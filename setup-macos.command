#!/bin/bash
cd "$(dirname "$0")"
./setup-macos.sh "$@"
status=$?
if [ $status -ne 0 ]; then
  echo
  read -n 1 -s -r -p "Setup failed. Press any key to close..."
fi
exit $status
