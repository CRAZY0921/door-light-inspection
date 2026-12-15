#!/usr/bin/env bash
# Watch the camera WHILE recording (connects to the running record container).
# Usage: ./view.sh [color|depth|both]   (default both)
set -euo pipefail
cd "$(dirname "$0")"
source scripts/lib.sh

WHICH="${1:-both}"
case "$WHICH" in color|depth|both) ;; *) die "Usage: ./view.sh [color|depth|both]" ;; esac

require_docker
is_running "$RECORD_CONTAINER" \
    || die "目前沒有在錄影。要調角度請用 ./preview.sh / Nothing is recording. Use ./preview.sh to adjust the angle."
setup_x

exec docker exec -it -e DISPLAY="$DISPLAY" "$RECORD_CONTAINER" \
    /opt/rs_tools/view_entry.sh "$WHICH"
