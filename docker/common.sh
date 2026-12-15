#!/usr/bin/env bash
# Shared helpers for scripts that run INSIDE the container.

# shellcheck disable=SC1091
set +u; source /opt/ros/humble/setup.bash; set -u

CAM_NS=camera
CAM_NAME=camera
PREFIX="/${CAM_NS}/${CAM_NAME}"

COLOR_TOPIC="${PREFIX}/color/image_raw"
COLOR_INFO_TOPIC="${PREFIX}/color/camera_info"
DEPTH_TOPIC="${PREFIX}/aligned_depth_to_color/image_raw"
DEPTH_INFO_TOPIC="${PREFIX}/aligned_depth_to_color/camera_info"

RECORD_TOPICS=("$COLOR_TOPIC" "$COLOR_INFO_TOPIC" "$DEPTH_TOPIC" "$DEPTH_INFO_TOPIC")

CAMERA_LOG=/tmp/camera.log
CAM_PID=""
VIEW_PIDS=()

# Start realsense2_camera in its own session so the terminal's Ctrl+C
# does not reach it: we stop it ourselves, after the recorder has closed the bag.
start_camera() {
    local fps="$1"
    echo "[INFO] 啟動相機 / Starting camera: 640x480 @ ${fps} FPS, align_depth=on"
    # Both the new (4.54+) and old (<=4.51) profile argument names are passed;
    # the launch file ignores the ones it does not declare.
    setsid ros2 launch realsense2_camera rs_launch.py \
        camera_namespace:="$CAM_NS" camera_name:="$CAM_NAME" \
        enable_color:=true enable_depth:=true \
        enable_infra1:=false enable_infra2:=false \
        align_depth.enable:=true enable_sync:=true \
        pointcloud.enable:=false \
        rgb_camera.color_profile:="640x480x${fps}" \
        depth_module.depth_profile:="640x480x${fps}" \
        rgb_camera.profile:="640x480x${fps}" \
        depth_module.profile:="640x480x${fps}" \
        >"$CAMERA_LOG" 2>&1 &
    CAM_PID=$!
}

stop_camera() {
    [ -n "$CAM_PID" ] || return 0
    if kill -0 "$CAM_PID" 2>/dev/null; then
        kill -INT -- "-$CAM_PID" 2>/dev/null
        for _ in $(seq 1 20); do
            kill -0 "$CAM_PID" 2>/dev/null || break
            sleep 0.5
        done
        kill -KILL -- "-$CAM_PID" 2>/dev/null
    fi
    wait "$CAM_PID" 2>/dev/null
    CAM_PID=""
}

camera_failed_hint() {
    echo
    echo "[錯誤 / ERROR] 相機沒有開始送影像 / The camera did not start streaming."
    if grep -qiE "busy|resource busy|failed to set power state|xioctl" "$CAMERA_LOG"; then
        echo "  -> 相機被別的程式佔用（preview 沒關？）。請關閉其他相機視窗或執行 ./stop.sh"
        echo "  -> Camera is busy (is preview still running?). Close it or run ./stop.sh"
    elif grep -qiE "No RealSense devices were found" "$CAMERA_LOG"; then
        echo "  -> 找不到相機：確認 USB 線有插好（藍色 USB 3 孔），然後重插一次。"
        echo "  -> No camera found: check the cable (blue USB 3 port) and re-plug it."
    fi
    echo "  相機紀錄最後幾行 / Last lines of the camera log:"
    tail -n 15 "$CAMERA_LOG" | sed 's/^/    /'
}

# Wait until the color and aligned-depth topics exist (camera is streaming).
wait_for_camera() {
    local timeout="${1:-30}" topics
    echo -n "[INFO] 等待相機 / Waiting for camera "
    for _ in $(seq 1 "$timeout"); do
        if ! kill -0 "$CAM_PID" 2>/dev/null; then
            echo; camera_failed_hint; return 1
        fi
        topics="$(ros2 topic list 2>/dev/null)"
        if grep -qx "$COLOR_TOPIC" <<<"$topics" && grep -qx "$DEPTH_TOPIC" <<<"$topics"; then
            echo " OK"
            warn_if_usb2
            return 0
        fi
        echo -n "."
        sleep 1
    done
    echo; camera_failed_hint; return 1
}

warn_if_usb2() {
    local usb
    usb="$(grep -oE "USB type: *[0-9.]+" "$CAMERA_LOG" | head -n1 | grep -oE "[0-9.]+$")"
    if [[ "$usb" == 2* ]]; then
        echo
        echo "[警告 / WARNING] 相機接在 USB 2（${usb}）！畫面可能掉幀或打不開。請改插藍色 USB 3 孔。"
        echo "                 Camera is on USB 2 (${usb})! Plug it into a blue USB 3 port."
        echo
    elif [ -n "$usb" ]; then
        echo "[INFO] USB ${usb} OK"
    fi
}

# Open rqt_image_view windows. Arg: color | depth | both
start_viewers() {
    local which="${1:-both}"
    if [ "$which" = "color" ] || [ "$which" = "both" ]; then
        ros2 run rqt_image_view rqt_image_view "$COLOR_TOPIC" >/dev/null 2>&1 &
        VIEW_PIDS+=("$!")
    fi
    if [ "$which" = "depth" ] || [ "$which" = "both" ]; then
        ros2 run rqt_image_view rqt_image_view "$DEPTH_TOPIC" >/dev/null 2>&1 &
        VIEW_PIDS+=("$!")
    fi
}

stop_viewers() {
    local p
    for p in "${VIEW_PIDS[@]}"; do
        kill "$p" 2>/dev/null
    done
    for p in "${VIEW_PIDS[@]}"; do
        wait "$p" 2>/dev/null
    done
    VIEW_PIDS=()
}
