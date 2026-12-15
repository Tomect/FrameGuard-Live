#!/bin/bash
# Create a LOCAL test package, not a public-release authorisation.
set -euo pipefail
cd "$(dirname "$0")/.."
[[ "$(uname -s)" == Darwin && "$(uname -m)" == arm64 ]] || { echo 'Run on Apple Silicon macOS.' >&2; exit 1; }
SDK="$(/usr/bin/python3 -I ndi_probe/sdk_paths.py sdk "${NDI_SDK_DIR:-/Library/NDI SDK for Apple}")"
LIB="${NDI_LIB_PATH:-$(/usr/bin/find "$SDK" -name libndi.dylib -print -quit 2>/dev/null || true)}"
NOTICE="${NDI_NOTICE_PATH:-$(find "$SDK" -name Processing.NDI.Lib.Licenses.txt -print -quit 2>/dev/null || true)}"
EULA="${NDI_EULA_PATH:-}"
[[ -f "$LIB" && -f "$NOTICE" && -f "$EULA" ]] || { echo 'Set NDI_LIB_PATH, NDI_NOTICE_PATH and NDI_EULA_PATH to the installed SDK runtime, third-party notices and actual SDK licence agreement.' >&2; exit 1; }
LIB="$(/usr/bin/python3 -I ndi_probe/sdk_paths.py library "$LIB")"
/usr/bin/lipo "$LIB" -verify_arch arm64
# Build against exactly the runtime that will be staged.
NDI_LIB_PATH="$LIB" ./ndi_probe/build.sh
VERSION="$(tr -d '\r\n' < VERSION)"
[[ "$VERSION" =~ ^[0-9]+\.[0-9]+\.[0-9]+(-[a-zA-Z0-9.-]+)?$ ]] || { echo 'Invalid VERSION' >&2; exit 1; }
mkdir -p dist
OUT="$PWD/dist/FrameGuard-Live-v${VERSION}-macos-arm64-LOCAL.zip"
STAGE="$(mktemp -d "$PWD/dist/.stage.XXXXXX")"
trap 'rm -rf "$STAGE"' EXIT
PKG="$STAGE/FrameGuard-Live-v${VERSION}-macos-arm64"
mkdir -p "$PKG/ndi_probe/lib" "$PKG/licenses" "$PKG/docs"
cp -R watchdog "$PKG/"
mkdir -p "$PKG/assets/branding"
for asset in frameguard-live-horizontal-white.png frameguard-live-icon-16.png frameguard-live-icon-32.png frameguard-live-icon-64.png frameguard-live-icon-256.png; do
  cp "assets/branding/$asset" "$PKG/assets/branding/"
done
find "$PKG/watchdog" -type d -name __pycache__ -prune -exec rm -rf {} +
cp 'Launch FrameGuard Live.command' 'Launch Remote Dashboard.command' README.md "$PKG/"
cp ndi_probe/ndi_probe "$PKG/ndi_probe/"
cp -L "$LIB" "$PKG/ndi_probe/lib/libndi.dylib"
cp "$NOTICE" "$PKG/licenses/Processing.NDI.Lib.Licenses.txt"
cp "$EULA" "$PKG/licenses/$(basename "$EULA")"
cp docs/DISTRIBUTION.md docs/SHOW-GUIDE.md "$PKG/docs/"
cp CHANGELOG.md SECURITY.md VERSION "$PKG/"
HELPER="$PKG/ndi_probe/ndi_probe"
# Resolve the helper's actual SDK load command, not an assumed install name.
OLD="$(otool -arch arm64 -L "$HELPER" | tail -n +2 | awk '/libndi[^ ]*\.dylib / {sub(/^[[:space:]]*/, ""); sub(/ \(compatibility version.*/, ""); print; exit}')"
[[ -n "$OLD" ]] || { echo 'Could not identify NDI library linkage; aborting.' >&2; exit 1; }
install_name_tool -change "$OLD" '@loader_path/lib/libndi.dylib' "$HELPER"
# Reject unresolved non-system dependencies. Never copy arbitrary SDK files.
python3 - "$HELPER" "$PKG/ndi_probe/lib/libndi.dylib" <<'PY'
import subprocess,sys
for index,p in enumerate(sys.argv[1:]):
    lines=subprocess.check_output(['otool','-arch','arm64','-L',p],text=True).splitlines()[1:]
    if index==1: lines=lines[1:] # dylib's own install ID
    for line in lines:
        dep=line.strip().split(' (compatibility version',1)[0]
        if dep.startswith(('/usr/lib/','/System/Library/')) or (index==0 and dep=='@loader_path/lib/libndi.dylib'): continue
        raise SystemExit(f'Unresolved dependency {dep} in {p}; review SDK redistribution and packaging before continuing.')
PY
# Local ad-hoc signing only; Developer ID signing/notarisation remain release gates.
codesign --force --sign - "$HELPER"
codesign --verify "$HELPER"
# Packaged launcher must not rebuild or require the SDK.
python3 - "$PKG/Launch FrameGuard Live.command" <<'PY'
from pathlib import Path
import sys
p=Path(sys.argv[1]);s=p.read_text();start=s.index('    if [[ ! -x ndi_probe/ndi_probe');end=s.index('    exec ',start)
s=s[:start]+'''    if [[ ! -x ndi_probe/ndi_probe || ! -f ndi_probe/lib/libndi.dylib ]]; then
      echo 'Bundled receiver or runtime missing. Re-extract the complete package.' >&2; exit 1
    fi
'''+s[end:];p.write_text(s)
PY
(cd "$STAGE" && /usr/bin/ditto -c -k --sequesterRsrc --keepParent "$(basename "$PKG")" "$OUT")
echo 'Local test archive created in dist/. Requires Python 3.10+ but not development SDK. Test on a clean Mac; do not publish until docs/DISTRIBUTION.md gates are satisfied.'
