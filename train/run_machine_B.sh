#!/usr/bin/env bash
# Machine B, in order: s from scratch -> s 25% data -> s 50% data -> imgsz 960 -> strong aug.
# Compare these against the baseline s_ft, which machine A trains.
# Extra args go to train.sh, e.g.  train/run_machine_B.sh --epochs 1
cd "$(dirname "$0")/.."
exec train/run_list.sh B s_scratch s_ft_data25 s_ft_data50 s_ft_img960 s_ft_aug_strong -- "$@"
