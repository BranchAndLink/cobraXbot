# cobraXbot

An internal Discord bot built for our team, combining hand-written modules, vibe-coded components, and AI-refactored improvements.

## Project Structure

* `disbot.py` (`MyBot`) — Entrypoint that configures Discord intents, loads cogs in `setup_hook`, syncs application commands, and starts the bot via `DISCORD_TOKEN`.
* `run_server.sh` (or your `llama.cpp` launcher script) — Starts the local `llama-server` instance (`PORT=9888`, `CONTEXT_SIZE=2048`) using `${HOME}` and optional `LLAMA_SERVER` override.
* `ai_cog.py` (`AIChatCog`) & `qa.py` — Connects to the local LLM server (`http://localhost:9888/completion`), maintains per-channel history, and dispatches tool calls (`TOOL_DEFINITIONS`).
* `games_cog.py` (`GamesCog`), `basta.py` (`Basta`), & `don_battleship.py` (`DonBattleShip`) — Runs Basta and Battleship rounds with `/game basta` and `/game ship` commands, background loops, and `on_message` input handling.
* `kanban_cog.py` (`KanbanCog`) — Persists per-guild tasks in `kanban.db` with slash commands (`/task_*`, `/kanban_help`) and helper methods.
* `mod_cog.py` (`Moderation`) — Stores warnings in `warnings.db` and provides moderation slash commands (`/warn`, `/list_warns`, `/clear_warns`, `/clear`, `/slowmode`, `/mod_help`).
* `solve_cog.py` (`MathCog`) — Evaluates, simplifies, and solves math expressions and equations with SymPy via `!solve` and `solve_expression`.
* `translations_cog.py` (`TranslationCog`) — Translates messages and custom text using `MyMemoryTranslator` and `langdetect` via `/translate` and the `Translate Message` context menu.
* `voice_record_cog.py` (`VoiceRecord`) — Records per-user utterance segments using `voice_recv`, `opuslib`, and `ffmpeg` into `recordings/`, exports `transcript_timing.json`, and manages session zip archives.


## Quick Start

1. Install dependencies (`discord.py`, `discord-ext-voice-recv`, `opuslib`, `Pillow`, `numpy`, `httpx`, `sympy`, `deep-translator`, `langdetect`) and ensure `ffmpeg` and `llama-server` are available.
2. Start the local LLM server on port `9888` (optionally setting `LLAMA_SERVER=/path/to/llama-server`).
3. Set `DISCORD_TOKEN` in your environment and run the bot:
```bash
python disbot.py

```