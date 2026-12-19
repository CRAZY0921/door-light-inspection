#!/usr/bin/env bash
# Extract training frames from every recording in bags/ into frames/.
#   - color topic only, one frame per INTERVAL seconds (sharpest in each slot)
#   - slots whose sharpest frame has Laplacian variance < BLUR are skipped
#   - bags whose name contains "test" (test set, e.g. 5F_test_run01) and bags
#     listed in skip_bags.txt are NOT extracted
#   - file names: <bag>_<stamp_ms>.jpg; <out>/index.csv and <out>/summary.csv
# Usage: ./extract_frames.sh [--interval 1] [--blur 20] [--out frames]
# Re-running replaces the .jpg/.csv files in the output folder (default frames/)
# and touches no other folder.
set -euo pipefail
CALLER_DIR="$PWD"
cd "$(dirname "$0")"
source scripts/lib.sh

INTERVAL=1
BLUR=20
FRAMES_DIR="${FRAMES_DIR:-$PROJECT_DIR/frames}"
while [ $# -gt 0 ]; do
    case "$1" in
        --interval) INTERVAL="${2:?}"; shift ;;
        --blur)     BLUR="${2:?}"; shift ;;
        --out)      FRAMES_DIR="${2:?--out needs a folder}"
                    [[ "$FRAMES_DIR" = /* ]] || FRAMES_DIR="$CALLER_DIR/$FRAMES_DIR"; shift ;;
        -h|--help)  sed -n '2,10p' "$0"; exit 0 ;;
        *) die "Unknown option: $1 (see ./extract_frames.sh --help)" ;;
    esac
    shift
done

# Names listed in a file, ignoring comments and blank lines.
read_list() { [ -f "$1" ] && sed -e 's/#.*//' -e 's/[[:space:]]//g' "$1" | grep -v '^$' || true; }
SKIP_LIST="$(read_list skip_bags.txt)"

BAGS=()
for d in "$BAG_DIR"/*/; do
    name="$(basename "$d")"
    [ -f "$d/metadata.yaml" ] || { warn "skip $name (no metadata.yaml)"; continue; }
    if [[ "${name,,}" == *test* ]]; then
        echo "[INFO] 測試集，不抽幀 / test set, excluded: $name"; continue
    fi
    if grep -qxF "$name" <<<"$SKIP_LIST"; then
        echo "[INFO] skip_bags.txt，不抽幀 / excluded: $name"; continue
    fi
    BAGS+=("/bags/$name")
done
[ "${#BAGS[@]}" -gt 0 ] || die "沒有要抽幀的 bag / No bags to extract."

require_docker
require_image
mkdir -p "$FRAMES_DIR"
FRAMES_DIR="$(cd "$FRAMES_DIR" && pwd)"
# Clear only the output folder (top level); frames_rejected/ and frames_final/
# from an older ./filter_frames.sh run are left alone.
find "$FRAMES_DIR" -maxdepth 1 \( -name '*.jpg' -o -name 'index.csv' -o -name 'summary.csv' \) -delete

echo "[INFO] ${#BAGS[@]} bags -> $FRAMES_DIR  (interval ${INTERVAL}s, blur < ${BLUR} skipped)"
# Runs as the host user, so every output file belongs to you, not root.
docker run --rm --init \
    --user "$(id -u):$(id -g)" -e HOME=/tmp -e ROS_LOG_DIR=/tmp/ros_log \
    -v "$BAG_DIR":/bags:ro \
    -v "$FRAMES_DIR":/frames \
    -v "$PROJECT_DIR/docker/extract_frames.py":/opt/extract_frames.py:ro \
    "$IMAGE_NAME" bash -c 'source /opt/ros/humble/setup.bash && exec python3 /opt/extract_frames.py "$@"' _ \
    --out /frames --interval "$INTERVAL" --blur "$BLUR" "${BAGS[@]}"
