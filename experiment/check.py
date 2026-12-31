# Checks the simulator before the experiment. Everything has to PASS
#   python3 check.py
# The seeds used here (2001 and up) are not used in the experiment
import csv
import filecmp
import math
import os
import shutil
import subprocess
from concurrent.futures import ProcessPoolExecutor

from metrics import calculate, silence
from run import CODE_DIR, folder_name, list_simulations, run_ns
from scenario import blocked, distance, make_scenario, position, received_power
from settings import *

CHECK_DIR = os.path.expanduser("~/vanet_ns2/check")
REPORT = []


def report(name, passed, details):
    REPORT.append("[%s] %s: %s" % ("PASS" if passed else "FAIL", name, details))
    print(REPORT[-1], flush=True)


def simulate(task):
    name, protocol, trucks, fading, seed, log = task
    folder = os.path.join(CHECK_DIR, name)
    s = {"protocol": protocol, "fading": fading, "rate": RATE, "threshold": THRESHOLD, "seed": seed}
    run_ns(folder, s, *make_scenario(seed, trucks), log=log)
    return folder


def check_baseline(_):
    # The original NS-2 of Ubuntu and ours have to agree exactly when the new features are not used
    traces = []
    for name, ns in (("original", "/usr/bin/ns"), ("ours", NS)):
        folder = os.path.join(CHECK_DIR, "baseline_" + name)
        os.makedirs(folder)
        subprocess.run([ns, os.path.join(CODE_DIR, "baseline.tcl")], cwd=folder, capture_output=True, check=True)
        traces.append(os.path.join(folder, "trace.tr"))
    same = filecmp.cmp(*traces, shallow=False)
    return "1. New features do not change NS-2", same, "the baseline trace is %s the original" % ("identical to" if same else "DIFFERENT from")


