#!/usr/bin/env bash
# Run ONE experiment in the training container.
# Usage: train/train.sh <config.yaml> [--epochs N] [--project DIR] [--device 0] [--force]
#   e.g. train/train.sh train/configs/s_ft.yaml
# Results: runs/<name>/ (name = config file name). A finished run is skipped;
# an interrupted one resumes from its last.pt. --force starts over.
set -euo pipefail
REPO="$(cd "$(dirname "$0")/.." && pwd)"
TRAIN_IMAGE="${TRAIN_IMAGE:-dl-fnal-train:latest}"

[ $# -ge 1 ] || { sed -n '2,7p' "$0"; exit 1; }
CFG="$(realpath "$1")"; shift
[ -f "$CFG" ] || { echo "[ERROR] config not found: $CFG" >&2; exit 1; }
case "$CFG" in "$REPO"/*) ;; *) echo "[ERROR] config must be inside the repo" >&2; exit 1 ;; esac
docker image inspect "$TRAIN_IMAGE" >/dev/null 2>&1 \
    || { echo "[ERROR] 請先執行 / run first: train/build.sh" >&2; exit 1; }

mkdir -p "$REPO/runs" "$REPO/.cache/weights" "$REPO/.cache/ultralytics" "$REPO/datasets"
TTY=(); [ -t 0 ] && [ -t 1 ] && TTY=(-it)
exec docker run --rm --init "${TTY[@]}" --gpus all --ipc=host \
    --user "$(id -u):$(id -g)" -e HOME=/tmp \
    -e YOLO_CONFIG_DIR=/work/.cache/ultralytics -e TRAIN_SIMULATE_OOM \
    -v "$REPO":/work -w /work \
    "$TRAIN_IMAGE" python train/train.py "/work/${CFG#"$REPO"/}" "$@"
