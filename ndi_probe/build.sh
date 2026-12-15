#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
# Only the installed, administrator-controlled SDK is trusted. Never use a
# general-purpose library search directory or embed an SDK directory rpath.
SDK="$(/usr/bin/python3 -I sdk_paths.py sdk "${NDI_SDK_DIR:-/Library/NDI SDK for Apple}")"
HEADER="$(/usr/bin/find "$SDK" -name Processing.NDI.Lib.h -print -quit)"
LIB="${NDI_LIB_PATH:-$(/usr/bin/find "$SDK" -name libndi.dylib -print -quit)}"
if [[ ! -f "$HEADER" || ! -f "$LIB" ]]; then
  echo 'Install the official NDI SDK for macOS; set NDI_SDK_DIR and/or NDI_LIB_PATH if needed.' >&2; exit 1
fi
HEADER="$(/usr/bin/python3 -I sdk_paths.py header "$HEADER")"
LIB="$(/usr/bin/python3 -I sdk_paths.py library "$LIB")"
/usr/bin/lipo "$LIB" -verify_arch arm64
TEMP="$(/usr/bin/mktemp "$PWD/.ndi-probe.XXXXXX")"
trap '/bin/rm -f "$TEMP"' EXIT
/usr/bin/clang++ -std=c++17 -arch arm64 -I"$(/usr/bin/dirname "$HEADER")" probe.cpp "$LIB" -Wl,-headerpad_max_install_names -o "$TEMP"
/usr/bin/python3 -I sdk_paths.py pin "$TEMP" "$LIB"
/usr/bin/codesign --force --sign - "$TEMP"
/usr/bin/codesign --verify --strict "$TEMP"
/bin/mv -f "$TEMP" ndi_probe
/usr/bin/file ndi_probe
