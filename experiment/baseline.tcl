# Three parked cars, plain AODV. check.py runs this with the original NS-2 and with ours,
# and both traces have to be identical when the new features are switched off
set ns [new Simulator]
set trace_file [open trace.tr w]
$ns trace-all $trace_file

set road [new Topography]
$road load_flatgrid 1000 100
create-god 3

$ns node-config -adhocRouting AODV \
    -llType LL \
    -macType Mac/802_11 \
    -ifqType Queue/DropTail/PriQueue \
    -ifqLen 50 \
    -antType Antenna/OmniAntenna \
    -propType Propagation/TwoRayGround \
    -phyType Phy/WirelessPhy \
    -channel [new Channel/WirelessChannel] \
    -topoInstance $road \
    -agentTrace ON -routerTrace ON -macTrace OFF

foreach {i x} {0 100  1 300  2 500} {
    set car($i) [$ns node]
    $car($i) set X_ $x
    $car($i) set Y_ 50
    $car($i) set Z_ 0
}

set sender [new Agent/UDP]
set receiver [new Agent/Null]
$ns attach-agent $car(0) $sender
$ns attach-agent $car(2) $receiver
$ns connect $sender $receiver
set traffic [new Application/Traffic/CBR]
$traffic set packetSize_ 512
$traffic set interval_ 0.1
$traffic attach-agent $sender

$ns at 1.0 "$traffic start"
$ns at 6.0 "$traffic stop"
$ns at 7.0 "$ns flush-trace; exit 0"
$ns run
