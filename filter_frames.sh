#!/usr/bin/env bash
# Keep frames that show a door or a ceiling light (YOLO-World, GPU), then pick
# a balanced final set.
#   <in>/            kept frames (+ ~10% of rejected ones returned as background)
#   <in>_rejected/   frames with no door/light (moved, not deleted)
#   <out>/           ~800 frames spread over every bag and over time (copies)
#   <in>/index.csv   + detected_classes, max_conf, detections, status, final
# Usage: ./filter_frames.sh [--in frames] [--out frames_final]
#                           [--conf 0.15] [--target 800] [--bg-ratio 0.1]
#                           [--equal] [--seed 0] [--model yolov8s-worldv2.pt]
#   --equal  same number of final frames per bag (default: by bag size)
# Re-running starts over: rejected frames are moved back into <in>/ first, and
# only the .jpg/.csv files in <out>/ are deleted. No other folder is touched.
set -euo pipefail
CALLER_DIR="$PWD"
cd "$(dirname "$0")"
source scripts/lib.sh

FILTER_IMAGE="${FILTER_IMAGE:-dl-fnal-filter:latest}"
IN_DIR="$PROJECT_DIR/frames"
OUT_DIR="$PROJECT_DIR/frames_final"
abs() { [[ "$1" = /* ]] && echo "$1" || echo "$CALLER_DIR/$1"; }
ARGS=()
while [ $# -gt 0 ]; do
    case "$1" in
        --in)  IN_DIR="$(abs "${2:?--in needs a folder}")"; shift ;;
        --out) OUT_DIR="$(abs "${2:?--out needs a folder}")"; shift ;;
        --conf|--target|--bg-ratio|--seed|--batch) ARGS+=("$1" "${2:?$1 needs a value}"); shift ;;
        --equal) ARGS+=(--equal) ;;
        --model) ARGS+=(--model "/models/${2:?--model needs a value}"); shift ;;
        -h|--help) sed -n '2,13p' "$0"; exit 0 ;;
        *) die "Unknown option: $1 (see ./filter_frames.sh --help)" ;;
    esac
    shift
done

[ -f "$IN_DIR/index.csv" ] || die "$IN_DIR/index.csv 不存在，請先執行 ./extract_frames.sh / Run ./extract_frames.sh first."
IN_DIR="$(cd "$IN_DIR" && pwd)"
REJ_DIR="${IN_DIR}_rejected"
mkdir -p "$REJ_DIR" "$OUT_DIR"
OUT_DIR="$(cd "$OUT_DIR" && pwd)"
[ "$OUT_DIR" != "$IN_DIR" ] && [ "$OUT_DIR" != "$REJ_DIR" ] \
    || die "--out 不能和輸入資料夾相同 / --out must differ from $IN_DIR and $REJ_DIR"

require_docker
if ! docker image inspect "$FILTER_IMAGE" >/dev/null 2>&1; then
    echo "[INFO] 建立 GPU image / Building GPU image $FILTER_IMAGE (first time only)..."
    docker build -f Dockerfile.filter -t "$FILTER_IMAGE" .
fi

# Start over: bring rejected frames back, clear only the output folder.
find "$REJ_DIR" -maxdepth 1 -name '*.jpg' -exec mv -t "$IN_DIR/" {} +
find "$OUT_DIR" -maxdepth 1 \( -name '*.jpg' -o -name '*.csv' \) -delete

echo "[INFO] $IN_DIR -> $OUT_DIR  (rejected: $REJ_DIR)"
# Runs as the host user, so every output file belongs to you, not root.
docker run --rm --init --gpus all --shm-size=2g \
    --user "$(id -u):$(id -g)" \
    -v "$IN_DIR":/data/in \
    -v "$REJ_DIR":/data/rejected \
    -v "$OUT_DIR":/data/out \
    -v "$PROJECT_DIR/docker/filter_frames.py":/opt/filter_frames.py:ro \
    "$FILTER_IMAGE" python /opt/filter_frames.py \
    --frames /data/in --rejected /data/rejected --final /data/out "${ARGS[@]}"
