#!/bin/bash
# Gotham — macOS setup. Creates .venv, installs the pinned packages and
# downloads/builds every model file. Safe to re-run at any time.
set -euo pipefail
cd "$(dirname "$0")"

if [ "$(uname -s)" != "Darwin" ]; then
  echo "setup-macos.sh is for macOS; use setup.bat on Windows."
  exit 1
fi

OS_MAJOR="$(sw_vers -productVersion | cut -d. -f1)"
if [ "${OS_MAJOR:-0}" -lt 14 ]; then
  echo "Error: macOS 14 (Sonoma) or newer is required by the pinned PySide6/ONNX Runtime wheels."
  exit 1
fi

PY=""
for candidate in python3.12 /opt/homebrew/bin/python3.12 /usr/local/bin/python3.12 python3; do
  if command -v "$candidate" >/dev/null 2>&1; then
    if "$candidate" -c 'import sys; raise SystemExit(0 if sys.version_info[:2] == (3, 12) else 1)' 2>/dev/null; then
      PY="$(command -v "$candidate")"
      break
    fi
  fi
done
if [ -z "$PY" ]; then
  echo "Python 3.12 is required."
  echo "Install it with:  brew install python@3.12"
  echo "or from https://www.python.org/downloads/"
  exit 1
fi

if [ "$(uname -m)" != "arm64" ]; then
  echo "Error: this build requires Apple Silicon (arm64)."
  echo "The pinned mediapipe wheel does not publish an Intel macOS build."
  exit 1
fi

if [ -x .venv/bin/python ] && ! .venv/bin/python -c 'import sys; raise SystemExit(0 if sys.version_info[:2] == (3, 12) else 1)' 2>/dev/null; then
  echo "Replacing .venv (it was not created with Python 3.12)..."
  rm -rf .venv
fi
if [ ! -x .venv/bin/python ]; then
  echo "Creating environment with $PY..."
  "$PY" -m venv .venv
fi

echo "Installing packages..."
.venv/bin/python -m pip --version >/dev/null 2>&1 || .venv/bin/python -m ensurepip --upgrade >/dev/null
.venv/bin/python -m pip install -q --disable-pip-version-check -r requirements.txt

.venv/bin/python tools/setup_models.py "$@"

chmod +x Gotham.command Gotham.app/Contents/MacOS/Gotham setup-macos.sh setup-macos.command 2>/dev/null || true

echo
echo "Gotham is ready."
echo "  Start it with:  ./Gotham.command          (or double-click Gotham.command / Gotham.app)"
echo "  Camera access:  allow Gotham (or Terminal) in System Settings > Privacy & Security > Camera."
echo "  Setup again any time to repair missing or damaged model files."
