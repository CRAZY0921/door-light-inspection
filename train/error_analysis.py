#!/usr/bin/env python3
"""Compare a model's predictions with the labels of one split and keep the mistakes.

    train/error_analysis.sh [--weights runs/s_ft/weights/best.pt] [--split test]
                            [--conf 0.25] [--iou 0.5] [--out error_check]

Matching per image (IoU >= --iou, predictions with conf >= --conf):
  1. a label and a prediction of the same class         -> correct
  2. a label left over and a prediction of another class -> class_wrong, split into
     door_state_wrong / light_state_wrong / door_and_light_wrong
  3. a label with no prediction                          -> missed
  4. a prediction left over                              -> extra_duplicate (on a
     labelled door that was already matched) or extra_other (elsewhere; note that
     only the main doorway is labelled, so this can be an unlabelled door)
Writes <out>/<image>.jpg (only images with a mistake; labels green, predictions
red, each with class and confidence), <out>/errors.csv (one row per mistake) and
<out>/summary.txt. Only .jpg/.csv/.txt files in <out>/ are deleted first.
"""
import argparse
import csv
import sys
from collections import Counter
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import train as T  # noqa: E402

GT_COLOR, PRED_COLOR = (60, 200, 60), (40, 40, 230)   # BGR: green labels, red predictions


