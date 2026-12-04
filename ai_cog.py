import asyncio
import functools
from collections.abc import Awaitable, Callable
from typing import Any, Optional

import discord
from qa import ask_streaming
from discord.ext import commands
import re

TOOL_DEFINITIONS =  [
  {
    "type": "function",
    "function": {
      "name": "db_add_task",
      "description": "Add a new task to the server Kanban board.",
      "parameters": {
        "type": "object",
        "properties": {
          "title": { "type": "string", "description": "The title of the task." },
          "assignee_name": { "type": "string", "description": "Optional display name of the user assigned." }
        },
        "required": [ "title"]
      }
    }
  },
       {
    "type": "function",
    "function": {
      "name": "web_search",
      "description": "Perform a web search.",
      "parameters": {
        "type": "object",
        "properties": {
          "query": { "type": "string", "description": "The search query." }
        },
        "required": ["query"]
      }
    }
  },
  # {
  #   "type": "function",
  #   "function": {
  #     "name": "db_move_task",
  #     "description": "Update the status of a Kanban task.",
  #     "parameters": {
  #       "type": "object",
  #       "properties": {
  #         "guild_id": { "type": "string", "description": "The Discord guild ID." },
  #         "task_id": { "type": "integer", "description": "The ID of the task." },
  #         "status": { "type": "string", "description": "New status: Backlog, To Do, In Progress, In Review, Blocked, or Done." }
  #       },
  #       "required": ["guild_id", "task_id", "status"]
  #     }
  #   }
  # },
  # {
  #   "type": "function",
  #   "function": {
  #     "name": "db_assign_task",
  #     "description": "Assign or reassign a Kanban task to a member.",
  #     "parameters": {
  #       "type": "object",
  #       "properties": {
  #         "guild_id": { "type": "string", "description": "The Discord guild ID." },
  #         "task_id": { "type": "integer", "description": "The ID of the task." },
  #         "assignee_id": { "type": "string", "description": "Discord ID of the new assignee." },
  #         "assignee_name": { "type": "string", "description": "Display name of the new assignee." }
  #       },
  #       "required": ["guild_id", "task_id", "assignee_id", "assignee_name"]
  #     }
  #   }
  # },
  # {
  #   "type": "function",
  #   "function": {
  #     "name": "db_unassign_task",
  #     "description": "Remove assignment from a Kanban task.",
  #     "parameters": {
  #       "type": "object",
  #       "properties": {
  #         "guild_id": { "type": "string", "description": "The Discord guild ID." },
  #         "task_id": { "type": "integer", "description": "The ID of the task." }
  #       },
  #       "required": ["guild_id", "task_id"]
  #     }
  #   }
  # },
  # {
  #   "type": "function",
  #   "function": {
  #     "name": "db_get_board",
  #     "description": "Retrieve all tasks and statuses for a guild's Kanban board.",
  #     "parameters": {
  #       "type": "object",
  #       "properties": {
  #         "guild_id": { "type": "string", "description": "The Discord guild ID." }
  #       },
  #       "required": ["guild_id"]
  #     }
  #   }
  # },
  # {
  #   "type": "function",
  #   "function": {
  #     "name": "db_warn_user",
  #     "description": "Log a warning for a user in the moderation database.",
  #     "parameters": {
  #       "type": "object",
  #       "properties": {
  #         "guild_id": { "type": "integer", "description": "The Discord guild ID." },
  #         "user_id": { "type": "integer", "description": "The ID of the user being warned." },
  #         "reason": { "type": "string", "description": "The reason for the warning." },
  #         "moderator_id": { "type": "integer", "description": "The ID of the moderator issuing the warning." }
  #       },
  #       "required": ["guild_id", "user_id", "reason", "moderator_id"]
  #     }
  #   }
  # },
  # {
  #   "type": "function",
  #   "function": {
  #     "name": "db_list_warns",
  #     "description": "List all warnings for a user within a guild.",
  #     "parameters": {
  #       "type": "object",
  #       "properties": {
  #         "guild_id": { "type": "integer", "description": "The Discord guild ID." },
  #         "user_id": { "type": "integer", "description": "The ID of the user." }
  #       },
  #       "required": ["guild_id", "user_id"]
  #     }
  #   }
  # },
  # {
  #   "type": "function",
  #   "function": {
  #     "name": "db_clear_warns",
  #     "description": "Clear all warnings for a user in a guild.",
  #     "parameters": {
  #       "type": "object",
  #       "properties": {
  #         "guild_id": { "type": "integer", "description": "The Discord guild ID." },
  #         "user_id": { "type": "integer", "description": "The ID of the user." }
  #       },
  #       "required": ["guild_id", "user_id"]
  #     }
  #   }
  # },
  {
    "type": "function",
    "function": {
      "name": "solve_expression",
      "description": "Solve or simplify a math expression or equation using SymPy.",
      "parameters": {
        "type": "object",
        "properties": {
          "expression": { "type": "string", "description": "The math expression or equation (e.g., '2*x+5=15' or 'x**2 + 2*x + 1')." }
        },
        "required": ["expression"]
      }
    }
  },
  {
    "type": "function",
    "function": {
      "name": "db_create_reminder",
      "description": "Schedule a reminder for a user at a specific absolute or relative time.",
      "parameters": {
        "type": "object",
        "properties": {
          "user_id": { "type": "integer", "description": "The ID of the user to remind." },
          "time_str": { "type": "string", "description": "Time string format: 'YYYY-MM-DD HH:MM', 'tomorrow HH:MM', or 'in Xh/Xm'." },
          "message": { "type": "string", "description": "The reminder text message." }
        },
        "required": [ "user_id", "time_str", "message"]
      }
    }
  },
  # {
  #   "type": "function",
  #   "function": {
  #     "name": "db_remove_reminder",
  #     "description": "Cancel or remove a scheduled reminder by its job ID.",
  #     "parameters": {
  #       "type": "object",
  #       "properties": {
  #         "job_id": { "type": "string", "description": "The unique job ID of the reminder." }
  #       },
  #       "required": ["job_id"]
  #     }
  #   }
  # },
  # {
  #   "type": "function",
  #   "function": {
  #     "name": "start_basta_game",
  #     "description": "Start a Luis Basta game in a specified Discord channel.",
  #     "parameters": {
  #       "type": "object",
  #       "properties": {
  #         "channel_id": { "type": "integer", "description": "The Discord channel ID where the game should run." }
  #       },
  #       "required": ["channel_id"]
  #     }
  #   }
  # },
  # {
  #   "type": "function",
  #   "function": {
  #     "name": "start_battleship_game",
  #     "description": "Start Don Raulito's Battleship game in a specified Discord channel.",
  #     "parameters": {
  #       "type": "object",
  #       "properties": {
  #         "channel_id": { "type": "integer", "description": "The Discord channel ID where the game should run." }
  #       },
  #       "required": ["channel_id"]
  #     }
  #   }
  # }
]



