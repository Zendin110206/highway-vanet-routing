#!/bin/bash
# Builds NS-2.35 with the truck, fading, and SNR additions of this project.
# An NS-2 that is already installed (/usr/bin/ns) is not changed. Run once:
#   bash install.sh
set -e
export PATH=/usr/local/bin:/usr/bin:/bin         # the Windows PATH makes the build slow in WSL
export DEB_HOST_MULTIARCH=x86_64-linux-gnu

HERE="$(cd "$(dirname "$0")" && pwd)"
TARGET=~/vanet_ns2
SOURCE=http://archive.ubuntu.com/ubuntu/pool/universe/n/ns2
VERSION=2.35+dfsg-5build2

echo "[1/4] Checking the Ubuntu packages"
PACKAGES="build-essential dpkg-dev curl patch tcl8.6-dev tk8.6-dev libotcl1-dev libtclcl1-dev libpcap0.8-dev libxt-dev python3-pandas python3-matplotlib python3-scipy python3-pil"
MISSING=""
for p in $PACKAGES; do
  dpkg -s "$p" > /dev/null 2>&1 || MISSING="$MISSING $p"
done
if [ -n "$MISSING" ]; then
  echo "Some packages are missing. Run this first: sudo apt install$MISSING"
  exit 1
fi

echo "[2/4] Downloading the NS-2.35 source from the Ubuntu archive"
mkdir -p $TARGET && cd $TARGET
for file in ns2_$VERSION.dsc ns2_$VERSION.debian.tar.xz ns2_2.35+dfsg.orig.tar.xz; do
  [ -f "$file" ] || curl -fsSLO "$SOURCE/$file"
done
echo "a3a097194c87fedbf2a7d3c8520790dc8688874cad0373af2db0ed33e463d52e  ns2_2.35+dfsg.orig.tar.xz" | sha256sum -c -

echo "[3/4] Adding the changes of this project"
rm -rf src
dpkg-source --no-check -x ns2_$VERSION.dsc src > /dev/null
cd src
patch -p1 < "$HERE/ns2-changes.patch"
cp "$HERE/truck.cc" mobile/truck.cc

echo "[4/4] Compiling, about 1 to 3 minutes"
CXXFLAGS="-O2 -fpermissive -w" CFLAGS="-O2 -w" ./configure --x-libraries=/usr/lib/x86_64-linux-gnu > ../configure.log 2>&1
make -j"$(nproc)" ns > ../build.log 2>&1
cp ns ../ns_vanet
echo "Done: $TARGET/ns_vanet"
