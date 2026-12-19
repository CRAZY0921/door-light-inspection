#!/usr/bin/env bash
# Machine A, in order: baseline (yolov8s fine-tune, 100% data) -> m -> n -> smaller lr.
# The baseline is trained ONLY here; its best.pt is copied to models/baseline_best.pt.
# Extra args go to train.sh, e.g.  train/run_machine_A.sh --epochs 1
cd "$(dirname "$0")/.."
exec train/run_list.sh A s_ft m_ft n_ft s_ft_lr_low -- "$@"
