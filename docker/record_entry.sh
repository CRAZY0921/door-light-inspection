#!/usr/bin/env bash
# Runs inside the container started by record.sh
set -u
source /opt/rs_tools/common.sh

NAME="$1"
FPS="${2:-15}"
STORAGE="${STORAGE:-mcap}"
OUT="/bags/${NAME}"
SHOWN="${HOST_BAG_DIR:-/bags}/${NAME}"   # path as seen on the host

finish() {
    stop_camera
    if [ -n "${HOST_UID:-}" ] && [ -e "$OUT" ]; then
        chown -R "${HOST_UID}:${HOST_GID:-$HOST_UID}" "$OUT"
    fi
}

# Ctrl+C reaches `ros2 bag record` directly (same process group); it closes
# the file cleanly. The trap only keeps this script alive to finish up.
trap 'echo; echo "[INFO] 停止錄影中，請稍候 / Stopping, please wait..."' INT
trap 'finish; exit 1' TERM

start_camera "$FPS"
wait_for_camera 30 || { finish; exit 1; }

echo
echo "=============================================================="
echo " 錄影中 / RECORDING  ->  ${SHOWN}"
echo " FPS: ${FPS}   格式 / format: ${STORAGE}"
echo " 要看畫面：另開一個終端機執行 ./view.sh"
echo " To watch: open another terminal and run ./view.sh"
echo " 按 Ctrl+C 停止錄影 / Press Ctrl+C to stop"
echo "=============================================================="
echo

ros2 bag record -s "$STORAGE" -o "$OUT" "${RECORD_TOPICS[@]}"
RC=$?

finish

echo
if [ -d "$OUT" ]; then
    echo "=============================================================="
    echo " 完成 / Done: ${SHOWN}"
    echo "=============================================================="
    ros2 bag info "$OUT" 2>/dev/null || true
else
    echo "[錯誤 / ERROR] 沒有產生錄影檔 / No bag was written (exit code ${RC})."
    exit 1
fi
