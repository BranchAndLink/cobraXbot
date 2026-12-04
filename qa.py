import datetime
import json
import re
import httpx
import sys
from typing import List, Dict, Callable, Awaitable, Optional, Any
from SearchIntent import wikisearch

MAX_HISTORY_LENGTH = 10


class ChannelHistoryManager:
    """Manages chat history isolated per channel_id."""

    def __init__(self, max_length: int = MAX_HISTORY_LENGTH):
        self.channels: Dict[str, List[Dict]] = {}
        self.max_length = max_length

    def get_history(self, channel_id: str) -> List[Dict]:
        if channel_id not in self.channels:
            self.channels[channel_id] = []
        return self.channels[channel_id]

    def add(self, channel_id: str, author: str, content: str, role: str = "user"):
        history = self.get_history(channel_id)
        history.append({
            "author": author,
            "content": content,
            "role": role,
            "timestamp": datetime.datetime.utcnow().isoformat()
        })
        self.channels[channel_id] = history[-self.max_length:]

    def clear(self, channel_id: str):
        if channel_id in self.channels:
            self.channels[channel_id].clear()


history_manager = ChannelHistoryManager()


def build_prompt_qwen(
    question: str,
    history: List[Dict],
    user_name: str = "User", tool_definitions: Optional[Any] = None
) -> str:
    """Builds a chat prompt embedding all JSON tools for agentic decision making."""
    now = datetime.datetime.utcnow()
    recent_msgs = []

    for msg in reversed(history):
        try:
            ts = datetime.datetime.fromisoformat(msg["timestamp"])
            if (now - ts).total_seconds() <= 300:
                role = msg.get("role", "user")
                author = msg.get("author", user_name)
                content = msg["content"].strip()

                if author in {"vrflzr", "ovrflzr", "ovrflwzr"}:
                    content = f"[From Boss]\n{content}"
                else:
                    content = f"[From {author}]\n{content}"

                recent_msgs.append({
                    "role": role,
                    "content": content
                })

                if len(recent_msgs) == 5:
                    break
        except Exception:
            continue

    recent_msgs.reverse()

    tools_json = json.dumps(tool_definitions, indent=2) if tool_definitions is not None else "[]"
    system_intro = (
        "You are cobraxava, a helpful assistant bot.\n"
        "You have access to these tools:\n"
        f"{tools_json}\n\n"
        "If you need to use a tool to answer the user, output ONLY a JSON block using this format:\n"
        "```json\n{\"tool\": \"function_name\", \"arguments\": {...}}\n```\n"
        "If no tool is needed, respond normally with regular text.\n"
        "Always refer to the USER as the boss, never yourself."
    )

    prompt_parts = [f"<|im_start|>system\n{system_intro}<|im_end|>\n"]

    for msg in recent_msgs:
        role = msg["role"]
        prompt_parts.append(f"<|im_start|>{role}\n{msg['content']}<|im_end|>\n")

    xtra = ""
    if user_name in ["vrflzr", "ovrflzr", "ovrflwzr"]:
        xtra = "[From Boss]\n"

    final_user_content = f"{xtra}{question.strip()}"
    prompt_parts.append(f"<|im_start|>user\n{final_user_content}<|im_end|>\n")
    prompt_parts.append("<|im_start|>assistant\n")

    return "".join(prompt_parts)


async def query_local_llm_stream(prompt: str, on_chunk, timeout: int = 1520):
    url = "http://localhost:9888/completion"
    headers = {"Content-Type": "application/json"}
    data = {
        "prompt": prompt,
        "stream": True,
        "n_predict": 2048,
        "stop": ["<|im_end|>", "<|endoftext|>"]
    }
    
    buffer = ""
    async with httpx.AsyncClient(timeout=httpx.Timeout(timeout)) as client:
        async with client.stream("POST", url, headers=headers, json=data) as response:
            async for line in response.aiter_lines():
                line = line.strip()
                if line and line.startswith("data:"):
                    line = line[len("data:"):].strip()
                if not line or not line.startswith("{"):
                    continue
                try:
                    token = json.loads(line).get("content", "")
                    buffer += token
                    await on_chunk(token)
                except Exception as e:
                    print(f"Stream parse error: {e}", exc_info=True)
    return buffer


async def ask_streaming(
        guild_id: Optional[int],
    channel_id: str,
    question: str,
    user_name: str = "User",
    on_sentence: Optional[Callable[[str], Awaitable[None]]] = None,
    bot_cog = None,
):
    """Executes a streaming completion loop with tool JSON detection, execution, and multi-turn response handling."""
    history = history_manager.get_history(channel_id)
    tool_defs = bot_cog.get_tool_definitions() if bot_cog else []
    print(f"Tool definitions for channel {channel_id}: {len(tool_defs)} tools available.")
    prompt = build_prompt_qwen(question, history, user_name, tool_defs)
    print(f"Prompt for channel {channel_id}:\n{prompt}")
    history_manager.add(channel_id, user_name, question.strip(), role="user")

    raw_output = ""
    prev_len = 0
    async def collect_chunk(token: str):
        nonlocal raw_output, prev_len
        raw_output += token
        #if full sentence detected, call on_sentence callback
        if on_sentence and token.endswith((".", "!", "?")):
            await on_sentence(raw_output[prev_len:].strip())
            prev_len = len(raw_output)

    await query_local_llm_stream(prompt, collect_chunk)
    cleaned_output = raw_output.strip()
    print(f"Raw output from LLM for channel {channel_id}: {cleaned_output}")
    total_buffer = ""

    json_match = re.search(r"```(?:json)?\s*({.*?})\s*```", cleaned_output, re.DOTALL)
    if json_match and bot_cog:
        try:
            tool_data = json.loads(json_match.group(1))
            tool_name = tool_data.get("tool")
            tool_args = tool_data.get("arguments", {})
            tool_args["guild_id"] = guild_id
            tool_args["channel_id"] = channel_id

            print(f"[Agentic Tool Call] Invoking tool: {tool_name} with arguments {tool_args}")
            
            # Special handling for web_search tool or delegate to bot_cog
            if tool_name == "web_search":
                tool_result = wikisearch(tool_args.get("query", ""))
            else:
                tool_result = await bot_cog.execute_tool(tool_name, tool_args)

            followup_prompt = (
                prompt +
                f"```json\n{json_match.group(1)}\n```\n"
                f"<|im_start|>user\nTool output: {json.dumps(tool_result)}. Now give the final response to the boss.<|im_end|>\n"
                f"<|im_start|>assistant\n"
            )

            final_output = ""
            prev_len = 0
            async def handle_final_chunk(token: str):
                nonlocal final_output, prev_len
                final_output += token
                if on_sentence and token.endswith((".", "!", "?")):
                    await on_sentence(final_output[prev_len:].strip())
                    prev_len = len(final_output)

            await query_local_llm_stream(followup_prompt, handle_final_chunk)
        except Exception as parse_err:
            print(f"Failed to parse or execute tool JSON: {parse_err}", exc_info=True)
            total_buffer = cleaned_output
            if on_sentence and len(total_buffer.strip())>0:
                await on_sentence(total_buffer)
    else:
        total_buffer = cleaned_output
        if on_sentence and len(total_buffer.strip())>0:
            await on_sentence(total_buffer)

    if total_buffer.strip():
        history_manager.add(channel_id, "cobraxava", total_buffer.strip(), role="assistant")
