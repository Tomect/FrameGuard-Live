# Preliminary traceability
Recovery IDs refer to SRS.md, not original requirement identifiers. Implementation indications are not verification claims.
| Recovery IDs | Candidate implementation | Verification evidence / gap |
|---|---|---|
| REC-01–04,07–09 | config.py, controller.py, state.py, monitor.py, ndi.py | test_watchdog.py, test_ndi.py; physical timing and capacity pending |
| REC-05,14,19 | ndi_probe/integrity.h, watchdog/index.html, network.py, alerts.py | test_integrity.py, test_network_stats.py, test_alerts_previews.py; physical checks pending |
| REC-06 | state.py | test_watchdog.py; rerun v0.11 |
| REC-10–11 | osc.py, incoming.py | test_iteration.py; response verification/retries pending |
| REC-12,15 | controller.py, remote.py, remote.html | test_global_remote.py; physical remote and global fallback pending |
| REC-13 | config.py, extras.py | test_iteration.py; inheritance, linked profiles and retention incomplete |
| REC-16 | scripts/package-macos-runtime.sh, docs/DISTRIBUTION.md | native packaging and licence approval pending |
| REC-17–18 | system-level acceptance | no complete evidence |
| REC-20 | alerts.py, README.md, extras.py | spoken alert tests added; v0.11 suite pending |

All paths under watchdog unless otherwise specified. Confirm exact implementation and test results during review; no full compliance claim.

| FGL-OSC-001–004 | watchdog/incoming.py, config.py, server.py, index.html | test_observability.py; physical restart, alias, acknowledgement and rejection tests pending |
| FGL-HLT-001–002 | watchdog/health.py, controller.py, index.html | test_observability.py; stale worker and resource tests pending |

| FGL-UI-001–002 | watchdog/index.html, controller.py | browser_smoke.py, test_ndi.py; execution pending |

| FGL-OSC-005 | watchdog/incoming.py, server.py, index.html, health.py | test_observability.py test_listener_stop_resume; execution pending |

## v0.12.0 verification update
Maintainer reported two consecutive clean regression runs (first explicitly 77/77), including observability and NDI discovery tests, and both dashboard syntax checks. This supersedes pending automated unittest execution notes for the tested development baseline. Browser smoke and individual physical acceptance evidence remain outstanding. See ../testing/TEST-RESULTS.md.

| FGL-PKG-001–002 | macos/desktop.py, scripts/build-macos-app.sh, watchdog/desktop_session.py, instance.py, ndi.py, server.py | test_desktop_session.py, frozen IP-only CI smoke; full SDK and clean-target acceptance pending |

FGL-PKG-001 verification hardening: watchdog/self_test.py and tests/test_desktop_session.py (fixed local destination, proxy independence, redirect rejection, invalid port); regression and frozen CI execution pending.

FGL-PKG-001: verify_runtime and the build interpreter guard must fail explicitly even with Python optimisation; missing sound/NDI regressions and Python -O CI step added. Results pending.

## v0.14 development amendments

| Scope | Implementation | Automated evidence and remaining checks |
|---|---|---|
| REC-01, REC-15, local session | watchdog/server.py, index.html, desktop_session.py, macos/desktop.py | test_local_auth.py, test_alerts_previews.py, test_dashboard_access.py, browser_smoke.py. Safari handoff pending. |
| REC-09–12, REC-15, operator access | watchdog/remote.py, server.py, controller.py, both dashboards | test_dashboard_access.py, test_global_remote.py, scripts/rehearse.py. Isolated physical LAN and QLab checks pending. |
| REC-03, REC-16, native helper | ndi_probe/sdk_paths.py, build.sh, watchdog/ndi.py, scripts | test_sdk_paths.py and test_ndi.py. Full SDK build and vendor/runtime review pending. |
| REC-14, REC-19, FGL-UI-001, FGL-HLT-002 | watchdog/show.js, show.css, index.html, remote.html, controller.py | browser_smoke.py, test_network_stats.py, test_dashboard_access.py. Multiscreen, accessibility and physical show acceptance pending. |
| REC-15, REC-20, scoped acknowledgement | watchdog/alerts.py, controller.py, server.py, both dashboards | test_dashboard_access.py, browser_smoke.py. Physical audio routing and real LAN verification pending. |
| REC-13–14, preflight, markers and local tab lock | watchdog/readiness.py, controller.py, server.py, index.html | test_dashboard_access.py, test_local_auth.py, browser_smoke.py. Crew handover and full-show acceptance pending. |
