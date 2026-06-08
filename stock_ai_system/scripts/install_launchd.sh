#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"

PYTHON=/Users/xiaoweibubailan/anaconda3/bin/python
export PYTHONPATH="$ROOT"

cd "$ROOT"
exec "$PYTHON" -m stock_ai.cli install-schedule --root "$ROOT" "$@"
