#!/usr/bin/env python3
"""Run one experiment from a YAML config (see train/configs/). Called by train.sh.

Steps: merge config with its base -> (optional) build a per-bag train subset ->
train (or resume an interrupted run) -> evaluate best.pt with batch 1 on val
and, if the data yaml has one, on the test split -> split evaluation (door open/closed and light on/off scored separately, when the
class names are door_<open|closed>_light_<on|off>) -> write
runs/<name>/metrics.json (read by summarize.py).

The test split is only evaluated: training, early stopping and the choice of
best.pt (Ultralytics' fitness on val) never see it.
"""
import argparse
import json
import os
import random
import re
import shutil
import sys
import time
from collections import defaultdict
from pathlib import Path

import numpy as np
import yaml

REPO = Path(__file__).resolve().parent.parent


def load_config(path: Path) -> dict:
    cfg = yaml.safe_load(path.read_text()) or {}
    base = cfg.pop("base", None)
    if base:
        merged = load_config(path.parent / base)
        args = {**merged.get("train_args", {}), **(cfg.get("train_args") or {})}
        merged.update(cfg)
        merged["train_args"] = args
        cfg = merged
    return cfg


def resolve_data(data: str) -> str:
    """Repo-relative path if it exists, else a built-in Ultralytics name (coco8.yaml)."""
    p = REPO / data
    return str(p) if p.exists() else data


# ---------------------------------------------------------------- data subset
def bag_of(img: str) -> str:
    m = re.match(r"^(.+)_\d+$", Path(img).stem)
    return m.group(1) if m else "_all"   # e.g. coco8: no bag in the name


def list_images(spec) -> list:
    from ultralytics.data.utils import IMG_FORMATS
    out = []
    for s in spec if isinstance(spec, list) else [spec]:
        s = Path(s)
        if s.is_dir():
            out += [str(p) for p in s.rglob("*") if p.suffix[1:].lower() in IMG_FORMATS]
        elif s.suffix == ".txt":
            for line in s.read_text().split():
                p = Path(line)
                out.append(str(p if p.is_absolute() else (s.parent / p).resolve()))
        else:
            out.append(str(s))
    return sorted(out)


def make_subset(data_yaml: str, frac: float, mode: str, seed: int, out_dir: Path):
    """Write a data yaml whose train split is a per-bag subset; val is unchanged."""
    from ultralytics.data.utils import check_det_dataset
    d = check_det_dataset(data_yaml)
    groups = defaultdict(list)
    for img in list_images(d["train"]):
        groups[bag_of(img)].append(img)          # sorted names = time order
    keep = []
    if mode == "whole_bags":
        bags = sorted(groups)
        chosen = random.Random(seed).sample(bags, max(1, round(len(bags) * frac)))
        for b in chosen:
            keep += groups[b]
    elif mode == "per_bag":
        for b in sorted(groups):
            items = groups[b]
            k = max(1, round(len(items) * frac))
            keep += [items[i] for i in np.unique(np.linspace(0, len(items) - 1, k).round().astype(int))]
    else:
        sys.exit(f"unknown subset_mode: {mode}")
    out_dir.mkdir(parents=True, exist_ok=True)
    txt = out_dir / "train_subset.txt"
    txt.write_text("\n".join(keep) + "\n")
    new = {"path": str(d["path"]), "train": str(txt), "val": d["val"], "names": d["names"]}
    sub_yaml = out_dir / "data_subset.yaml"
    sub_yaml.write_text(yaml.safe_dump(new, allow_unicode=True, sort_keys=False))
    n_all = sum(len(v) for v in groups.values())
    print(f"[INFO] subset {mode} {frac:.0%}: {len(keep)}/{n_all} train images "
          f"from {len(groups)} bag(s); val unchanged")
    return str(sub_yaml), len(keep)


def count_train_images(data_yaml: str) -> int:
    from ultralytics.data.utils import check_det_dataset
    return len(list_images(check_det_dataset(data_yaml)["train"]))


# ---------------------------------------------------------------- evaluation
# Split evaluation: each class name like "door_open_light_on" carries two
# attributes. A box counts for "door" if its door state is right (light ignored)
# and for "light" if its light state is right (door ignored).
GROUPS = {"door": ("door_open", "door_closed"), "light": ("light_on", "light_off")}


def group_maps(names: dict) -> dict:
    """{group: {class_id: group_class_id}}; {} if the names do not fit the pattern."""
    maps = {}
    for g, values in GROUPS.items():
        m = {}
        for i, n in names.items():
            hits = [k for k, v in enumerate(values) if v in n]
            if len(hits) != 1:
                return {}
            m[int(i)] = hits[0]
        maps[g] = m
    return maps


