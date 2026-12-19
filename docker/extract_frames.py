#!/usr/bin/env python3
"""Extract one sharp color frame per time interval from ROS 2 bags.

Runs inside the Docker image (see extract_frames.sh). For every bag:
  * reads only /camera/camera/color/image_raw
  * splits the recording into slots of --interval seconds (by header stamp)
  * keeps the sharpest frame of each slot (Laplacian variance of the grayscale
    image); if even that one is below --blur, the slot is skipped as blurry
  * writes <out>/<bag>_<stamp_ms>.jpg
and appends per-frame rows to <out>/index.csv and per-bag rows to <out>/summary.csv.
"""
import argparse
import csv
import glob
import os
import sys

import cv2
import numpy as np
import rosbag2_py
from rclpy.serialization import deserialize_message
from sensor_msgs.msg import Image

TOPIC = "/camera/camera/color/image_raw"


def to_bgr(msg):
    img = np.frombuffer(msg.data, np.uint8).reshape(msg.height, msg.step)
    if msg.encoding in ("rgb8", "bgr8"):
        img = img[:, : msg.width * 3].reshape(msg.height, msg.width, 3)
        return cv2.cvtColor(img, cv2.COLOR_RGB2BGR) if msg.encoding == "rgb8" else img.copy()
    if msg.encoding == "mono8":
        return cv2.cvtColor(img[:, : msg.width], cv2.COLOR_GRAY2BGR)
    raise ValueError(f"unsupported encoding {msg.encoding}")


def sharpness(bgr):
    return float(cv2.Laplacian(cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY), cv2.CV_64F).var())


def extract(bag_dir, out_dir, interval, blur, quality, index_writer):
    name = os.path.basename(bag_dir.rstrip("/"))
    for old in glob.glob(os.path.join(out_dir, f"{name}_*.jpg")):
        os.remove(old)  # re-running replaces this bag's frames

    storage = rosbag2_py.Info().read_metadata(bag_dir, "").storage_identifier
    reader = rosbag2_py.SequentialReader()
    reader.open(rosbag2_py.StorageOptions(uri=bag_dir, storage_id=storage),
                rosbag2_py.ConverterOptions("", ""))
    reader.set_filter(rosbag2_py.StorageFilter(topics=[TOPIC]))

    interval_ns = int(interval * 1e9)
    t0 = None
    slot, best = None, None          # best = (sharpness, stamp_ns, bgr)
    stats = {"frames": 0, "slots": 0, "saved": 0, "blurry": 0}

    def flush():
        if best is None:
            return
        stats["slots"] += 1
        score, stamp, bgr = best
        if score < blur:
            stats["blurry"] += 1
            return
        fname = f"{name}_{stamp // 1_000_000}.jpg"
        cv2.imwrite(os.path.join(out_dir, fname), bgr, [cv2.IMWRITE_JPEG_QUALITY, quality])
        index_writer.writerow([fname, name, stamp, f"{(stamp - t0) / 1e9:.3f}", f"{score:.1f}"])
        stats["saved"] += 1

    while reader.has_next():
        _, data, recv_ns = reader.read_next()
        msg = deserialize_message(data, Image)
        stamp = msg.header.stamp.sec * 1_000_000_000 + msg.header.stamp.nanosec or recv_ns
        if t0 is None:
            t0 = stamp
        stats["frames"] += 1
        s = (stamp - t0) // interval_ns
        if s != slot:
            flush()
            slot, best = s, None
        bgr = to_bgr(msg)
        score = sharpness(bgr)
        if best is None or score > best[0]:
            best = (score, stamp, bgr)
    flush()
    return name, stats


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("bags", nargs="+")
    ap.add_argument("--out", default="/frames")
    ap.add_argument("--interval", type=float, default=1.0)
    ap.add_argument("--blur", type=float, default=20.0)
    ap.add_argument("--quality", type=int, default=95)
    a = ap.parse_args()

    os.makedirs(a.out, exist_ok=True)
    index_path = os.path.join(a.out, "index.csv")
    rows = []
    with open(index_path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["file", "bag", "stamp_ns", "t_from_start_s", "laplacian_var"])
        for i, bag in enumerate(a.bags, 1):
            name, st = extract(bag, a.out, a.interval, a.blur, a.quality, w)
            rows.append((name, st))
            print(f"[{i}/{len(a.bags)}] {name:<18} frames {st['frames']:5d}  slots {st['slots']:4d}  "
                  f"saved {st['saved']:4d}  blurry {st['blurry']:3d}", flush=True)

    with open(os.path.join(a.out, "summary.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["bag", "color_frames", "slots", "saved", "skipped_blurry"])
        for name, st in rows:
            w.writerow([name, st["frames"], st["slots"], st["saved"], st["blurry"]])

    tot = {k: sum(st[k] for _, st in rows) for k in ("slots", "saved", "blurry")}
    print(f"TOTAL  bags {len(rows)}  slots {tot['slots']}  saved {tot['saved']}  "
          f"skipped_blurry {tot['blurry']}   (interval {a.interval}s, blur < {a.blur})")


if __name__ == "__main__":
    sys.exit(main())
