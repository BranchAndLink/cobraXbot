import discord
from discord.ext import commands
from discord import app_commands
import sqlite3

DB_PATH = "warnings.db"

class Moderation(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.conn = sqlite3.connect(DB_PATH)
        self.cursor = self.conn.cursor()
        self.cursor.execute("""
            CREATE TABLE IF NOT EXISTS warnings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                guild_id INTEGER,
                user_id INTEGER,
                reason TEXT,
                moderator_id INTEGER,
                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        """)
        self.conn.commit()

    # --- Backend Helper Methods for AI Tool Invocation ---

    def db_warn_user(self, guild_id: int, user_id: int, reason: str, moderator_id: int) -> int:
        self.cursor.execute(
            "INSERT INTO warnings (guild_id, user_id, reason, moderator_id) VALUES (?, ?, ?, ?)",
            (guild_id, user_id, reason, moderator_id)
        )
        self.conn.commit()
        return self.cursor.lastrowid

    def db_list_warns(self, guild_id: int, user_id: int) -> list:
        self.cursor.execute(
            "SELECT reason, timestamp, moderator_id FROM warnings WHERE user_id = ? AND guild_id = ?",
            (user_id, guild_id)
        )
        return self.cursor.fetchall()

    def db_clear_warns(self, guild_id: int, user_id: int) -> int:
        self.cursor.execute(
            "DELETE FROM warnings WHERE user_id = ? AND guild_id = ?",
            (user_id, guild_id)
        )
        self.conn.commit()
        return self.cursor.rowcount

    # --- Slash Commands ---

    @app_commands.command(name="warn", description="Warn a user")
    async def warn(self, interaction: discord.Interaction, user: discord.User, reason: str):
        self.db_warn_user(interaction.guild.id, user.id, reason, interaction.user.id)

        # DM the user
        try:
            await user.send(f"⚠️ You have been warned in {interaction.guild.name} for: {reason}")
        except discord.Forbidden:
            await interaction.channel.send(f"⚠️ Could not DM {user.mention}, but warning logged.")

        # Public notice
        await interaction.channel.send(f"⚠️ {user.mention} has been warned for: {reason}")

        # Ephemeral confirmation
        await interaction.response.send_message(f"✅ Warning logged for {user}.", ephemeral=True)

    @app_commands.command(name="list_warns", description="List warnings for a user")
    async def list_warns(self, interaction: discord.Interaction, user: discord.User):
        rows = self.db_list_warns(interaction.guild.id, user.id)

        if not rows:
            await interaction.response.send_message(f"{user} has no warnings in this server.", ephemeral=True)
            return

        msg = f"📋 Warnings for {user} in {interaction.guild.name}:\n"
        for idx, (reason, timestamp, mod_id) in enumerate(rows, start=1):
            msg += f"{idx}. {reason} (by <@{mod_id}> at {timestamp})\n"

        await interaction.response.send_message(msg, ephemeral=True)

    @app_commands.command(name="clear_warns", description="Clear all warnings for a user in this server")
    async def clear_warns(self, interaction: discord.Interaction, user: discord.User):
        self.db_clear_warns(interaction.guild.id, user.id)
        await interaction.channel.send(f"🗑️ Cleared all warnings for {user.mention} in {interaction.guild.name}.")
        await interaction.response.send_message(f"✅ Warnings cleared for {user}.", ephemeral=True)

    @app_commands.command(name="clear", description="Bulk delete up to 5000 recent messages")
    async def clear(self, interaction: discord.Interaction, amount: int):
        if amount < 1 or amount > 5000:
            await interaction.response.send_message("Bro, give me a number between 1 and 5000.", ephemeral=True)
            return

        deleted_total = 0
        remaining = amount
        while remaining > 0:
            batch = min(remaining, 100)
            deleted = await interaction.channel.purge(limit=batch)
            deleted_total += len(deleted)
            remaining -= batch

        await interaction.response.send_message(f"✅ Deleted {deleted_total} messages (only those <14 days old).", ephemeral=True)

    @app_commands.command(name="slowmode", description="Set channel slowmode in seconds")
    async def slowmode(self, interaction: discord.Interaction, seconds: int):
        await interaction.channel.edit(slowmode_delay=seconds)
        await interaction.response.send_message(f"🐢 Slowmode set to {seconds} seconds.", ephemeral=True)

    @app_commands.command(name="mod_help", description="Show moderation commands help")
    async def mod_help(self, interaction: discord.Interaction):
        help_text = (
            f"**Moderation Commands for {interaction.guild.name}:**\n"
            "• `/clear <amount>` → Bulk delete messages (<14 days)\n"
            "• `/warn @user <reason>` → Warn a user (DM + public notice)\n"
            "• `/list_warns @user` → Show warnings for a user in this server\n"
            "• `/clear_warns @user` → Clear all warnings for a user in this server\n"
            "• `/slowmode <seconds>` → Set channel slowmode\n"
            "• `/mod_help` → Show this help menu"
        )
        await interaction.response.send_message(help_text, ephemeral=True)

async def setup(bot):
    await bot.add_cog(Moderation(bot))
