import datetime
import asyncio
from collections import deque
import feedparser
import discord
from discord.ext import commands, tasks

RSS_URLS = ["https://www.aljazeera.com/xml/rss/all.xml"]
FRIENDLY_NAMES = ["Al Jazeera"]
NEWS_CHANNEL_NAME = "world_news"

class RSSCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.seen_links = deque(maxlen=40)

    def cog_load(self):
        self.rss_task.start()

    def cog_unload(self):
        self.rss_task.cancel()

    def is_recent(self, entry, max_hours=6):
        if not hasattr(entry, 'published_parsed') or not entry.published_parsed:
            return False
        published = datetime.datetime(*entry.published_parsed[:6])
        age = (datetime.datetime.utcnow() - published).total_seconds()
        return age < max_hours * 3600

    @tasks.loop(minutes=10)
    async def rss_task(self):
        try:
            # Gather all channels across all servers matching the name
            target_channels = [
                ch for ch in self.bot.get_all_channels() 
                if ch.name == NEWS_CHANNEL_NAME and isinstance(ch, discord.TextChannel)
            ]

            if not target_channels:
                return

            for url, name in zip(RSS_URLS, FRIENDLY_NAMES):
                # Run feedparser in an executor to avoid blocking the asyncio event loop
                loop = asyncio.get_running_loop()
                feed = await loop.run_in_executor(None, feedparser.parse, url)

                entries = sorted(
                    feed.entries, 
                    key=lambda e: getattr(e, 'published_parsed', (0,)*6), 
                    reverse=False
                )

                for entry in entries:
                    if entry.link not in self.seen_links and self.is_recent(entry):
                        self.seen_links.append(entry.link)

                        embed = discord.Embed(
                            title=f"**📰 {entry.title.upper()}**",
                            url=entry.link,
                            description=f"**{entry.summary.strip() if hasattr(entry, 'summary') else ''}**",
                            color=discord.Color.red()
                        )
                        embed.set_footer(text=f"📡 Source • {name}")
                        if hasattr(entry, 'published_parsed') and entry.published_parsed:
                            embed.timestamp = datetime.datetime(*entry.published_parsed[:6])

                        # Broadcast to matching channels
                        for channel in target_channels:
                            try:
                                await channel.send(embed=embed)
                            except discord.HTTPException as e:
                                print(f"Failed to send RSS to {channel.guild.name}: {e}")

                        # Short delay between news items to satisfy rate limits without freezing
                        await asyncio.sleep(1)

        except Exception as e:
            print(f"Error in RSS task loop: {e}")

    @rss_task.before_loop
    async def before_rss_task(self):
        await self.bot.wait_until_ready()

async def setup(bot: commands.Bot):
    await bot.add_cog(RSSCog(bot))
