"""Read ESPN league data and preview free-agent rankings and matchup recaps."""

import os
import unicodedata
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv
from espn_api.basketball import League
from nba_api.stats.endpoints import playergamelogs

from fantasy_scoring import calculate_fantasy_points
from player_lookup import PLAYERS


# Player matching


# Return a looser search key for comparing names across ESPN and NBA data.
def comparison_key(name):
    # Split accented letters into a base letter and a mark, then drop the marks.
    decomposed = unicodedata.normalize("NFKD", name.casefold())
    plain_characters = []
    for character in decomposed:
        if not unicodedata.combining(character):
            plain_characters.append(character)
    plain = "".join(plain_characters)
    words = plain.replace(".", "").split()

    # Check that the list has words before looking at its last item with [-1].
    if words and words[-1] in {"jr", "sr", "ii", "iii", "iv"}:
        words.pop()

    return " ".join(words)
# This stricter helper trims spaces and ignores case while preserving accents.
def normalize_name(name):
    return name.strip().casefold()


def match_espn_players(espn_players, nba_players=PLAYERS):
    """Return NBA records by ID, plus unmatched and ambiguous ESPN names."""
    # Both indexes group NBA records by name. The inner dictionaries use NBA IDs
    # so repeated records for the same player count as one candidate.
    exact_index = {}
    fallback_index = {}
    for player in nba_players:
        player_id = player["player_id"]
        exact_name = normalize_name(player["name"])
        loose_name = comparison_key(player["name"])

        if exact_name not in exact_index:
            exact_index[exact_name] = {}
        exact_index[exact_name][player_id] = player

        if loose_name not in fallback_index:
            fallback_index[loose_name] = {}
        fallback_index[loose_name][player_id] = player

    matched_by_id = {}
    unmatched = []
    ambiguous = []

    for espn_player in espn_players:
        name = espn_player.name
        candidates = exact_index.get(normalize_name(name))
        # Try the accent and suffix cleanup only when the exact lookup finds no records.
        if not candidates:
            candidates = fallback_index.get(comparison_key(name))

        if not candidates:
            unmatched.append(name)
        elif len(candidates) > 1:
            # A name shared by several NBA IDs needs more information to resolve.
            ambiguous.append(name)
        else:
            # Key the results by NBA ID so each player can be ranked only once.
            matched_by_id.update(candidates)

    return matched_by_id, unmatched, ambiguous

# Free-agent rankings

# Manually reported season-ending injuries for the 2026–27 season.
SEASON_ENDING_IDS = {1642349}  # Ajay Mitchell


def rank_free_agents(candidates, games, limit=10):
    by_id = {}
    for player in candidates:
        player_id = player["player_id"]
        if player_id not in SEASON_ENDING_IDS:
            by_id[player_id] = player
    eligible = games.loc[games["PLAYER_ID"].isin(by_id)].copy()
    eligible["GAME_DATE"] = pd.to_datetime(eligible["GAME_DATE"], format="mixed")
    # Sort first so each player's group starts with their most recent game.
    newest = eligible.sort_values("GAME_DATE", ascending=False)
    last_five = newest.drop_duplicates(["PLAYER_ID", "GAME_ID"]).groupby("PLAYER_ID").head(5)

    rankings = []
    for player_id, player_games in last_five.groupby("PLAYER_ID"):
        if len(player_games) < 5:
            continue

        scores = []
        for _, game in player_games.iterrows():
            score = calculate_fantasy_points(game)
            scores.append(score)
        rankings.append({
            **by_id[player_id],
            "last_five_fantasy_ppg": float(sum(scores) / len(scores)),
            "last_five_minutes": float(pd.to_numeric(player_games["MIN"], errors="coerce").mean()),
        })

    def recent_fantasy_average(player):
        return player["last_five_fantasy_ppg"]

    ranked = sorted(rankings, key=recent_fantasy_average, reverse=True)
    return ranked[:limit]


def load_free_agent_rankings():
    # ESPN supplies availability. The NBA game log supplies the stats we score.
    league = League(
        league_id=1710319639,
        year=2027,
        espn_s2=os.environ["ESPN_S2"],
        swid=os.environ["ESPN_SWID"],
    )
    available = league.free_agents(size=1000)
    matched, _, _ = match_espn_players(available)
    roster_players = []
    for team in league.teams:
        for player in team.roster:
            roster_players.append(player)
    rostered, _, _ = match_espn_players(roster_players)
    # Only use ESPN's injury label when the spelling identifies one matched NBA player.
    injury_records = []
    for player in available:
        status = getattr(player, "injuryStatus", None)
        if status and status.upper() not in {"ACTIVE", "NORMAL", "HEALTHY"}:
            injury_records.append(player)
    statuses = {}
    for player in injury_records:
        status_match, _, _ = match_espn_players([player], matched.values())
        for player_id in status_match:
            statuses[player_id] = player.injuryStatus

    candidates = []
    for player_id, player in matched.items():
        if player_id in rostered:
            continue

        candidate = player.copy()
        candidate["injury_status"] = statuses.get(player_id)
        candidates.append(candidate)
    if not candidates:
        return []

    request = playergamelogs.PlayerGameLogs(
        season_nullable="2026-27",
        season_type_nullable="Regular Season",
        timeout=30,
    )
    return rank_free_agents(candidates, request.get_data_frames()[0])


