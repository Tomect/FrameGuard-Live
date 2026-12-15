# Change log

## v0.14.0-dev — show operations and dashboard access
- Add advisory Preflight checks, a local tab lock, incident markers and search/filter/export for the latest 100 local events.
- Add an armed overview with controls above expanded diagnostics, sticky issue and camera navigation that preserves your place while checking healthy cameras, keyboard focus, local health and global fallback shortcuts, and per-camera alert acknowledgement on both operator dashboards.
- Guard acknowledgements against changed incidents. Surface stale observations independently of camera health and discard pre-command status responses. No automatic retry after an ambiguous control timeout.
- Integrate and extend the per-launch local dashboard session and native SDK checks from earlier work in #7 and #6. Reopen the dashboard from the Dock or press Return in an interactive source Terminal. Bare local bookmarks no longer grant access.
- Add a local remote-control lock, revoke active sessions, restrict dashboard scripts and request formats, and keep detailed global errors local. Read-only LAN viewing and explicitly shared previews continue during lock.
- Require confirmation for real test sends and for stopping all monitoring while armed or latched. Incoming OSC monitor stop is rejected in those states.
- Add a repeatable eight-camera synthetic rehearsal with local and read-only dashboards. No SDK, production data or QLab workspace required.

## v0.13.0-dev — macOS app candidate
- Replace remaining packaged self-test and build-interpreter assertions with explicit exceptions; check missing runtime assets and desktop regressions under Python -O.
- Harden frozen dashboard self-test: direct loopback HTTP connection, fixed resource paths, no proxy/redirect handling and explicit response validation (Aikido SSRF finding).
- Serve real multi-resolution ICO favicons with correct MIME type, versioned browser URLs and static HEAD support; retain PNG and Apple touch icons. Safari visual retest pending.
- Use approved horizontal branding on local and remote dashboards, compact in armed view; add browser and Apple touch icons, bundled static assets and allowlisted HTTP routes. No changes to show-control behaviour.
- Add native Cocoa lifecycle wrapper, PyInstaller arm64 build, local NDI staging, signature verification and frozen smoke test; shared directory lock and SDK-independent CI packaging. Full SDK/clean-target testing pending.

## Unreleased — repository maintenance
- Upgrade SHA-pinned checkout, setup-python and setup-node actions to v6 (Node.js 24 action runtime); retain Node.js 22 for project syntax/tests. First hosted CI matrix passed before this upgrade.
- Restore SDK-independent GitHub Actions on Linux/macOS, Python 3.10/3.13; pinned action commits, read-only token, no-skip regression gate, syntax checks and Chromium smoke.
- Reinstate ignore rules and remove tracked Python bytecode and locally compiled NDI helper. Source and original audio asset retained; no history rewrite.
- Derive local macOS archive names from VERSION instead of the old hard-coded 0.10.0 label. Packaging still requires local SDK/licence review.

## v0.12.0 — development pre-release (2026-11-30)
- Persistent incoming OSC settings, restart to apply; explicit unique camera aliases, command copying, bounded message history, receive/accept/reject counts and optional acknowledgements.
- Session-only incoming OSC stop/resume, armed confirmation, retained counters and history; camera monitoring and outgoing OSC unaffected.
- System health: worker liveness and stale observations, process CPU, peak RSS, disk space, audio, database and incoming/outgoing OSC counts; no automatic restart or rearm.
- Camera-first armed presentation, setup hidden, diagnostic/event panels collapsed, operational controls retained, setup restored on disarm.
- NDI discovery highlights monitored, assigned/stopped, ambiguous and unassigned sources.
- Corrected spoken-alert regression expectations and synchronised audio/OSC integration assertions; no runtime changes from these test fixes.
- Maintainer reported two consecutive clean 77-test regression runs, both dashboard JavaScript syntax checks passed on the first clean run, and satisfactory local testing. Detailed physical acceptance, browser smoke, CI and distribution gates remain outstanding.
- Baseline authorised by maintainer for merge into main; not production-approved.

## v0.11.0 — development pre-release (2026-11-29)
- Configurable alert sound, volume, spoken camera names followed by confirmed failure reasons, and local PCM WAV import.
- Opt-in incoming OSC with allowlist and existing confirmation gates.
- Named show snapshots and camera templates, local RTT history graph, manual network checks and sanitised diagnostic ZIP.
- AI-generated software disclosure. Full settings inheritance, audio device selection and extended history remain pending.
- Local startup confirmed following spoken-alert indentation correction; six basic incoming OSC commands confirmed by maintainer on 30 November.

## v0.10.0 — development pre-release
- Rename product to FrameGuard Live; migrate old configuration and SQLite logs once, retaining original data.
- Periodic per-camera ICMP RTT, mean/min/max, RTT variation and loss over a rolling five-minute window. Configurable interval and thresholds, independent warnings.
- On missing frames: immediate ping, shared cached NDI rediscovery, advertised endpoint TCP connection check and macOS route/next-hop assessment. No automatic source reassignment or show actions from diagnostics.
- Expandable diagnostics on both dashboards; auto-open on degradation or failure; manual collapse respected until severity increases.
- Repository preparation: tests workflow, ignore rules, security and contribution guidance, distribution checklist and local runtime staging script.
- Retains v0.9.1 features. Public release and licensing not yet approved.

## v0.9.1
- Asynchronous IP checks after NDI loss.
## v0.9
- Global fallback and optional remote dashboard.
## v0.8
- Black/frozen frame checks and 30-second new-failure indication.
## v0.7
- Audible alerts and previews.
## v0.6
- NDI discovery and monitoring integration.
## v0.5
- Multi-camera monitoring and browser dashboard.
