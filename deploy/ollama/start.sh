#!/bin/sh
set -eu

CHAT_MODEL="${OLLAMA_CHAT_MODEL:-gemma3:270m}"
SERVICE_PORT="${PORT:-11434}"
SERVER_ADDRESS="127.0.0.1:${SERVICE_PORT}"

OLLAMA_HOST="0.0.0.0:${SERVICE_PORT}" ollama serve &
SERVER_PID=$!

until OLLAMA_HOST="$SERVER_ADDRESS" ollama list >/dev/null 2>&1; do
    sleep 1
done

OLLAMA_HOST="$SERVER_ADDRESS" ollama pull "$CHAT_MODEL"

wait "$SERVER_PID"
