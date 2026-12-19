#!/usr/bin/env python3
"""Merge the two labelled YOLOv8 datasets into datasets/door_light/ and draw the labels.

    python train/make_door_light.py      (in the training container, see README)

Sources (from classmates, left untouched):
  datasets/YOLOv8_教室門標註/  train + val (2F, split by recording run)
  datasets/YOLOv8_一樓測試集/   test (1F, 89 images)
Writes:
  datasets/door_light/{images,labels}/{train,valid,test}/, data.yaml, stats.csv
  label_check/<split>/*.jpg   every image with its boxes drawn
  label_check/overview.jpg    50 random images (seed 0) in one grid
The classmates' train/val split is kept as is; the script only checks that no
bag (file name without _<timestamp>) appears in more than one split.
"""
import csv
import random
import re
import shutil
import sys
from collections import Counter, defaultdict
from pathlib import Path

import cv2
import numpy as np
import yaml

REPO = Path(__file__).resolve().parent.parent
SRC_TRAIN = REPO / "datasets" / "YOLOv8_教室門標註"
SRC_TEST = REPO / "datasets" / "YOLOv8_一樓測試集"
OUT = REPO / "datasets" / "door_light"
CHECK = REPO / "label_check"
SPLITS = {"train": (SRC_TRAIN, "train"), "valid": (SRC_TRAIN, "val"), "test": (SRC_TEST, "test")}
COLORS = [(48, 114, 244), (0, 166, 242), (224, 125, 37), (148, 184, 0)]  # BGR per class id
N_OVERVIEW, SEED = 50, 0


def names_of(src: Path) -> list:
    names = yaml.safe_load((src / "data.yaml").read_text())["names"]
    names = [names[i] for i in sorted(names)] if isinstance(names, dict) else list(names)
    txt = [l.strip() for l in (src / "classes.txt").read_text().splitlines() if l.strip()]
    if txt != names:
        sys.exit(f"[ERROR] {src.name}: data.yaml names {names} != classes.txt {txt}")
    return names


def bag_of(stem: str) -> str:
    m = re.match(r"^(.+)_\d+$", stem)
    return m.group(1) if m else stem


def read_labels(path: Path) -> list:
    rows = []
    for line in path.read_text().splitlines():
        if not line.strip():
            continue
        c, *box = line.split()
        box = [float(v) for v in box]
        if len(box) != 4 or not all(0 <= v <= 1 for v in box):
            sys.exit(f"[ERROR] bad label line in {path}: {line!r}")
        rows.append((int(c), box))
    return rows