def format_free_agent_rankings(rankings):
    if not rankings:
        return "No available players with five scored games were found."

    lines = [f"🔥 Top {len(rankings)} Available Players · Last 5 Games (includes waivers)"]
    for rank, player in enumerate(rankings, start=1):
        line = (
            f"{rank}. **{player['name']}** — {player['last_five_fantasy_ppg']:.1f} Fantasy PPG"
            f" · Season: {player['fantasy_ppg']:.1f}"
        )
        if pd.notna(player["last_five_minutes"]):
            line += f" · {player['last_five_minutes']:.1f} MPG"
        if player.get("injury_status"):
            line += f" · ⚠️ {player['injury_status']}"
        lines.append(line)
    return "\n".join(lines)


# Matchup recap

def is_ready_for_recap(period, current_period, matchups):
    # Wait for ESPN to move to a new period and report a winner for every matchup.
    if period >= current_period:
        return False

    if not matchups:
        return False

    for matchup in matchups:
        if matchup.winner not in {"HOME", "AWAY"}:
            return False

    return True


def build_weekly_recap(period, matchups):
    lines = [f"🏀 Matchup Period {period} Recap"]

    for box in matchups:
        home = f"{box.home_team.team_name} {box.home_score:.0f}"
        away = f"{box.away_team.team_name} {box.away_score:.0f}"

        if box.winner == "HOME":
            winner = home
            opponent = away
        else:
            winner = away
            opponent = home
        lines.append(f"🏆 {winner} — {opponent}")

    return "\n".join(lines)


def latest_recap_data(league):
    current_period = league.currentMatchupPeriod
    prev_period = current_period - 1
    if prev_period < 1:
        return None, "No previous matchup period yet."
    previous_matchups = league.box_scores(matchup_period=prev_period)
    if not is_ready_for_recap(prev_period, current_period, previous_matchups):
        return None, "The previous matchup period isn't ready for a recap yet."

    return prev_period, build_weekly_recap(prev_period, previous_matchups)


def load_latest_recap(league):
    _, message = latest_recap_data(league)
    return message


def connect_recap_league():
    return League(
        league_id=1710319639,
        year=2027,
        espn_s2=os.environ["ESPN_S2"],
        swid=os.environ["ESPN_SWID"],
    )


def fetch_latest_recap():
    return load_latest_recap(connect_recap_league())


def fetch_ready_recap():
    league = connect_recap_league()
    period, message = latest_recap_data(league)
    if period is None:
        return None
    return league.year, period, message

# Standalone PowerShell preview

def main():
    load_dotenv(Path(__file__).resolve().parent.parent / ".env")
    if not os.environ.get("ESPN_S2") or not os.environ.get("ESPN_SWID"):
        print("Set ESPN_S2 and ESPN_SWID in this PowerShell terminal first.")
        return

    try:
        print(format_free_agent_rankings(load_free_agent_rankings()))
    except Exception as error:
        # The full error message can contain private ESPN credentials.
        print(f"Free-agent request failed: {type(error).__name__}")

    league = League(
            league_id=1710319639,
            year=2027,
            espn_s2=os.environ["ESPN_S2"],
            swid=os.environ["ESPN_SWID"],
        )

    try:
        matchups = league.box_scores()
    except Exception as error:
        print(f"ESPN matchup request failed: {type(error).__name__}")
        return

    print("\n🏀 Current ESPN Matchups")

    for matchup in matchups:
        away_name = getattr(matchup.away_team, "team_name", "BYE")
        home_name = getattr(matchup.home_team, "team_name", "BYE")

        if away_name == "BYE" or home_name == "BYE":
            if away_name == "BYE":
                team_name = home_name
            else:
                team_name = away_name
            print(f"{team_name} has a bye.")
            continue

        print(
            f"{away_name} {matchup.away_score:.0f}"
            f" — {matchup.home_score:.0f} {home_name}"
        )

    current_period = league.currentMatchupPeriod
    # print(current_period)

    if current_period <= 1:
        print("No previous matchup period to compare yet.")
        return

    try:
        previous_matchups = league.box_scores(matchup_period=current_period - 1)
    except Exception as error:
        print(f"ESPN matchup request failed: {type(error).__name__}")
        return

    for period, boxes in (
        (current_period, matchups),
        (current_period - 1, previous_matchups),
    ):
        print(f"\nMatchup period {period}")
        for box in boxes:
            away = getattr(box.away_team, "team_name", "BYE")
            home = getattr(box.home_team, "team_name", "BYE")
            print(f"{away} vs. {home} → ESPN winner field: {box.winner}")

    previous_period = current_period - 1

    print(
        f"Period {previous_period} ready for recap: "
        f"{is_ready_for_recap(previous_period, current_period, previous_matchups)}"
    )
    print(
        f"Period {current_period} ready for recap: "
        f"{is_ready_for_recap(current_period, current_period, matchups)}"
    )

    if current_period - 1 == 10 and is_ready_for_recap(
        10, current_period, previous_matchups
    ):
        print()
        print(build_weekly_recap(10, previous_matchups))

if __name__ == "__main__":
    main()
