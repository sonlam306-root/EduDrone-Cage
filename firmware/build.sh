#!/usr/bin/env bash
# Build ESP-Drone firmware for EduDrone Cage.
#   Needs ESP-IDF release/v5.5 exported (". $IDF_PATH/export.sh").
#   ./build.sh            -> clone upstream at the pinned commit, apply patches, build
#   ./build.sh flash PORT -> also flash and open the monitor
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
UPSTREAM=https://github.com/espressif/esp-drone.git
PIN=9d5a4f85199ea056f40472b2248e10dcb6988b5c     # esp-drone master, 2026-12 (IDF 5.5 / 6.1)
SRC="${SRC:-$HERE/esp-drone}"

if [ ! -d "$SRC/.git" ]; then
  git clone "$UPSTREAM" "$SRC"
fi
cd "$SRC"
# apply the patches once, on top of the pinned upstream commit
if [ "$(git rev-parse HEAD~1 2>/dev/null)" != "$PIN" ] || ! git log -1 --format=%s | grep -q "EduDrone Cage"; then
  git fetch -q origin
  git checkout -q --detach "$PIN"
  git -c user.name=build -c user.email=build@localhost am -q "$HERE"/patches/*.patch
fi
cp "$HERE/sdkconfig.defaults.edudrone" .
idf.py -D SDKCONFIG_DEFAULTS="sdkconfig.defaults;sdkconfig.defaults.edudrone" set-target esp32s3
idf.py build
if [ "${1:-}" = "flash" ]; then
  idf.py -p "${2:?serial port, e.g. /dev/ttyACM0}" flash monitor
fi
