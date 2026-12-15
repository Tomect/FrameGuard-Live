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

## v0.12 additional tests (pending)
- [ ] AT-15: save disabled/enable settings, restart normally, verify CLI override and bind-error visibility.
- [ ] AT-16: unique alias, UUID, duplicate rejection, copy reference and unknown alias.
- [ ] AT-17: malformed, unexpected args, unauthorized source, bounded history, confirmation rejected; optional reply status and no reply to unauthorized input.
- [ ] AT-18: health metrics, worker start/stop, stale/dead worker fault, send error counter, no unexpected OSC or auto-rearm; verify remote does not expose local diagnostics.

- [ ] AT-19: system health incoming OSC counts match the detailed listener panel for accepted and rejected datagrams; counters reset on application restart.

- [ ] AT-20: arm any camera via UI/OSC, verify setup hidden, cameras prominent, mute/ack and manual/global controls retained; diagnostic panels collapsed but expandable; disarm all and verify setup restored; reload while armed.
- [ ] AT-21: scan NDI with assigned monitored, stopped/disabled, unassigned and duplicate-name/different-endpoint sources; verify labels, names and no false match. Existing armed endpoint change confirmation unchanged.

- [ ] AT-22: stop incoming OSC, verify listener status and rejection of further external actions without affecting camera monitoring/outgoing OSC; resume, verify commands and retained counts; verify armed confirmation and startup settings unchanged.

## v0.12.0 baseline note
Maintainer reported satisfactory local testing and authorised merge on 30 November 2026. Specific physical checklist items were not individually reported, so unchecked items remain unverified at item level. Automated verification evidence is in TEST-RESULTS.md.

- [ ] AT-23: full SDK app build on arm64, signature and frozen self-test, extract/install on clean macOS 15+ without Python/Homebrew/SDK; launch, discovery, reception, local/remote OSC, audio, persistence, quit/reopen and duplicate launch; verify no unintended outgoing commands.

- [ ] AT-24: verify branded header and tab icon on local/remote Safari and Chromium in both themes, armed view stays compact, iOS home-screen icon, and packaged asset availability; verify unknown asset URLs denied and remote permissions unchanged.

## Live dashboard rehearsal

- With a dedicated test show, verify eight cameras on the intended screen at the intended display zoom. Check Auto, Grid, List and Overview before and after external arming. Confirm the card controls stay reachable with concurrent failures and network degradation.
- With cameras 2 and 7 failed, use Next issue to reach 2, Right to inspect 3 and Next issue to reach 7. Check Home/End, open Details and return. Verify no OSC or audio action. Check diagnostic expansion, readable focus and preview expiry with light, dark and reduced-motion preferences.
- Trigger two audible incidents. Acknowledge one on the local dashboard and one from a signed-in remote device. Verify recovery and new failures remain independent. Check late acknowledgements cannot clear replacement alerts.
- Stop the test listener or disconnect a test viewer. Verify a stale warning and disabled commands. Check lock, logout, fresh login, stale status recovery and expiry on the actual isolated LAN. Confirm incoming OSC monitor stop is rejected while armed or latched.

- Review Preflight against a missing failure command, missing auto-restore address and an external camera with its listener off. Verify no cue is sent.
- Lock the local tab, reload and exercise navigation, mute, Ack and Mark time. Verify that fallback and incoming control still use the normal decision rules. Unlock deliberately. Confirm the marker and filtered export match the rehearsal timeline. Check no raw marker appears on the remote viewer or in the diagnostic archive.
