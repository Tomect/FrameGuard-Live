#!/bin/bash
# Local, ad-hoc signed development bundle. No public redistribution permission.
set -euo pipefail
cd "$(dirname "$0")/.."
ROOT="$PWD"
[[ "$(uname -s)" == Darwin && "$(uname -m)" == arm64 ]] || { echo 'Use a native Apple Silicon Mac.' >&2; exit 1; }
IP_ONLY=0
if [[ "${1:-}" == --ip-only ]]; then IP_ONLY=1; shift; fi
[[ $# == 0 ]] || { echo 'Usage: build-macos-app.sh [--ip-only]' >&2; exit 2; }
PY="${FRAMEGUARD_BUILD_PYTHON:-python3}"
"$PY" - <<'PY'
import platform, sys
if platform.machine() != "arm64" or sys.version_info[:2] != (3, 13):
    raise SystemExit("Use native Python 3.13 for building")
PY
VERSION="$(tr -d '\r\n' < VERSION)"
[[ "$VERSION" =~ ^[0-9]+\.[0-9]+\.[0-9]+(-[a-zA-Z0-9.-]+)?$ ]] || { echo 'Invalid VERSION' >&2; exit 1; }
SHORT="${VERSION%%-*}"
if [[ "$IP_ONLY" == 0 ]]; then
  SDK="$(/usr/bin/python3 -I ndi_probe/sdk_paths.py sdk "${NDI_SDK_DIR:-/Library/NDI SDK for Apple}")"
  LIB="${NDI_LIB_PATH:-$(/usr/bin/find "$SDK" -name libndi.dylib -print -quit 2>/dev/null || true)}"
  NOTICE="${NDI_NOTICE_PATH:-$(find "$SDK" -name Processing.NDI.Lib.Licenses.txt -print -quit 2>/dev/null || true)}"
  EULA="${NDI_EULA_PATH:-}"
  [[ -f "$LIB" && -f "$NOTICE" && -f "$EULA" ]] || { echo 'Set NDI_LIB_PATH, NDI_NOTICE_PATH and NDI_EULA_PATH to the actual SDK runtime, notices and licence agreement. No proprietary runtime is downloaded automatically.' >&2; exit 1; }
  LIB="$(/usr/bin/python3 -I ndi_probe/sdk_paths.py library "$LIB")"
  /usr/bin/lipo "$LIB" -verify_arch arm64
  NDI_LIB_PATH="$LIB" ./ndi_probe/build.sh
fi
mkdir -p "$ROOT/dist"
STAGE="$(mktemp -d "$ROOT/dist/.app-stage.XXXXXX")"
trap 'rm -rf "$STAGE"' EXIT
"$PY" -m venv "$STAGE/venv"
V="$STAGE/venv/bin/python"
"$V" -m pip install -r macos/requirements-build.txt
ICON="$ROOT/assets/branding/frameguard-live.icns"
ICON_ARGS=()
if [[ -f "$ICON" ]]; then
  ICON_ARGS=(--icon "$ICON")
  echo "Using FrameGuard Live application icon: $ICON"
else
  echo "Warning: branding icon not found at $ICON; using the default application icon." >&2
fi
"$V" -m PyInstaller --noconfirm --clean --onedir --windowed --target-arch arm64 \
  --name 'FrameGuard Live' --osx-bundle-identifier uk.co.tect.frameguardlive \
  ${ICON_ARGS[@]+"${ICON_ARGS[@]}"} \
  --paths "$ROOT" --distpath "$STAGE/dist" --workpath "$STAGE/work" --specpath "$STAGE" \
  --add-data "$ROOT/watchdog/index.html:watchdog" --add-data "$ROOT/watchdog/remote.html:watchdog" \
  --add-data "$ROOT/watchdog/show.js:watchdog" --add-data "$ROOT/watchdog/show.css:watchdog" \
  --add-data "$ROOT/watchdog/alert.wav:watchdog" \
  --add-data "$ROOT/assets/branding/frameguard-live-horizontal-white.png:assets/branding" \
  --add-data "$ROOT/assets/branding/frameguard-live-icon-16.png:assets/branding" \
  --add-data "$ROOT/assets/branding/frameguard-live-icon-32.png:assets/branding" \
  --add-data "$ROOT/assets/branding/frameguard-live-icon-64.png:assets/branding" \
  --add-data "$ROOT/assets/branding/frameguard-live-icon-256.png:assets/branding" \
  "$ROOT/macos/desktop.py"
APP="$STAGE/dist/FrameGuard Live.app"
RES="$APP/Contents/Resources"
mkdir -p "$RES/licenses" "$APP/Contents/Helpers"
cp README.md CHANGELOG.md VERSION "$RES/"
mkdir -p "$RES/docs"
cp docs/DISTRIBUTION.md "$RES/"
cp docs/SHOW-GUIDE.md "$RES/docs/"
cp SECURITY.md "$RES/"
# Keep installed SDK runtime private to the app. Fail closed on unknown dependencies.
if [[ "$IP_ONLY" == 0 ]]; then
  cp ndi_probe/ndi_probe "$APP/Contents/Helpers/ndi_probe"
  cp -L "$LIB" "$APP/Contents/Frameworks/libndi.dylib"
  cp "$NOTICE" "$RES/licenses/Processing.NDI.Lib.Licenses.txt"
  mkdir -p "$RES/licenses/NDI-SDK-Agreement"
  cp "$EULA" "$RES/licenses/NDI-SDK-Agreement/$(basename "$EULA")"
  H="$APP/Contents/Helpers/ndi_probe"
  L="$APP/Contents/Frameworks/libndi.dylib"
  OLD="$(otool -arch arm64 -L "$H" | tail -n +2 | awk '/libndi[^ ]*\.dylib / {sub(/^[[:space:]]*/, ""); sub(/ \(compatibility version.*/, ""); print; exit}')"
  [[ -n "$OLD" ]] || { echo 'Cannot resolve NDI linkage' >&2; exit 1; }
  install_name_tool -change "$OLD" '@loader_path/../Frameworks/libndi.dylib' "$H"
  "$V" - "$H" "$L" <<'PY'
import subprocess,sys
for i,p in enumerate(sys.argv[1:]):
    lines=subprocess.check_output(['otool','-arch','arm64','-L',p],text=True).splitlines()[1:]
    if i==1: lines=lines[1:]
    for line in lines:
        dep=line.strip().split(' (compatibility version',1)[0]
        if dep.startswith(('/usr/lib/','/System/Library/')) or (i==0 and dep=='@loader_path/../Frameworks/libndi.dylib'): continue
        raise SystemExit(f'Unresolved native dependency {dep} in {p}')
PY
  codesign --force --sign - "$L"
  codesign --force --sign - "$H"
fi
"$V" - "$APP/Contents/Info.plist" "$SHORT" <<'PY'
import plistlib,sys
from pathlib import Path
p=Path(sys.argv[1]); d=plistlib.loads(p.read_bytes())
d.update(CFBundleShortVersionString=sys.argv[2],CFBundleVersion=sys.argv[2],
         LSMinimumSystemVersion='15.0',NSLocalNetworkUsageDescription='FrameGuard Live monitors NDI cameras and exchanges OSC on the trusted show network.')
p.write_bytes(plistlib.dumps(d))
PY
codesign --force --sign - "$APP"
codesign --verify --deep --strict --verbose=2 "$APP"
lipo "$APP/Contents/MacOS/FrameGuard Live" -verify_arch arm64
# Frozen executable self-test, not the build interpreter; isolated temp data.
if [[ "$IP_ONLY" == 0 ]]; then
  "$APP/Contents/MacOS/FrameGuard Live" --self-test --require-ndi
  SUFFIX=LOCAL
else
  "$APP/Contents/MacOS/FrameGuard Live" --self-test
  SUFFIX=IP-ONLY
fi
OUT="$ROOT/dist/FrameGuard-Live-v${VERSION}-macos-arm64-${SUFFIX}.zip"
ditto -c -k --sequesterRsrc --keepParent "$APP" "$OUT"
shasum -a 256 "$OUT" > "$OUT.sha256"
echo "Created $OUT (ad-hoc signed development build; not notarised)."
