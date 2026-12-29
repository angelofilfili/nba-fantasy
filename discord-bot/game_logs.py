from nba_api.stats.endpoints import playergamelog
import pandas as pd

from fantasy_scoring import calculate_fantasy_points

def get_recent_games(player_id: int, season: str, limit: int = 5):
    if limit < 1:
        raise ValueError("limit must be positive")

    request = playergamelog.PlayerGameLog(
        player_id=player_id,
        season=season,
        season_type_all_star="Regular Season",
        timeout=15,
    )
    games = request.get_data_frames()[0]
    games["GAME_DATE"] = pd.to_datetime(games["GAME_DATE"], format="mixed")
    recent_games = games.sort_values("GAME_DATE", ascending=False).head(limit)

    results = []
    for _, row in recent_games.iterrows():
        results.append({
            "date": row["GAME_DATE"].strftime("%Y-%m-%d"),
            "matchup": row["MATCHUP"],
            "fantasy_points": float(calculate_fantasy_points(row)),
        })
    return results


if __name__ == "__main__":
    recent_games = get_recent_games(2544, "2026-27")
    for game in recent_games:
        print(f"{game['date']} | {game['matchup']} | {game['fantasy_points']:.1f} fantasy points")

    if recent_games:
        total = 0
        for game in recent_games:
            total += game["fantasy_points"]
        average = total / len(recent_games)
        print(f"Last {len(recent_games)} games: {average:.1f} Fantasy PPG")
    else:
        print("No games found.")


