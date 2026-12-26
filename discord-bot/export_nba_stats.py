from nba_api.stats.endpoints import leaguedashplayerstats

import json
from pathlib import Path

from fantasy_scoring import calculate_fantasy_points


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
        "fantasy_ppg": fantasy_ppg,
        "player_id": row["PLAYER_ID"]
    }

    player_list.append(player_dict)

output_path = Path(__file__).with_name("players_2026_27.json")
with output_path.open("w", encoding="utf-8") as file:
    json.dump(player_list, file, indent=2)