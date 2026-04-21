#!/bin/bash
# run.sh — Wrapper untuk jalankan game analyzer scripts
# Usage:
#   ./run.sh live --url "https://game-url.com"
#   ./run.sh pipeline --url "https://game-url.com" --sessions 3 --spins 20
#   ./run.sh analyze output/raw_log.json
#   ./run.sh analyze output/manual_log.csv

VENV="/root/game_capture/.venv/bin/python"
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)/script"

case "$1" in
  live)
    shift
    $VENV "$SCRIPT_DIR/live_capture.py" "$@"
    ;;
  pipeline)
    shift
    $VENV "$SCRIPT_DIR/run_pipeline.py" "$@"
    ;;
  analyze)
    shift
    $VENV "$SCRIPT_DIR/analyze_only.py" "$@"
    ;;
  agent)
    shift
    $VENV "$SCRIPT_DIR/agent_play.py" "$@"
    ;;
  *)
    echo "Usage:"
    echo "  ./run.sh agent  --user USERNAME --pass PASSWORD [--spins 50] [--headless]"
    echo "  ./run.sh live   --url <URL> [--live-update 5] [--headless]"
    echo "  ./run.sh pipeline --url <URL> [--sessions 3] [--spins 20]"
    echo "  ./run.sh analyze <raw_log.json or manual_log.csv>"
    ;;
esac