def make_grouped_validator(maps: dict):
    """Ultralytics' DetectionValidator that also scores door and light separately.

    Uses the very predictions and labels of the normal val run: each image's
    classes are mapped to the group's classes and matched like Ultralytics does
    (IoU 0.5:0.95), then P/R/F1 are taken at the confidence of best mean F1.
    """
    import torch
    from ultralytics.models.yolo.detect import DetectionValidator
    from ultralytics.utils.metrics import ap_per_class, box_iou

    lut = {g: torch.tensor([m[i] for i in range(len(m))]) for g, m in maps.items()}

    class GroupedValidator(DetectionValidator):
        result = {}

        def init_metrics(self, model):
            super().init_metrics(model)
            self.grouped = {g: {"tp": [], "conf": [], "pred_cls": [], "target_cls": []} for g in lut}

        def _process_batch(self, preds, batch):
            out = super()._process_batch(preds, batch)
            n = preds["cls"].shape[0]
            iou = box_iou(batch["bboxes"], preds["bboxes"]) if batch["cls"].shape[0] and n else None
            for g, t in lut.items():
                pc = t.to(preds["cls"].device)[preds["cls"].long()]
                tc = t.to(batch["cls"].device)[batch["cls"].long()]
                tp = (self.match_predictions(pc, tc, iou).cpu().numpy() if iou is not None
                      else np.zeros((n, self.niou), dtype=bool))
                st = self.grouped[g]
                st["tp"].append(tp)
                st["conf"].append(preds["conf"].cpu().numpy())
                st["pred_cls"].append(pc.cpu().numpy())
                st["target_cls"].append(tc.cpu().numpy())
            return out

        def get_stats(self):
            stats = super().get_stats()
            res = {}
            for g, st in self.grouped.items():
                tcls = np.concatenate(st["target_cls"])
                r = ap_per_class(np.concatenate(st["tp"]), np.concatenate(st["conf"]),
                                 np.concatenate(st["pred_cls"]), tcls)
                p, rr, f1, ap, ucls = r[2], r[3], r[4], r[5], r[6]
                res[g] = [{"class": GROUPS[g][int(c)], "n_labels": int((tcls == c).sum()),
                           "precision": float(p[j]), "recall": float(rr[j]), "f1": float(f1[j]),
                           "ap50": float(ap[j, 0]), "ap50_95": float(ap[j].mean())}
                          for j, c in enumerate(ucls)]
            GroupedValidator.result = res
            return stats

    return GroupedValidator


def evaluate(save_dir: Path, data_yaml: str, imgsz: int, device: str, split: str = "val") -> dict:
    from ultralytics import YOLO
    from ultralytics.data.utils import check_det_dataset
    model = YOLO(save_dir / "weights" / "best.pt")
    maps = group_maps(check_det_dataset(data_yaml)["names"])
    validator = make_grouped_validator(maps) if maps else None
    # workers=0: images are loaded in this process. Avoids a dataloader-worker deadlock
    # seen once in evaluate.py; with batch 1 on a few hundred images it costs seconds.
    r = model.val(validator=validator, data=data_yaml, split=split, imgsz=imgsz, batch=1, device=device,
                  workers=0, project=str(save_dir), name="eval" if split == "val" else f"eval_{split}",
                  exist_ok=True, plots=False, verbose=False)
    names = r.names
    per_class = []
    for j, c in enumerate(r.box.ap_class_index):
        per_class.append({"class": names[int(c)], "precision": float(r.box.p[j]),
                          "recall": float(r.box.r[j]), "f1": float(r.box.f1[j]),
                          "ap50": float(r.box.ap50[j]), "ap50_95": float(r.box.ap[j])})
    speed = {k: float(v) for k, v in r.speed.items()}
    return {"grouped": validator.result if validator else {}, "map50": float(r.box.map50), "map50_95": float(r.box.map),
            "precision": float(r.box.mp), "recall": float(r.box.mr),
            "per_class": per_class, "speed_ms": speed,
            "ms_per_img": sum(speed.values())}


def evaluate_splits(save_dir: Path, data_yaml: str, imgsz: int, device: str, name: str):
    """best.pt on val, then on test if the data yaml has one. Returns (val metrics, test or None).

    Test is evaluation only: called after training, once best.pt was chosen on val.
    Also used by evaluate.py to fill in runs trained with an older version.
    """
    from ultralytics.data.utils import check_det_dataset
    print(f"[EVAL] {name}: best.pt on val (batch 1)")
    m = evaluate(save_dir, data_yaml, imgsz, device)
    test = None
    if check_det_dataset(data_yaml).get("test"):
        print(f"[EVAL] {name}: best.pt on test (batch 1, evaluation only)")
        t = evaluate(save_dir, data_yaml, imgsz, device, split="test")
        test = {k: t[k] for k in ("map50", "map50_95", "precision", "recall", "per_class", "grouped")}
    return m, test


