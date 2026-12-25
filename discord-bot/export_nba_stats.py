from nba_api.stats.endpoints import leaguedashplayerstats

import json
from pathlib import Path

weights = {
    "FGM": 2,
    "FGA": -1,
    "FTM": 1,
    "FTA": -1,
    "FG3M": 1,
    "REB": 1,
    "AST": 2,
    "STL": 4,
    "BLK": 4,
    "TOV": -2,
    "PTS": 1,
}

def calculate_fantasy_points(stats):
    total = 0
    for stat, weight in weights.items():
        total += stats[stat] * weight
    return total


request = leaguedashplayerstats.LeagueDashPlayerStats(
    season="2026-27",
    per_mode_detailed="PerGame",
    timeout=15,
)

dataframe = request.get_data_frames()[0]
columns = ["PLAYER_NAME","TEAM_ABBREVIATION","PTS"]
print(dataframe[columns].head())

player_list = []

for index, row in dataframe.iterrows():

    fantasy_ppg = round(float(calculate_fantasy_points(row)),1)

    player_dict = {
        "name": row["PLAYER_NAME"],
        "team": row["TEAM_ABBREVIATION"],
        "ppg": float(row["PTS"]),
        "fantasy_ppg": fantasy_ppg
    }

    player_list.append(player_dict)

output_path = Path(__file__).with_name("players_2026_27.json")
with output_path.open("w", encoding="utf-8") as file:
    json.dump(player_list, file, indent=2)