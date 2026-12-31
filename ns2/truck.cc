// truck.cc - propagation model "highway with trucks" for NS-2.35
//
// It works in four steps:
//   1. Calculate the received power with the Free Space (Friis) formula.
//   2. Draw a straight line from the sending car to the receiving car.
//      Does a truck cross that line?
//   3. If so, lower the received power by "loss" dB.
//   4. Multiply by a random Nakagami-m fading value.
//
// A truck is only a moving box. It has no radio and takes no part in the
// routing, so it is not an NS-2 node.
//
// Use from Tcl:
//   set prop [new Propagation/Truck]
//   $prop add-truck 760 5.4 22.2     ;# start x (m), y (m), speed (m/s)
//   $prop loss 10                    ;# in dB
//   $prop fading 1.5                 ;# m of Nakagami-m; 0 = no fading
//   $prop log power.csv              ;# log every calculation (for check.py)

#include <stdio.h>
#include <stdlib.h>
#include <float.h>
#include <string.h>
#include <math.h>
#include <algorithm>
#include <vector>
#include "propagation.h"
#include "wireless-phy.h"
#include "mobilenode.h"
#include "packet-stamp.h"
#include "ranvar.h"

// Size of a "Type 3 (truck/bus)" vehicle in 3GPP TR 37.885.
const double TRUCK_LENGTH = 13.0;  // meters, along the road (x axis)
const double TRUCK_WIDTH = 2.6;    // meters, across the road (y axis)

struct Truck {
  double start_x;    // center of the truck at t = 0
  double y;          // a truck stays in its lane
  double speed;
};

class TruckPropagation : public FreeSpace {
public:
  TruckPropagation() : loss_dB_(0), fading_m_(0), file_(0) {}
  ~TruckPropagation() { if (file_) fclose(file_); }

  int command(int argc, const char *const *argv);
  double Pr(PacketStamp *sender, PacketStamp *receiver, WirelessPhy *radio);
  double getDist(double Pr, double Pt, double Gt, double Gr, double hr, double ht, double L, double lambda);

private:
  bool truck_crosses(const Truck &truck, double x1, double y1, double x2, double y2);
  bool link_blocked(double x1, double y1, double x2, double y2);
  double random_fading();

  std::vector<Truck> trucks_;
  double loss_dB_;
  double fading_m_;
  FILE *file_;
};

// Makes the model available in Tcl as "Propagation/Truck".
static class TruckPropagationClass : public TclClass {
public:
  TruckPropagationClass() : TclClass("Propagation/Truck") {}
  TclObject *create(int, const char *const *) { return new TruckPropagation; }
} class_truck_propagation;

int TruckPropagation::command(int argc, const char *const *argv) {
  if (argc == 5 && strcmp(argv[1], "add-truck") == 0) {
    Truck truck;
    truck.start_x = atof(argv[2]);
    truck.y = atof(argv[3]);
    truck.speed = atof(argv[4]);
    trucks_.push_back(truck);
    return TCL_OK;
  }
  if (argc == 3 && strcmp(argv[1], "loss") == 0) {
    loss_dB_ = atof(argv[2]);
    return TCL_OK;
  }
  if (argc == 3 && strcmp(argv[1], "fading") == 0) {
    fading_m_ = atof(argv[2]);
    return TCL_OK;
  }
  if (argc == 3 && strcmp(argv[1], "log") == 0) {
    file_ = fopen(argv[2], "w");
    if (!file_) return TCL_ERROR;
    fprintf(file_, "time,from,to,distance_m,power_dBm,blocked,fading\n");
    return TCL_OK;
  }
  return FreeSpace::command(argc, argv);
}

// NS-2 calls this exactly once for every packet at every receiver.
// The result decides the reception AND gives the SNR, so both always agree.
double TruckPropagation::Pr(PacketStamp *sender, PacketStamp *receiver, WirelessPhy *radio) {
  double x1, y1, z1, x2, y2, z2;
  sender->getNode()->getLoc(&x1, &y1, &z1);
  receiver->getNode()->getLoc(&x2, &y2, &z2);
  double distance = sqrt((x2 - x1) * (x2 - x1) + (y2 - y1) * (y2 - y1));

  // Step 1: Free Space. All antennas have the same height and a gain of 1 (0 dBi).
  double lambda = radio->getLambda();
  double divisor = 4 * M_PI * distance / lambda;
  double power = sender->getTxPr() / (divisor * divisor);

  // Steps 2 and 3: lower the power if a truck crosses the straight line.
  bool blocked = link_blocked(x1, y1, x2, y2);
  if (blocked) power = power * pow(10, -loss_dB_ / 10);

  // Step 4: fading. Its mean is 1, so the mean power does not change.
  double fading = random_fading();
  power = power * fading;

  if (file_) fprintf(file_, "%.9f,%d,%d,%.3f,%.4f,%d,%.6f\n", Scheduler::instance().clock(),
                     sender->getNode()->address(), receiver->getNode()->address(),
                     distance, 10 * log10(power * 1000), blocked ? 1 : 0, fading);
  return power;
}

// NS-2 uses this distance to choose which cars to check when a packet is sent.
// With fading, a signal can be strong by chance and reach farther than Free Space allows,
// so every car has to be checked. The random models of NS-2 (Nakagami, Shadowing) do the same.
double TruckPropagation::getDist(double Pr, double Pt, double Gt, double Gr, double hr, double ht, double L, double lambda) {
  if (fading_m_ > 0) return DBL_MAX;
  return FreeSpace::getDist(Pr, Pt, Gt, Gr, hr, ht, L, lambda);
}

bool TruckPropagation::link_blocked(double x1, double y1, double x2, double y2) {
  for (size_t i = 0; i < trucks_.size(); i++) {
    if (truck_crosses(trucks_[i], x1, y1, x2, y2)) return true;
  }
  return false;  // the loss counts once, even with more than one truck on the line
}

// Seen from above: does the line (x1,y1)-(x2,y2) pass through the rectangle of the truck?
bool TruckPropagation::truck_crosses(const Truck &truck, double x1, double y1, double x2, double y2) {
  double time = Scheduler::instance().clock();
  double truck_x = truck.start_x + truck.speed * time;

  // The part of the line that is next to the truck in the x direction.
  double left_x = std::max(truck_x - TRUCK_LENGTH / 2, std::min(x1, x2));
  double right_x = std::min(truck_x + TRUCK_LENGTH / 2, std::max(x1, x2));
  if (left_x > right_x) return false;  // the truck is not between the two cars

  // The y value of the line at both ends of that part.
  double left_y = y1, right_y = y2;
  if (fabs(x2 - x1) > 0.001) {
    double slope = (y2 - y1) / (x2 - x1);
    left_y = y1 + slope * (left_x - x1);
    right_y = y1 + slope * (right_x - x1);
  }
  double low_y = std::min(left_y, right_y);
  double high_y = std::max(left_y, right_y);
  return high_y >= truck.y - TRUCK_WIDTH / 2 && low_y <= truck.y + TRUCK_WIDTH / 2;
}

// Nakagami-m: the POWER follows a Gamma distribution with shape m and mean 1.
// A large m means a calm signal, m = 1 is Rayleigh fading (severe).
// Every packet gets its own value, independent of the packet before it. This is a simplification.
double TruckPropagation::random_fading() {
  if (fading_m_ <= 0) return 1.0;
  GammaRandomVariable gamma(fading_m_, 1.0 / fading_m_);
  return gamma.value();
}
