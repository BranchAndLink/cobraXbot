#!/bin/bash

MODEL_PATH="${HOME}/QWEN3-0.6B-Q5_K_M.gguf"
SERVER_BIN="${LLAMA_SERVER:-${HOME}/llama.cpp/new_build/bin/llama-server}"
PORT=9888
CONTEXT_SIZE=2048

exec "$SERVER_BIN" \
  --model "$MODEL_PATH" \
  --port "$PORT" \
  -c "$CONTEXT_SIZE" \
  --jinja \
  --reasoning-format deepseek \
  --temp 0.6 \
  --top-p 0.95 \
  --presence-penalty 1.2 \
  -n 512 \
  --mmap "$@"
