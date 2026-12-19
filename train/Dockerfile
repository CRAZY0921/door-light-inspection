# Training image (separate from the ROS recording image).
# PyTorch with CUDA 12.8: required for RTX 50xx (Blackwell, sm_120).
FROM pytorch/pytorch:2.7.1-cuda12.8-cudnn9-runtime

ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update && apt-get install -y --no-install-recommends libgl1 libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

# Pinned so both machines train with exactly the same code.
RUN pip install --no-cache-dir ultralytics==8.4.249 pyyaml matplotlib pandas

WORKDIR /work
