#!/usr/bin/env bash
# Shared helpers for the host-side scripts (build.sh, preview.sh, ...).

IMAGE_NAME="${IMAGE_NAME:-realsense-humble-recorder:latest}"
# Project root = the folder above this scripts/ folder, wherever it was cloned.
PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BAG_DIR="${BAG_DIR:-$PROJECT_DIR/bags}"
DEFAULT_FPS=15
PREVIEW_CONTAINER=rs_preview
RECORD_CONTAINER=rs_record
PLAY_CONTAINER=rs_play

die()  { echo "[錯誤 / ERROR] $*" >&2; exit 1; }
warn() { echo "[警告 / WARNING] $*" >&2; }

require_docker() {
    command -v docker >/dev/null 2>&1 \
        || die "找不到 Docker，請先依照 README 安裝 / Docker not found, install it first (see README)."
    docker info >/dev/null 2>&1 \
        || die "無法連到 Docker（沒啟動，或使用者不在 docker 群組，見 README）/ Cannot talk to Docker (not running, or user not in 'docker' group, see README)."
}

require_image() {
    docker image inspect "$IMAGE_NAME" >/dev/null 2>&1 \
        || die "還沒建 image，請先執行 ./build.sh / Image missing, run ./build.sh first."
}

is_running() {
    [ -n "$(docker ps -q --filter "name=^/$1\$")" ]
}

# Only one container can open the camera at a time.
require_camera_free() {
    if is_running "$PREVIEW_CONTAINER"; then
        die "preview 還開著，相機被佔用。請先關掉 preview（Ctrl+C）或執行 ./stop.sh
       Preview is still running and holds the camera. Close it (Ctrl+C) or run ./stop.sh"
    fi
    if is_running "$RECORD_CONTAINER"; then
        die "已經有錄影在進行。要看畫面請用 ./view.sh；要停止請在錄影視窗按 Ctrl+C 或執行 ./stop.sh
       A recording is already running. Use ./view.sh to watch it, or Ctrl+C / ./stop.sh to stop it."
    fi
}

ensure_bag_dir() {
    mkdir -p "$BAG_DIR" \
        || die "無法建立錄影資料夾 / Cannot create recordings folder: $BAG_DIR"
}

validate_fps() {
    case "$1" in
        6|15|30|60) ;;
        *) die "FPS 只能是 6、15、30、60 / FPS must be 6, 15, 30 or 60 (got '$1')." ;;
    esac
}

setup_x() {
    [ -n "${DISPLAY:-}" ] \
        || die "沒有 DISPLAY：請在桌面上的終端機執行（不能用 SSH）/ No DISPLAY: run this from a terminal on the desktop, not over SSH."
    xhost +local:docker >/dev/null 2>&1 \
        || warn "xhost 失敗，視窗可能打不開 / xhost failed, windows may not open."
}

# GUI options (rqt windows on the host screen). Call setup_x first.
gui_args() {
    GUI_ARGS=(
        -e DISPLAY="$DISPLAY"
        -e QT_X11_NO_MITSHM=1
        -v /tmp/.X11-unix:/tmp/.X11-unix
    )
}

# Common `docker run` options for the camera: USB access, GUI, bag folder.
docker_run_args() {
    gui_args
    DOCKER_ARGS=(
        --rm -it --init
        --privileged
        -v /dev:/dev
        "${GUI_ARGS[@]}"
        -v "$BAG_DIR":/bags
        -e HOST_BAG_DIR="$BAG_DIR"
        -e HOST_UID="$(id -u)"
        -e HOST_GID="$(id -g)"
    )
}
