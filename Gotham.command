#!/bin/bash
# Double-click launcher for macOS. Accepts the same arguments as `python -m gotham`.
cd "$(dirname "$0")"
if [ ! -x .venv/bin/python ]; then
  echo "Gotham is not set up yet. Run setup-macos.command first."
  osascript -e 'display dialog "Gotham is not set up yet.\n\nRun setup-macos.command first." with title "Gotham" buttons {"OK"} default button "OK"' >/dev/null 2>&1 || true
  read -n 1 -s -r -p "Press any key to close..."
  exit 1
fi
exec .venv/bin/python -m gotham "$@"
