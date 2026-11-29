# Acceptance checklist
All items initially NOT VERIFIED for v0.11.0 unless explicitly recorded.
- [ ] AT-01: startup disarmed; monitoring independent of arming.
- [ ] AT-02: stop NDI while Wi-Fi connected; fallback before diagnostics; reachable IP.
- [ ] AT-03: disconnect Wi-Fi; loss diagnostic; restore after configured dwell.
- [ ] AT-04: black/frozen detection independently and together; disabled checks do not trigger.
- [ ] AT-05: anti-flapping latch, manual restore/reset and confirmation gates.
- [ ] AT-06: global threshold/latch, suppression and manual reset.
- [ ] AT-07: alert sounds, WAV, volume, speech name/reason, multiple failures, mute/ack.
- [ ] AT-08: thumbnail, 30-second failure flash, diagnostics auto-expand, latency graph.
- [ ] AT-09: show snapshots/templates, disarmed loading, restart persistence.
- [ ] AT-10: incoming OSC localhost and allowlist, reject unauthorised and confirmation-required commands.
- [ ] AT-11: remote read-only/authenticated controls, stale state, thumbnail permissions.
- [ ] AT-12: diagnostic ZIP excludes credentials, addresses, names and payloads.
- [ ] AT-13: eight cameras concurrent with QLab; timing targets and 12 h soak.
- [ ] AT-14: native runtime installation on clean supported Mac; licence/signing checks.
