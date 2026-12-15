#!/usr/bin/env bash
# Build the Docker image (ROS 2 Humble + realsense2_camera + rqt_image_view).
set -euo pipefail
cd "$(dirname "$0")"
source scripts/lib.sh

require_docker
echo "[INFO] 建立 image（第一次約 5–15 分鐘）/ Building image (first time ~5-15 min): $IMAGE_NAME"
docker build -t "$IMAGE_NAME" .
echo "[OK] 完成 / Done. 下一步 / Next: ./check_camera.sh  ->  ./preview.sh"
