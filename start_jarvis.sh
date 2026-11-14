#!/bin/bash
# Enciende lo que Jarvis necesita (Ollama, Docker, el contenedor) y abre el chat.
# Espera a que cada pieza este lista antes de seguir.
set -euo pipefail
export PATH="/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:$PATH"
cd "$(dirname "$0")"

ollama_ok() { curl -s -m 2 http://127.0.0.1:11434/api/version >/dev/null 2>&1; }
docker_ok() { docker info >/dev/null 2>&1; }
jarvis_ok() { [ "$(curl -s -o /dev/null -w '%{http_code}' -m 2 http://127.0.0.1:8000/health)" = "200" ]; }

ollama_ok || open -a Ollama
docker_ok || open -a Docker

for _ in $(seq 1 60); do docker_ok && break; sleep 3; done
docker_ok || { echo "Docker no respondio a tiempo."; exit 1; }

for _ in $(seq 1 30); do ollama_ok && break; sleep 2; done
ollama_ok || { echo "Ollama no respondio a tiempo."; exit 1; }

docker compose up -d

for _ in $(seq 1 30); do jarvis_ok && break; sleep 2; done
jarvis_ok || { echo "Jarvis no respondio a tiempo."; exit 1; }

[ "${1:-}" = "--no-open" ] || open http://127.0.0.1:8000
