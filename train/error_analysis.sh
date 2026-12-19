#!/usr/bin/env bash
# Predict one split with a model, draw labels (green) and predictions (red) on the
# images with a mistake, and list every mistake in <out>/errors.csv.
# Usage: train/error_analysis.sh [--weights runs/s_ft/weights/best.pt] [--split test]
#                                [--conf 0.25] [--iou 0.5] [--out error_check]
# Only the .jpg/.csv/.txt files in <out>/ are replaced. Details: train/error_analysis.py
set -euo pipefail
REPO="$(cd "$(dirname "$0")/.." && pwd)"
TRAIN_IMAGE="${TRAIN_IMAGE:-dl-fnal-train:latest}"
case "${1:-}" in -h|--help) sed -n '2,6p' "$0"; exit 0 ;; esac
docker image inspect "$TRAIN_IMAGE" >/dev/null 2>&1 \
    || { echo "[ERROR] 請先執行 / run first: train/build.sh" >&2; exit 1; }
mkdir -p "$REPO/.cache/ultralytics"
exec docker run --rm --init --gpus all --ipc=host \
    --user "$(id -u):$(id -g)" -e HOME=/tmp -e YOLO_CONFIG_DIR=/work/.cache/ultralytics \
    -v "$REPO":/work -w /work \
    "$TRAIN_IMAGE" python train/error_analysis.py "$@"
