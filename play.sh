#!/usr/bin/env bash
# Play back a recording with COLOR + ALIGNED DEPTH windows. No camera needed.
# Usage: ./play.sh                       list playable recordings in bags/
#        ./play.sh <NAME> [--loop] [--rate R]
#        e.g. ./play.sh 3F_1216_run01 --loop --rate 0.5
set -euo pipefail
cd "$(dirname "$0")"
source scripts/lib.sh

usage() {
    echo "用法 / Usage: ./play.sh <檔名/NAME> [--loop] [--rate 速度/RATE]"
    echo "  --loop      循環播放 / repeat forever"
    echo "  --rate 0.5  播放速度（0.5 = 半速、2 = 兩倍速）/ speed (0.5 = half, 2 = double)"
    echo "不加檔名會列出可以播放的錄影 / Without a name, lists playable recordings."
}

# Print playable recordings (folders with metadata.yaml) with length and size.
list_bags() {
    local d name secs size n=0 broken=()
    echo "可以播放的錄影 / Playable recordings in $BAG_DIR:"
    for d in "$BAG_DIR"/*/; do
        [ -d "$d" ] || continue
        name="$(basename "$d")"
        if [ ! -f "$d/metadata.yaml" ]; then
            broken+=("$name"); continue
        fi
        secs="$(awk '/^  duration:/{getline; printf "%.1f", $2/1e9; exit}' "$d/metadata.yaml")"
        size="$(du -sh "$d" | cut -f1)"
        printf "  %-28s %8s s  %6s\n" "$name" "${secs:-?}" "$size"
        n=$((n + 1))
    done
    [ "$n" -eq 0 ] && echo "  (沒有 / none)"
    if [ "${#broken[@]}" -gt 0 ]; then
        echo "無法播放（缺 metadata.yaml，錄影可能沒有正常結束）/ Not playable (no metadata.yaml, recording did not finish):"
        printf "  %s\n" "${broken[@]}"
    fi
}

NAME=""
LOOP=0
RATE=1.0
while [ $# -gt 0 ]; do
    case "$1" in
        --loop|-l) LOOP=1 ;;
        --rate|-r)
            [ $# -ge 2 ] || die "--rate 後面要接數字，例如 --rate 0.5 / --rate needs a number, e.g. --rate 0.5"
            RATE="$2"; shift ;;
        --rate=*) RATE="${1#*=}" ;;
        -h|--help) usage; exit 0 ;;
        -*) usage; die "不認識的選項 / Unknown option: $1" ;;
        *)  [ -z "$NAME" ] || die "只能給一個檔名 / Only one name allowed."
            NAME="$1" ;;
    esac
    shift
done

if ! [[ "$RATE" =~ ^([0-9]+([.][0-9]*)?|[.][0-9]+)$ ]] || ! awk -v r="$RATE" 'BEGIN { exit !(r > 0) }'; then
    die "--rate 必須是大於 0 的數字 / --rate must be a number above 0 (got '$RATE')."
fi

ensure_bag_dir

if [ -z "$NAME" ]; then
    list_bags
    echo
    usage
    exit 0
fi

# Accept "bags/NAME/" too (from Tab completion).
NAME="${NAME%/}"
NAME="${NAME##*/}"

if [ ! -d "$BAG_DIR/$NAME" ]; then
    echo "[錯誤 / ERROR] 找不到 / Not found: $BAG_DIR/$NAME" >&2
    echo >&2
    list_bags >&2
    exit 1
fi
[ -f "$BAG_DIR/$NAME/metadata.yaml" ] \
    || die "$NAME 缺 metadata.yaml，錄影可能沒有正常結束，無法播放 / has no metadata.yaml (recording did not finish), cannot play."

require_docker
require_image
docker run --rm --entrypoint test "$IMAGE_NAME" -x /opt/rs_tools/play_entry.sh \
    || die "image 是舊的，請先執行 ./build.sh / Image is out of date, run ./build.sh first."
is_running "$PLAY_CONTAINER" \
    && die "已經有一個播放視窗開著，請先關掉它（Ctrl+C）/ A playback is already open, close it first (Ctrl+C)."
setup_x

PLAY_ARGS=(--rate "$RATE")
[ "$LOOP" -eq 1 ] && PLAY_ARGS+=(--loop)

# No camera: no --privileged, no /dev. No network either, so the played-back
# topics can never reach a preview/record container running at the same time.
gui_args
exec docker run --rm -it --init \
    --name "$PLAY_CONTAINER" \
    --network none -e ROS_LOCALHOST_ONLY=1 \
    --shm-size=512m \
    "${GUI_ARGS[@]}" \
    -v "$BAG_DIR":/bags:ro \
    "$IMAGE_NAME" /opt/rs_tools/play_entry.sh "$NAME" "${PLAY_ARGS[@]}"
