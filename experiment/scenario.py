# Places the cars and trucks. The same seed always gives the same positions
import math
import random

from settings import *


def make_scenario(seed, truck_count):
    # Cars and trucks use separate random numbers, so adding trucks never moves a car
    car_random, truck_random = random.Random(seed), random.Random(100000 + seed)
    cars, trucks = [], []
    for y in (LEFT_LANE, RIGHT_LANE):
        for i in range(CARS_PER_LANE):
            x = 100 + i * CAR_SPACING + car_random.uniform(-CAR_SHIFT, CAR_SHIFT)
            speed = CAR_SPEED + car_random.uniform(-1, 1)
            cars.append((x, y, speed / 3.6))
    for i in range(truck_count):
        x = 100 + (i + 0.5) * TRUCK_RANGE / truck_count + truck_random.uniform(-TRUCK_SHIFT, TRUCK_SHIFT)
        trucks.append((x, MIDDLE_LANE, TRUCK_SPEED / 3.6))
    return cars, trucks


def write_scenario(file_name, cars, trucks):
    with open(file_name, "w") as f:
        for name, vehicles in (("cars", cars), ("trucks", trucks)):
            f.write("set %s {}\n" % name)
            for x, y, v in vehicles:
                f.write("lappend %s {%.4f %.4f %.6f}\n" % (name, x, y, v))


def position(vehicle, time):
    x, y, v = vehicle
    return x + v * time, y


def distance(a, b, time):
    (x1, y1), (x2, y2) = position(a, time), position(b, time)
    return math.hypot(x1 - x2, y1 - y2)


def received_power(meters, loss=0.0):
    # Friis formula in dB, without fading
    return TX_POWER - 20 * math.log10(4 * math.pi * meters * FREQUENCY / 299792458) - loss


def blocked(a, b, trucks, time):
    # Does a truck cross the straight line between two cars?
    (x1, y1), (x2, y2) = position(a, time), position(b, time)
    if y1 == y2:
        return False                    # same lane, and trucks only drive in the middle lane
    edges = [x1 + (MIDDLE_LANE + s * TRUCK_WIDTH / 2 - y1) / (y2 - y1) * (x2 - x1) for s in (-1, 1)]
    for truck in trucks:
        truck_x = position(truck, time)[0]
        if min(edges) <= truck_x + TRUCK_LENGTH / 2 and max(edges) >= truck_x - TRUCK_LENGTH / 2:
            return True
    return False
