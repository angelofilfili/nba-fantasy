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