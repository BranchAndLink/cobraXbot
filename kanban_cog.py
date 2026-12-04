import sqlite3
from typing import Optional
import discord
from discord import app_commands
from discord.ext import commands


class KanbanCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.init_db()

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect("kanban.db")

    def init_db(self):
        with self._connect() as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS tasks (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    guild_id TEXT NOT NULL,
                    title TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'To Do',
                    assignee_id TEXT,
                    assignee_name TEXT
                )
            """)
            conn.commit()

    # --- Backend Helper Methods for AI Tool Invocation ---

    def db_add_task(
        self,
        guild_id: str,
        title: str,
        assignee_id: Optional[str] = None,
        assignee_name: Optional[str] = None,
        **kwargs,
    ) -> int:
        clean_title = discord.utils.escape_markdown(title[:100])
        with self._connect() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "INSERT INTO tasks (guild_id, title, status, assignee_id, assignee_name) VALUES (?, ?, 'To Do', ?, ?)",
                (guild_id, clean_title, assignee_id, assignee_name),
            )
            conn.commit()
            return cursor.lastrowid

    def db_move_task(self, guild_id: str, task_id: int, status: str) -> bool:
        with self._connect() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "UPDATE tasks SET status = ? WHERE id = ? AND guild_id = ?",
                (status, task_id, guild_id),
            )
            conn.commit()
            return cursor.rowcount > 0

    def db_assign_task(self, guild_id: str, task_id: int, assignee_id: str, assignee_name: str) -> bool:
        with self._connect() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "UPDATE tasks SET assignee_id = ?, assignee_name = ? WHERE id = ? AND guild_id = ?",
                (assignee_id, assignee_name, task_id, guild_id),
            )
            conn.commit()
            return cursor.rowcount > 0

    def db_unassign_task(self, guild_id: str, task_id: int) -> bool:
        with self._connect() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "UPDATE tasks SET assignee_id = NULL, assignee_name = NULL WHERE id = ? AND guild_id = ?",
                (task_id, guild_id),
            )
            conn.commit()
            return cursor.rowcount > 0

    def db_update_task(self, guild_id: str, task_id: int, title: str) -> bool:
        clean_title = discord.utils.escape_markdown(title[:100])
        with self._connect() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "UPDATE tasks SET title = ? WHERE id = ? AND guild_id = ?",
                (clean_title, task_id, guild_id),
            )
            conn.commit()
            return cursor.rowcount > 0

    def db_remove_task(self, guild_id: str, task_id: int) -> bool:
        with self._connect() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "DELETE FROM tasks WHERE id = ? AND guild_id = ?",
                (task_id, guild_id),
            )
            conn.commit()
            return cursor.rowcount > 0

    def db_get_board(
        self,
        guild_id: str,
        assignee_name: Optional[str] = None,
        status_filter: Optional[str] = None,
        limit: int = 20,
        offset: int = 0,
    ) -> list:
        with self._connect() as conn:
            cursor = conn.cursor()
            query = "SELECT id, title, status, assignee_id, assignee_name FROM tasks WHERE guild_id = ?"
            params = [guild_id]

            if assignee_name:
                query += " AND assignee_name = ?"
                params.append(assignee_name)
            if status_filter:
                query += " AND status = ?"
                params.append(status_filter)

            query += " ORDER BY id ASC LIMIT ? OFFSET ?"
            params.extend([limit, offset])

            cursor.execute(query, tuple(params))
            return cursor.fetchall()

    def db_get_task(self, guild_id: str, task_id: int) -> Optional[tuple]:
        with self._connect() as conn:
            cursor = conn.cursor()
            cursor.execute(
                "SELECT id, title, status, assignee_id, assignee_name FROM tasks WHERE guild_id = ? AND id = ?",
                (guild_id, task_id),
            )
            return cursor.fetchone()

    # --- Slash Commands ---

    @app_commands.command(name="kanban_help", description="Show how to use the Kanban bot")
    async def kanban_help(self, interaction: discord.Interaction):
        embed = discord.Embed(
            title="📋 Kanban Bot - Command Guide",
            description="Manage project tasks directly inside your server using slash commands.",
            color=discord.Color.teal(),
        )

        embed.add_field(
            name="🛠️ Commands",
            value=(
                "• `/task_board [assignee] [status]` — View board, filter by assignee and/or status\n"
                "• `/task_details <task_id>` — Show the full message/details of a specific task\n"
                "• `/task_add <title> [assignee]` — Create a new task (To Do)\n"
                "• `/task_update <task_id> <title>` — Update task text\n"
                "• `/task_remove <task_id>` — Remove a task\n"
                "• `/task_move <task_id> <status>` — Update task status\n"
                "• `/task_assign <task_id> <assignee>` — Assign task to a server member\n"
                "• `/task_unassign <task_id>` — Remove assignment from a task\n"
                "• `/kanban_help` — Display this help menu"
            ),
            inline=False,
        )

        embed.add_field(
            name="📊 Available Statuses",
            value="`Backlog` • `To Do` • `In Progress` • `In Review` • `Blocked` • `Done`",
            inline=False,
        )

        embed.add_field(
            name="💡 Workflow Example",
            value=(
                "1. `/task_add title: Build login screen assignee: @Developer`\n"
                "2. `/task_move task_id: 1 status: In Progress`\n"
                "3. `/task_board`"
            ),
            inline=False,
        )

        await interaction.response.send_message(embed=embed)

    @app_commands.command(name="task_add", description="Add a new task to the board")
    async def task_add(
        self,
        interaction: discord.Interaction,
        title: str,
        assignee: Optional[discord.Member] = None,
    ):
        guild_id = str(interaction.guild_id)
        assignee_id = str(assignee.id) if assignee else None
        assignee_name = assignee.display_name if assignee else None

        new_id = self.db_add_task(guild_id, title, assignee_id, assignee_name)
        clean_title = discord.utils.escape_markdown(title[:100])

        msg = f"✅ Added task `#{new_id}`: **{clean_title}**"
        if assignee:
            msg += f" (Assigned to {assignee.mention})"
        await interaction.response.send_message(msg)

    @app_commands.command(name="task_update", description="Update the text of an existing task")
    async def task_update(self, interaction: discord.Interaction, task_id: int, title: str):
        guild_id = str(interaction.guild_id)
        if not title.strip():
            await interaction.response.send_message("❌ Task text cannot be empty.", ephemeral=True)
            return

        success = self.db_update_task(guild_id, task_id, title)
        if not success:
            await interaction.response.send_message(f"❌ Task `#{task_id}` not found.", ephemeral=True)
            return

        clean_title = discord.utils.escape_markdown(title[:100])
        await interaction.response.send_message(f"✏️ Updated task `#{task_id}`: **{clean_title}**")

    @app_commands.command(name="task_remove", description="Remove a task from the board")
    async def task_remove(self, interaction: discord.Interaction, task_id: int):
        guild_id = str(interaction.guild_id)
        success = self.db_remove_task(guild_id, task_id)

        if not success:
            await interaction.response.send_message(f"❌ Task `#{task_id}` not found.", ephemeral=True)
            return

        await interaction.response.send_message(f"🗑️ Removed task `#{task_id}`")

    @app_commands.command(name="task_assign", description="Assign or reassign a task to a member")
    async def task_assign(
        self,
        interaction: discord.Interaction,
        task_id: int,
        assignee: discord.Member,
    ):
        guild_id = str(interaction.guild_id)
        success = self.db_assign_task(guild_id, task_id, str(assignee.id), assignee.display_name)

        if not success:
            await interaction.response.send_message(f"❌ Task `#{task_id}` not found.", ephemeral=True)
            return

        await interaction.response.send_message(f"👤 Assigned task `#{task_id}` to {assignee.mention}")

    @app_commands.command(name="task_unassign", description="Remove assignment from a task")
    async def task_unassign(self, interaction: discord.Interaction, task_id: int):
        guild_id = str(interaction.guild_id)
        success = self.db_unassign_task(guild_id, task_id)

        if not success:
            await interaction.response.send_message(f"❌ Task `#{task_id}` not found.", ephemeral=True)
            return

        await interaction.response.send_message(f"👤 Unassigned task `#{task_id}`")

    @app_commands.command(name="task_move", description="Change task status")
    @app_commands.choices(status=[
        app_commands.Choice(name="Backlog", value="Backlog"),
        app_commands.Choice(name="To Do", value="To Do"),
        app_commands.Choice(name="In Progress", value="In Progress"),
        app_commands.Choice(name="In Review", value="In Review"),
        app_commands.Choice(name="Blocked", value="Blocked"),
        app_commands.Choice(name="Done", value="Done"),
    ])
    async def task_move(self, interaction: discord.Interaction, task_id: int, status: app_commands.Choice[str]):
        guild_id = str(interaction.guild_id)
        success = self.db_move_task(guild_id, task_id, status.value)

        if not success:
            await interaction.response.send_message(f"❌ Task `#{task_id}` not found.", ephemeral=True)
            return

        await interaction.response.send_message(f"🔄 Task `#{task_id}` moved to **{status.value}**")

    @app_commands.command(name="task_board", description="Display the Kanban board, filter by assignee and/or status")
    @app_commands.choices(status=[
        app_commands.Choice(name="Backlog", value="Backlog"),
        app_commands.Choice(name="To Do", value="To Do"),
        app_commands.Choice(name="In Progress", value="In Progress"),
        app_commands.Choice(name="In Review", value="In Review"),
        app_commands.Choice(name="Blocked", value="Blocked"),
        app_commands.Choice(name="Done", value="Done"),
    ])
    async def task_board(
        self,
        interaction: discord.Interaction,
        assignee: Optional[discord.Member] = None,
        status: Optional[app_commands.Choice[str]] = None,
    ):
        guild_id = str(interaction.guild_id)
        assignee_name = assignee.display_name if assignee else None
        status_val = status.value if status else None

        limit = 20
        offset = 0
        first = True
        statuses = [status_val] if status_val else ["Backlog", "To Do", "In Progress", "In Review", "Blocked", "Done"]

        title_parts = []
        if assignee:
            title_parts.append(f"for {assignee.display_name}")
        if status:
            title_parts.append(f"({status.value})")
        title_suffix = " " + " ".join(title_parts) if title_parts else ""

        while True:
            rows = self.db_get_board(guild_id, assignee_name=assignee_name, status_filter=status_val, limit=limit, offset=offset)
            if not rows and offset == 0:
                embed = discord.Embed(
                    title=f"📋 Server Kanban Board{title_suffix}",
                    description="No tasks found.",
                    color=discord.Color.blue(),
                )
                if first:
                    await interaction.response.send_message(embed=embed)
                else:
                    await interaction.followup.send(embed=embed)
                break

            if not rows:
                break

            page_num = (offset // limit) + 1
            embed = discord.Embed(title=f"📋 Server Kanban Board{title_suffix} (Page {page_num})", color=discord.Color.blue())

            for s in statuses:
                items = []
                for r in rows:
                    task_id, title, task_status, assignee_id, _ = r
                    if task_status == s:
                        assignee_str = f" → <@{assignee_id}>" if assignee_id and not assignee else ""
                        items.append(f"`#{task_id}` {title}{assignee_str}")

                if items:
                    embed.add_field(name=s, value="\n".join(items), inline=False)

            if first:
                await interaction.response.send_message(embed=embed)
                first = False
            else:
                await interaction.followup.send(embed=embed)

            if len(rows) < limit:
                break
            offset += limit

    @app_commands.command(name="task_details", description="Show the full details and message of a specific task")
    async def task_details(self, interaction: discord.Interaction, task_id: int):
        guild_id = str(interaction.guild_id)
        task = self.db_get_task(guild_id, task_id)

        if not task:
            await interaction.response.send_message(f"❌ Task `#{task_id}` not found.", ephemeral=True)
            return

        tid, title, status, assignee_id, assignee_name = task
        assignee_str = f"<@{assignee_id}> ({assignee_name})" if assignee_id else "Unassigned"

        embed = discord.Embed(title=f"🔍 Task Details: #{tid}", color=discord.Color.purple())
        embed.add_field(name="Title / Message", value=title, inline=False)
        embed.add_field(name="Status", value=status, inline=True)
        embed.add_field(name="Assignee", value=assignee_str, inline=True)

        await interaction.response.send_message(embed=embed)


async def setup(bot: commands.Bot):
    await bot.add_cog(KanbanCog(bot))
