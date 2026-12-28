import os
import unicodedata

from espn_api.basketball import League
from player_lookup import PLAYERS
from nba_api.stats.endpoints import playergamelogs

import pandas as pd

from fantasy_scoring import calculate_fantasy_points


# Return a looser search key for comparing names across ESPN and NBA data.
def comparison_key(name):
    # Split accented letters into a base letter and a mark, then drop the marks.
    decomposed = unicodedata.normalize("NFKD", name.casefold())
    plain = "".join(char for char in decomposed if not unicodedata.combining(char))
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
        exact_index.setdefault(normalize_name(player["name"]), {})[player_id] = player
        fallback_index.setdefault(comparison_key(player["name"]), {})[player_id] = player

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

# Manually reported season-ending injuries for the 2026–27 season.
SEASON_ENDING_IDS = {1642349}  # Ajay Mitchell


def rank_free_agents(candidates, games, limit=10):
    by_id = {
        player["player_id"]: player
        for player in candidates
        if player["player_id"] not in SEASON_ENDING_IDS
    }
    eligible = games.loc[games["PLAYER_ID"].isin(by_id)].copy()
    eligible["GAME_DATE"] = pd.to_datetime(eligible["GAME_DATE"], format="mixed")
    newest = eligible.sort_values("GAME_DATE", ascending=False)
    last_five = newest.drop_duplicates(["PLAYER_ID", "GAME_ID"]).groupby("PLAYER_ID").head(5)

    rankings = []
    for player_id, player_games in last_five.groupby("PLAYER_ID"):
        if len(player_games) < 5:
            continue

        scores = [calculate_fantasy_points(row) for _, row in player_games.iterrows()]
        rankings.append({
            **by_id[player_id],
            "last_five_fantasy_ppg": float(sum(scores) / len(scores)),
            "last_five_minutes": float(pd.to_numeric(player_games["MIN"], errors="coerce").mean()),
        })

    return sorted(rankings, key=lambda player: player["last_five_fantasy_ppg"], reverse=True)[:limit]


def load_free_agent_rankings():
    league = League(
        league_id=1710319639,
        year=2027,
        espn_s2=os.environ["ESPN_S2"],
        swid=os.environ["ESPN_SWID"],
    )
    available = league.free_agents(size=1000)
    matched, _, _ = match_espn_players(available)
    rostered, _, _ = match_espn_players(
        player for team in league.teams for player in team.roster
    )
    # Only use ESPN's injury label when the spelling identifies one matched NBA player.
    injury_records = [
        player for player in available
        if getattr(player, "injuryStatus", None)
        and player.injuryStatus.upper() not in {"ACTIVE", "NORMAL", "HEALTHY"}
    ]
    statuses = {}
    for player in injury_records:
        status_match, _, _ = match_espn_players([player], matched.values())
        for player_id in status_match:
            statuses[player_id] = player.injuryStatus

    candidates = [
        {**player, "injury_status": statuses.get(player_id)}
        for player_id, player in matched.items()
        if player_id not in rostered
    ]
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


def main():
    if not os.environ.get("ESPN_S2") or not os.environ.get("ESPN_SWID"):
        print("Set ESPN_S2 and ESPN_SWID in this PowerShell terminal first.")
        return

    try:
        print(format_free_agent_rankings(load_free_agent_rankings()))
    except Exception as error:
        # The full error message can contain private ESPN credentials.
        print(f"Free-agent request failed: {type(error).__name__}")


if __name__ == "__main__":
    main()
