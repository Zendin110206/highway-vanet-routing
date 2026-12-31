# Draws the charts from summary.csv and backup_paths.csv
#   python3 plots.py
# The sizes fit a two-column IEEE page: 3.38 inches for one column, 7 inches for two
# Every protocol has its own color, marker, and line style, so the charts also work in black and white
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.ticker import MaxNLocator

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "experiment"))
from settings import *

ONE_COLUMN, TWO_COLUMNS = 3.38, 7.0
STYLE = {"AODV": ("AODV", "#257de0", "o", "-"), "AOMDV": ("AOMDV", "#e0561a", "s", "--"),
         "SNR": ("AODV-SNR (instant)", "#008f73", "^", "-."), "SNR-avg": ("AODV-SNR (average)", "#6a4ce2", "D", ":")}
FADING_NAMES = {0: "None", 3: "$m$ = 3", 1.5: "$m$ = 1.5", 1: "$m$ = 1"}

plt.rcParams.update({"font.family": "STIXGeneral", "mathtext.fontset": "stix", "font.size": 8, "axes.labelsize": 8,
                     "xtick.labelsize": 8, "ytick.labelsize": 8, "legend.fontsize": 8, "axes.linewidth": 0.7,
                     "xtick.direction": "in", "ytick.direction": "in", "xtick.major.width": 0.7, "ytick.major.width": 0.7,
                     "axes.grid": True, "grid.color": "#a0a0a0", "grid.linestyle": ":", "grid.linewidth": 0.5, "axes.axisbelow": True,
                     "legend.frameon": True, "legend.edgecolor": "#606060", "legend.fancybox": False, "legend.framealpha": 1,
                     "patch.linewidth": 0.6, "hatch.linewidth": 0.6, "pdf.fonttype": 42})


def save(figure, name):
    os.makedirs(os.path.join(HERE, "figures"), exist_ok=True)
    figure.savefig(os.path.join(HERE, "figures", name + ".png"), bbox_inches="tight", pad_inches=0.05, dpi=300)
    plt.close(figure)
    print("Saved: figures/%s.png" % name)


def draw_line(ax, x, data, metric, protocol):
    # The small vertical line at each point is the 95% confidence interval
    name, color, marker, line = STYLE[protocol]
    ax.errorbar(x, data[metric], yerr=data[metric + "_ci"], label=name, color=color, marker=marker, linestyle=line, markersize=4.8,
                markerfacecolor="white", markeredgewidth=1.1, linewidth=1.3, elinewidth=0.8, capsize=2, capthick=0.8)


def format_axis(ax, x_label, y_label):
    ax.set_xlabel(x_label)
    ax.set_ylabel(y_label)
    ax.margins(0.08)
    ax.set_ylim(bottom=0)
    ax.yaxis.set_major_locator(MaxNLocator(integer=True, nbins=6, steps=[1, 2, 5, 10]))


def four_protocols(ax, table, x_column, x_values, metric):
    for i, protocol in enumerate(STYLE):
        data = table[table.protocol == protocol].set_index(x_column).loc[x_values]
        draw_line(ax, [j + (i - 1.5) * 0.05 for j in range(len(x_values))], data, metric, protocol)    # shifted a little, so the points do not overlap
    ax.set_xticks(range(len(x_values)))


def label_panels(axes, name, gap=-0.38):
    for ax, letter, title in zip(axes, "abc", name):
        ax.text(0.5, gap, "(%s) %s" % (letter, title), transform=ax.transAxes, ha="center", va="top", fontsize=8)


def add_legend(figure, ax, columns=4):
    figure.tight_layout(w_pad=1.2)
    figure.legend(*ax.get_legend_handles_labels(), ncol=columns, loc="lower center", bbox_to_anchor=(0.5, 0.985), handlelength=3)


def plot_per_truck_count(r, metric, label, name):
    figure, axes = plt.subplots(1, 3, figsize=(TWO_COLUMNS, 1.95), sharey=True)
    for ax, trucks in zip(axes, TRUCK_COUNTS):
        four_protocols(ax, r[(r.experiment == "main") & (r.trucks == trucks)], "fading", FADING, metric)
        ax.set_xticklabels([FADING_NAMES[f] for f in FADING])
        format_axis(ax, "Nakagami fading", label if trucks == 0 else "")
    label_panels(axes, ["No trucks", "5 trucks", "10 trucks"])
    add_legend(figure, axes[0])
    save(figure, name)


def plot_five_trucks(r, metrics, name):
    figure, axes = plt.subplots(1, len(metrics), figsize=(TWO_COLUMNS, 1.95))
    for ax, (metric, label, _) in zip(axes, metrics):
        four_protocols(ax, r[(r.experiment == "main") & (r.trucks == MIDDLE_TRUCKS)], "fading", FADING, metric)
        ax.set_xticklabels([FADING_NAMES[f] for f in FADING])
        format_axis(ax, "Nakagami fading", label)
    label_panels(axes, [m[2] for m in metrics])
    add_legend(figure, axes[0])
    save(figure, name)