def handle_thinking_stream(send_func):
    """
    Decorator that wraps a send function taking a single `msg` argument. 
    Tracks <think> and </think> states, automatically applying delete_after=2.0 
    to thought blocks.
    """
    in_think_block = False

    @functools.wraps(send_func)
    async def wrapper(msg: str):
        nonlocal in_think_block
        
        if not isinstance(msg, str):
            return await send_func(msg)

        # Check for state changes within the chunk/message
        if in_think_block==False and "<think>" in msg and not in_think_block:
            in_think_block = True
            #set send and return
            return await send_func(msg, delete_after=7.0)
            
        if in_think_block and ("</think>" in msg or "<think>" in msg):
            in_think_block = False
            # Strip tags and send the tail of the think block with a delay before turning off
            clean_msg = msg.replace("</think>", "").strip()
            clean_msg = clean_msg.replace("<think>", "").strip()
            if clean_msg:
                return await send_func(clean_msg, delete_after=7.0)
            return

        if in_think_block:
            # Inside think block: send temporarily
            return await send_func(msg, delete_after=7.0)
        
        # Normal message sending
        return await send_func(msg)

    return wrapper


class AIChatCog(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.tools: dict[str, Callable[..., Any]] = {}
        self._register_tools()

    def _register_tools(self):
        kanban_cog = self.bot.get_cog("KanbanCog")
        if kanban_cog:
            self.tools["db_add_task"] = kanban_cog.db_add_task
            self.tools["db_move_task"] = kanban_cog.db_move_task
            self.tools["db_assign_task"] = kanban_cog.db_assign_task
            self.tools["db_unassign_task"] = kanban_cog.db_unassign_task
            self.tools["db_get_board"] = kanban_cog.db_get_board

        moderation_cog = self.bot.get_cog("Moderation")
        if moderation_cog:
            self.tools["db_warn_user"] = moderation_cog.db_warn_user
            self.tools["db_list_warns"] = moderation_cog.db_list_warns
            self.tools["db_clear_warns"] = moderation_cog.db_clear_warns

        math_cog = self.bot.get_cog("MathCog")
        if math_cog:
            self.tools["solve_expression"] = math_cog.solve_expression

        reminders_cog = self.bot.get_cog("Reminders")
        if reminders_cog:
            self.tools["db_create_reminder"] = reminders_cog.db_create_reminder
            self.tools["db_remove_reminder"] = reminders_cog.db_remove_reminder

        games_cog = self.bot.get_cog("GamesCog")
        if games_cog:
            self.tools["start_basta_game"] = games_cog.start_basta_game
            self.tools["start_battleship_game"] = games_cog.start_battleship_game

    def get_tool_definitions(self) -> dict[str, Any]:
        return TOOL_DEFINITIONS

    async def execute_tool(self, tool_name: str, arguments: dict[str, Any]) -> Any:
        if not self.tools:
            self._register_tools()
        
        tool = self.tools.get(tool_name)
        if not tool:
            return {"error": f"Tool '{tool_name}' not found."}
        
        try:
            if asyncio.iscoroutinefunction(tool):
                return await tool(**arguments)
            else:
                return tool(**arguments)
        except Exception as e:
            return {"error": str(e)}

    async def ask_question(
        self, 
        guild_id: Optional[int],
        channel_id: str, 
        question: str, 
        user_name: str = "User", 
        on_sentence: Callable[[str], Awaitable[None]] = None,
    ):
        await ask_streaming(
            guild_id=guild_id,
            channel_id=channel_id,
            question=question.strip(),
            user_name=user_name,
            on_sentence=on_sentence, 
            bot_cog=self
        )


        

    @commands.Cog.listener()
    async def on_message(self, message: discord.Message):
        if message.author == self.bot.user or not isinstance(message.author, discord.Member):
            return

        msg = message.content.lower().strip()
        roles = [role.name for role in message.author.roles]

        if "leader" in roles or "admin" in roles:
            if "here" in msg and ("i'm" in msg or "boss" in msg or "i am" in msg):
                await message.channel.send("Boss, I'm glad to see you :D")
            if "who is the smartest" in msg or "who is the fairest" in msg:
                await message.channel.send("Boss, of course, You are!!! We Love You")

        if msg.startswith("cobraxava") and ("admin" in roles or "moderator" in roles or "team" in roles or "leader" in roles):
            async with message.channel.typing():
                resp = msg[len("cobraxava") + 1:]
                channel_id = str(message.channel.id)
                await self.ask_question(guild_id=message.guild.id if message.guild else None, channel_id=channel_id, question=resp, user_name=message.author.global_name or message.author.name, on_sentence=handle_thinking_stream(message.channel.send))

        if "hello" in msg and "cobraxava" in msg:
            await message.channel.send("Hellowwww, enjoy our server !!!")

async def setup(bot: commands.Bot):
    await bot.add_cog(AIChatCog(bot))
