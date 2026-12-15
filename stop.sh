#!/usr/bin/env bash
# Stop any preview / recording container left running (frees the camera).
set -uo pipefail
cd "$(dirname "$0")"
source scripts/lib.sh

stopped=0
for c in "$RECORD_CONTAINER" "$PREVIEW_CONTAINER"; do
    if is_running "$c"; then
        echo "[INFO] 停止 / Stopping $c ..."
        # Same as pressing Ctrl+C: the recorder closes the bag file cleanly first.
        docker exec "$c" pkill -INT -f "ros2 bag record" >/dev/null 2>&1
        docker kill --signal=INT "$c" >/dev/null 2>&1
        timeout 30 docker wait "$c" >/dev/null 2>&1 || docker stop -t 5 "$c" >/dev/null 2>&1
        stopped=1
    fi
done
if [ "$stopped" -eq 1 ]; then
    echo "[OK] 相機已釋放 / Camera released."
else
    echo "[INFO] 沒有在執行的容器 / Nothing running."
fi
