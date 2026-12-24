import json
from pathlib import Path

def load_players():
    path = Path(__file__).with_name("players.json")
    with path.open(encoding="utf-8") as file:
        return json.load(file)

PLAYERS = load_players()

def find_player(name):
    name = name.strip().casefold()
    for player in PLAYERS:
        fix_name = player["name"].strip().casefold()
        if fix_name == name:
            return player

    matches = []

    for player in PLAYERS:
        fix_name = player["name"].split()[0].strip().casefold()
        if fix_name == name:
            matches.append(player)

    if len(matches) > 1:
        return matches
    elif len(matches) == 1:
        return matches[0]

    return None

def top_scores(limit):
    ranked = sorted(PLAYERS, key=lambda player: player["ppg"], reverse=True)
    return ranked[:limit]