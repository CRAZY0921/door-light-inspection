#!/usr/bin/env bash
# Keep frames that show a door or a ceiling light (YOLO-World, GPU), then pick
# a balanced final set.
#   frames/           kept frames (+ ~10% of rejected ones returned as background)
#   frames_rejected/  frames with no door/light (moved, not deleted)
#   frames_final/     ~800 frames spread over every bag and over time (copies)
#   frames/index.csv  + detected_classes, max_conf, detections, status, final
# Usage: ./filter_frames.sh [--conf 0.15] [--target 800] [--bg-ratio 0.1]
#                           [--seed 0] [--model yolov8s-worldv2.pt]
# Re-running starts over: rejected frames are moved back first.
set -euo pipefail
cd "$(dirname "$0")"
source scripts/lib.sh

FILTER_IMAGE="${FILTER_IMAGE:-dl-fnal-filter:latest}"
ARGS=()
while [ $# -gt 0 ]; do
    case "$1" in
        --conf|--target|--bg-ratio|--seed|--batch) ARGS+=("$1" "${2:?$1 needs a value}"); shift ;;
        --model) ARGS+=(--model "/models/${2:?--model needs a value}"); shift ;;
        -h|--help) sed -n '2,11p' "$0"; exit 0 ;;
        *) die "Unknown option: $1 (see ./filter_frames.sh --help)" ;;
    esac
    shift
done

[ -f frames/index.csv ] || die "frames/index.csv 不存在，請先執行 ./extract_frames.sh / Run ./extract_frames.sh first."
require_docker
if ! docker image inspect "$FILTER_IMAGE" >/dev/null 2>&1; then
    echo "[INFO] 建立 GPU image / Building GPU image $FILTER_IMAGE (first time only)..."
    docker build -f Dockerfile.filter -t "$FILTER_IMAGE" .
fi

# Start over: bring rejected frames back, clear the final set.
mkdir -p frames_rejected frames_final
find frames_rejected -maxdepth 1 -name '*.jpg' -exec mv -t frames/ {} +
find frames_final -maxdepth 1 \( -name '*.jpg' -o -name '*.csv' \) -delete

# Runs as the host user, so every output file belongs to you, not root.
docker run --rm --init --gpus all --shm-size=2g \
    --user "$(id -u):$(id -g)" \
    -v "$PROJECT_DIR":/work \
    -v "$PROJECT_DIR/docker/filter_frames.py":/opt/filter_frames.py:ro \
    "$FILTER_IMAGE" python /opt/filter_frames.py "${ARGS[@]}"
