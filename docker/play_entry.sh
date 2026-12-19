#!/usr/bin/env bash
# Runs inside the container started by play.sh
# Args: <NAME> [extra `ros2 bag play` options, e.g. --loop --rate 0.5]
set -u
source /opt/rs_tools/common.sh

NAME="$1"; shift
BAG="/bags/${NAME}"
WATCH_PID=""

cleanup() {
    [ -n "$WATCH_PID" ] && kill "$WATCH_PID" 2>/dev/null
    stop_viewers
}

# Ctrl+C reaches `ros2 bag play` directly; this trap only keeps the script
# alive so it can close the windows afterwards.
trap 'echo; echo "[INFO] 停止播放 / Stopping playback..."' INT
trap 'cleanup; exit 0' TERM

start_viewers both
sleep 3   # let the windows subscribe before the first frame is sent

# If the user closes both windows, stop playback too.
(
    while sleep 1; do
        for p in "${VIEW_PIDS[@]}"; do
            kill -0 "$p" 2>/dev/null && continue 2
        done
        pkill -INT -f "ros2 bag play"
        exit 0
    done
) &
WATCH_PID=$!

echo
echo "=============================================================="
echo " 播放中 / PLAYING: ${NAME}   $*"
echo " 空白鍵 暫停/繼續 · Ctrl+C 或關閉兩個視窗結束"
echo " Space = pause/resume · Ctrl+C or close both windows to quit"
echo "=============================================================="
echo

ros2 bag play "$BAG" "$@"

cleanup
echo "[INFO] 播放結束 / Playback finished."
