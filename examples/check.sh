#!/usr/bin/env bash
# Example: preserve the monitor's status code for automation.
set -eu
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
exec python3 "$SCRIPT_DIR/../health_monitor.py" "$@"
