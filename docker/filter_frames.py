#!/usr/bin/env python3
"""Filter extracted frames with YOLO-World, then pick a balanced final set.

Runs inside the GPU image (see filter_frames.sh). Steps:
  1. Detect "door" / "ceiling light" / "light panel" on every frame.
  2. Frames with no detection >= --conf are moved to frames_rejected/.
  3. About --bg-ratio of the rejected frames (random, fixed --seed) are moved
     back to frames/ as background images.
  4. From frames/ (detected + background), pick about --target frames:
     each bag gets a share proportional to its frame count (or the same share
     with --equal), and inside a bag the frames are spread evenly over time.
     Copies go to frames_final/.
  5. index.csv gets: detected_classes, max_conf, detections, status, final.
"""
import argparse
import csv
import os
import random
import shutil
import sys
from collections import defaultdict

import numpy as np
from ultralytics import YOLOWorld

CLASSES = ["door", "ceiling light", "light panel"]
BASE_COLS = ["file", "bag", "stamp_ns", "t_from_start_s", "laplacian_var"]


RAW_CONF = 0.01  # predict low, apply --conf afterwards: max_conf is known for every frame


def detect(model, paths, conf, batch, device):
    """Return {filename: [(class_name, conf), ...]} sorted by confidence (all >= conf)."""
    out = {}
    for i in range(0, len(paths), batch):
        chunk = paths[i:i + batch]
        for path, r in zip(chunk, model.predict(chunk, conf=min(conf, RAW_CONF), device=device,
                                                 imgsz=640, verbose=False)):
            dets = [(CLASSES[int(c)], float(s))
                    for c, s in zip(r.boxes.cls.tolist(), r.boxes.conf.tolist())]
            out[os.path.basename(path)] = sorted(dets, key=lambda d: -d[1])
        print(f"\r  detect {min(i + batch, len(paths))}/{len(paths)}", end="", flush=True)
    print()
    return out


def allocate(counts, target):
    """Largest-remainder split of `target` proportional to counts (capped)."""
    total = sum(counts.values())
    if total <= target:
        return dict(counts)
    raw = {b: target * n / total for b, n in counts.items()}
    q = {b: min(counts[b], int(v)) for b, v in raw.items()}
    rest = target - sum(q.values())
    for b in sorted(raw, key=lambda b: raw[b] - int(raw[b]), reverse=True):
        if rest == 0:
            break
        if q[b] < counts[b]:
            q[b] += 1
            rest -= 1
    return q


