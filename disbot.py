import os
import asyncio
import discord
from discord.ext import commands

intents = discord.Intents.default()
intents.message_content = True
intents.reactions = True
intents.members = True
intents.messages = True
intents.voice_states = True

class MyBot(commands.Bot):
    
    async def setup_hook(self):
        print("--setup-hook--")
        # List of extension cogs to load
        extensions = [
            "kanban_cog",
            "solve_cog",
            "translator_cog",
            "games_cog",
            "ai_cog",
            "rss_cog",
            "mod_cog",
            "reminder_cog",
            "voice_record",
        ]

        for ext in extensions:
            try:
                await self.load_extension(ext)
                print(f"Successfully loaded extension: {ext}")
            except Exception as e:
                print(f"Failed to load extension {ext}: {e}")

        # Sync slash commands
        try:
            synced = await self.tree.sync()
            print(f"Successfully synced {len(synced)} slash command(s).")
        except Exception as e:
            print(f"Error syncing slash commands: {e}")

    async def on_ready(self):
        print(f"::Logged in as {self.user} (ID: {self.user.id})")

bot = MyBot(command_prefix="!", intents=intents)

TOKEN="---none----"
async def main():
    async with bot:
        token = os.getenv("DISCORD_TOKEN", TOKEN)
        await bot.start(token)

if __name__ == "__main__":
    asyncio.run(main())