def iou_matrix(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    if not len(a) or not len(b):
        return np.zeros((len(a), len(b)))
    x1 = np.maximum(a[:, None, 0], b[None, :, 0]); y1 = np.maximum(a[:, None, 1], b[None, :, 1])
    x2 = np.minimum(a[:, None, 2], b[None, :, 2]); y2 = np.minimum(a[:, None, 3], b[None, :, 3])
    inter = np.clip(x2 - x1, 0, None) * np.clip(y2 - y1, 0, None)
    area = lambda r: (r[:, 2] - r[:, 0]) * (r[:, 3] - r[:, 1])
    return inter / (area(a)[:, None] + area(b)[None, :] - inter + 1e-9)


def attrs(name: str):
    door = "open" if "door_open" in name else "closed" if "door_closed" in name else None
    light = "on" if "light_on" in name else "off" if "light_off" in name else None
    return door, light


def class_error(gt_name: str, pred_name: str) -> str:
    (gd, gl), (pd_, pl) = attrs(gt_name), attrs(pred_name)
    if gd != pd_ and gl != pl:
        return "door_and_light_wrong"
    return "door_state_wrong" if gd != pd_ else "light_state_wrong"


def match_image(gxy, gcls, pxy, pcls, pconf, thr):
    """Returns (rows, matched) where rows = [(type, gt_idx or None, pred_idx or None, iou)]."""
    iou = iou_matrix(gxy, pxy)
    order = np.argsort(-pconf)
    g_used, p_used, rows = set(), set(), []
    for same_class in (True, False):
        for j in order:
            if j in p_used:
                continue
            cand = [(iou[i, j], i) for i in range(len(gxy)) if i not in g_used and iou[i, j] >= thr
                    and ((gcls[i] == pcls[j]) == same_class)]
            if cand:
                v, i = max(cand)
                g_used.add(i); p_used.add(j)
                rows.append(("correct" if same_class else "class_wrong", i, j, v))
    for i in range(len(gxy)):
        if i not in g_used:
            rows.append(("missed", i, None, float(iou[i].max()) if iou.shape[1] else 0.0))
    for j in range(len(pxy)):
        if j not in p_used:
            best = float(iou[:, j].max()) if len(gxy) else 0.0
            rows.append(("extra_duplicate" if best >= thr else "extra_other", None, j, best))
    return rows


def draw_box(img, xyxy, color, text, above=True):
    h, w = img.shape[:2]
    t = max(2, round(w / 400))
    x1, y1, x2, y2 = [int(v) for v in xyxy]
    cv2.rectangle(img, (x1, y1), (x2, y2), color, t)
    fs = 0.45 * t
    (tw, th), _ = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, fs, t)
    if above:
        ty = max(y1, th + 8)
    else:                                    # predictions: label inside the box bottom
        ty = min(max(y2, th + 8), h - 2)
    tx = min(max(x1, 0), max(w - tw - 8, 0))
    cv2.rectangle(img, (tx, ty - th - 8), (tx + tw + 8, ty), color, -1)
    cv2.putText(img, text, (tx + 4, ty - 5), cv2.FONT_HERSHEY_SIMPLEX, fs, (255, 255, 255), t)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--weights", default="runs/s_ft/weights/best.pt")
    ap.add_argument("--data", default="datasets/door_light/data.yaml")
    ap.add_argument("--split", default="test")
    ap.add_argument("--conf", type=float, default=0.25)
    ap.add_argument("--iou", type=float, default=0.5)
    ap.add_argument("--imgsz", type=int, default=640)
    ap.add_argument("--out", default="error_check")
    ap.add_argument("--device", default="0")
    a = ap.parse_args()

    from ultralytics import YOLO
    from ultralytics.data.utils import check_det_dataset, img2label_paths
    d = check_det_dataset(T.resolve_data(a.data))
    names = {int(k): v for k, v in d["names"].items()}
    model = YOLO(T.REPO / a.weights)
    if {int(k): v for k, v in model.names.items()} != names:
        sys.exit(f"[ERROR] model classes {model.names} != data classes {names}")
    out = (T.REPO / a.out)
    out.mkdir(parents=True, exist_ok=True)
    for f in out.iterdir():
        if f.is_file() and f.suffix in (".jpg", ".csv", ".txt"):
            f.unlink()

    imgs = T.list_images(d[a.split])
    rows_csv, per_image, n_labels = [], {}, 0
    for img_path, r in zip(imgs, model.predict(imgs, conf=a.conf, imgsz=a.imgsz, device=a.device,
                                               stream=True, verbose=False)):
        h, w = r.orig_shape
        lab = Path(img2label_paths([img_path])[0])
        gt = np.array([l.split()[:5] for l in lab.read_text().splitlines() if l.strip()]
                      if lab.exists() else [], dtype=float).reshape(-1, 5)
        gcls = gt[:, 0].astype(int)
        gxy = np.stack([(gt[:, 1] - gt[:, 3] / 2) * w, (gt[:, 2] - gt[:, 4] / 2) * h,
                        (gt[:, 1] + gt[:, 3] / 2) * w, (gt[:, 2] + gt[:, 4] / 2) * h], 1)
        n_labels += len(gt)
        pxy = r.boxes.xyxy.cpu().numpy()
        pconf = r.boxes.conf.cpu().numpy()
        pcls = r.boxes.cls.cpu().numpy().astype(int)
        matches = match_image(gxy, gcls, pxy, pcls, pconf, a.iou)
        name = Path(img_path).name
        errs = []
        for typ, i, j, v in matches:
            if typ == "correct":
                continue
            gname = names[gcls[i]] if i is not None else ""
            pname = names[pcls[j]] if j is not None else ""
            sub = class_error(gname, pname) if typ == "class_wrong" else ""
            errs.append(typ)
            rows_csv.append({"file": name, "gt_class": gname, "pred_class": pname,
                             "confidence": f"{pconf[j]:.3f}" if j is not None else "",
                             "error_type": sub or typ, "iou": f"{v:.3f}"})
        per_image[name] = {"errors": errs, "subs": [rw["error_type"] for rw in rows_csv if rw["file"] == name]}
        if errs:
            im = cv2.imread(img_path)
            for i in range(len(gxy)):
                draw_box(im, gxy[i], GT_COLOR, f"GT {names[gcls[i]]}")
            for j in range(len(pxy)):
                draw_box(im, pxy[j], PRED_COLOR, f"P {names[pcls[j]]} {pconf[j]:.2f}", above=False)
            kinds = ", ".join(sorted(set(per_image[name]["subs"])))
            cv2.rectangle(im, (0, 0), (w, 30), (0, 0, 0), -1)
            cv2.putText(im, f"{name}   {kinds}   (green = label, red = prediction)", (8, 21),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 1)
            cv2.imwrite(str(out / name), im, [cv2.IMWRITE_JPEG_QUALITY, 92])

    with open(out / "errors.csv", "w", newline="") as f:
        wr = csv.DictWriter(f, fieldnames=["file", "gt_class", "pred_class", "confidence", "error_type", "iou"])
        wr.writeheader()
        wr.writerows(rows_csv)

    # summary: boxes per error type, and images per error type
    box_cnt = Counter(rw["error_type"] for rw in rows_csv)
    img_cnt = Counter()
    for v in per_image.values():
        for s in set(v["subs"]):
            img_cnt[s] += 1
    door_imgs = sum(1 for v in per_image.values() if {"door_state_wrong", "door_and_light_wrong"} & set(v["subs"]))
    light_imgs = sum(1 for v in per_image.values() if {"light_state_wrong", "door_and_light_wrong"} & set(v["subs"]))
    n_err_imgs = sum(1 for v in per_image.values() if v["errors"])
    order = ["door_state_wrong", "light_state_wrong", "door_and_light_wrong", "missed",
             "extra_duplicate", "extra_other"]
    lines = [f"weights {a.weights}  split {a.split}  ({len(imgs)} images, {n_labels} labelled boxes)",
             f"conf >= {a.conf}, IoU >= {a.iou}",
             f"images with at least one mistake: {n_err_imgs} / {len(imgs)}  -> {a.out}/",
             "", f"{'error type':<22}{'boxes':>7}{'images':>8}"]
    lines += [f"{k:<22}{box_cnt[k]:>7}{img_cnt[k]:>8}" for k in order]
    lines += ["", f"door state wrong (incl. both wrong):  {door_imgs} images",
              f"light state wrong (incl. both wrong): {light_imgs} images"]
    conf_gt = Counter((rw["gt_class"], rw["pred_class"]) for rw in rows_csv if rw["error_type"] in order[:3])
    if conf_gt:
        lines += ["", "wrong class: label -> prediction (boxes)"]
        lines += [f"  {g} -> {p}: {n}" for (g, p), n in conf_gt.most_common()]
    text = "\n".join(lines)
    (out / "summary.txt").write_text(text + "\n")
    print(text)


if __name__ == "__main__":
    sys.exit(main())
