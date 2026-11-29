#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
SDK="${NDI_SDK_DIR:-/Library/NDI SDK for Apple}"
HEADER="$(find "$SDK" -name Processing.NDI.Lib.h -print -quit 2>/dev/null || true)"
LIB="${NDI_LIB_PATH:-$(find "$SDK" /usr/local/lib -name libndi.dylib -print -quit 2>/dev/null || true)}"
if [[ ! -f "$HEADER" || ! -f "$LIB" ]]; then
  echo 'Install the official NDI SDK for macOS; set NDI_SDK_DIR and/or NDI_LIB_PATH if needed.' >&2; exit 1
fi
clang++ -std=c++17 -arch arm64 -I"$(dirname "$HEADER")" probe.cpp "$LIB" -Wl,-headerpad_max_install_names -Wl,-rpath,"$(dirname "$LIB")" -o ndi_probe
file ndi_probe