def plot_links(r):
    data = r[(r.experiment == "main") & (r.trucks == MIDDLE_TRUCKS)]
    figure, axes = plt.subplots(1, 2, figsize=(ONE_COLUMN, 1.75))
    for ax, metric, label in zip(axes, ("link_length_m", "hops"), ("Link length (m)", "Hop count")):
        four_protocols(ax, data, "fading", FADING, metric)
        ax.set_xticklabels(["None" if f == 0 else "%g" % f for f in FADING])
        format_axis(ax, "Nakagami $m$", label)
    label_panels(axes, ["Link length", "Hop count"], -0.44)
    add_legend(figure, axes[0], 2)
    save(figure, "link_length_and_hops")


def plot_load(r):
    data = r[r.experiment.isin(["main", "load"]) & (r.trucks == MIDDLE_TRUCKS) & (r.fading == MIDDLE_FADING)]
    rate = [RATE] + EXTRA_RATES
    figure, axes = plt.subplots(1, 3, figsize=(TWO_COLUMNS, 1.95))
    for ax, metric, label in zip(axes, ("pdr_percent", "throughput_kbps", "delay_ms"),
                                 ("Packet delivery ratio (%)", "Throughput (kb/s)", "End-to-end delay (ms)")):
        four_protocols(ax, data, "rate", rate, metric)
        ax.set_xticklabels(rate)
        format_axis(ax, "Traffic load (packets/s per flow)", label)
    label_panels(axes, ["Packet delivery ratio", "Throughput", "End-to-end delay"])
    add_legend(figure, axes[0])
    save(figure, "load")


def plot_threshold(r):
    data = r[(r.protocol == "SNR-avg") & (r.trucks == MIDDLE_TRUCKS) & (r.fading == MIDDLE_FADING) & (r.rate == RATE)].sort_values("threshold")
    figure, axes = plt.subplots(1, 2, figsize=(ONE_COLUMN, 1.6))
    for ax, metric, label in zip(axes, ("pdr_percent", "hops"), ("Packet delivery ratio (%)", "Average hops count")):
        draw_line(ax, data.threshold, data, metric, "SNR-avg")
        ax.set_xticks(data.threshold)
        ax.set_xticklabels(["%d" % a for a in data.threshold])
        format_axis(ax, "SNR threshold (dB)", label)
    figure.tight_layout(w_pad=0.8)
    save(figure, "threshold")


def plot_backups(c):
    # Without fading a link almost never breaks, so only the conditions with fading are drawn
    figure, ax = plt.subplots(figsize=(ONE_COLUMN, 1.8))
    for i, (trucks, color, hatch) in enumerate(zip(TRUCK_COUNTS, ["#ffffff", "#f3a27c", "#b9470f"], ["....", "////", ""])):
        data = c[(c.trucks == trucks) & (c.rate == RATE)].set_index("fading").loc[FADING[1:]]
        x = [j + (i - 1) * 0.27 for j in range(3)]
        ax.bar(x, data.backup_percent, 0.24, color=color, hatch=hatch, edgecolor="#222222", label="%d trucks" % trucks if trucks else "No trucks")
        ax.errorbar(x, data.backup_percent, yerr=data.backup_percent_ci, fmt="none", ecolor="black", elinewidth=0.8, capsize=2, capthick=0.8)
    ax.set_xticks(range(3), [FADING_NAMES[f] for f in FADING[1:]])
    ax.grid(axis="x", visible=False)
    format_axis(ax, "Nakagami fading", "Route breaks with a\nstored backup path (%)")
    ax.legend(ncol=3, loc="lower center", bbox_to_anchor=(0.46, 1.01), columnspacing=1, handlelength=1.6)
    save(figure, "backup_paths")


if __name__ == "__main__":
    summary = pd.read_csv(os.path.join(HERE, "summary.csv"))
    plot_per_truck_count(summary, "pdr_percent", "Packet delivery ratio (%)", "pdr")
    plot_five_trucks(summary, [("throughput_kbps", "Throughput (kb/s)", "Throughput"),
                              ("delay_ms", "End-to-end delay (ms)", "End-to-end delay"),
                              ("overhead", "Routing overhead per\nreceived data packet", "Routing overhead")], "throughput_delay_overhead")
    plot_links(summary)
    plot_load(summary)
    plot_threshold(summary)
    plot_backups(pd.read_csv(os.path.join(HERE, "backup_paths.csv")))
    plot_per_truck_count(summary, "silence_s", "Silence per flow (s)", "silence")
