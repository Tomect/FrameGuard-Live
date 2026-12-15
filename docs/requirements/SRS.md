# Requirements baseline recovery
Historical reference: NDW-SRS-001 v1.0, 29 November 2026. Original baseline comprised 160 requirements and 59 agreed design decisions. Proposed successor identifier: FGL-SRS-001 (not yet baselined).
Status: partial recovery from conversation summaries; original wording, numbering and approval evidence are not fully available. The original baseline remains authoritative. The following REC identifiers are local recovery references only.
| Reference | Recovered requirement |
|---|---|
| REC-01 | Local browser application on Apple Silicon macOS; double-click launcher; load last show disarmed. |
| REC-02 | Monitor multiple independent cameras, target eight simultaneously, no artificial limit. |
| REC-03 | Per-camera NDI or IP monitoring; exact NDI source identity preferred; unique changed address may update while disarmed on scan; armed changes require confirmation. |
| REC-04 | Configurable failure and recovery timing; defaults 2 s failure, 5 s recovery, 120 s amber. |
| REC-05 | Optional independent black/frozen detection, disabled by default; OR enabled checks. Secondary degradation warnings do not trigger fallback. |
| REC-06 | Three distinct failure episodes in 120 s default latch restoration inhibition. Manual restore clears inhibition, not counters; reset history clears counters only. |
| REC-07 | Health monitoring continues disarmed; stopping monitoring is separate. Continuous or external OSC arming per camera. |
| REC-08 | Green healthy, amber recovered, red failed, purple recovered but restoration inhibited/disabled/pending, blue initialising, grey stopped/error; independent arm indicator. |
| REC-09 | Manual fail on healthy and manual restore while failed require confirmation; latter reassesses after timeout. Disarming failed camera sends failure only if not already requested. Armed configuration edits require confirmation. |
| REC-10 | One OSC address with optional typed arguments per action; per-camera destination override; default localhost UDP 53000; optional response verification/retry. |
| REC-11 | Incoming OSC localhost default 53010, configurable remote IP allowlist; no heartbeat requirement. |
| REC-12 | Global threshold by count or percentage of armed cameras; latched fallback, manual reset, optional separate global restore; suppress individual automatic actions during global fallback, allow manual actions, no blind replay. |
| REC-13 | Templates, application/show/camera inheritance, autosave, save as, export, persistent logs with configurable retention; fresh operational history after restart. |
| REC-14 | Fixed/automatic sorting, light/dark/system, fullscreen optional lock, optional periodic thumbnails and audio. |
| REC-15 | Optional remote read-only dashboard and authenticated control; HTTP only on trusted isolated show network with explicit warning; no internet exposure. |
| REC-16 | Optional update checking; distribution subject to SDK and application licensing. |
| REC-17 | Provisional verification targets: 12 h soak, timing ±250 ms, OSC dispatch ≤100 ms, dashboard ≤500 ms. |
| REC-18 | Independent receiver cannot establish QLab's actual reception or rendering. |
| REC-19 | Later amendments: failure flash for 30 s, periodic network latency/loss and failure investigation, expandable diagnostics with automatic expansion on failure/degradation. |
| REC-20 | Later amendments: custom/spoken audio, camera name then failure mode, GitHub source and AI disclosure. |

Priority classifications were proposed but not separately approved. Recover the original 160 entries and 59 decisions before declaring complete traceability.

## v0.12 proposed amendments (user requested OSC and system health improvements)
- FGL-OSC-001: persistent application-level listener settings; default disabled, explicit private bind/allowlist; changes saved only disarmed and global reset, restart required; CLI session override.
- FGL-OSC-002: unique optional camera aliases, UUID compatibility, copyable command reference.
- FGL-OSC-003: session receive/accept/reject counts, bounded 50-entry local history, rejection reason; no remote exposure.
- FGL-OSC-004: optional explicit reply UDP port, off by default; supported command status only, no reply to malformed or unauthorised packets. Not cue delivery verification.
- FGL-HLT-001: local process uptime, CPU, peak RSS, available disk, worker health/observation freshness, audio, database, remote configuration, outgoing OSC counts.
- FGL-HLT-002: health reporting is observational; no automatic worker restart or rearm. Stale threshold provisional max(5s, failure timeout+2s). No change to fallback semantics.


- FGL-UI-001: automatically prioritise cameras whenever any camera is armed (including OSC); hide configuration controls, collapse supplementary panels on transition, retain mute/acknowledgement and manual/global operational controls; restore setup when all cameras disarmed.
- FGL-UI-002: NDI scan shall distinguish matched monitored, matched non-monitoring, unassigned and identity-review sources using exact identity and worker status; monitoring status is not video health.

- FGL-OSC-005: local operator may stop/resume an enabled incoming OSC listener for the current session; confirmation required while armed or global latch active; preserve statistics/history, saved startup settings, camera state and outgoing OSC.

- FGL-PKG-001: provide a double-clickable Apple Silicon macOS 15+ application candidate with bundled Python and locally staged NDI runtime; source launcher remains supported. No target Homebrew/Python/SDK requirement intended; verify on clean target.
- FGL-PKG-002: preserve show data/disarmed startup, browser dashboard, local/remote access defaults; native quit confirmation and cooperative per-directory instance lock. Quit must not emit restoration/failure OSC.

## v0.14 development proposals

These are new proposals for review. They do not revise the historical baseline.

- Local show data and commands require a per-launch session, including previews. Reopening the dashboard must preserve current camera and latch states.
- The local operator can revoke remote control without interrupting monitoring or public viewer status. Only a fresh sign-in after unlocking can recover control.
- Explicit confirmation applies to OSC and audio tests and to stopping monitoring while armed or latched. Incoming OSC cannot supply this confirmation.
- Native source helpers must use a validated, fixed SDK library and remove inherited loader overrides. Verify on a Mac with the supported SDK before relying on NDI.

- Proposed extension to REC-14 and REC-19. Keep operators' primary camera actions accessible above diagnostic detail, with persistent issue navigation, explicit layout selection, keyboard movement and a stale-data warning. Preserve automatic diagnostic expansion.
- Proposed extension to REC-15 and REC-20. Local and signed-in remote operators may acknowledge one displayed audio event or a displayed group without changing camera state or clearing newer incidents. Viewers retain navigation only.

- Proposed local workflow extension to REC-13 and REC-14. Provide advisory preflight, an optional per-tab accidental-click lock, timestamped incident markers and local search of recent events. Keep monitoring, external control, authorised automatic actions and the global latch independent.
