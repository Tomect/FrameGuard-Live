# Recovered design decisions
The original 59 decisions are not available verbatim. This is a thematic record, not a renumbering.
| Decision | Rationale |
|---|---|
| Local browser instead of Tkinter | Earlier GUI prototype was unusable on target Mac. |
| Native NDI frames rather than ping alone | IP reachability does not establish video availability. |
| Disarmed startup, separate monitoring | Avoid unintended show-control actions while preserving visibility. |
| Recovery dwell and anti-flapping latch | Avoid repeated fallback/restoration during intermittent streams. |
| Global latch and suppression | Avoid conflicting individual automatic actions during global fallback. |
| Diagnostics after fallback, periodic in background | Fault isolation without delaying show protection. |
| Expandable statistics | Keep operational dashboard uncluttered, surface abnormal conditions. |
| Remote opt-in, trusted LAN only | Limit exposure; HTTP is unencrypted. |
| FrameGuard Live name | Protocol-independent identity and SDK naming concerns. |
| Git source separate from proprietary runtime | Licensing and reproducibility. |
| AI disclosure | Explicit human direction and transparent provenance. |
| Development pre-release | Startup confirmed; full acceptance outstanding. |
