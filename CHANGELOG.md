# v0.11.0 — development pre-release (2026-11-29)

## 0.12.0-dev — 2026-11-30

- Camera-first armed presentation: hide setup controls, collapse diagnostic/event panels on arming, restore setup on disarming; retain operational controls and warnings. NDI scan identifies already monitored, configured/stopped, ambiguous and unassigned sources.

- Display incoming OSC receive, accept and reject counts alongside outgoing counts in system health.
- Persistent incoming OSC settings, restart to apply; command aliases, counters, bounded rejection history, optional acknowledgements.
- Local system health dashboard and session OSC send counters; no automatic rearm or restart.
- User-confirmed v0.11 application-wide arm/disarm, monitor start/stop and mute/unmute.
- New regression tests authored; execution pending.

- Local startup confirmed by the maintainer after correcting an indentation regression in the spoken-alert update. Full regression and physical acceptance tests remain outstanding; not production-approved.

- Configurable alert sound, volume, spoken camera names followed by confirmed failure reasons, and local PCM WAV import.
- Opt-in incoming OSC with allowlist and existing confirmation gates.
- Named show snapshots and camera templates, local RTT history graph, manual network checks and sanitised diagnostic ZIP.
- AI-generated software disclosure. Full settings inheritance, audio device selection and extended history remain pending.

# Change log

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

- Incoming OSC panel: session-only Stop listening / Resume listening controls, confirmation when armed or global fallback latched, preserve session counts and history; outgoing OSC and camera monitoring unaffected.

- Correct spoken-alert regression test to assert the two-element macOS say command and inspect text at index 1. No runtime change. Record maintainer's 77-test run (75 pass, one error, one skip); rerun pending.

- Synchronise audio/OSC integration regression assertions with controller transactions to avoid observing intermediate health changes. Retain and strengthen exact failure/restoration assertions; no runtime changes. Record second maintainer regression run (76 passes, one failure, no skips).
