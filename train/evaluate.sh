#!/usr/bin/env bash
# Re-evaluate finished experiments with their best.pt (valid + test, door / light
# scored separately) and write the scores back into each metrics.json.
# For runs trained with an older version (e.g. copied from machine A).
# Usage: train/evaluate.sh [runs_dir] [--only EXP ...] [--data datasets/door_light/data.yaml]
#                          [--device 0] [--force]
#   default: runs/, only runs missing test or door / light scores; --force = all.
#   The original file is kept once as metrics.json.orig. Then run train/summarize.sh.
set -euo pipefail
REPO="$(cd "$(dirname "$0")/.." && pwd)"
TRAIN_IMAGE="${TRAIN_IMAGE:-dl-fnal-train:latest}"

ARGS=()
if [ $# -gt 0 ] && [[ "$1" != -* ]]; then
    DIR="$(realpath "$1")"; shift
    case "$DIR" in "$REPO"/*) ;; *) echo "[ERROR] runs dir must be inside the repo" >&2; exit 1 ;; esac
    ARGS+=("${DIR#"$REPO"/}")
fi
case "${1:-}" in -h|--help) sed -n '2,8p' "$0"; exit 0 ;; esac
docker image inspect "$TRAIN_IMAGE" >/dev/null 2>&1 \
    || { echo "[ERROR] 請先執行 / run first: train/build.sh" >&2; exit 1; }

mkdir -p "$REPO/.cache/weights" "$REPO/.cache/ultralytics"
exec docker run --rm --init --gpus all --ipc=host \
    --user "$(id -u):$(id -g)" -e HOME=/tmp \
    -e YOLO_CONFIG_DIR=/work/.cache/ultralytics \
    -v "$REPO":/work -w /work \
    "$TRAIN_IMAGE" python train/evaluate.py "${ARGS[@]}" "$@"
