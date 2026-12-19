#!/usr/bin/env python3
"""Re-evaluate finished experiments and write the results back into metrics.json.

For runs trained with an older train.py (e.g. copied from machine A) that have
no test scores or no door / light split scores. Called by evaluate.sh.

For every <runs_dir>/<exp>/metrics.json with weights/best.pt:
  * evaluates best.pt on val and, if the data yaml has one, on test, exactly as
    train.py does after training (train.evaluate_splits)
  * replaces the accuracy numbers in metrics.json (val at the top level, test
    under "test", door / light under "grouped") and adds "reevaluated"
  * keeps everything about the training itself, and speed_ms / ms_per_img /
    gpu, which were measured on the machine that trained the run
  * the first time, saves the original file as metrics.json.orig
By default only runs missing test or door / light scores are done; --force
re-evaluates all of them. Nothing is trained, and test is only evaluated.
"""
import argparse
import json
import shutil
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import train as T  # noqa: E402

KEYS = ("map50", "map50_95", "precision", "recall", "per_class", "grouped")


def complete(m: dict) -> bool:
    return "grouped" in m and "test" in m


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("runs_dir", nargs="?", default="runs", help="repo-relative, default runs")
    ap.add_argument("--only", nargs="+", metavar="EXP", help="only these experiments")
    ap.add_argument("--data", help="data yaml to use instead of the one in metrics.json")
    ap.add_argument("--device", default="0")
    ap.add_argument("--force", action="store_true", help="also re-evaluate runs that are complete")
    a = ap.parse_args()

    runs = (T.REPO / a.runs_dir).resolve()
    files = sorted(runs.glob("*/metrics.json"))
    if a.only:
        files = [f for f in files if f.parent.name in a.only]
        missing = set(a.only) - {f.parent.name for f in files}
        if missing:
            sys.exit(f"[ERROR] no metrics.json for: {', '.join(sorted(missing))} in {runs}")
    if not files:
        sys.exit(f"[ERROR] no finished experiments (metrics.json) in {runs}/")

    from ultralytics import YOLO, settings
    from ultralytics.data.utils import check_det_dataset
    settings.update({"datasets_dir": str(T.REPO / "datasets"),
                     "weights_dir": str(T.REPO / ".cache" / "weights"), "runs_dir": str(T.REPO / "runs")})
    import torch
    gpu = torch.cuda.get_device_name(0) if torch.cuda.is_available() else "cpu"

    status = {}
    for mj in files:
        save_dir, name = mj.parent, mj.parent.name
        m = json.loads(mj.read_text())
        if complete(m) and not a.force:
            print(f"[SKIP] {name}: already has test and door / light scores (--force to redo)")
            status[name] = "skipped (complete)"
            continue
        best = save_dir / "weights" / "best.pt"
        if not best.exists():
            print(f"[WARN] {name}: {best.relative_to(T.REPO)} missing, cannot evaluate")
            status[name] = "FAILED: no best.pt"
            continue
        data_rel = a.data or m["data"]
        data = T.resolve_data(data_rel)
        try:
            names = check_det_dataset(data)["names"]
        except Exception as e:
            print(f"[WARN] {name}: data {data_rel} not usable ({e}); use --data")
            status[name] = f"FAILED: data {data_rel}"
            continue
        model_names = YOLO(best).names
        if {int(k): v for k, v in model_names.items()} != {int(k): v for k, v in names.items()}:
            print(f"[WARN] {name}: model classes {list(model_names.values())} != "
                  f"{data_rel} classes {list(names.values())}; not evaluated")
            status[name] = "FAILED: classes differ from data"
            continue

        old_val = m.get("map50")
        val, test = T.evaluate_splits(save_dir, data, int(m.get("imgsz", 640)), a.device, name)
        backup = mj.with_name("metrics.json.orig")
        if not backup.exists():
            shutil.copy2(mj, backup)
        m.update({k: val[k] for k in KEYS})
        m["test"] = test
        m["reevaluated"] = {"at": datetime.now().isoformat(timespec="seconds"), "gpu": gpu,
                            "data": data_rel, "previous_val_map50": old_val}
        mj.write_text(json.dumps(m, indent=2, ensure_ascii=False))

        note = ""
        if old_val is not None and abs(old_val - val["map50"]) > 0.005:
            note = (f"  [CHECK] val mAP50 was {old_val:.3f}, now {val['map50']:.3f}: "
                    "different data or labels than at training time?")
        t_txt = f"  test mAP50 {test['map50']:.3f}" if test else "  (no test split)"
        print(f"[DONE] {name}: val mAP50 {val['map50']:.3f}{t_txt}{note}")
        status[name] = "updated" + (" (val changed, check)" if note else "")

    print("\n=== evaluate ===")
    for n, st in status.items():
        print(f"  {n:<18} {st}")
    print("Next: train/summarize.sh" + (f" {a.runs_dir}" if a.runs_dir != "runs" else ""))
    return 1 if any(st.startswith("FAILED") for st in status.values()) else 0


if __name__ == "__main__":
    sys.exit(main())
