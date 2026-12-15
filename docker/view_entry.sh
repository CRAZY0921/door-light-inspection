#!/usr/bin/env bash
# Runs via `docker exec` inside the recording container (view.sh).
set -u
source /opt/rs_tools/common.sh

WHICH="${1:-both}"

trap 'stop_viewers; exit 0' INT TERM

start_viewers "$WHICH"
echo "[INFO] 視窗已開啟（不影響錄影）。關閉視窗或按 Ctrl+C 結束。"
echo "[INFO] Viewer open (recording is not affected). Close it or press Ctrl+C."
wait "${VIEW_PIDS[@]}"
