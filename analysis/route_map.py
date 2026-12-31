# Draws the road and the route that a packet really used in the simulation
#   python3 route_map.py
# The example is seed 1001 with 5 trucks and medium fading. Both simulations are run again here
import os
import shutil

import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle

from plots import STYLE, TWO_COLUMNS, save        # plots.py also makes the experiment folder importable
from metrics import follow_route, read_trace
from run import run_ns
from scenario import blocked, distance, make_scenario, position
from settings import *

EXAMPLE_SEED, EXAMPLE_TIME, EXAMPLE_FLOW = 1001, 60.0, FLOWS[0]
MAP_DIR = os.path.expanduser("~/vanet_ns2/route_map")


def example_route(protocol, cars, trucks):
    # The delivered packet from car 0 to car 33 that was sent closest to second 60
    folder = os.path.join(MAP_DIR, protocol)
    run_ns(folder, {"protocol": protocol, "fading": MIDDLE_FADING, "rate": RATE, "threshold": THRESHOLD, "seed": EXAMPLE_SEED}, cars, trucks)
    sent, received, carriers, _ = read_trace(os.path.join(folder, "trace.tr"))
    candidates = [n for n, (flow, _) in received.items() if flow == EXAMPLE_FLOW]
    packet = min(candidates, key=lambda n: abs(sent[n][1] - EXAMPLE_TIME))
    return sent[packet][1], [(a, b) for a, b, _ in follow_route(carriers[packet], *EXAMPLE_FLOW)]


def draw_one(ax, protocol, cars, trucks):
    name, color, _, _ = STYLE[protocol]
    time, route = example_route(protocol, cars, trucks)
    zero = min(position(c, time)[0] for c in cars)
    points = [(position(c, time)[0] - zero, c[1]) for c in cars]
    ax.add_patch(Rectangle((-40, 0), 1760, 10.8, color="#f0f0f0"))
    for y in (3.6, 7.2):
        ax.plot([-40, 1720], [y, y], color="white", linewidth=1.5, dashes=(8, 6))
    for a, b in route:
        hit = blocked(cars[a], cars[b], trucks, time)
        ax.plot(*zip(points[a], points[b]), color=color, linewidth=1.8, linestyle="--" if hit else "-")
    used = {i for link in route for i in link}
    for i, (x, y) in enumerate(points):
        ax.add_patch(Rectangle((x - 9, y - 0.9), 18, 1.8, color=color if i in used else "#aab2ba", zorder=3))
    for i, letter in zip(EXAMPLE_FLOW, "SD"):
        x, y = points[i]
        ax.text(x, y - 3.9 if y < 5 else y + 1.4, letter, ha="center", fontsize=8, fontweight="bold")
    for t in trucks:
        x = position(t, time)[0] - zero
        if -40 < x < 1720:
            ax.add_patch(Rectangle((x - TRUCK_LENGTH / 2, t[1] - TRUCK_WIDTH / 2), TRUCK_LENGTH, TRUCK_WIDTH, color="#222222", zorder=3))
    mean = sum(distance(cars[a], cars[b], time) for a, b in route) / len(route)
    ax.set_title("(%s) %s: %d hops, average link length %.0f m" % ("a" if protocol == "AODV" else "b", name, len(route), mean), fontsize=8, loc="left", pad=8)
    ax.set(xlim=(-40, 1720), ylim=(-3, 12.6), yticks=[])
    ax.grid(False)
    ax.tick_params(length=0)
    for side in ax.spines.values():
        side.set_visible(False)
    print("%s: second %.1f, %d hops, mean %.0f m" % (protocol, time, len(route), mean))


if __name__ == "__main__":
    shutil.rmtree(MAP_DIR, ignore_errors=True)
    cars, trucks = make_scenario(EXAMPLE_SEED, MIDDLE_TRUCKS)
    figure, axes = plt.subplots(2, 1, figsize=(TWO_COLUMNS, 2.15), sharex=True)
    draw_one(axes[0], "AODV", cars, trucks)
    draw_one(axes[1], "SNR-avg", cars, trucks)
    axes[1].set_xlabel("Distance from the rearmost car (m)")
    boxes = [Rectangle((0, 0), 1, 1, color=c) for c in ("#aab2ba", "#222222")]
    figure.tight_layout(h_pad=0.4)
    figure.legend(boxes, ["Car", "Truck"], ncol=2, loc="upper right", bbox_to_anchor=(0.985, 1.0), handlelength=1.2)
    save(figure, "route_map")
    shutil.rmtree(MAP_DIR)
