# Takes 12 seconds of real packets from the traces of seed 1001 and saves them for the animation
#   python3 extract_routes.py      (after experiment/run.py)
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "experiment"))
from metrics import follow_route, read_trace
from run import code_id, folder_name
from scenario import make_scenario
from settings import *

LENGTH = 12                    # seconds of the simulation that are shown
SHOWN = ("AODV", "AOMDV", "SNR-avg")


def read_protocol(protocol):
    s = {"experiment": "main", "protocol": protocol, "trucks": MIDDLE_TRUCKS, "fading": MIDDLE_FADING, "rate": RATE,
         "threshold": THRESHOLD if protocol == "SNR-avg" else "", "seed": SEEDS[0]}
    return read_trace(os.path.join(WORK_DIR, code_id(), folder_name(s), "trace.tr"))[:3]


def pdr(data, flow, start, end):
    sent, received, _ = data
    packets = [n for n, (f, t) in sent.items() if f == flow and start <= t < end]
    return 100 * sum(n in received for n in packets) / len(packets)


def packets_of(data, flow, start, end):
    sent, received, carriers = data
    packets = []
    for n, (f, time) in sorted(sent.items(), key=lambda x: x[1][1]):
        if f == flow and start <= time < end:
            hops = follow_route(carriers[n], *flow)[::-1] if n in received else []
            packets.append({"sent": round(time, 3), "route": [h[0] for h in hops] + [flow[1]] if hops else []})
    return packets


data = {p: read_protocol(p) for p in SHOWN}
# The example has to be typical, not the most dramatic one:
#   1. take the flow whose AODV delivery is closest to the AODV mean of this simulation,
#   2. take the 12 seconds in which all three protocols are closest to their own mean.
aodv_mean = sum(pdr(data["AODV"], f, MEASURE_START, MEASURE_END) for f in FLOWS) / len(FLOWS)
flow = min(FLOWS, key=lambda f: abs(pdr(data["AODV"], f, MEASURE_START, MEASURE_END) - aodv_mean))
whole = {p: pdr(data[p], flow, MEASURE_START, MEASURE_END) for p in SHOWN}
start = min(range(10, 108), key=lambda t: sum(abs(pdr(data[p], flow, t, t + LENGTH) - whole[p]) for p in SHOWN))

cars, trucks = make_scenario(SEEDS[0], MIDDLE_TRUCKS)
example = {"seed": SEEDS[0], "start": start, "end": start + LENGTH, "flow": flow, "cars": cars, "trucks": trucks,
           "packets": {p: packets_of(data[p], flow, start, start + LENGTH) for p in SHOWN}}
with open(os.path.join(HERE, "example_routes.json"), "w") as f:
    json.dump(example, f)
for p in SHOWN:
    print("%-8s %d of %d packets shown arrived, %.1f%% in the whole simulation"
          % (p, sum(bool(x["route"]) for x in example["packets"][p]), len(example["packets"][p]), whole[p]))
