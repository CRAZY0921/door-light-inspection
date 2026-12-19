#!/usr/bin/env python3
"""Collect every experiment in a runs folder into one table and comparison plots.

Usage (via train/summarize.sh, or with pandas+matplotlib installed):
    python train/summarize.py [runs_dir]          default: runs

Reads   <runs_dir>/<exp>/metrics.json   (written by train.py after evaluation)
        <runs_dir>/<exp>/results.csv    (Ultralytics, one row per epoch)
Writes  <runs_dir>/summary.csv          one row per experiment, per-class P/R/F1 as columns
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


def table(exps):
    rows, classes = [], []
    for n, (m, _) in exps.items():
        for c in m["per_class"]:
            if c["class"] not in classes:
                classes.append(c["class"])
    for n, (m, _) in exps.items():
        r = {"experiment": n, "model": m["model"], "pretrained": m["pretrained"],
             "data_%": round(100 * m["train_fraction"]), "train_imgs": m.get("n_train_images"),
             "imgsz": m["imgsz"], "batch": m.get("batch_used"),
             "epochs": f'{m["epochs_run"]}/{m["epochs_planned"]}', "best_epoch": m["best_epoch"],
             "mAP@0.5": round(m["map50"], 4), "mAP@0.5:0.95": round(m["map50_95"], 4),
             "P": round(m["precision"], 4), "R": round(m["recall"], 4),
             "ms/img": round(m["ms_per_img"], 2), "train_h": m["train_hours"], "gpu": m["gpu"]}
        pc = {c["class"]: c for c in m["per_class"]}
        for c in classes:
            for k, short in (("precision", "P"), ("recall", "R"), ("f1", "F1")):
                r[f"{c} {short}"] = round(pc[c][k], 4) if c in pc else None
        rows.append(r)
    return pd.DataFrame(rows), classes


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
    df, classes = table(exps)
    df.to_csv(runs / "summary.csv", index=False)

    main_cols = [c for c in df.columns if not any(c.startswith(k + " ") for k in classes)]
    md = [f"# Experiment summary ({runs})", "",
          f"Baseline: `{BASELINE}`. Metrics: best.pt on the val split, batch 1. "
          "ms/img = preprocess + inference + postprocess.", "", md_table(df[main_cols]), "",
          "## Per-class precision / recall / F1", ""]
    pc_rows = []
    for n, (m, _) in exps.items():
        for c in m["per_class"]:
            pc_rows.append({"experiment": n, "class": c["class"], "P": round(c["precision"], 4),
                            "R": round(c["recall"], 4), "F1": round(c["f1"], 4),
                            "AP@0.5": round(c["ap50"], 4)})
    md.append(md_table(pd.DataFrame(pc_rows)))
    md += ["", "![loss](curves_loss.png)", "", "![mAP](curves_map.png)", ""]
    (runs / "summary.md").write_text("\n".join(md))

    plot(exps, [("train loss (box+cls+dfl)", lambda r: total(r, "train")),
                ("val loss (box+cls+dfl)", lambda r: total(r, "val"))],
         runs / "curves_loss.png", "Loss per epoch")
    plot(exps, [("mAP@0.5", lambda r: r["metrics/mAP50(B)"]),
                ("mAP@0.5:0.95", lambda r: r["metrics/mAP50-95(B)"])],
         runs / "curves_map.png", "Validation mAP per epoch")

    with pd.option_context("display.width", 200, "display.max_columns", 20):
        print(df[["experiment", "model", "data_%", "imgsz", "batch", "epochs",
                  "mAP@0.5", "mAP@0.5:0.95", "P", "R", "ms/img"]].to_string(index=False))
    print(f"\n-> {runs}/summary.csv, summary.md, curves_loss.png, curves_map.png")


if __name__ == "__main__":
    main()
