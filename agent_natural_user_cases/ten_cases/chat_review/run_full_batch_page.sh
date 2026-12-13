#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
cd "$ROOT"
source .venv/bin/activate
export ABB_RUNTIME_OWNERS_DIR="$ROOT/tmp/abb-runtime-owners"
export DOCKER_CONFIG="$ROOT/tmp/docker-config"
export DOCKER_BUILDKIT=1
export DOCKER_DEFAULT_PLATFORM=linux/amd64
PORT="${PORT:-8780}"
OUTPUT="${OUTPUT:-results/native-batch-all-140-$(date +%Y%m%d-%H%M%S)}"
exec python agent_natural_user_cases/ten_cases/chat_review/manual_batch.py \
  --all-cases --view --port "$PORT" --output "$OUTPUT"
