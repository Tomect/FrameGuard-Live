#!/bin/bash
cd "$(dirname "$0")" || exit 1
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"
for py in /opt/homebrew/bin/python3.13 /opt/homebrew/bin/python3 /usr/local/bin/python3 python3; do
  if command -v "$py" >/dev/null 2>&1 && "$py" -c 'import sys; sys.exit(sys.version_info < (3,10))' 2>/dev/null; then
    if [[ ! -x ndi_probe/ndi_probe || ndi_probe/probe.cpp -nt ndi_probe/ndi_probe || ndi_probe/integrity.h -nt ndi_probe/ndi_probe || ndi_probe/build.sh -nt ndi_probe/ndi_probe || ndi_probe/sdk_paths.py -nt ndi_probe/ndi_probe ]]; then
      echo 'Building native NDI helper (requires installed NDI SDK)…'
      ./ndi_probe/build.sh || { rm -f ndi_probe/ndi_probe; echo 'NDI unavailable; IP monitoring remains available. See README.'; }
    fi
    exec "$py" -m watchdog.server "$@"
  fi
done
echo 'Python 3.10 or newer required. Install with brew install python@3.13.'
read -r
exit 1
