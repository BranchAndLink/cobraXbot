# cobraXbot

Our team's own Discord bot, put together from a mix of hand-written code, quick experiments, and AI-cleaned pieces.

## What it does

* Chats using a local model (`QWEN3-0.6B-Q5_K_M.gguf` on port `9888`), remembers recent channel messages, trims thought blocks automatically, and calls tools like tasks, reminders, math, and search.
* Runs Basta and Battleship games right in a channel (`/game basta`, `/game ship`).
* Keeps track of team tasks on a per-server Kanban board (`/task_*`).
* Helps with moderation (`/warn`, `/clear`, `/slowmode`, and checking or clearing warnings).
* Solves math expressions and equations (`!solve`).
* Translates messages and text (`/translate` or right-clicking a message).
* Records voice channel speech split by pauses into `.opus` clips plus a timing JSON, and zips or deletes recordings (`/start_record`, `/stop_record`, `/sample_record`, `/delete_record`).

## Getting it running

1. Install the Python dependencies from `requirements.txt` (including `discord.py==2.7.1` and the custom voice receive git commit), and make sure `ffmpeg` and `llama-server` are installed.
2. Start the local model server on port `9888`.
3. Set `DISCORD_TOKEN` and run:
```bash
python disbot.py

```