def draw(img, labels, names, caption):
    h, w = img.shape[:2]
    t = max(2, round(w / 320))
    for c, (cx, cy, bw, bh) in labels:
        x1, y1 = int((cx - bw / 2) * w), int((cy - bh / 2) * h)
        x2, y2 = int((cx + bw / 2) * w), int((cy + bh / 2) * h)
        col = COLORS[c % len(COLORS)]
        cv2.rectangle(img, (x1, y1), (x2, y2), col, t)
        txt = f"{c} {names[c]}"
        (tw, th), _ = cv2.getTextSize(txt, cv2.FONT_HERSHEY_SIMPLEX, 0.4 * t, t)
        ty = max(y1, th + 6)
        cv2.rectangle(img, (x1, ty - th - 6), (x1 + tw + 6, ty), col, -1)
        cv2.putText(img, txt, (x1 + 3, ty - 4), cv2.FONT_HERSHEY_SIMPLEX, 0.4 * t, (255, 255, 255), t)
    cv2.rectangle(img, (0, h - 22 * t // 2 - 8), (w, h), (0, 0, 0), -1)
    cv2.putText(img, caption, (6, h - 6), cv2.FONT_HERSHEY_SIMPLEX, 0.35 * t, (255, 255, 255), max(1, t // 2))
    return img


def main():
    names = names_of(SRC_TRAIN)
    if names_of(SRC_TEST) != names:
        sys.exit(f"[ERROR] class names differ: {names} vs {names_of(SRC_TEST)}")

    for d in (OUT, CHECK):
        if d.exists():
            shutil.rmtree(d)
    items, bags = [], defaultdict(set)
    for split, (src, sub) in SPLITS.items():
        (OUT / "images" / split).mkdir(parents=True)
        (OUT / "labels" / split).mkdir(parents=True)
        (CHECK / split).mkdir(parents=True)
        imgs = sorted(p for p in (src / "images" / sub).iterdir() if p.suffix.lower() in (".jpg", ".png"))
        for img in imgs:
            lab = src / "labels" / sub / f"{img.stem}.txt"
            if not lab.exists():
                sys.exit(f"[ERROR] no label for {img}")
            shutil.copy2(img, OUT / "images" / split / img.name)
            shutil.copy2(lab, OUT / "labels" / split / lab.name)
            items.append((split, img.name, read_labels(lab)))
            bags[bag_of(img.stem)].add(split)
    shared = {b: s for b, s in bags.items() if len(s) > 1}
    if shared:
        sys.exit(f"[ERROR] bags in more than one split: {shared}")

    (OUT / "data.yaml").write_text(
        "# Merged door/light dataset (made by train/make_door_light.py).\n"
        "# Paths are relative to this file's folder.\n"
        "# Class = door state + room light state, one box per main doorway.\n"
        + yaml.safe_dump({"train": "images/train", "val": "images/valid", "test": "images/test",
                          "names": dict(enumerate(names))}, allow_unicode=True, sort_keys=False))

    # boxes per split and class
    cnt = {s: Counter() for s in SPLITS}
    n_img = Counter()
    for split, _, labels in items:
        n_img[split] += 1
        for c, _ in labels:
            cnt[split][c] += 1
    with open(OUT / "stats.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["split", "images", "bags"] + names + ["total_boxes"])
        for s in SPLITS:
            nb = sum(1 for v in bags.values() if s in v)
            w.writerow([s, n_img[s], nb] + [cnt[s][i] for i in range(len(names))] + [sum(cnt[s].values())])
    print(f"{'split':<7}{'imgs':>6}" + "".join(f"{n:>24}" for n in names) + f"{'total':>7}")
    for s in SPLITS:
        print(f"{s:<7}{n_img[s]:>6}" + "".join(f"{cnt[s][i]:>24}" for i in range(len(names)))
              + f"{sum(cnt[s].values()):>7}")

    # every image with its boxes, then the overview grid
    for split, name, labels in items:
        img = cv2.imread(str(OUT / "images" / split / name))
        cv2.imwrite(str(CHECK / split / name), draw(img, labels, names, f"{split}  {name}"),
                    [cv2.IMWRITE_JPEG_QUALITY, 90])
    pick = sorted(random.Random(SEED).sample(items, min(N_OVERVIEW, len(items))), key=lambda x: (x[0], x[1]))
    tw, th, cols = 384, 216, 5
    tiles = [cv2.resize(cv2.imread(str(CHECK / s / n)), (tw, th), interpolation=cv2.INTER_AREA) for s, n, _ in pick]
    while len(tiles) % cols:
        tiles.append(np.zeros((th, tw, 3), np.uint8))
    grid = np.vstack([np.hstack(tiles[i:i + cols]) for i in range(0, len(tiles), cols)])
    cv2.imwrite(str(CHECK / "overview.jpg"), grid, [cv2.IMWRITE_JPEG_QUALITY, 90])
    (CHECK / "overview.txt").write_text("\n".join(f"{s}/{n}" for s, n, _ in pick) + "\n")
    print(f"-> {OUT.relative_to(REPO)}/  ({len(items)} images, {len(bags)} bags)")
    print(f"-> {CHECK.relative_to(REPO)}/overview.jpg  ({len(pick)} random images, seed {SEED}, list in overview.txt)")


if __name__ == "__main__":
    main()
