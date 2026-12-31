# Every number of the experiment is in this file.
# The radio, the truck loss, the flows, and the SNR rule are also written in highway.tcl.
# Change both places together. check.py fails if they do not match.
import os

# Road and vehicles
LEFT_LANE, MIDDLE_LANE, RIGHT_LANE = 1.8, 5.4, 9.0   # meters; cars on the left and right, trucks in the middle
CARS_PER_LANE = 17              # 34 cars in total
CAR_SPACING = 100.0             # meters
CAR_SHIFT = 15.0                # each car is shifted randomly by up to 15 meters
CAR_SPEED = 100.0               # km/h, random from 99 to 101
TRUCK_SPEED = 80.0              # km/h
TRUCK_LENGTH, TRUCK_WIDTH = 13.0, 2.6   # meters, same as in truck.cc
TRUCK_RANGE = 2250.0            # trucks are spread along the road that the cars will pass
TRUCK_SHIFT = 30.0
TRUCK_LOSS = 10.0               # dB

# Radio
FREQUENCY = 5.9e9
TX_POWER = 20.0                 # dBm
DECODE_LEVEL = -82.0            # dBm
NOISE = -97.0                   # dBm, so SNR = received power - (-97)

# Data
FLOWS = [(0, 33), (1, 32), (2, 31), (3, 30), (4, 29)]   # five senders and their receivers
PACKET_SIZE = 512               # bytes
MEASURE_START, MEASURE_END = 10.0, 120.0   # seconds; the first 10 seconds are a warm-up
SILENCE_LIMIT = 0.5             # seconds; a longer gap counts as silence

# Average SNR rule
NEW_SAMPLE_WEIGHT = 0.2         # new average = 0.8 x old average + 0.2 x SNR of this packet
MIN_SAMPLES = 3                 # before 3 samples, the SNR of this packet is used
SAMPLE_LIFETIME = 4.5           # seconds; after a longer silence the average starts again

# What is compared
PROTOCOLS = ["AODV", "AOMDV", "SNR", "SNR-avg"]
TRUCK_COUNTS = [0, 5, 10]
FADING = [0, 3, 1.5, 1]         # 0 = no fading, other values are m
RATE = 10                       # packets per second of each sender
EXTRA_RATES = [20, 50]
THRESHOLD = 21.0                # dB
EXTRA_THRESHOLDS = [18.0, 24.0, 27.0]
MIDDLE_TRUCKS, MIDDLE_FADING = 5, 1.5   # used for the extra rates and thresholds
SEEDS = list(range(1001, 1031))         # 30 repetitions

# Where things are
NS = os.path.expanduser("~/vanet_ns2/ns_vanet")
WORK_DIR = os.path.expanduser("~/vanet_ns2/work")   # raw traces are large, so they stay outside the repository
