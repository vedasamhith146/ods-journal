#!/usr/bin/env bash
set -e

# Change to script directory
cd "$(dirname "$0")"

# Auto-load LITELLM_KEY from $HOME/ods/.env if it exists and key isn't already set
if [ -z "$LITELLM_KEY" ] && [ -f "$HOME/ods/.env" ]; then
  set -a
  source "$HOME/ods/.env"
  set +a
fi

# Friendly startup banner
echo "╔════════════════════════════════════════════════════════════╗"
echo "║                                                            ║"
echo "║   ODS Journal — Living Journal                             ║"
echo "║   Starting server on port 5050...                          ║"
echo "║                                                            ║"
echo "╚════════════════════════════════════════════════════════════╝"
echo

# Run the server
python3 server.py