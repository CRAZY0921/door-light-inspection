#!/usr/bin/env bash
# Check that a RealSense camera is plugged in, and on USB 3.
set -uo pipefail

found=0
for dev in /sys/bus/usb/devices/*; do
    [ -f "$dev/idVendor" ] || continue
    [ "$(cat "$dev/idVendor")" = "8086" ] || continue
    product="$(cat "$dev/product" 2>/dev/null || echo "Intel device")"
    [[ "$product" == *RealSense* ]] || continue
    found=1
    speed="$(cat "$dev/speed" 2>/dev/null || echo 0)"
    serial="$(cat "$dev/serial" 2>/dev/null || echo "?")"
    echo "找到相機 / Found: $product (serial $serial)"
    if [ "${speed%%.*}" -ge 5000 ] 2>/dev/null; then
        echo "[OK] USB 3 (${speed} Mbps)。可以開始 ./preview.sh / Ready for ./preview.sh"
    else
        echo "[警告 / WARNING] 目前是 USB 2 (${speed} Mbps)！"
        echo "  請改插電腦上「藍色」或標 SS 的 USB 孔，用原廠 USB 3 線，並把接頭插到底（可翻面再試）。"
        echo "  Plug into a blue / 'SS' USB 3 port with a USB 3 cable, fully inserted (try flipping USB-C)."
    fi
done

if [ "$found" -eq 0 ]; then
    echo "[錯誤 / ERROR] 找不到 RealSense 相機 / No RealSense camera found."
    echo "  確認 USB 線兩端都插好，拔掉再插一次，等 5 秒後重新執行。"
    echo "  Check both ends of the cable, re-plug, wait 5 s and run this again."
    exit 1
fi
