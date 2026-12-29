import discord
from discord.ext import commands, tasks
from discord import app_commands

from player_lookup import find_player
from player_lookup import top_scores
from player_lookup import suggest_player_names

import os
from pathlib import Path
import asyncio
import json
import logging
from time import monotonic
from check_espn_league import (
    fetch_latest_recap,
    fetch_ready_recap,
    format_free_agent_rankings,
    load_free_agent_rankings,
)
from game_logs import get_recent_games

from requests.exceptions import Timeout
from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent
RECAP_STATE_PATH = PROJECT_ROOT / ".weekly_recap_state.json"
load_dotenv(PROJECT_ROOT / ".env")

STAT_LABELS = {
    "ppg": "Points per game (PPG)",
    "fantasy_ppg": "Fantasy PPG",
}

class FantasyBot(commands.Bot):
    async def setup_hook(self):
        await self.tree.sync()
        if os.environ.get("ESPN_RECAP_CHANNEL_ID"):
            weekly_recap.start()


bot = FantasyBot(command_prefix="!", intents=discord.Intents.default())


@tasks.loop(hours=1)
async def weekly_recap():
    logger = logging.getLogger("discord.recap")
    try:
        channel_id = int(os.environ["ESPN_RECAP_CHANNEL_ID"])
        guild_id = int(os.environ["ESPN_DISCORD_GUILD_ID"])
        channel = bot.get_channel(channel_id)
        if channel is None:
            channel = await bot.fetch_channel(channel_id)
        if not isinstance(channel, discord.TextChannel) or channel.guild.id != guild_id:
            logger.warning("Weekly recap channel must be a text channel in the configured league server.")
            return

        recap = await asyncio.to_thread(fetch_ready_recap)
        if recap is None:
            return

        season, period, message = recap
        try:
            state = json.loads(RECAP_STATE_PATH.read_text(encoding="utf-8"))
        except FileNotFoundError:
            state = {}

        season_key = str(season)
        if period <= state.get(season_key, 0):
            return

        # Prepare the state before sending, then record it only after Discord accepts the post.
        state[season_key] = period
        pending = RECAP_STATE_PATH.with_suffix(".json.tmp")
        pending.write_text(json.dumps(state, indent=2), encoding="utf-8")
        await channel.send(message, allowed_mentions=discord.AllowedMentions.none())
        pending.replace(RECAP_STATE_PATH)
    except Exception as error:
        # ESPN errors can contain session credentials.
        logger.warning("Weekly recap check failed: %s", type(error).__name__)


@weekly_recap.before_loop
async def wait_for_recap_startup():
    await bot.wait_until_ready()


@bot.tree.command(name="recap_preview", description="Recapping the previous matchup")
async def recap_preview(interaction: discord.Interaction):
    if interaction.guild_id is None or str(interaction.guild_id) != os.environ.get("ESPN_DISCORD_GUILD_ID"):
        await interaction.response.send_message("Check failed.", ephemeral=True)
        return
    if interaction.user.id != interaction.guild.owner_id:
        await interaction.response.send_message("Check failed.", ephemeral=True)
        return
    # A public defer lets everyone in the channel see the completed recap.
    await interaction.response.defer()
    try:
        message = await asyncio.to_thread(fetch_latest_recap)
    except Exception as error:
        # ESPN errors can contain session credentials.
        logging.getLogger("discord.recap").warning(
            "ESPN recap failed: %s", type(error).__name__
        )
        message = "The ESPN recap is unavailable right now."

    await interaction.edit_original_response(
        content=message,
        allowed_mentions=discord.AllowedMentions.none(),
    )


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
        message = f'{result["name"]} {result["team"]} - {result["ppg"]} PPG · {result["fantasy_ppg"]:.1f} Fantasy PPG'
        await interaction.response.defer()
        try:
            recent_games = await asyncio.to_thread(get_recent_games, result["player_id"], "2026-27")
        except Timeout:
            message += "\nRecent games unavailable: the NBA request timed out."
        else:
            if not recent_games:
                message += "\nNo recent games found."
            else:
                lines = []
                total = 0

                for game in recent_games:
                    score = game["fantasy_points"]
                    lines.append(
                        f"{game['date']} | {game['matchup']} | {score:.1f} fantasy points"
                    )
                    total += score

                count = len(recent_games)
                average = total / count
                if count == 1:
                    game_label = "game"
                else:
                    game_label = "games"
                lines.append(f"Last {count} {game_label}: {average:.1f} Fantasy PPG")

                message += "\n\n" + "\n".join(lines)
        await interaction.edit_original_response(content=message)
        return
    await interaction.response.send_message(message)

