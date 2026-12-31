# Reads trace.tr of one simulation and calculates every metric
import os
import re
from collections import Counter

from scenario import blocked, distance
from settings import *

MESSAGE_KIND = re.compile(r"\((REQUEST|REPLY|ERROR|HELLO)\)")


def mean(values):
    return sum(values) / len(values) if values else None      # empty, not zero, when there is no data


def read_trace(file_name):
    sent, received = {}, {}     # packet id -> (flow, time)
    carriers = {}               # packet id -> {car: (car that brought it there first, time)}
    messages = Counter()        # routing messages during the measurement
    for line in open(file_name):
        k = line.split()
        if len(k) < 17 or k[0] not in ("s", "r", "f"):
            continue
        event, time, car = k[0], float(k[1]), int(k[2].strip("_"))
        layer, packet, kind = k[3], int(k[5]), k[6]
        if kind == "cbr":
            flow = (int(k[13].strip("[").split(":")[0]), int(k[14].split(":")[0]))
            if event == "r":
                carriers.setdefault(packet, {}).setdefault(car, (int(k[10], 16), time))
            if event == "s" and layer == "AGT":
                sent[packet] = (flow, time)
            if event == "r" and layer == "AGT":
                received.setdefault(packet, (flow, time))
        elif kind in ("AODV", "AOMDV") and layer == "RTR" and event in ("s", "f"):
            if MEASURE_START <= time < MEASURE_END:
                messages[MESSAGE_KIND.search(line).group(1)] += 1
    return sent, received, carriers, messages


def follow_route(carriers, sender, receiver):
    # Backwards from the receiver to the sender, so stray copies of the packet are not counted
    hops, here = [], receiver
    while here != sender:
        previous, time = carriers[here]
        hops.append((previous, here, time))
        here = previous
    return hops


def silence(arrivals, normal_gap):
    # Total time without a packet for more than 0.5 seconds, including the start and the end
    total, previous = 0.0, MEASURE_START
    for time in sorted(t for t in arrivals if MEASURE_START <= t < MEASURE_END) + [MEASURE_END]:
        if time - previous > SILENCE_LIMIT:
            total += time - previous - normal_gap
        previous = time
    return total


def read_backups(file_name):
    # Each time a link used by AOMDV broke: was there another valid path in the table?
    breaks = backups = 0
    if os.path.exists(file_name):
        for line in open(file_name):
            k = line.split(",")
            if MEASURE_START <= float(k[0]) < MEASURE_END and k[4] == "1":
                breaks += 1
                backups += int(k[6]) > 0
    return breaks, backups


def calculate(folder, cars, trucks, rate, flows=FLOWS):
    sent, received, carriers, messages = read_trace(os.path.join(folder, "trace.tr"))
    silences = [silence([t for f, t in received.values() if f == flow], 1 / rate) for flow in flows]

    # Only packets that were sent during the measurement count
    sent = {n: v for n, v in sent.items() if MEASURE_START <= v[1] < MEASURE_END}
    received = {n: v for n, v in received.items() if n in sent}
    sent_per_flow = Counter(f for f, _ in sent.values())
    received_per_flow = Counter(f for f, _ in received.values())

    routes = {n: follow_route(carriers[n], *f) for n, (f, _) in received.items()}
    links = [hop for n in routes for hop in routes[n]]
    breaks, backups = read_backups(os.path.join(folder, "backup.csv"))
    n = len(received)
    return {
        "sent": len(sent),
        "received": n,
        "pdr_percent": 100 * n / len(sent),
        "worst_flow_pdr": min(100 * received_per_flow[f] / sent_per_flow[f] for f in flows),
        "throughput_kbps": n * PACKET_SIZE * 8 / (MEASURE_END - MEASURE_START) / 1000,
        "delay_ms": mean([1000 * (received[i][1] - sent[i][1]) for i in received]),
        "silence_s": mean(silences),
        "hops": mean([len(r) for r in routes.values()]),
        "link_length_m": mean([distance(cars[a], cars[b], t) for a, b, t in links]),
        "blocked_links_percent": mean([100 * blocked(cars[a], cars[b], trucks, t) for a, b, t in links]),
        "rreq": messages["REQUEST"],
        "rrep": messages["REPLY"],
        "rerr": messages["ERROR"],
        "hello": messages["HELLO"],
        "overhead": sum(messages.values()) / n if n else None,       # routing packets per delivered data packet
        "overhead_without_hello": (sum(messages.values()) - messages["HELLO"]) / n if n else None,
        "aomdv_breaks": breaks,
        "aomdv_backups": backups,
    }
