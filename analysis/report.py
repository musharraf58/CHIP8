"""Week 3: turn the recorded numbers into tables and graphs for the report.

    python analysis/autoplay.py      # 1. play the games, save counts + traces
    python analysis/cache_sim.py     # 2. run every cache configuration
    python analysis/report.py        # 3. tables -> results/summary.md, graphs -> results/*.png
"""

import csv
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.chdir(ROOT)

import matplotlib                      # noqa: E402
matplotlib.use("Agg")
import matplotlib.pyplot as plt        # noqa: E402

import variant                         # noqa: E402

# colours (validated categorical palette, light mode) and text inks
SERIES = ["#257de0", "#f47230", "#00b894", "#f2a600"]
TEXT = "#191919"
TEXT_2 = "#666666"
GRID = "#e5e5e5"

plt.rcParams.update({
    "font.size": 9, "axes.edgecolor": GRID, "axes.labelcolor": TEXT_2,
    "xtick.color": TEXT_2, "ytick.color": TEXT_2, "axes.titlecolor": TEXT,
    "axes.titlesize": 10, "axes.spines.top": False, "axes.spines.right": False,
    "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.8,
    "lines.linewidth": 2, "savefig.dpi": 200, "axes.axisbelow": True,
})

GAMES = list(variant.GAMES)
TITLES = {"br8kout": "Br8kout", "flightrunner": "Flight Runner", "caveexplorer": "Cave Explorer"}


def load_counts():
    out = {}
    for g in GAMES:
        with open(f"results/traces/{g}.json") as f:
            out[g] = json.load(f)
    return out


def load_cache():
    with open("results/cache_results.csv") as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        for k in ("size", "block", "ways", "hits", "misses"):
            r[k] = int(r[k])
        r["miss_rate"] = float(r["miss_rate"])
        r["amat"] = float(r["amat"])
    return rows


def pct(a, b):
    return 100 * a / b if b else 0


# ---------------------------------------------------------------------------
def tables(counts, cache):
    L = []
    L.append("## Instruction mix (2 minutes of play)\n")
    L.append("| Game | Instructions | Arith/logic | Data transfer | Control |")
    L.append("|---|---:|---:|---:|---:|")
    for g in GAMES:
        c = counts[g]
        ic, gr = c["instructions"], c["groups"]
        L.append(f"| {TITLES[g]} | {ic:,} | {gr.get('alu', 0):,} ({pct(gr.get('alu', 0), ic):.1f}%) "
                 f"| {gr.get('data', 0):,} ({pct(gr.get('data', 0), ic):.1f}%) "
                 f"| {gr.get('control', 0):,} ({pct(gr.get('control', 0), ic):.1f}%) |")

    L.append("\n## Top 5 opcodes per game\n")
    for g in GAMES:
        top = list(counts[g]["per_opcode"].items())[:5]
        ic = counts[g]["instructions"]
        L.append(f"- **{TITLES[g]}**: " + ", ".join(f"{k} {pct(v, ic):.1f}%" for k, v in top))

    L.append("\n## CPI and CPU time (1 MHz clock, DXYN = 1 + "
             f"{variant.DXYN_COST_PER_ROW} x N)\n")
    L.append("| Game | IC | Cycles | CPI | CPU time | Pipelined cycles | Pipelined CPI | "
             "Pipelined CPU time | Speed-up |")
    L.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    for g in GAMES:
        c = counts[g]
        L.append(f"| {TITLES[g]} | {c['instructions']:,} | {c['total_cycles']:,} | {c['cpi']:.3f} | "
                 f"{c['cpu_time_s'] * 1000:.1f} ms | {c['pipeline_cycles']:,} | "
                 f"{c['pipeline_cpi']:.3f} | {c['pipeline_cpu_time_s'] * 1000:.1f} ms | "
                 f"{c['total_cycles'] / c['pipeline_cycles']:.2f}x |")

    L.append("\n## Pipeline details\n")
    L.append("| Game | Taken jumps/skips/calls/returns | % of IC | Load-use stalls (FX65) | "
             "Stalls if every LD counts | Pipelined CPI with every LD |")
    L.append("|---|---:|---:|---:|---:|---:|")
    for g in GAMES:
        c = counts[g]
        L.append(f"| {TITLES[g]} | {c['taken_branches']:,} | {pct(c['taken_branches'], c['instructions']):.1f}% | "
                 f"{c['load_use_stalls']:,} | {c['load_use_stalls_any_ld']:,} | {c['pipeline_cpi_any_ld']:.3f} |")

    L.append(f"\n## Cache: best AMAT per game (hit 1 cycle, miss penalty {variant.MISS_PENALTY} cycles)\n")
    L.append("| Game | Size | Best config | Miss rate | AMAT |")
    L.append("|---|---:|---|---:|---:|")
    for g in GAMES:
        for size in (16, 64, 128, 256, 512):
            rs = [r for r in cache if r["game"] == g and r["size"] == size]
            b = min(rs, key=lambda r: r["amat"])
            L.append(f"| {TITLES[g]} | {size} B | {b['block']} B blocks, {b['ways']}-way | "
                     f"{100 * b['miss_rate']:.2f}% | {b['amat']:.2f} |")

    L.append("\n## Direct-mapped miss rate (%), rows = cache size, columns = block size\n")
    for g in GAMES:
        L.append(f"**{TITLES[g]}**\n")
        L.append("| Size | 2 B | 4 B | 8 B | 16 B |")
        L.append("|---:|---:|---:|---:|---:|")
        for size in (16, 32, 64, 128, 256, 512):
            cells = []
            for block in (2, 4, 8, 16):
                r = [r for r in cache if r["game"] == g and r["size"] == size
                     and r["block"] == block and r["ways"] == 1]
                cells.append(f"{100 * r[0]['miss_rate']:.2f}" if r else "-")
            L.append(f"| {size} | " + " | ".join(cells) + " |")
        L.append("")
    with open("results/summary.md", "w") as f:
        f.write("\n".join(L) + "\n")
    print("wrote results/summary.md")


