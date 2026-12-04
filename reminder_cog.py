import discord
from discord.ext import commands
from discord import app_commands
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from datetime import datetime, timedelta
import uuid
import re


scheduler = AsyncIOScheduler()
scheduler.start()

class Reminders(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    # --- Backend Helper Methods for AI Tool Invocation ---

    def db_create_reminder(self, guild_id: int, channel_id: int, user_id: int, time_str: str, message: str, **kwargs) -> str:
        now = datetime.now()
        run_time = None

        # Parse absolute datetime
        try:
            run_time = datetime.strptime(time_str, "%Y-%m-%d %H:%M")
        except ValueError:
            # Relative options
            if time_str.startswith("tomorrow"):
                try:
                    match = re.match(r"tomorrow\s*(\d{1,2}):(\d{2})", time_str)
                    if match:
                        hh = int(match.group(1))
                        mm = int(match.group(2))
                        run_time = (now + timedelta(days=1)).replace(hour=hh, minute=mm, second=0)
                except Exception:
                    pass
            elif time_str.startswith("in"):
                try:
                    match = re.match(r"in\s*(\d+)([hm])", time_str)
                    if match:
                        val = int(match.group(1))
                        unit = match.group(2)
                        if unit == "h":
                            run_time = now + timedelta(hours=val)
                        elif unit == "m":
                            run_time = now + timedelta(minutes=val)
                except Exception:
                    pass

        if not run_time:
            raise ValueError("Format must be YYYY-MM-DD HH:MM, 'tomorrow HH:MM', or 'in Xh/Xm'")

        job_id = str(uuid.uuid4())
        scheduler.add_job(
            self.send_reminder,
            "date",
            run_date=run_time,
            id=job_id,
            args=[guild_id, channel_id, user_id, message]
        )
        return job_id

    def db_remove_reminder(self, job_id: str) -> bool:
        try:
            scheduler.remove_job(job_id)
            return True
        except Exception:
            return False

    # --- Slash Commands ---

    @app_commands.command(name="remindat", description="Set a reminder at datetime or relative time")
    async def remind_at(self, interaction: discord.Interaction, user: discord.User, time_str: str, *, message: str):
        try:
            job_id = self.db_create_reminder(
                guild_id=interaction.guild.id,
                channel_id=interaction.channel.id,
                user_id=user.id,
                time_str=time_str,
                message=message
            )
        except ValueError as e:
            await interaction.response.send_message(f"⚠️ {e}", ephemeral=True)
            return

        now = datetime.now()
        await interaction.response.send_message(
            f"🕒 Server time: {now.strftime('%Y-%m-%d %H:%M:%S')}\n"
            f"⏰ Reminder set for {user.mention}.\n"
            f"🆔 Job ID: `{job_id}` (use `/remove_reminder {job_id}` to cancel)",
            ephemeral=True
        )

    @app_commands.command(name="remove_reminder", description="Remove a scheduled reminder by job ID")
    async def remove_reminder(self, interaction: discord.Interaction, job_id: str):
        success = self.db_remove_reminder(job_id)
        if success:
            await interaction.response.send_message(f"🗑️ Reminder {job_id} removed.", ephemeral=True)
        else:
            await interaction.response.send_message(f"⚠️ No reminder found with ID {job_id}.", ephemeral=True)

    @app_commands.command(name="help_remindat", description="Show usage help for reminder commands")
    async def help_remindat(self, interaction: discord.Interaction):
        help_text = (
            "**Reminder Commands:**\n"
            "• `/remindat @user YYYY-MM-DD HH:MM Message` → absolute time\n"
            "• `/remindat @user tomorrow HH:MM Message` → tomorrow shortcut\n"
            "• `/remindat @user in 3h Message` → relative hours\n"
            "• `/remindat @user in 30m Message` → relative minutes\n"
            "• `/remove_reminder <job_id>` → cancel a scheduled reminder\n\n"
            "🕒 Server time is used as reference for scheduling."
        )
        await interaction.response.send_message(help_text, ephemeral=True)

    async def send_reminder(self, guild_id, channel_id, user_id, message):
        guild = self.bot.get_guild(guild_id)
        channel = guild.get_channel(channel_id)
        user = await self.bot.fetch_user(user_id)
        await channel.send(f"🔔 Reminder for {user.mention}: {message}")

async def setup(bot):
    await bot.add_cog(Reminders(bot))