# ---------------------------------------------------------------- main
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("config")
    ap.add_argument("--epochs", type=int, help="override (e.g. 1 for a smoke test)")
    ap.add_argument("--project", default="runs", help="results folder, repo-relative")
    ap.add_argument("--device", default="0")
    ap.add_argument("--force", action="store_true", help="delete an existing run and start over")
    a = ap.parse_args()

    cfg_path = Path(a.config).resolve()
    cfg = load_config(cfg_path)
    name = cfg.get("name") or cfg_path.stem
    targs = dict(cfg.get("train_args") or {})
    if a.epochs:
        targs["epochs"] = a.epochs
    project = (REPO / a.project).resolve()
    save_dir = project / name

    from ultralytics import YOLO, settings
    settings.update({"datasets_dir": str(REPO / "datasets"),
                     "weights_dir": str(REPO / ".cache" / "weights"),
                     "runs_dir": str(REPO / "runs")})

    if a.force and save_dir.exists():
        shutil.rmtree(save_dir)
    if (save_dir / "metrics.json").exists():
        print(f"[SKIP] {name}: already finished ({save_dir}/metrics.json). Use --force to redo.")
        return 0

    data = resolve_data(cfg["data"])
    frac = float(cfg.get("train_fraction", 1.0))
    os.chdir(REPO / ".cache" / "weights")   # pretrained/AMP-check weights download here once

    t0 = time.time()
    last = save_dir / "weights" / "last.pt"
    if last.exists():
        print(f"[RESUME] {name} from {last}")
        YOLO(str(last)).train(resume=True)
        sub_txt = save_dir / "train_subset.txt"
        n_train = len(sub_txt.read_text().split()) if sub_txt.exists() else count_train_images(data)
        import torch
        targs["batch"] = torch.load(last, map_location="cpu", weights_only=False)["train_args"]["batch"]
    else:
        if frac < 1:
            train_data, n_train = make_subset(data, frac, cfg.get("subset_mode", "per_bag"),
                                              int(targs.get("seed", 0)), save_dir)
        else:
            train_data, n_train = data, count_train_images(data)
        fallback = cfg.get("oom_fallback_batch")
        model = None
        while True:
            print(f"[TRAIN] {name}: model {cfg['model']} pretrained={cfg.get('pretrained', True)} "
                  f"data {cfg['data']} ({n_train} train images) args {targs}")
            try:
                if os.environ.get("TRAIN_SIMULATE_OOM") == "1" and targs.get("batch") != fallback:
                    raise RuntimeError("CUDA out of memory (simulated by TRAIN_SIMULATE_OOM=1)")
                model = YOLO(cfg["model"])
                model.train(data=str(train_data), project=str(project), name=name, exist_ok=True,
                            pretrained=bool(cfg.get("pretrained", True)), device=a.device, **targs)
                break
            except Exception as e:
                oom = "out of memory" in str(e).lower() or type(e).__name__ == "OutOfMemoryError"
                if not oom or not fallback or targs.get("batch") == fallback:
                    raise
                print(f"[OOM] {name}: batch {targs.get('batch')} does not fit; "
                      f"restarting from epoch 1 with batch {fallback}")
                import torch
                model = None
                torch.cuda.empty_cache()
                for p in (save_dir / "weights", save_dir / "results.csv"):
                    shutil.rmtree(p, ignore_errors=True) if p.is_dir() else p.unlink(missing_ok=True)
                targs["batch"] = fallback
    hours = (time.time() - t0) / 3600

    # epochs actually run and best epoch, from Ultralytics' results.csv
    import pandas as pd
    res = pd.read_csv(save_dir / "results.csv")
    res.columns = [c.strip() for c in res.columns]
    best_row = res.loc[res["metrics/mAP50-95(B)"].idxmax()]

    m, test = evaluate_splits(save_dir, data, int(targs.get("imgsz", 640)), a.device, name)

    import torch
    metrics = {
        "name": name, "config": str(cfg_path.relative_to(REPO)),
        "model": cfg["model"], "pretrained": bool(cfg.get("pretrained", True)),
        "data": cfg["data"], "train_fraction": frac,
        "subset_mode": cfg.get("subset_mode", "per_bag") if frac < 1 else None,
        "n_train_images": n_train, "imgsz": int(targs.get("imgsz", 640)),
        "epochs_planned": int(targs.get("epochs", 100)), "epochs_run": int(len(res)),
        "best_epoch": int(best_row["epoch"]), "train_hours": round(hours, 3),
        "gpu": torch.cuda.get_device_name(0) if torch.cuda.is_available() else "cpu",
        "batch_used": targs.get("batch"), "train_args": targs, **m,   # top level = val
        "test": test,                                                 # None: no test split
    }
    (save_dir / "metrics.json").write_text(json.dumps(metrics, indent=2, ensure_ascii=False))
    (save_dir / "config_resolved.yaml").write_text(
        yaml.safe_dump({**cfg, "name": name, "train_args": targs}, allow_unicode=True, sort_keys=False))
    export = cfg.get("export_best_to")
    if export:
        if a.project == "runs" and not a.epochs:
            dst = REPO / export
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(save_dir / "weights" / "best.pt", dst)
            print(f"[EXPORT] {name}: best.pt -> {export}")
        else:
            print(f"[EXPORT] skipped for a test run (--project/--epochs set): {export} not touched")
    t_txt = (f"  | test mAP50 {test['map50']:.3f}  mAP50-95 {test['map50_95']:.3f}" if test else "")
    print(f"[DONE] {name}: val mAP50 {m['map50']:.3f}  mAP50-95 {m['map50_95']:.3f}{t_txt}  "
          f"{m['ms_per_img']:.1f} ms/img  -> {save_dir}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