# ---------------------------------------------------------------------------
def plot_mix(counts):
    fig, ax = plt.subplots(figsize=(6.2, 2.6))
    labels = [("alu", "Arithmetic/logic"), ("data", "Data transfer"), ("control", "Control")]
    y = range(len(GAMES))
    left = [0] * len(GAMES)
    for i, (key, label) in enumerate(labels):
        vals = [pct(counts[g]["groups"].get(key, 0), counts[g]["instructions"]) for g in GAMES]
        ax.barh(list(y), vals, left=left, color=SERIES[i], height=0.55, label=label,
                edgecolor="white", linewidth=2)
        for yi, (l, v) in enumerate(zip(left, vals)):
            ax.text(l + v / 2, yi, f"{v:.0f}%", ha="center", va="center", color="white",
                    fontsize=8.5, fontweight="bold")
        left = [a + b for a, b in zip(left, vals)]
    ax.set_yticks(list(y), [TITLES[g] for g in GAMES])
    ax.invert_yaxis()
    ax.set_xlim(0, 100)
    ax.set_xlabel("% of executed instructions")
    ax.grid(axis="y", visible=False)
    ax.legend(ncol=3, loc="lower center", bbox_to_anchor=(0.45, 1.0), frameon=False)
    fig.tight_layout()
    fig.savefig("results/fig_instruction_mix.png")
    plt.close(fig)


def plot_lines(cache, by, fixed, fname, title_extra, legend_fmt):
    """One panel per game: miss rate vs cache size, one line per value of `by`."""
    fig, axes = plt.subplots(1, 3, figsize=(7.2, 2.7), sharey=True)
    values = sorted({r[by] for r in cache})
    for ax, g in zip(axes, GAMES):
        for i, v in enumerate(values):
            rs = sorted((r for r in cache if r["game"] == g and r[by] == v
                         and all(r[k] == fv for k, fv in fixed.items())),
                        key=lambda r: r["size"])
            if not rs:
                continue
            xs = [r["size"] for r in rs]
            ys = [100 * r["miss_rate"] for r in rs]
            ax.plot(xs, ys, color=SERIES[i], marker="o", markersize=3.5,
                    label=legend_fmt(v))
        ax.set_xscale("log", base=2)
        ax.set_xticks([16, 32, 64, 128, 256, 512], ["16", "32", "64", "128", "256", "512"])
        ax.minorticks_off()
        ax.set_title(TITLES[g])
        ax.set_xlabel("Cache size (bytes)")
        ax.set_ylim(bottom=0)
    axes[0].set_ylabel("Miss rate (%)")
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, ncol=len(labels), loc="upper center", frameon=False,
               bbox_to_anchor=(0.5, 1.02), title=title_extra, title_fontsize=8.5)
    fig.tight_layout(rect=(0, 0, 1, 0.86))
    fig.savefig(fname)
    plt.close(fig)


def main():
    counts = load_counts()
    cache = load_cache()
    tables(counts, cache)
    plot_mix(counts)
    plot_lines(cache, "block", {"ways": 1}, "results/fig_miss_rate_block.png",
               "Direct-mapped, by block size", lambda v: f"{v} B blocks")
    plot_lines(cache, "ways", {"block": 4}, "results/fig_miss_rate_ways.png",
               "4 B blocks, by associativity",
               lambda v: "direct-mapped" if v == 1 else f"{v}-way")
    print("wrote results/fig_*.png")


if __name__ == "__main__":
    main()
