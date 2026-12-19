#!/usr/bin/env bash
# Run summarize.py in the training container.  Usage: train/summarize.sh [runs_dir]
set -euo pipefail
REPO="$(cd "$(dirname "$0")/.." && pwd)"
DIR="$(realpath "${1:-$REPO/runs}")"
case "$DIR" in "$REPO"/*) ;; *) echo "[ERROR] runs dir must be inside the repo" >&2; exit 1 ;; esac
exec docker run --rm --user "$(id -u):$(id -g)" -e HOME=/tmp -e MPLCONFIGDIR=/tmp \
    -v "$REPO":/work -w /work "${TRAIN_IMAGE:-dl-fnal-train:latest}" \
    python train/summarize.py "/work/${DIR#"$REPO"/}"