def check_power(task):
    # Calculate the received power and the truck status again in Python and compare them with the NS-2 log
    folder, truck_count, fading, seed = task
    cars, trucks = make_scenario(seed, truck_count)
    n = wrong = total = squares = farthest = 0
    difference = 0.0
    for row in csv.DictReader(open(os.path.join(folder, "power.csv"))):
        factor = float(row["fading"])
        n, total, squares = n + 1, total + factor, squares + factor ** 2
        farthest = max(farthest, float(row["distance_m"]))
        if n % 20 == 0 and factor > 0.001:          # 1 of 20 rows is enough, that is tens of thousands
            time, a, b = float(row["time"]), cars[int(row["from"])], cars[int(row["to"])]
            hit = blocked(a, b, trucks, time)
            expected = received_power(distance(a, b, time), TRUCK_LOSS * hit) + 10 * math.log10(factor)
            difference = max(difference, abs(expected - float(row["power_dBm"])))
            wrong += hit != (row["blocked"] == "1")
    average = total / n
    variance = squares / n - average ** 2
    expected_variance = 1 / fading if fading else 0
    return [("2. Received power and trucks, m=%s" % fading, difference < 0.02 and wrong == 0,
             "largest difference %.4f dB, wrong truck status %d of %d" % (difference, wrong, n // 20)),
            ("3. Fading distribution, m=%s" % fading, abs(average - 1) < 0.01 and abs(variance - expected_variance) < 0.03,
             "mean %.3f (theory 1), variance %.3f (theory %.3f)" % (average, variance, expected_variance)),
            ("4. Cars within reach, m=%s" % fading, (farthest > 1500) == (fading > 0),
             "the farthest car that was calculated is %.0f m away" % farthest)]


def check_snr(task):
    # Calculate the SNR, its average, and the decision to accept or reject again
    folder, use_average = task
    power = {}
    for row in csv.DictReader(open(os.path.join(folder, "power.csv"))):
        power.setdefault((row["to"], row["from"]), []).append((float(row["time"]), float(row["power_dBm"])))
    history, pointer = {}, {}
    n = rejected = wrong = unknown = 0
    difference = 0.0
    for line in open(os.path.join(folder, "snr.csv")):
        time, me, neighbor, kind, snr, value, _, accepted = line.strip().split(",")
        time, snr, link = float(time), float(snr), (me, neighbor)
        # The SNR has to come from the power of the packet that just arrived, not from a new random value
        i = pointer.get(link, 0)
        while i < len(power[link]) and power[link][i][0] <= time + 1e-7:
            i += 1
        pointer[link] = i
        unknown += not any(abs(p - NOISE - snr) < 0.0002 for _, p in power[link][max(0, i - 6):i])
        # Moving average, which starts again after a long silence
        average, count, last = history.get(link, (0, 0, -99))
        if count == 0 or time - last > SAMPLE_LIFETIME:
            average, count = snr, 1
        else:
            average, count = (1 - NEW_SAMPLE_WEIGHT) * average + NEW_SAMPLE_WEIGHT * snr, count + 1
        history[link] = (average, count, time)
        expected = average if use_average and count >= MIN_SAMPLES else snr
        difference = max(difference, abs(expected - float(value)))
        wrong += (expected >= THRESHOLD) != (accepted == "1") and abs(expected - THRESHOLD) > 1e-5
        rejected += kind == "RREQ" and accepted == "0"
        n += 1
    return [("5. SNR, %s" % ("average" if use_average else "single packet"), difference < 0.001 and wrong == unknown == 0 and rejected > 0,
             "%d decisions, largest difference %.6f dB, wrong decisions %d, SNR without a source %d, rejected RREQs %d"
             % (n, difference, wrong, unknown, rejected))]


def check_metrics():
    # An artificial trace: flow 0-33 is smooth, flow 1-32 is silent for 5 seconds, and every packet has a stray copy
    folder = os.path.join(CHECK_DIR, "artificial")
    os.makedirs(folder)
    pattern = "%s %.9f _%d_ %s  --- %d cbr 532 [0 0 %x 800] ------- [%d:0 %d:0 30 0] [0] 0 0\n"
    packet = 0
    with open(os.path.join(folder, "trace.tr"), "w") as f:
        for i in range(20, 1200):
            for a, b in ((0, 33), (1, 32)):
                packet, t = packet + 1, i / 10
                f.write(pattern % ("s", t, a, "AGT", packet, 0, a, b))
                for wait, car, via in ((.001, 15, a), (.002, 6, a), (.003, 7, 6)):
                    f.write(pattern % ("r", t + wait, car, "RTR", packet, via, a, b))
                if not (a == 1 and 50 <= t < 55):
                    f.write(pattern % ("r", t + .002, b, "AGT", packet, 15, a, b))
                    f.write(pattern % ("r", t + .004, b, "AGT", packet, 7, a, b))      # stray copy
    m = calculate(folder, *make_scenario(2001, 0), 10, [(0, 33), (1, 32)])
    passed = (m["sent"], m["received"], m["hops"]) == (2200, 2150, 2) and abs(m["silence_s"] - 2.5) < 0.01 and abs(m["delay_ms"] - 2) < 0.001
    report("6. Metrics per flow", passed, "received %d of %d, %.1f hops, silence %.2f s (mean of 0 and 5)"
           % (m["received"], m["sent"], m["hops"], m["silence_s"]))
    s = [silence(t, .1) for t in ([], [10 + i / 10 for i in range(500)], [70 + i / 10 for i in range(500)])]
    passed = all(abs(a - b) < .11 for a, b in zip(s, (109.9, 59.9, 59.9)))
    report("7. Silence at the start and the end", passed, "no packets %.1f, stops halfway %.1f, starts halfway %.1f s" % tuple(s))


def check_with_awk(folder, trucks, seed):
    # Count the packets again with awk, which works very differently from metrics.py
    program = ('$4=="AGT" && $1=="s" && $2>=10 && $2<120 {sent[$6]=1; a++} '
               '$4=="AGT" && $1=="r" && ($6 in sent) && !($6 in received) {received[$6]=1; b++} END {print a, b}')
    output = subprocess.run(["awk", program, folder + "/trace.tr"], capture_output=True, text=True).stdout
    m = calculate(folder, *make_scenario(seed, trucks), RATE)
    report("8. Packets counted by awk", output.split() == [str(m["sent"]), str(m["received"])],
           "awk %s, metrics.py %d %d" % (output.strip(), m["sent"], m["received"]))


def check_scenario():
    closest, fixed = 1e9, True
    for seed in SEEDS:
        cars, _ = make_scenario(seed, 0)
        fixed = fixed and all(make_scenario(seed, n)[0] == cars for n in TRUCK_COUNTS)
        for time in range(10, 121, 10):
            closest = min([closest] + [distance(cars[a], cars[b], time) for a, b in FLOWS])
        fixed = fixed and max(position(c, 122)[0] for c in cars) < 5990
    report("9. The flows need relays", closest > 509 and fixed,
           "sender and receiver are never closer than %.0f m, the radio range is 509 m; adding trucks moves no car" % closest)
    names = {folder_name(s) for s in list_simulations(SEEDS)}
    report("10. List of simulations", len(names) == 1770, "%d simulations, no duplicates" % len(names))


if __name__ == "__main__":
    shutil.rmtree(CHECK_DIR, ignore_errors=True)
    tasks = [("m0", "AODV", 10, 0, 2005, 1), ("m3", "AODV", 10, 3, 2004, 1), ("single", "SNR", 5, 1.5, 2002, 1),
             ("average", "SNR-avg", 5, 1, 2003, 1), ("repeat_a", "SNR-avg", 5, 1.5, 2006, 0), ("repeat_b", "SNR-avg", 5, 1.5, 2006, 1),
             ("other_seed", "SNR-avg", 5, 1.5, 2007, 0)]
    with ProcessPoolExecutor(8) as pool:
        baseline = pool.submit(check_baseline, 0)
        folder = dict(zip([t[0] for t in tasks], pool.map(simulate, tasks)))
        report(*baseline.result())
        waiting = [pool.submit(check_power, (folder[t[0]], t[2], t[3], t[4])) for t in tasks[:4]]
        waiting += [pool.submit(check_snr, (folder["single"], False)), pool.submit(check_snr, (folder["average"], True))]
        for w in waiting:
            for result in w.result():
                report(*result)
    check_metrics()
    check_with_awk(folder["repeat_a"], 5, 2006)
    check_scenario()
    same = filecmp.cmp(folder["repeat_a"] + "/trace.tr", folder["repeat_b"] + "/trace.tr", shallow=False)
    other = not filecmp.cmp(folder["repeat_a"] + "/trace.tr", folder["other_seed"] + "/trace.tr", shallow=False)
    report("11. Repeatable", same and other, "the same seed gives an identical trace, another seed gives a different one")

    with open(os.path.join(CODE_DIR, "check_results.txt"), "w") as f:
        f.write("\n".join(REPORT) + "\n")
    print("Passed %d of %d" % (sum("[PASS]" in r for r in REPORT), len(REPORT)))
    shutil.rmtree(CHECK_DIR)