@player.autocomplete("name")
async def suggest_players(interaction: discord.Interaction, current: str):
    names = suggest_player_names(current)
    choices = []

    for name in names[:25]:
        choice = app_commands.Choice(name=name, value=name)
        choices.append(choice)
    return choices



@bot.tree.command(name="leaders", description="Sort by highest PPG or Fantasy PPG scorers")
async def leaders(interaction: discord.Interaction, limit: int, team: str | None = None, stat: str="ppg"):
    if limit < 1:
        message = "Please provide a positive number."
        await interaction.response.send_message(message)
        return

    if stat not in ("ppg","fantasy_ppg"):
        message = 'Please provide a stat (ppg or fantasy_ppg).'
        await interaction.response.send_message(message)
        return
    
    leaderboard = top_scores(limit,team,stat)

    if len(leaderboard) == 0:
        message = f'No players found for team "{team}".'
        await interaction.response.send_message(message)
        return

    adapted = []

    for rank, player in enumerate(leaderboard, start=1):
        if (stat == "ppg"):
            adapted.append(f"{rank}. {player["name"]} - {player["ppg"]} PPG")
        elif (stat == "fantasy_ppg"):
            adapted.append(f"{rank}. {player["name"]} - {player["fantasy_ppg"]} Fantasy PPG")

    message = "\n".join(adapted)

    await interaction.response.send_message(message)

@leaders.autocomplete("stat")
async def suggest_stats(interaction: discord.Interaction, current: str):
    choices = []
    current = current.strip().casefold()
    for key, label in STAT_LABELS.items():
        if current in label.casefold() or current in key:
            choice = app_commands.Choice(name=label, value=key)
            choices.append(choice)
    return choices[:25]


        





FREE_AGENTS_CACHE_SECONDS = 600
free_agents_lock = asyncio.Lock()
free_agents_reply = ""
free_agents_expires_at = 0.0


@bot.tree.command(name="freeagents", description="Rank available players by their last five fantasy scores")
async def freeagents(interaction: discord.Interaction):
    global free_agents_reply, free_agents_expires_at

    # The ESPN league is private. Serve its rankings only in the configured server.
    if interaction.guild_id is None or str(interaction.guild_id) != os.environ.get("ESPN_DISCORD_GUILD_ID"):
        await interaction.response.send_message("This command is available in the configured league server.", ephemeral=True)
        return

    if not os.environ.get("ESPN_S2") or not os.environ.get("ESPN_SWID"):
        await interaction.response.send_message(
            "ESPN credentials are missing from the bot's startup terminal.",
            ephemeral=True,
        )
        return

    await interaction.response.defer()
    async with free_agents_lock:
        if monotonic() >= free_agents_expires_at:
            try:
                rankings = await asyncio.to_thread(load_free_agent_rankings)
            except Exception as error:
                # ESPN errors can contain session credentials.
                logging.getLogger("discord.freeagents").warning(
                    "Free-agent rankings failed: %s", type(error).__name__
                )
                message = "Free-agent rankings are unavailable right now."
            else:
                free_agents_reply = format_free_agent_rankings(rankings)
                free_agents_expires_at = monotonic() + FREE_AGENTS_CACHE_SECONDS
                message = free_agents_reply
        else:
            message = free_agents_reply

    await interaction.edit_original_response(content=message)


if __name__ == "__main__":
    token = os.environ["DISCORD_BOT_TOKEN"]
    bot.run(token)
