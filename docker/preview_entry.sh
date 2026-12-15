#!/usr/bin/env bash
# Runs inside the container started by preview.sh
set -u
source /opt/rs_tools/common.sh

FPS="${1:-15}"

cleanup() {
    trap - INT TERM
    echo
    echo "[INFO] 關閉預覽 / Closing preview..."
    stop_viewers
    stop_camera
    exit 0
}
trap cleanup INT TERM

start_camera "$FPS"
wait_for_camera 30 || { stop_camera; exit 1; }

start_viewers both
echo
echo "=============================================================="
echo " 預覽中：左右兩個視窗分別是 彩色 與 對齊深度。"
echo " Previewing: two windows show COLOR and ALIGNED DEPTH."
echo " 深度畫面若全黑，勾選視窗裡的 'Dynamic range'。"
echo " If the depth view is black, tick 'Dynamic range' in its window."
echo " 調好角度後，按 Ctrl+C 或關閉兩個視窗結束預覽。"
echo " When done, press Ctrl+C or close both windows."
echo "=============================================================="

# Returns when both windows are closed, or earlier on Ctrl+C (trap).
wait "${VIEW_PIDS[@]}"
cleanup
