import discord
from discord.ext import commands
from discord import app_commands

from player_lookup import find_player
from player_lookup import top_scores
from player_lookup import suggest_player_names

import os

class FantasyBot(commands.Bot):
    async def setup_hook(self):
        await self.tree.sync()


bot = FantasyBot(command_prefix="!", intents=discord.Intents.default())

@bot.tree.command(name="player", description="Look up a player's sample stats")
async def player(interaction: discord.Interaction, name: str):

    result = find_player(name)

    if result is None:
        message = f'I couldn’t find a player named "{name}".'

    elif isinstance(result,list):
        names = []
        for item in result:
            names.append(item["name"])
        message = ", ".join(names)

    else:
        message = f'{result["name"]} {result["team"]} - {result["ppg"]} PPG'

    await interaction.response.send_message(message)

@player.autocomplete("name")
async def suggest_players(interaction: discord.Interaction, current: str):
    names = suggest_player_names(current)
    choices = []

    for name in names[:25]:
        choice = app_commands.Choice(name=name, value=name)
        choices.append(choice)
    return choices



@bot.tree.command(name="leaders", description="Sort by highest PPG scorers")
async def leaders(interaction: discord.Interaction, limit: int, team: str | None = None):
    if limit < 1:
        message = "Please provide a positive number."
        await interaction.response.send_message(message)
        return
    
    leaderboard = top_scores(limit,team)

    if len(leaderboard) == 0:
        message = f'No players found for team "{team}".'
        await interaction.response.send_message(message)
        return

    adapted = []

    for rank, player in enumerate(leaderboard, start=1):
        adapted.append(f"{rank}. {player["name"]} - {player["ppg"]} PPG")

    message = "\n".join(adapted)

    await interaction.response.send_message(message)




if __name__ == "__main__":
    token = os.environ["DISCORD_BOT_TOKEN"]
    bot.run(token)
