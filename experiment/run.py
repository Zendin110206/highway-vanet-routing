# Runs all simulations and saves the metrics to results.csv
#   python3 run.py        all 30 seeds, 1,770 simulations
#   python3 run.py 2      only 2 seeds, to try it out (saved to results_trial.csv)
# If it stops halfway, run it again. Finished simulations are not repeated
import csv
import hashlib
import json
import os
import shutil
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor

from metrics import calculate
from scenario import make_scenario, write_scenario
from settings import *

CODE_DIR = os.path.dirname(os.path.abspath(__file__))
WORKERS = max(1, os.cpu_count() - 4)            # leave 4 threads, so the computer stays usable


def list_simulations(seeds):
    simulations = []

    def add(experiment, protocol, trucks, fading, rate, threshold):
        for seed in seeds:
            simulations.append({"experiment": experiment, "protocol": protocol, "trucks": trucks, "fading": fading, "rate": rate,
                                "threshold": threshold if protocol.startswith("SNR") else "", "seed": seed})

    for protocol in PROTOCOLS:
        for trucks in TRUCK_COUNTS:
            for fading in FADING:
                add("main", protocol, trucks, fading, RATE, THRESHOLD)
        for rate in EXTRA_RATES:
            add("load", protocol, MIDDLE_TRUCKS, MIDDLE_FADING, rate, THRESHOLD)
    for threshold in EXTRA_THRESHOLDS:
        add("threshold", "SNR-avg", MIDDLE_TRUCKS, MIDDLE_FADING, RATE, threshold)
    return simulations


def code_id():
    # Changes with the code or with NS-2, so old results are never reused by accident
    content = b""
    for name in (NS, "highway.tcl", "scenario.py", "metrics.py", "settings.py"):
        content += open(os.path.join(CODE_DIR, name), "rb").read()
    return hashlib.sha256(content).hexdigest()[:12]


def folder_name(s):
    return "{experiment}_{protocol}_trucks{trucks}_m{fading}_rate{rate}_threshold{threshold}_seed{seed}".format(**s)


def run_ns(folder, s, cars, trucks, log=0):
    os.makedirs(folder)
    write_scenario(os.path.join(folder, "scenario.tcl"), cars, trucks)
    command = [NS, os.path.join(CODE_DIR, "highway.tcl"), s["protocol"], str(s["fading"]), str(s["rate"]),
               str(s["threshold"] or THRESHOLD), str(s["seed"]), str(log)]
    with open(os.path.join(folder, "screen.txt"), "w") as screen:
        subprocess.run(command, cwd=folder, stdout=screen, stderr=screen, check=True, timeout=900)


def one_simulation(task):
    s, code = task
    folder = os.path.join(WORK_DIR, code, folder_name(s))
    result_file = os.path.join(folder, "result.json")
    if not os.path.exists(result_file):
        shutil.rmtree(folder, ignore_errors=True)
        cars, trucks = make_scenario(s["seed"], s["trucks"])
        run_ns(folder, s, cars, trucks)
        result = {**s, **calculate(folder, cars, trucks, s["rate"])}
        if s["seed"] != SEEDS[0]:
            os.remove(os.path.join(folder, "trace.tr"))     # very large, so only the first seed is kept
        with open(result_file + ".part", "w") as f:
            json.dump(result, f)
        os.rename(result_file + ".part", result_file)
    return json.load(open(result_file))


if __name__ == "__main__":
    seed_count = int(sys.argv[1]) if len(sys.argv) > 1 else len(SEEDS)
    code = code_id()
    # Sorted by seed, so every condition has about the same number of repetitions if it is stopped early
    simulations = sorted(list_simulations(SEEDS[:seed_count]), key=lambda s: s["seed"])
    print("Running %d simulations, %d at a time" % (len(simulations), WORKERS), flush=True)

    results = []
    with ProcessPoolExecutor(WORKERS) as pool:
        for result in pool.map(one_simulation, [(s, code) for s in simulations]):
            results.append(result)
            if len(results) % 59 == 0:
                print("%d of %d finished" % (len(results), len(simulations)), flush=True)

    file_name = "results.csv" if seed_count == len(SEEDS) else "results_trial.csv"
    with open(os.path.join(CODE_DIR, file_name), "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(results[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(results)
    print("Saved: %s, %d simulations" % (file_name, len(results)))
