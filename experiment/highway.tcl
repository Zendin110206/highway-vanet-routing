# One simulation: 34 moving cars, up to 10 trucks, and 5 pairs of senders and receivers
# Usage: ns_vanet highway.tcl protocol fading rate threshold seed log
# The positions come from scenario.tcl, which is written by scenario.py

foreach {protocol fading rate threshold seed log} $argv {}
ns-random $seed

# Four ways to choose a route
set routing AODV
if {$protocol == "AOMDV"} { set routing AOMDV }
if {$protocol == "SNR"} { Agent/AODV set snr_threshold_ $threshold }
if {$protocol == "SNR-avg"} {
    Agent/AODV set snr_threshold_ $threshold
    Agent/AODV set snr_average_ 1
}

# SNR = received power - noise. New average = 0.8 x old average + 0.2 x SNR of this packet
Agent/AODV set noise_dBm_ -97
Agent/AODV set new_sample_weight_ 0.2
Agent/AODV set min_samples_ 3
Agent/AODV set sample_lifetime_ 4.5

# To be fair, AODV and AOMDV detect a broken link in the same way
Agent/AODV set use_hello_ 1
Agent/AODV set local_repair_ 0
Agent/AOMDV set use_mac_feedback_ 1
Agent/AOMDV set use_hello_ 1
Agent/AOMDV set max_rreq_wait_ 10
Agent/AOMDV set path_lifetime_ 10
Agent/AOMDV set log_backup_ 1

# Car radio at 5.9 GHz
Phy/WirelessPhy set freq_ 5.9e9
Phy/WirelessPhy set Pt_ 0.1
Phy/WirelessPhy set RXThresh_ 6.30957e-12
Phy/WirelessPhy set CSThresh_ 3.16228e-12
Mac/802_11 set dataRate_ 6.0e6
Mac/802_11 set basicRate_ 6.0e6
Mac/802_11 set SlotTime_ 0.000013
Mac/802_11 set SIFS_ 0.000032
Mac/802_11 set CWMin_ 15
Mac/802_11 set CWMax_ 1023
Mac/802_11 set RTSThreshold_ 3000
Mac/802_11 set PreambleLength_ 96
Mac/802_11 set PLCPHeaderLength_ 24
Mac/802_11 set PLCPDataRate_ 3.0e6

# Simulator and trace file
source scenario.tcl
set ns [new Simulator]
set trace_file [open trace.tr w]
$ns trace-all $trace_file

# A road of 6000 x 20 meters
set road [new Topography]
$road load_flatgrid 6000 20
create-god [llength $cars]

# The signal: distance, trucks, and fading
set signal [new Propagation/Truck]
$signal loss 10
$signal fading $fading
foreach truck $trucks { eval $signal add-truck $truck }

# Only for check.py: log every power and SNR calculation
if {$log} {
    $signal log power.csv
    Agent/AODV set log_snr_ 1
}

# Equipment of every car
$ns node-config -adhocRouting $routing \
    -llType LL \
    -macType Mac/802_11 \
    -ifqType Queue/DropTail/PriQueue \
    -ifqLen 50 \
    -antType Antenna/OmniAntenna \
    -propInstance $signal \
    -phyType Phy/WirelessPhy \
    -channel [new Channel/WirelessChannel] \
    -topoInstance $road \
    -agentTrace ON -routerTrace ON -macTrace OFF

# Place the cars and let them drive
set i 0
foreach data $cars {
    foreach {x y speed} $data {}
    set car($i) [$ns node]
    $car($i) random-motion 0
    $car($i) set X_ $x
    $car($i) set Y_ $y
    $car($i) set Z_ 0
    $ns at 0.0 "$car($i) setdest 5990.0 $y $speed"
    incr i
}

# The five rearmost cars of the left lane send to the five foremost cars of the right lane
# The starts are 0.137 seconds apart, so the flows are not synchronized
set i 0
foreach {from to} {0 33  1 32  2 31  3 30  4 29} {
    set sender($i) [new Agent/UDP]
    set receiver($i) [new Agent/Null]
    $ns attach-agent $car($from) $sender($i)
    $ns attach-agent $car($to) $receiver($i)
    $ns connect $sender($i) $receiver($i)
    set traffic($i) [new Application/Traffic/CBR]
    $traffic($i) set packetSize_ 512
    $traffic($i) set interval_ [expr 1.0 / $rate]
    $traffic($i) attach-agent $sender($i)
    $ns at [expr 2.0 + 0.137 * $i] "$traffic($i) start"
    $ns at 120.0 "$traffic($i) stop"
    incr i
}

# Stop at 122 seconds, so the last packets have time to arrive
$ns at 122.0 "$ns flush-trace; exit 0"
$ns run
