import asyncio
import discord
from discord.ext import commands
from discord import app_commands
from basta import Basta
from don_battleship import DonBattleShip


class GamesCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.basta_games = {}
        self.ship_games = {}

    # --- Backend Helper Methods for AI Tool Invocation / Programmatic Start ---

    async def start_basta_game(self, channel_id: int) -> str:
        channel = self.bot.get_channel(channel_id)
        if not channel:
            return "Error: Channel not found."
        chn = channel.name
        if chn in self.basta_games:
            return "Basta game is already running in this channel."

        basta = Basta()
        self.basta_games[chn] = basta
        genx = basta.start_yield()

        asyncio.create_task(self._run_basta_loop(channel, chn, basta, genx))
        return "Basta game started successfully."

    async def start_battleship_game(self, channel_id: int) -> str:
        channel = self.bot.get_channel(channel_id)
        if not channel:
            return "Error: Channel not found."
        chn = channel.name
        if chn in self.ship_games:
            return "Battleship game is already running in this channel."

        don_ship = DonBattleShip(chn)
        self.ship_games[chn] = don_ship
        genx = don_ship.start_yield()

        asyncio.create_task(self._run_battleship_loop(channel, chn, don_ship, genx))
        return "Don's Battleship game started successfully."

    # --- Loop Runners ---

    async def _run_basta_loop(self, channel, chn, basta, genx):
        try:
            for cmd, timex, en_cat, es_cat, llist, rest_time in genx:
                if chn not in self.basta_games:
                    break
                if cmd == "start":
                    await channel.send(
                        f"category: {en_cat} categoría: {es_cat}\n"
                        f"letters letras: {llist}\nStarted: {rest_time} sec"
                    )
                    await asyncio.sleep(timex)
                elif cmd == "inform":
                    await channel.send(f"Basta Juego:\n{rest_time} sec")
                    await asyncio.sleep(timex)
                elif cmd == "result":
                    res = basta.result()
                    await channel.send(f"Basta Juego:\n{res}")
                    if chn in self.basta_games:
                        del self.basta_games[chn]
        except Exception:
            if chn in self.basta_games:
                del self.basta_games[chn]

    async def _run_battleship_loop(self, channel, chn, don_ship, genx):
        try:
            for cmd, timex in genx:
                if chn not in self.ship_games:
                    break
                if cmd == "start":
                    _, image_path = don_ship.inform(True)
                    await channel.send("Don's Battle ship:\n", file=discord.File(image_path))
                    await asyncio.sleep(timex)
                elif cmd == "inform":
                    res, image_path = don_ship.inform(True)
                    await channel.send(f"Don's Battle ship:\n{res}\n", file=discord.File(image_path))
                    await asyncio.sleep(timex)
                elif cmd == "result":
                    res, image_path = don_ship.result()
                    await channel.send(f"Don's Battle ship:\n{res}\n", file=discord.File(image_path))
                    if chn in self.ship_games:
                        del self.ship_games[chn]
        except Exception:
            if chn in self.ship_games:
                del self.ship_games[chn]

    # --- Slash Commands Group ---
    game_group = app_commands.Group(name="game", description="Play or manage server games (Basta & Battleship)")

    # --- Basta Subcommands ---
    basta_group = app_commands.Group(name="basta", description="Basta game commands", parent=game_group)

    @basta_group.command(name="start", description="Start the Basta game in this channel")
    async def basta_start(self, interaction: discord.Interaction):
        result_msg = await self.start_basta_game(interaction.channel_id)
        await interaction.response.send_message(
            result_msg, ephemeral=("already running" in result_msg or "Error" in result_msg)
        )

    @basta_group.command(name="rules", description="Show the rules of Basta")
    async def basta_rules(self, interaction: discord.Interaction):
        basta = Basta()
        rules = basta.rules()
        image_path = basta.game_pic()
        await interaction.response.send_message(f"Basta Juego:\n{rules}\n\n", file=discord.File(image_path))

    @basta_group.command(name="end", description="End the active Basta game in this channel")
    async def basta_end(self, interaction: discord.Interaction):
        chn = interaction.channel.name
        if chn in self.basta_games:
            self.basta_games[chn].end()
            del self.basta_games[chn]
            await interaction.response.send_message("Basta game has been ended.")
        else:
            await interaction.response.send_message("No active Basta game running in this channel.", ephemeral=True)

    # --- Battleship Subcommands ---
    ship_group = app_commands.Group(name="ship", description="Don's Battleship game commands", parent=game_group)

    @ship_group.command(name="start", description="Start Don's Battleship game in this channel")
    async def ship_start(self, interaction: discord.Interaction):
        result_msg = await self.start_battleship_game(interaction.channel_id)
        await interaction.response.send_message(
            result_msg, ephemeral=("already running" in result_msg or "Error" in result_msg)
        )

    @ship_group.command(name="rules", description="Show the rules of Don's Battleship")
    async def ship_rules(self, interaction: discord.Interaction):
        don_ship = DonBattleShip()
        rules = don_ship.rules()
        image_path = don_ship.game_pic()
        await interaction.response.send_message(f"Don's Battle ship:\n{rules}\n", file=discord.File(image_path))

    @ship_group.command(name="end", description="End the active Battleship game in this channel")
    async def ship_end(self, interaction: discord.Interaction):
        chn = interaction.channel.name
        if chn in self.ship_games:
            self.ship_games[chn].end()
            del self.ship_games[chn]
            await interaction.response.send_message("Battleship game has been ended.")
        else:
            await interaction.response.send_message("No active Battleship game running in this channel.", ephemeral=True)

    # --- Listener for In-Game Submissions (Answers / Coordinates) ---
    @commands.Cog.listener()
    async def on_message(self, message: discord.Message):
        if message.author == self.bot.user or not isinstance(message.author, discord.Member):
            return

        chn = message.channel.name

        # --- Basta Active Input Handler ---
        if chn in self.basta_games:
            self.basta_games[chn].add(f"{message.author.name} {message.author.global_name}", message.content)
            try:
                await message.delete()
            except Exception:
                pass
            reply_msg = (
                f"Basta Juego:\n{message.author.global_name}\n"
                "en: Keep Adding. There is still time\n"
                "es: Sigue añadiendo, todavía hay tiempo\n"
            )
            await message.channel.send(reply_msg)
            return

        # --- Battleship Active Input Handler ---
        if chn in self.ship_games:
            vv = self.ship_games[chn].add(f"{message.author.name} {message.author.global_name}", message.content)
            if vv == -1:
                await message.channel.send("Don's Battle ship:\nPlease check the coordinate format and range")
            elif vv == -2:
                await message.channel.send("Don's Battle ship:\nYou already tried. Wait the next iteration from the spy")
            elif vv == 0:
                await message.channel.send("Don's Battle ship:\nIt's already targeted. Try other targets")


async def setup(bot: commands.Bot):
    await bot.add_cog(GamesCog(bot))
