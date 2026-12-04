# cli_test.py
import json
import re
import httpx
from datetime import datetime, timedelta
import uuid
import sympy as sp

# --- 1. Small Tools Implementation ---

def solve_expression(expression: str) -> str:
    """Solves or simplifies a mathematical expression or equation using SymPy."""
    try:
        if '=' in expression:
            lhs, rhs = expression.split('=')
            lhs_sym = sp.sympify(lhs)
            rhs_sym = sp.sympify(rhs)
            equation = sp.Eq(lhs_sym, rhs_sym)
            solutions = sp.solve(equation)
            return f"Solution: {solutions}"
        else:
            parsed_expression = sp.sympify(expression)
            simplified_expression = sp.simplify(parsed_expression)
            return f"Simplified: {simplified_expression}"
    except Exception:
        return "Invalid mathematical expression."

def create_reminder(time_str: str, message: str) -> str:
    """Schedules a reminder (simulated for CLI test)."""
    now = datetime.now()
    run_time = None
    try:
        run_time = datetime.strptime(time_str, "%Y-%m-%d %H:%M")
    except ValueError:
        if time_str.startswith("tomorrow"):
            match = re.match(r"tomorrow\s*(\d{1,2}):(\d{2})", time_str)
            if match:
                hh = int(match.group(1))
                mm = int(match.group(2))
                run_time = (now + timedelta(days=1)).replace(hour=hh, minute=mm, second=0)
        elif time_str.startswith("in"):
            match = re.match(r"in\s*(\d+)([hm])", time_str)
            if match:
                val = int(match.group(1))
                unit = match.group(2)
                if unit == "h":
                    run_time = now + timedelta(hours=val)
                elif unit == "m":
                    run_time = now + timedelta(minutes=val)

    if not run_time:
        return "Error: Format must be YYYY-MM-DD HH:MM, 'tomorrow HH:MM', or 'in Xh/Xm'"

    job_id = str(uuid.uuid4())[:8]
    return f"Reminder successfully scheduled for {run_time}. Job ID: {job_id}"

TOOL_DEFINITIONS = [
    {
        "type": "function",
        "function": {
            "name": "solve_expression",
            "description": "Solves or simplifies a mathematical equation or expression.",
            "parameters": {
                "type": "object",
                "properties": {
                    "expression": {"type": "string", "description": "The math expression or equation, e.g. '2*x + 5 = 15'"}
                },
                "required": ["expression"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "create_reminder",
            "description": "Sets a reminder at an absolute datetime or relative time.",
            "parameters": {
                "type": "object",
                "properties": {
                    "time_str": {"type": "string", "description": "Time string like '2026-12-31 12:00', 'tomorrow 14:00', or 'in 2h'"},
                    "message": {"type": "string", "description": "The reminder message text."}
                },
                "required": ["time_str", "message"]
            }
        }
    }
]

# --- 2. Local LLM Request Handler with Streaming & Event Hooks ---

def build_cli_prompt(question: str) -> str:
    tools_json = json.dumps(TOOL_DEFINITIONS, indent=2)
    system_intro = (
        "You are cobraxava, a helpful assistant bot.\n"
        "You have access to these tools:\n"
        f"{tools_json}\n\n"
        "If you need to use a tool to answer the user, output ONLY a JSON block using this format:\n"
        "```json\n{\"tool\": \"function_name\", \"arguments\": {...}}\n```\n"
        "If no tool is needed, respond normally with regular text.\n"
        "Always refer to the USER as the boss, never yourself."
    )
    return f"<|im_start|>system\n{system_intro}<|im_end|>\n<|im_start|>user\n{question}<|im_end|>\n<|im_start|>assistant\n"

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
                    print(f"Stream parse error: {e}")
    return buffer

# --- 3. CLI Loop with Event Simulation ---

import asyncio

async def process_user_interaction(user_input: str, emit_event):
    await emit_event("thinking", "Analyzing request and selecting tools...")
    
    prompt = build_cli_prompt(user_input)
    raw_output = ""
    
    async def collect_chunk(token: str):
        nonlocal raw_output
        raw_output += token

    await query_local_llm_stream(prompt, collect_chunk)
    cleaned_output = raw_output.strip()

    # Check if model triggered a tool call
    json_match = re.search(r"```(?:json)?\s*({.*?})\s*```", cleaned_output, re.DOTALL)
    if json_match:
        try:
            tool_data = json.loads(json_match.group(1))
            tool_name = tool_data.get("tool")
            tool_args = tool_data.get("arguments", {})

            await emit_event("tool_call", f"Invoking tool: {tool_name} with arguments {tool_args}")

            # Execute tool locally
            if tool_name == "solve_expression":
                tool_result = solve_expression(tool_args.get("expression", ""))
            elif tool_name == "create_reminder":
                tool_result = create_reminder(tool_args.get("time_str", ""), tool_args.get("message", ""))
            else:
                tool_result = f"Unknown tool {tool_name}"

            await emit_event("tool_result", f"Tool returned: {tool_result}")
            await emit_event("thinking", "Synthesizing final answer...")

            # Feed result back for final response
            followup_prompt = (
                prompt +
                f"```json\n{json_match.group(1)}\n```\n"
                f"<|im_start|>user\nTool output: {tool_result}. Now give the final response to the boss.<|im_end|>\n"
                f"<|im_start|>assistant\n"
            )

            final_output = ""
            async def handle_final_chunk(token: str):
                nonlocal final_output
                final_output += token
                await emit_event("stream_token", token)

            await query_local_llm_stream(followup_prompt, handle_final_chunk)
            await emit_event("done", final_output)
            return

        except Exception as parse_err:
            await emit_event("error", f"Failed to parse tool JSON: {parse_err}")

    # Fallback for standard text responses
    await emit_event("done", cleaned_output)

def main():
    print("🤖 CLI Tool Test with Simulated WebSocket Events initialized.")
    print("Type your messages below. Type 'exit' to quit.\n")

    async def run_cli():
        while True:
            try:
                user_input = input("Boss > ")
                if not user_input.strip():
                    continue
                if user_input.lower() == "exit":
                    break

                # Mock WebSocket emitter function representing what you'd send via websockets
                async def mock_websocket_emitter(event_type: str, payload: str):
                    if event_type == "thinking":
                        print(f"🔄 [WS: thinking] {payload}")
                    elif event_type == "tool_call":
                        print(f"🛠️ [WS: tool_call] {payload}")
                    elif event_type == "tool_result":
                        print(f"⚙️ [WS: tool_result] {payload}")
                    elif event_type == "stream_token":
                        print(payload, end="", flush=True)
                    elif event_type == "done":
                        print(f"\nAI > {payload}\n")
                    elif event_type == "error":
                        print(f"⚠️ [WS: error] {payload}")

                await process_user_interaction(user_input, mock_websocket_emitter)

            except (KeyboardInterrupt, EOFError):
                break

    asyncio.run(run_cli())

if __name__ == "__main__":
    main()
