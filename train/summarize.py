#!/usr/bin/env python3
"""Collect every experiment in a runs folder into one table and comparison plots.

Usage (via train/summarize.sh, or with pandas+matplotlib installed):
    python train/summarize.py [runs_dir]          default: runs

Reads   <runs_dir>/<exp>/metrics.json   (written by train.py after evaluation)
        <runs_dir>/<exp>/results.csv    (Ultralytics, one row per epoch)
Writes  <runs_dir>/summary.csv          one row per experiment; every metric twice, as
                                        "valid ..." and "test ..." columns: mAP, P/R,
                                        per-class P/R/F1, door / light P/R
        <runs_dir>/summary.md           the same as Markdown tables
        <runs_dir>/curves_loss.png      train / val loss per epoch, by comparison group
        <runs_dir>/curves_map.png       mAP@0.5 / mAP@0.5:0.95 per epoch, by comparison group
"""
import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.ticker import MaxNLocator  # noqa: E402

BASELINE = "s_ft"
ORDER = ["s_ft", "s_scratch", "n_ft", "m_ft", "s_ft_data25", "s_ft_data50",
         "s_ft_lr_low", "s_ft_img960", "s_ft_aug_strong"]
# Each panel compares a few runs against the baseline (max 4 lines per panel).
GROUPS = [
    ("(a) pretrained vs scratch", ["s_ft", "s_scratch"]),
    ("(b) model size", ["n_ft", "s_ft", "m_ft"]),
    ("(c) training data", ["s_ft_data25", "s_ft_data50", "s_ft"]),
    ("(d) tuning", ["s_ft", "s_ft_lr_low", "s_ft_img960", "s_ft_aug_strong"]),
]
LABEL = {"s_ft": "s fine-tune (baseline)", "s_scratch": "s from scratch",
         "n_ft": "n fine-tune", "m_ft": "m fine-tune",
         "s_ft_data25": "s 25% data", "s_ft_data50": "s 50% data",
         "s_ft_lr_low": "s lr 0.001", "s_ft_img960": "s imgsz 960",
         "s_ft_aug_strong": "s strong aug"}

# Categorical slots in fixed order (validated reference palette, light surface).
# The baseline always takes slot 1 so it is the same blue in every panel.
SLOTS = ["#257de0", "#f47230", "#00b894", "#f2a600"]
SURFACE, TEXT, TEXT2, GRID = "#ffffff", "#191919", "#666666", "#e6e6e6"


def load(runs: Path):
    exps = {}
    for mj in sorted(runs.glob("*/metrics.json")):
        m = json.loads(mj.read_text())
        res = pd.read_csv(mj.parent / "results.csv")
        res.columns = [c.strip() for c in res.columns]
        exps[m["name"]] = (m, res)
    key = {n: (ORDER.index(n) if n in ORDER else len(ORDER), n) for n in exps}
    return dict(sorted(exps.items(), key=lambda kv: key[kv[0]]))


SPLITS = (("valid", None), ("test", "test"))   # (label, key in metrics.json; None = top level)


def split_metrics(m, key):
    """The metrics of one split: val is the top level of metrics.json, test is m["test"]."""
    return m if key is None else m.get(key)


def table(exps):
    """One row per experiment: run info, then `valid ...` and `test ...` columns."""
    rows, classes, states = [], [], []
    for n, (m, _) in exps.items():
        for _, key in SPLITS:
            sm = split_metrics(m, key) or {}
            for c in sm.get("per_class", []):
                if c["class"] not in classes:
                    classes.append(c["class"])
            for items in (sm.get("grouped") or {}).values():
                for c in items:
                    if c["class"] not in states:
                        states.append(c["class"])
    for n, (m, _) in exps.items():
        r = {"experiment": n, "model": m["model"], "pretrained": m["pretrained"],
             "data_%": round(100 * m["train_fraction"]), "train_imgs": m.get("n_train_images"),
             "imgsz": m["imgsz"], "batch": m.get("batch_used"),
             "epochs": f'{m["epochs_run"]}/{m["epochs_planned"]}', "best_epoch": m["best_epoch"],
             "ms/img": round(m["ms_per_img"], 2), "train_h": m["train_hours"], "gpu": m["gpu"]}
        for label, key in SPLITS:
            sm = split_metrics(m, key)
            rnd = (lambda v: round(v, 4)) if sm else (lambda v: None)
            sm = sm or {}
            r[f"{label} mAP@0.5"] = rnd(sm.get("map50"))
            r[f"{label} mAP@0.5:0.95"] = rnd(sm.get("map50_95"))
            r[f"{label} P"] = rnd(sm.get("precision"))
            r[f"{label} R"] = rnd(sm.get("recall"))
            pc = {c["class"]: c for c in sm.get("per_class", [])}
            for c in classes:
                for k, short in (("precision", "P"), ("recall", "R"), ("f1", "F1")):
                    r[f"{label} {c} {short}"] = round(pc[c][k], 4) if c in pc else None
            gc = {c["class"]: c for items in (sm.get("grouped") or {}).values() for c in items}
            for c in states:   # door / light scored separately
                for k, short in (("precision", "P"), ("recall", "R")):
                    r[f"{label} {c} {short}"] = round(gc[c][k], 4) if c in gc else None
        rows.append(r)
    return pd.DataFrame(rows), classes, states


