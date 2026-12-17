#!/bin/bash
# Runs the photo sorter on http://127.0.0.1:8765 (same as ./start.sh).
#   ./run.sh          your photos
#   ./run.sh --demo   a fake camera roll, to see what it looks like
#   PORT=8766 ./run.sh   if port 8765 is busy
exec "$(dirname "$0")/start.sh" "$@"
