#!/usr/bin/env bash
# Run several experiments one after another; used by run_machine_A/B.sh.
# Usage: train/run_list.sh <label> <exp1> <exp2> ... [-- extra train.sh args]
# A failed experiment is logged and the next one still runs.
set -uo pipefail
cd "$(dirname "$0")/.."
LABEL="$1"; shift
EXPS=(); EXTRA=()
while [ $# -gt 0 ]; do
    if [ "$1" = "--" ]; then shift; EXTRA=("$@"); break; fi
    EXPS+=("$1"); shift
done

mkdir -p runs/logs
declare -A RESULT
START=$(date +%s)
for i in "${!EXPS[@]}"; do
    e="${EXPS[$i]}"
    echo; echo "=== [$LABEL $((i + 1))/${#EXPS[@]}] $e   $(date '+%F %T') ==="
    if train/train.sh "train/configs/$e.yaml" "${EXTRA[@]}" 2>&1 | tee -a "runs/logs/$e.log"; then
        RESULT[$e]=OK
    else
        RESULT[$e]=FAILED
    fi
done

echo; echo "=== 機器 / machine $LABEL done in $(( ($(date +%s) - START) / 60 )) min ==="
for e in "${EXPS[@]}"; do printf "  %-18s %s\n" "$e" "${RESULT[$e]}"; done
[[ " ${RESULT[*]} " != *FAILED* ]]
