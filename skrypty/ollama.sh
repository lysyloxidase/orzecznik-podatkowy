#!/usr/bin/env bash
set -euo pipefail
export OLLAMA_NO_CLOUD=1
export OLLAMA_HOST=127.0.0.1:11435
export OLLAMA_DEBUG_LOG_REQUESTS=false
exec ollama serve
