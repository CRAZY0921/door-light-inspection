#!/usr/bin/env bash
# Record COLOR + ALIGNED DEPTH + camera_info to <project>/bags/<NAME>. Ctrl+C to stop.
# Usage: ./record.sh <NAME> [FPS]    e.g. ./record.sh 3F_1215_run03
#        FPS default 15; STORAGE=sqlite3 ./record.sh ... for .db3 instead of .mcap
set -euo pipefail
cd "$(dirname "$0")"
source scripts/lib.sh

NAME="${1:-}"
FPS="${2:-${FPS:-$DEFAULT_FPS}}"
STORAGE="${STORAGE:-mcap}"

if [ -z "$NAME" ]; then
    echo "用法 / Usage: ./record.sh <檔名/NAME> [FPS]"
    echo "例 / Example: ./record.sh 3F_1215_run03"
    exit 1
fi
[[ "$NAME" =~ ^[A-Za-z0-9._-]+$ ]] \
    || die "檔名只能用英文、數字、底線、減號、點 / Name may only use letters, digits, _ - ."
[ -e "$BAG_DIR/$NAME" ] \
    && die "$BAG_DIR/$NAME 已經存在，請換一個檔名 / already exists, choose another name."
case "$STORAGE" in mcap|sqlite3) ;; *) die "STORAGE must be mcap or sqlite3" ;; esac
validate_fps "$FPS"

require_docker
require_image
require_camera_free
setup_x
ensure_bag_dir

docker_run_args
exec docker run "${DOCKER_ARGS[@]}" --name "$RECORD_CONTAINER" \
    -e STORAGE="$STORAGE" \
    "$IMAGE_NAME" /opt/rs_tools/record_entry.sh "$NAME" "$FPS"
