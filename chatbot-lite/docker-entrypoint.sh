#!/bin/sh
# Start the bundled Ollama server (model is baked into the image), wait until it is ready, then serve the API.
set -e

ollama serve >/tmp/ollama.log 2>&1 &

for _ in $(seq 1 60); do
  if ollama list >/dev/null 2>&1; then break; fi
  sleep 1
done
ollama list >/dev/null 2>&1 || { echo "Ollama failed to start:"; cat /tmp/ollama.log; exit 1; }

exec uvicorn faq_retrieval.app:app --host 0.0.0.0 --port 8000
