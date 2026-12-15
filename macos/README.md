# FrameGuard Live macOS application (development)
**FrameGuard Live is AI-generated software developed using OpenAI ChatGPT under TEC Team direction.** This is a local test build, not a public distribution authorisation.

Build on Apple Silicon macOS 15 or newer with native Python 3.13, Xcode command-line tools and the installed official NDI SDK. Set NDI_EULA_PATH to the actual installed SDK agreement (and NDI_LIB_PATH / NDI_NOTICE_PATH if discovery fails). From the repository root:

```bash
export FRAMEGUARD_BUILD_PYTHON=/opt/homebrew/bin/python3.13
export NDI_EULA_PATH="/actual/path/to/the/SDK/agreement"
./scripts/build-macos-app.sh
```

The script builds an arm64 .app using PyInstaller onedir and a small Cocoa lifecycle window, stages the SDK runtime privately, checks native linkage, ad-hoc signs, verifies the signature and executes a frozen-process smoke test before archiving. Extract the ZIP from dist, move FrameGuard Live.app to Applications and double-click. Python/Homebrew/SDK are build-machine dependencies only; the target needs macOS 15+ on Apple Silicon. No signed/notarised distribution or clean-target acceptance is implied. Keep the source installation available until verified.

The dashboard opens in the default browser; the Dock application stays running when the browser/window closes. Open Dashboard from its menu; Remote Access offers optional session-only private-LAN HTTP, read-only by default or password-authenticated control. Quit requires confirmation, shuts down monitoring and leaves QLab output untouched. The app reuses the same Application Support directory and starts disarmed. Do not run older versions concurrently. A cooperative directory lock protects updated source/desktop instances.

For SDK-independent build validation only: `./scripts/build-macos-app.sh --ip-only` (no NDI runtime, clearly named archive). Do not use the IP-only build for NDI. No proprietary files or archives belong in Git.

Acceptance: install on a clean Apple Silicon Mac without Python, Homebrew or global SDK runtime; verify launch, NDI initialisation and discovery, actual frame reception, audio, incoming/outgoing OSC, remote dashboard, quit/relaunch, duplicate launch and existing data. A local ad-hoc signature is not Developer ID signing or notarisation; Gatekeeper policy may prevent running on another Mac. Do not disable Gatekeeper globally. Review application and SDK licensing, Python/third-party notices, Developer ID and notarisation before any distribution.

## Dependency lockfile preparation

The root `pyproject.toml` describes the existing macOS Python 3.13 build dependencies and Linux Chromium smoke-test tooling. Generate the universal dependency lock with uv from the repository root:

```sh
brew install uv
uv lock
uv lock --check
git add uv.lock
git commit -m "Lock FrameGuard Python tooling dependencies"
```

The lock includes transitive Python dependencies for the supported tooling environments. The source application still supports Python 3.10+ as previously documented. The existing pip build and CI installation commands are unchanged until the generated lock has been reviewed and integrated; merely generating it does not enforce reproducible builds. NDI, the Python interpreter, macOS and Chromium binaries are outside the Python package lock. Do not hand-author resolved package versions or hashes.

Local dashboard control now requires a randomly generated per-launch capability token, passed via a browser URL fragment and removed from the address bar. Use Open Dashboard from the Dock app after a restart or in a new browser tab. No additional password prompt. The token remains in tab-scoped browser storage until the tab closes, and is invalidated when the local server restarts. Remote operator authentication and read-only mode remain separate.