def allocate_equal(counts, target):
    """Same share for every bag; a bag with too few frames gives its rest to the others."""
    q = {b: 0 for b in counts}
    left = min(target, sum(counts.values()))
    while left > 0:
        open_bags = sorted((b for b in counts if q[b] < counts[b]), key=lambda b: counts[b] - q[b])
        for i, b in enumerate(open_bags):
            share = -(-left // (len(open_bags) - i))  # ceil: spread the remainder
            add = min(share, counts[b] - q[b])
            q[b] += add
            left -= add
    return q


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--frames", default="/work/frames")
    ap.add_argument("--rejected", default="/work/frames_rejected")
    ap.add_argument("--final", default="/work/frames_final")
    ap.add_argument("--model", default="/models/yolov8s-worldv2.pt")
    ap.add_argument("--conf", type=float, default=0.15)
    ap.add_argument("--bg-ratio", type=float, default=0.10)
    ap.add_argument("--target", type=int, default=800)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--batch", type=int, default=32)
    ap.add_argument("--device", default="0")
    ap.add_argument("--samples", type=int, default=10)
    ap.add_argument("--equal", action="store_true",
                    help="same number of final frames per bag instead of proportional")
    a = ap.parse_args()

    index_path = os.path.join(a.frames, "index.csv")
    with open(index_path, newline="") as f:
        rows = [{k: r[k] for k in BASE_COLS} for r in csv.DictReader(f)]
    rows = [r for r in rows if os.path.exists(os.path.join(a.frames, r["file"]))]
    print(f"[INFO] {len(rows)} frames, model {os.path.basename(a.model)}, "
          f"classes {CLASSES}, conf >= {a.conf}, device {a.device}")

    model = YOLOWorld(a.model)
    model.set_classes(CLASSES)
    raw = detect(model, [os.path.join(a.frames, r["file"]) for r in rows],
                 a.conf, a.batch, a.device)
    dets = {f: [d for d in v if d[1] >= a.conf] for f, v in raw.items()}

    # 2-3. reject, then return a random share as background
    rejected = []
    for r in rows:
        d = dets.get(r["file"], [])
        r["detected_classes"] = ";".join(sorted({c for c, _ in d}))
        top = raw.get(r["file"], [])
        r["max_conf"] = f"{top[0][1]:.3f}" if top else "0"   # best score, even below --conf
        r["detections"] = ";".join(f"{c}:{s:.2f}" for c, s in d)
        if d:
            r["status"] = "detected"
        else:
            r["status"] = "rejected"
            rejected.append(r)
    rng = random.Random(a.seed)
    n_bg = round(len(rejected) * a.bg_ratio)
    for r in rng.sample(rejected, n_bg):
        r["status"] = "background"
    os.makedirs(a.rejected, exist_ok=True)
    for r in rows:
        if r["status"] == "rejected":
            shutil.move(os.path.join(a.frames, r["file"]), os.path.join(a.rejected, r["file"]))

    # 4. balanced pick over bags and time
    pool = defaultdict(list)
    for r in rows:
        r["final"] = "0"
        if r["status"] != "rejected":
            pool[r["bag"]].append(r)
    quota = (allocate_equal if a.equal else allocate)({b: len(v) for b, v in pool.items()}, a.target)
    os.makedirs(a.final, exist_ok=True)
    for b, items in pool.items():
        items.sort(key=lambda r: float(r["t_from_start_s"]))
        k = quota[b]
        if k == 0:
            continue
        for i in np.unique(np.linspace(0, len(items) - 1, k).round().astype(int)):
            r = items[i]
            r["final"] = "1"
            shutil.copy2(os.path.join(a.frames, r["file"]), os.path.join(a.final, r["file"]))

    # 5. index.csv (also copied next to the final set)
    cols = BASE_COLS + ["detected_classes", "max_conf", "detections", "status", "final"]
    for path in (index_path, os.path.join(a.final, "index.csv")):
        with open(path, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=cols)
            w.writeheader()
            w.writerows(rows if path == index_path else [r for r in rows if r["final"] == "1"])

    # summary
    st = defaultdict(lambda: defaultdict(int))
    for r in rows:
        st[r["bag"]][r["status"]] += 1
        st[r["bag"]]["final"] += r["final"] == "1"
        if r["final"] == "1" and r["status"] == "background":
            st[r["bag"]]["final_bg"] += 1
    cls_count = defaultdict(int)
    for r in rows:
        for c in r["detected_classes"].split(";"):
            if c:
                cls_count[c] += 1
    with open(os.path.join(a.final, "summary.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["bag", "frames", "detected", "rejected", "background", "final", "final_background"])
        for b in sorted(st):
            s = st[b]
            w.writerow([b, s["detected"] + s["rejected"] + s["background"], s["detected"],
                        s["rejected"], s["background"], s["final"], s["final_bg"]])
    print(f"{'bag':<16}{'frames':>7}{'detect':>7}{'reject':>7}{'bg':>5}{'final':>7}")
    for b in sorted(st):
        s = st[b]
        print(f"{b:<16}{s['detected'] + s['rejected'] + s['background']:>7}{s['detected']:>7}"
              f"{s['rejected']:>7}{s['background']:>5}{s['final']:>7}")
    tot = defaultdict(int)
    for s in st.values():
        for k, v in s.items():
            tot[k] += v
    print(f"TOTAL frames {len(rows)}  detected {tot['detected']}  "
          f"rejected {tot['rejected'] + tot['background']} "
          f"(moved {tot['rejected']}, {tot['background']} returned as background)  "
          f"final {tot['final']} (incl. {tot['final_bg']} background)")
    best = np.array([float(r["max_conf"]) for r in rows])
    print("kept by threshold (door/light found): " + ", ".join(
        f">={t}: {int((best >= t).sum())}" for t in (0.03, 0.05, 0.08, 0.10, 0.15, 0.20)))
    print("frames with class: " + ", ".join(f"{c} {n}" for c, n in sorted(cls_count.items())))

    srng = random.Random(a.seed + 1)
    kept = [r for r in rows if r["status"] == "detected"]
    rej = [r for r in rows if r["status"] == "rejected"]
    print("\nSPOT-CHECK kept (frames/):")
    for r in sorted(srng.sample(kept, min(a.samples, len(kept))), key=lambda r: r["file"]):
        print(f"  {r['file']}  {r['detections']}")
    print("SPOT-CHECK rejected (frames_rejected/):")
    for r in sorted(srng.sample(rej, min(a.samples, len(rej))), key=lambda r: r["file"]):
        print(f"  {r['file']}")


if __name__ == "__main__":
    sys.exit(main())