def per_class_rows(exps):
    rows = []
    for label, key in SPLITS:
        for n, (m, _) in exps.items():
            for c in (split_metrics(m, key) or {}).get("per_class", []):
                rows.append({"split": label, "experiment": n, "class": c["class"],
                             "P": round(c["precision"], 4), "R": round(c["recall"], 4),
                             "F1": round(c["f1"], 4), "AP@0.5": round(c["ap50"], 4)})
    return pd.DataFrame(rows)


def grouped_rows(exps):
    """One row per split, experiment and door/light state (older runs have none)."""
    rows = []
    for label, key in SPLITS:
        for n, (m, _) in exps.items():
            for g, items in ((split_metrics(m, key) or {}).get("grouped") or {}).items():
                for c in items:
                    rows.append({"split": label, "experiment": n, "group": g, "state": c["class"],
                                 "labels": c["n_labels"], "P": round(c["precision"], 4),
                                 "R": round(c["recall"], 4), "F1": round(c["f1"], 4),
                                 "AP@0.5": round(c["ap50"], 4)})
    return pd.DataFrame(rows)


def md_table(df):
    cols = list(df.columns)
    lines = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    for _, r in df.iterrows():
        lines.append("| " + " | ".join("" if pd.isna(v) else str(v) for v in r) + " |")
    return "\n".join(lines)


