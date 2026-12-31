# Turns results.csv into averages and differences
#   python3 summarize.py
# Output:
#   summary.csv        mean of every condition with its 95% confidence interval
#   comparisons.csv    difference between two conditions for the same seeds
#   backup_paths.csv   how often AOMDV still had a backup path when a link broke
import os
import sys

import pandas as pd
from scipy import stats

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "experiment"))
from settings import *

CONDITION = ["experiment", "protocol", "trucks", "fading", "rate", "threshold"]
METRICS = ["pdr_percent", "worst_flow_pdr", "throughput_kbps", "delay_ms", "silence_s", "hops",
           "link_length_m", "blocked_links_percent", "overhead", "overhead_without_hello"]
PROTOCOL_PAIRS = [("AOMDV", "AODV"), ("SNR", "AODV"), ("SNR-avg", "AODV"), ("SNR-avg", "AOMDV"), ("SNR-avg", "SNR")]


def mean_and_ci(data):
    # The true value is most likely between mean - ci and mean + ci
    data = data.dropna()
    if len(data) < 2:
        return None, None
    return data.mean(), stats.t.ppf(0.975, len(data) - 1) * data.std() / len(data) ** 0.5


def make_summary(data):
    rows = []
    for condition, group in data.groupby(CONDITION, dropna=False):
        row = dict(zip(CONDITION, condition))
        row["simulations"] = len(group)
        for m in METRICS:
            row[m], row[m + "_ci"] = mean_and_ci(group[m])
        rows.append(row)
    return pd.DataFrame(rows)


def difference(kind, name_a, name_b, a, b, details):
    # Paired by seed, so both sides always have the same cars and trucks
    a, b = a.set_index("seed"), b.set_index("seed")
    rows = []
    for m in METRICS:
        mean, ci = mean_and_ci(a[m] - b[m])
        rows.append({"kind": kind, "A": name_a, "B": name_b, **details, "metric": m,
                     "A_minus_B": mean, "ci": ci, "detected": "yes" if abs(mean) > ci else "no"})
    return rows


def make_comparisons(data):
    rows = []
    main = data[data.experiment == "main"]
    middle = data[(data.trucks == MIDDLE_TRUCKS) & (data.fading == MIDDLE_FADING)]
    # 1. Between protocols, under the same condition
    for (trucks, fading, rate), group in data[data.experiment != "threshold"].groupby(["trucks", "fading", "rate"]):
        for a, b in PROTOCOL_PAIRS:
            rows += difference("protocol", a, b, group[group.protocol == a], group[group.protocol == b],
                               {"trucks": trucks, "fading": fading, "rate": rate})
    # 2. Effect of the trucks and of the fading
    for protocol in PROTOCOLS:
        one = main[main.protocol == protocol]
        for fading in FADING:
            group = one[one.fading == fading]
            for trucks in TRUCK_COUNTS[1:]:
                rows += difference("trucks", "%d trucks" % trucks, "0 trucks", group[group.trucks == trucks], group[group.trucks == 0],
                                   {"protocol": protocol, "fading": fading, "rate": RATE})
        for trucks in TRUCK_COUNTS:
            group = one[one.trucks == trucks]
            for fading in FADING[1:]:
                rows += difference("fading", "m = %g" % fading, "no fading", group[group.fading == fading], group[group.fading == 0],
                                   {"protocol": protocol, "trucks": trucks, "rate": RATE})
    # 3. Effect of the SNR threshold, compared with 21 dB
    reference = middle[(middle.experiment == "main") & (middle.protocol == "SNR-avg")]
    for threshold in EXTRA_THRESHOLDS:
        rows += difference("threshold", "%g dB" % threshold, "%g dB" % THRESHOLD,
                           middle[(middle.experiment == "threshold") & (middle.threshold == threshold)], reference,
                           {"protocol": "SNR-avg", "trucks": MIDDLE_TRUCKS, "fading": MIDDLE_FADING, "rate": RATE})
    return pd.DataFrame(rows)


def make_backup_paths(data):
    # A simulation without a broken link has no percentage, so it is left out of the mean
    aomdv = data[(data.protocol == "AOMDV") & (data.aomdv_breaks > 0)].copy()
    aomdv["percent"] = 100 * aomdv.aomdv_backups / aomdv.aomdv_breaks
    rows = []
    for (trucks, fading, rate), group in aomdv.groupby(["trucks", "fading", "rate"]):
        mean, ci = mean_and_ci(group.percent)
        rows.append({"trucks": trucks, "fading": fading, "rate": rate, "simulations_with_breaks": len(group),
                     "breaks": group.aomdv_breaks.sum(), "backups": group.aomdv_backups.sum(),
                     "backup_percent": mean, "backup_percent_ci": ci})
    return pd.DataFrame(rows)


if __name__ == "__main__":
    data = pd.read_csv(os.path.join(HERE, "..", "experiment", "results.csv"))
    print("Read %d simulations, %d seeds" % (len(data), data.seed.nunique()))
    for name, table in (("summary", make_summary(data)), ("comparisons", make_comparisons(data)), ("backup_paths", make_backup_paths(data))):
        table.to_csv(os.path.join(HERE, name + ".csv"), index=False, float_format="%.6g", lineterminator="\n")
        print("Saved: %s.csv, %d rows" % (name, len(table)))
