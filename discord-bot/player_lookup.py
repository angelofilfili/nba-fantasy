import json
from pathlib import Path

def load_players():
    path = Path(__file__).with_name("players_2026_27.json")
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

def top_scores(limit, team = None, stat="ppg"):
    selected = []

    if team == None:
        selected = PLAYERS
    else:
        for player in PLAYERS:
            if player["team"].casefold() == team.strip().casefold():
                selected.append(player)

    def stat_value(player):
        return player[stat]

    ranked = sorted(selected, key=stat_value, reverse=True)
    return ranked[:limit]

def suggest_player_names(text):

    text = text.strip().casefold()
    matches = []

    if len(text) == 0:
        return matches

    for player in PLAYERS:
        if player["name"].casefold().startswith(text):
            matches.append(player["name"])

    return matches