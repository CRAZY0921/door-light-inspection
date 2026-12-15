#!/usr/bin/env bash
# Show what is inside a recording: duration, message counts per topic.
# Usage: ./bag_info.sh <NAME>     (no NAME: list recordings in <project>/bags)
set -euo pipefail
cd "$(dirname "$0")"
source scripts/lib.sh

NAME="${1:-}"
ensure_bag_dir
if [ -z "$NAME" ]; then
    echo "錄影檔 / Recordings in $BAG_DIR:"
    du -sh "$BAG_DIR"/*/ 2>/dev/null || echo "  (空的 / empty)"
    echo "用法 / Usage: ./bag_info.sh <NAME>"
    exit 0
fi
[ -d "$BAG_DIR/$NAME" ] || die "找不到 / Not found: $BAG_DIR/$NAME"

require_docker
require_image
docker run --rm -v "$BAG_DIR":/bags "$IMAGE_NAME" \
    bash -c 'source /opt/ros/humble/setup.bash && ros2 bag info "/bags/$1"' _ "$NAME"
