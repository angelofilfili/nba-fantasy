from nba_api.stats.endpoints import leaguedashplayerstats

import json
from pathlib import Path


request = leaguedashplayerstats.LeagueDashPlayerStats(
    season="2023-24",
    per_mode_detailed="PerGame",
    timeout=15,
)

dataframe = request.get_data_frames()[0]
columns = ["PLAYER_NAME","TEAM_ABBREVIATION","PTS"]
print(dataframe[columns].head())

player_list = []

for index, row in dataframe.iterrows():
    player_dict = {
        "name": row["PLAYER_NAME"],
        "team": row["TEAM_ABBREVIATION"],
        "ppg": float(row["PTS"])
    }

    player_list.append(player_dict)

print(len(player_list))
print(player_list[0])
print(player_list[1])

output_path = Path(__file__).with_name("players_2023_24.json")
with output_path.open("w", encoding="utf-8") as file:
    json.dump(player_list, file, indent=2)