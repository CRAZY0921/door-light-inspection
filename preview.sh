#!/usr/bin/env bash
# Start the camera and show COLOR + ALIGNED DEPTH windows to adjust the angle.
# Usage: ./preview.sh [FPS]          (default 15)
set -euo pipefail
cd "$(dirname "$0")"
source scripts/lib.sh

FPS="${1:-${FPS:-$DEFAULT_FPS}}"
validate_fps "$FPS"
require_docker
require_image
require_camera_free
setup_x
ensure_bag_dir

docker_run_args
exec docker run "${DOCKER_ARGS[@]}" --name "$PREVIEW_CONTAINER" \
    "$IMAGE_NAME" /opt/rs_tools/preview_entry.sh "$FPS"
