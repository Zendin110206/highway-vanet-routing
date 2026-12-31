# Highway VANET Routing

<div align="center">

**When the signal between cars keeps changing, is it better to keep a backup route or to avoid weak links from the start?**

[![NS-2.35](https://img.shields.io/badge/NS--2-2.35-2563eb)](https://www.isi.edu/nsnam/ns/)
[![Simulations](https://img.shields.io/badge/simulations-1%2C770-6a4ce2)](experiment/results.csv)
[![License](https://img.shields.io/badge/license-MIT-16a34a)](LICENSE)

[Results](#results) · [How it works](#how-it-works) · [Run it yourself](#run-it-yourself) · [Limits](#limits)

<img src="docs/route_demo.gif" alt="Three highways with the same cars and trucks. AODV and AOMDV lose many packets, AODV-SNR delivers all of them." width="100%" />

</div>

Cars on a highway can warn each other by radio, but one radio does not reach very far. A message has to be passed on from car to car, and a routing protocol decides which cars pass it on.

Two things get in the way. A truck between two cars blocks the signal for a while. **Fading**, the signal bouncing off the road and other vehicles, makes it jump up and down for every single packet.

This project puts both into the network simulator NS-2 and compares four ways to choose a route:

| Protocol | How it chooses |
| --- | --- |
| **AODV** | the route with the fewest hops |
| **AOMDV** | the same, but it also stores backup routes |
| **AODV-SNR (instant)** | ignores a link if the last packet over it was weak |
| **AODV-SNR (average)** | ignores a link if it has been weak on average |

## Results

Delivered packets with 5 trucks on the road, mean of 30 runs:

| Fading | AODV | AOMDV | AODV-SNR (instant) | AODV-SNR (average) |
| --- | ---: | ---: | ---: | ---: |
| None | 99.7% | 99.7% | 99.6% | 99.6% |
| Mild | 86.9% | 87.5% | 99.6% | 99.7% |
| Medium | 62.2% | 61.7% | 97.7% | 99.3% |
| Severe | 45.3% | 47.0% | 85.1% | **95.8%** |

![Delivered packets for no trucks, 5 trucks, and 10 trucks](analysis/figures/pdr.png)

- **Fading hurts much more than trucks.** Trucks alone change the delivery by less than one percentage point, because there is almost always a way around them.
- **Backup routes hardly help.** When a link broke under fading, AOMDV still had another route in only 15–23% of the cases.
- **Strong links help a lot.** AODV and AOMDV jump about 300 m per hop, the SNR variants only 170–200 m. More hops, but each one fails far less often.
- **It is not free.** The SNR variants need almost twice as many hops. With five times more traffic the channel fills up, and the lead over AODV shrinks from 37 to 11 points. If the SNR limit is set too high (27 dB), delivery drops to 55%.

All charts are in [`analysis/figures`](analysis/figures), all 1,770 results in [`experiment/results.csv`](experiment/results.csv).

## How it works

![Routes chosen by AODV and by AODV-SNR on the same road](analysis/figures/route_map.png)

34 cars drive at about 100 km/h in the two outer lanes. Up to 10 slower trucks drive in the middle lane. Five cars at the back send data to five cars at the front, up to 1.6 km away, so every packet needs help from other cars.

NS-2 has no trucks and no SNR rule, so this project adds them:

- [`ns2/truck.cc`](ns2/truck.cc) is a new signal model. It starts with the distance (Friis), takes off 10 dB if a truck crosses the straight line between two cars, and multiplies the result by a random Nakagami fading value.
- [`ns2/ns2-changes.patch`](ns2/ns2-changes.patch) teaches AODV to ignore route requests over weak links. It also lets AODV and AOMDV notice a broken link in the same way, which they do not do by default. Without that the comparison would not be fair.

Every condition runs with the same 30 seeds, so all protocols face exactly the same cars and trucks.

## Run it yourself

You need Ubuntu 24.04 (WSL on Windows works) and about 40 minutes for the full experiment on a laptop with 16 threads.

```bash
bash ns2/install.sh          # builds a separate NS-2 in ~/vanet_ns2, needed once

cd experiment
python3 check.py             # 21 checks of the simulator, about a minute
python3 run.py 1             # a quick try with one seed, 59 simulations
python3 run.py               # everything, 1,770 simulations

cd ../analysis
python3 summarize.py         # averages and confidence intervals
python3 plots.py             # charts
python3 route_map.py         # the map above

cd ../animation
python3 extract_routes.py    # real packets for the animation
python3 make_gif.py
```

`check.py` compares the simulator with a separate calculation in Python: the received power, the trucks, the fading, and every decision of the SNR rule. It also checks that NS-2 behaves exactly as before when the new parts are switched off. The last run is in [`check_results.txt`](experiment/check_results.txt).

## What is where

| Folder | Content |
| --- | --- |
| [`ns2`](ns2) | the additions to NS-2 and the script that builds it |
| [`experiment`](experiment) | the scenario, the 1,770 simulations, the checks, and the results |
| [`analysis`](analysis) | summaries, comparisons, and charts |
| [`animation`](animation) | the script behind the animation at the top |

## Limits

- This is a simulation. Nothing was measured on a real road.
- Every packet gets its own random fading value. On a real road a bad signal can last longer.
- A truck always takes off 10 dB, although the real loss varies.
- There is one road layout, with traffic in one direction.
- The radio is the simplified 802.11 of NS-2, not 5G or C-V2X.

## Built on

- Istikmal, A. Kurniawan, and Hendrawan, [Selective route based on SNR with cross-layer scheme in wireless ad hoc network](https://doi.org/10.1155/2017/1378374), 2017. The idea of an SNR limit in AODV.
- M. K. Marina and S. R. Das, [Ad hoc on-demand multipath distance vector routing](https://doi.org/10.1002/wcm.432), 2006. AOMDV.
- T. Abbas et al., [A measurement based shadow fading model for vehicle-to-vehicle network simulations](https://doi.org/10.1155/2015/190607), 2015. The 10 dB loss behind a vehicle.
- V. Taliwal et al., [Empirical determination of channel characteristics for DSRC vehicle-to-vehicle communication](https://doi.org/10.1145/1023875.1023890), 2004. Nakagami fading on a highway.

## Credits

This started as an assignment for the Adaptive Network course at Telkom University, which I did together with M. Tsaqif Mustofa.

The code is released under the [MIT license](LICENSE). The patch contains lines from NS-2, which keep their original licenses.
