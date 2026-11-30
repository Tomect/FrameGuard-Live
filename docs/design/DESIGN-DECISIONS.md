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

v0.12: Persist listener configuration separately from show data; apply only on normal restart to avoid mid-show socket replacement. Aliases explicitly assigned and unique, not derived from changing camera names. Acknowledgements opt-in on fixed port; no response to unauthorised/malformed/unknown non-camera commands. Health detects but does not restart workers to avoid unexpected action/latch changes. Peak RSS is not live memory; CPU is process-only, not native helper usage.

Armed camera-first view is presentation-only, separate from manual fullscreen show mode; setup hidden for any armed camera, details can be reopened without disarming, prior expansion restored on disarm. NDI discovery annotates exact name and endpoint matches; same-name ambiguous or mismatched identities are flagged, never represented as monitored matches. Existing discovery reassignment rules unchanged.

Incoming listener stop/resume is session-only, not a change to saved settings. Socket is closed and receiver stopped; resuming uses the current session bind/allowlist and retains counts/history. Local GUI only, explicit confirmation while armed or global latch active; no camera state change.

macOS app candidate: PyInstaller onedir with Cocoa Dock lifecycle, existing browser operational UI, same data path and separate opt-in remote server. Local SDK staged in Contents/Frameworks with receiver in Contents/Helpers, exact dependency validation and ad-hoc signing. IP-only CI never embeds proprietary runtime; no public distribution. Native quit confirmation, advisory lock shared by updated source and app, no automatic output change on shutdown.

Frozen dashboard self-test uses a direct HTTPConnection to literal IPv4 loopback and the actual local server port, fixed paths, no proxies or redirects, and bounded validated responses. No change to normal host/remote operation. Addresses Aikido low-severity SSRF findings in the former urllib self-test calls.

NDI source build hardening: validate canonical root-owned SDK files and ancestor modes, pin the exact native library, reject non-system transitive dependencies and helper rpaths, sign before replacing helper. Packaged runtime remains application-relative. Trust the local account, official SDK and administrator; ACL and vendor provenance review remain deployment assumptions.
