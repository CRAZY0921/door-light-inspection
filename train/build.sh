#!/usr/bin/env bash
# Build the training image and check that Docker can use the NVIDIA GPU.
set -euo pipefail
cd "$(dirname "$0")/.."
TRAIN_IMAGE="${TRAIN_IMAGE:-dl-fnal-train:latest}"

die() { echo "[錯誤 / ERROR] $*" >&2; exit 1; }

echo "== 1/4 NVIDIA driver"
command -v nvidia-smi >/dev/null && nvidia-smi --query-gpu=name,memory.total,driver_version --format=csv,noheader \
    || die "找不到 nvidia-smi：請先安裝 NVIDIA 驅動 / nvidia-smi not found: install the NVIDIA driver first."

echo "== 2/4 NVIDIA Container Toolkit"
if ! command -v nvidia-ctk >/dev/null; then
    die "沒有安裝 NVIDIA Container Toolkit，請照 README「訓練」一節安裝 / NVIDIA Container Toolkit is not installed; see the README training section."
fi
if ! docker info 2>/dev/null | grep -qiE 'runtimes:.*nvidia|nvidia.com/gpu'; then
    die "Docker 還沒設定 NVIDIA runtime，請執行 / Docker is not configured for NVIDIA, run:
       sudo nvidia-ctk runtime configure --runtime=docker && sudo systemctl restart docker"
fi
echo "OK: $(nvidia-ctk --version 2>/dev/null | head -1)"

echo "== 3/4 Build $TRAIN_IMAGE"
docker build -t "$TRAIN_IMAGE" train/

echo "== 4/4 GPU test inside the container + download pretrained weights"
mkdir -p .cache/weights .cache/ultralytics
docker run --rm --gpus all --ipc=host --user "$(id -u):$(id -g)" -e HOME=/tmp \
    -e YOLO_CONFIG_DIR=/work/.cache/ultralytics -v "$PWD":/work -w /work/.cache/weights \
    "$TRAIN_IMAGE" python -c "
import torch
assert torch.cuda.is_available(), 'CUDA not available in container'
name = torch.cuda.get_device_name(0); cap = torch.cuda.get_device_capability(0)
x = torch.randn(512, 512, device='cuda'); (x @ x).sum().item()
print(f'GPU OK: {name} sm_{cap[0]}{cap[1]}, torch {torch.__version__}')
from ultralytics.utils.downloads import attempt_download_asset
for w in ('yolov8n.pt', 'yolov8s.pt', 'yolov8m.pt'):
    attempt_download_asset(w)
print('weights ready in .cache/weights/')
"
echo "[OK] 完成 / Done. 下一步 / Next: train/smoke_test.sh"
