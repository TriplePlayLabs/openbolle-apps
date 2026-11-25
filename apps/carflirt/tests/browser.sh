#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
BOLLE_REPO=${BOLLE_REPO:-../bolle}
BOLLE_REPO=$(cd "$BOLLE_REPO" && pwd)
node tests/browser.cjs --preflight
# Only production WASM build objects plus an observation probe; never USB/serial.
cd "$BOLLE_REPO/firmware/sim"
WEBOUT=build_carflirt/web ./build_web.sh
mkdir -p build_carflirt
emcc -Os -DBOLLE_SIM=1 -DSIM_WEB=1 -DLV_CONF_INCLUDE_SIMPLE -I. -I../bolleos/managed_components/lvgl__lvgl -c "$OLDPWD/tests/probe.c" -o build_carflirt/probe.o
objects=(build_web/app/*.o)
emcc -Os "${objects[@]}" build_carflirt/probe.o build_web/liblvgl.a -o build_carflirt/web/bollesim.js \
 -sMODULARIZE=1 -sEXPORT_NAME=BolleSim -sEXPORT_ES6=1 -sENVIRONMENT=web -sALLOW_MEMORY_GROWTH=1 -sINITIAL_MEMORY=33554432 -sSTACK_SIZE=1048576 \
 -sEXPORTED_FUNCTIONS=_main,_bs_tick,_bs_fb,_bs_fb_versie,_bs_opdracht,_bs_plugins,_bs_logo,_malloc,_free \
 -sEXPORTED_RUNTIME_METHODS=ccall,cwrap,HEAPU8,UTF8ToString -sFILESYSTEM=0
cd "$OLDPWD"
BOLLE_REPO="$BOLLE_REPO" node tests/browser.cjs