def style(ax, title, ylabel):
    ax.set_facecolor(SURFACE)
    ax.set_title(title, color=TEXT, fontsize=10, loc="left")
    ax.set_ylabel(ylabel, color=TEXT2, fontsize=9)
    ax.grid(True, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color(GRID)
    ax.tick_params(colors=TEXT2, labelsize=8)
    ax.xaxis.set_major_locator(MaxNLocator(integer=True))


def end_labels(ax, ends):
    """Direct labels at line ends, spread apart and kept inside the plot area."""
    if not ends:
        return
    lo, hi = ax.get_ylim()
    gap = (hi - lo) * 0.075
    ends = sorted(ends, key=lambda e: e[1])
    ys = [e[1] for e in ends]
    for i in range(1, len(ys)):                       # push up to keep a minimum gap
        ys[i] = max(ys[i], ys[i - 1] + gap)
    over = ys[-1] - (hi - gap * 0.5)                  # then shift the stack down to fit
    if over > 0:
        ys = [y - over for y in ys]
    ys = [max(y, lo + gap * 0.5) for y in ys]
    for (x, _, text), y in zip(ends, ys):
        ax.annotate(text, (x, y), xytext=(6, 0), textcoords="offset points",
                    va="center", fontsize=7.5, color=TEXT, annotation_clip=False)


def plot(exps, metrics, out, suptitle):
    """metrics: list of (row label, function(results_df) -> series)."""
    groups = [(t, [n for n in names if n in exps]) for t, names in GROUPS]
    groups = [(t, ns) for t, ns in groups if ns]
    extra = [n for n in exps if not any(n in ns for _, ns in groups)]
    for i in range(0, len(extra), 3):  # experiments outside the plan: own panels
        groups.append(("other", ([BASELINE] if BASELINE in exps else []) + extra[i:i + 3]))
    if not groups:
        return
    fig, axes = plt.subplots(len(metrics), len(groups), figsize=(4.2 * len(groups), 3.2 * len(metrics)),
                             sharey="row", squeeze=False, facecolor=SURFACE)
    for row, (ylabel, fn) in enumerate(metrics):
        for col, (title, names) in enumerate(groups):
            ax = axes[row][col]
            style(ax, title if row == 0 else "", ylabel if col == 0 else "")
            others = [n for n in names if n != BASELINE]
            ends = []
            for n in names:
                color = SLOTS[0] if n == BASELINE else SLOTS[1 + others.index(n) % 3]
                res = exps[n][1]
                y = fn(res)
                ax.plot(res["epoch"], y, color=color, linewidth=2, label=LABEL.get(n, n))
                if len(res) == 1:
                    ax.plot(res["epoch"], y, "o", color=color, markersize=8,
                            markeredgecolor=SURFACE, markeredgewidth=2)
                ends.append((res["epoch"].iloc[-1], float(y.iloc[-1]), LABEL.get(n, n)))
            last_epoch = max(int(exps[n][1]["epoch"].max()) for n in names)
            if last_epoch < 5:   # very short runs (smoke test): keep whole-number ticks
                ax.set_xlim(0.5, last_epoch + 0.5)
                ax.set_xticks(range(1, last_epoch + 1))
            if row == len(metrics) - 1:
                ax.set_xlabel("epoch", color=TEXT2, fontsize=9)
            if row == 0:
                ax.legend(fontsize=7.5, frameon=False, labelcolor=TEXT, loc="best")
            end_labels(ax, ends)
    fig.suptitle(suptitle, color=TEXT, fontsize=12, x=0.01, ha="left")
    fig.tight_layout()
    fig.savefig(out, dpi=130, facecolor=SURFACE)
    plt.close(fig)


def total(res, split):
    return sum(res[f"{split}/{k}_loss"] for k in ("box", "cls", "dfl"))


def main():
    runs = Path(sys.argv[1] if len(sys.argv) > 1 else "runs")
    exps = load(runs)
    if not exps:
        sys.exit(f"no finished experiments (metrics.json) in {runs}/")
    df, classes, states = table(exps)
    df.to_csv(runs / "summary.csv", index=False)
    has_test = any(m.get("test") for m, _ in exps.values())
    no_test = [n for n, (m, _) in exps.items() if not m.get("test")]

    info = ["experiment", "model", "pretrained", "data_%", "train_imgs", "imgsz", "batch",
            "epochs", "best_epoch", "ms/img", "train_h", "gpu"]
    split_cols = {label: ["experiment"] + [f"{label} {k}" for k in ("mAP@0.5", "mAP@0.5:0.95", "P", "R")]
                  for label, _ in SPLITS}
    md = [f"# Experiment summary ({runs})", "",
          f"Baseline: `{BASELINE}`. Metrics: best.pt with batch 1. best.pt is chosen on **valid**; "
          "**test** (1F, never used for training or for choosing the model) is evaluated once "
          "after training. ms/img = preprocess + inference + postprocess (valid).", "",
          "## Runs", "", md_table(df[info]), "",
          "## Valid", "", md_table(df[split_cols["valid"]]), "",
          "## Test", ""]
    if has_test:
        md.append(md_table(df[split_cols["test"]]))
        if no_test:
            md += ["", f"No test evaluation (older run or no test split): {', '.join(no_test)}"]
    else:
        md.append("No experiment has a test evaluation.")
    pcd = per_class_rows(exps)
    md += ["", "## Per-class precision / recall / F1", "", md_table(pcd)]
    gdf = grouped_rows(exps)
    if len(gdf):
        md += ["", "## Door and light scored separately", "",
               "Same boxes, one attribute at a time: **door** counts a box as correct when the "
               "door state (open/closed) is right whatever the light, **light** when the room "
               "light state (on/off) is right whatever the door. IoU >= 0.5; P/R at the "
               "confidence of best mean F1, as for the per-class table.", "",
               md_table(gdf)]
    md += ["", "![loss](curves_loss.png)", "", "![mAP](curves_map.png)", ""]
    (runs / "summary.md").write_text("\n".join(md))

    plot(exps, [("train loss (box+cls+dfl)", lambda r: total(r, "train")),
                ("val loss (box+cls+dfl)", lambda r: total(r, "val"))],
         runs / "curves_loss.png", "Loss per epoch")
    plot(exps, [("mAP@0.5", lambda r: r["metrics/mAP50(B)"]),
                ("mAP@0.5:0.95", lambda r: r["metrics/mAP50-95(B)"])],
         runs / "curves_map.png", "Validation mAP per epoch")

    with pd.option_context("display.width", 220, "display.max_columns", 30):
        print(df[["experiment", "model", "data_%", "imgsz", "batch", "epochs", "ms/img"]].to_string(index=False))
        for label, _ in SPLITS:
            if label == "test" and not has_test:
                print("\nTest: no experiment has a test evaluation.")
                continue
            cols = split_cols[label] + [f"{label} {c} {k}" for c in states for k in ("P", "R")]
            t = df[cols].rename(columns=lambda c: c.replace(f"{label} ", "", 1))
            print(f"\n{label.capitalize()}:" + ("  (door / light P R = scored separately)" if states else ""))
            print(t.to_string(index=False))
    print(f"\n-> {runs}/summary.csv, summary.md, curves_loss.png, curves_map.png")

if __name__ == "__main__":
    main()
