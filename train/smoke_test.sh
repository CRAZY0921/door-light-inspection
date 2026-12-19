#!/usr/bin/env bash
# Pipeline check: every config for 1 epoch into runs/_smoke/, then summarize.
set -uo pipefail
cd "$(dirname "$0")/.."
EXPS=()
for f in train/configs/*.yaml; do
    n="$(basename "$f" .yaml)"; [[ "$n" == _* ]] || EXPS+=("$n")
done
train/run_list.sh smoke "${EXPS[@]}" -- --epochs 1 --project runs/_smoke --force
RC=$?
train/summarize.sh runs/_smoke
exit $RC
