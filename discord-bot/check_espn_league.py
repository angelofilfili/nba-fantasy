import os

from espn_api.basketball import League
from player_lookup import PLAYERS, find_player

from game_logs import get_recent_games

import unicodedata


def comparison_key(name):
    decomposed = unicodedata.normalize("NFKD", name.casefold())
    plain = "".join(char for char in decomposed if not unicodedata.combining(char))
    words = plain.replace(".", "").split()

    if words and words[-1] in {"jr", "sr", "ii", "iii", "iv"}:
        words.pop()

    return " ".join(words)



def normalize_name(name):
    return name.strip().casefold()


def main():
    espn_s2 = os.environ.get("ESPN_S2")
    swid = os.environ.get("ESPN_SWID")

    if not espn_s2 or not swid:
        print("Set ESPN_S2 and ESPN_SWID in this PowerShell terminal first.")
        return

    try:
        league = League(
            league_id=1710319639,
            year=2027,
            espn_s2=espn_s2,
            swid=swid,
        )
    except Exception as error:
        print(f"ESPN request failed: {type(error).__name__}")
        return

    print(f"Connected. Found {len(league.teams)} teams.")
    # for team in league.teams:
    #     print(team.team_name)
    team = league.teams[0]
    print(team.team_name)
    for player in team.roster:
        print(player.name)

    freeagents = league.free_agents(size=5)

    for player in freeagents:
        espn_name = player.name
        match = find_player(espn_name)

        if (
            not isinstance(match, dict)
            or match["name"].strip().casefold() != espn_name.strip().casefold()
        ):
            print(f"{espn_name} — No unique NBA match")
            continue

        print(f"\n{espn_name} — NBA ID: {match['player_id']}")
        recent_games = get_recent_games(match["player_id"], "2026-27", limit=5)

        if not recent_games:
            print("No recent games found.")
            break

        total = 0
        for game in recent_games:
            score = game["fantasy_points"]
            total += score
            print(f"{game['date']} | {game['matchup']} | {score:.1f} fantasy points")

        count = len(recent_games)
        average = total / count
        game_label = "game" if count == 1 else "games"
        print(f"Last {count} {game_label}: {average:.1f} Fantasy PPG")
        break


    freeagents = league.free_agents(size=1000)

    nba_names = {player["name"].strip().casefold() for player in PLAYERS}

    rostered_names = set()
    for team in league.teams:
        for player in team.roster:
            rostered_names.add(player.name.strip().casefold())

    available_names = {player.name.strip().casefold() for player in freeagents}
    unaccounted_for = nba_names - (rostered_names | available_names)

    print(f"\nESPN returned {len(freeagents)} available players.")
    print(f"NBA players missing from both ESPN lists: {len(unaccounted_for)}")

    for name in sorted(unaccounted_for)[:10]:
        print(f"- {name}")

    espn_by_key = {}
    for name in rostered_names | available_names:
        key = comparison_key(name)
        espn_by_key.setdefault(key, []).append(name)

    for nba_name in sorted(unaccounted_for):
        candidates = sorted(espn_by_key.get(comparison_key(nba_name), []))
        print(f"{nba_name} -> {', '.join(candidates) or 'No match after cleanup'}")



        
if __name__ == "__main__":
    main()