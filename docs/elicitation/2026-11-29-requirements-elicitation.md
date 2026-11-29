# Requirements elicitation archive — 29 November 2026
**Reconstructed summary, not a verbatim transcript.** The original three elicitation rounds and final baseline were conducted in ChatGPT. Full original exchanges were not retrieved; no invented quotations or question numbers are included.

## Initial need
Monitor multiple wireless phone video feeds used in live theatre, detect interruption and invoke QLab fallback via OSC. Prefer inexpensive local operation on a Mac. Earlier ICMP-only browser prototype followed an unsuccessful Tkinter approach.

## Agreed themes
- Multiple independent cameras, names, configurable failure/recovery timers, actions and anti-flapping inhibition.
- Distinguish health from armed state; monitor even disarmed; manual controls and confirmation gates.
- NDI discovery and exact identity, IP mode, optional integrity checks, thumbnails and audible alerts.
- Global fallback threshold and latch, suppression of individual automatic actions, manual reset.
- Config persistence, sorting, show profiles, templates, inheritance, event history and remote dashboard.
- Target eight cameras, 12-hour provisional soak and timing targets documented in the recovered SRS.

## Subsequent requests
Add black/frozen detection, flash failed camera for 30 seconds, global fallback and remote dashboard, ping on loss, periodic latency and network checks, expandable statistics with automatic expansion, rename to FrameGuard Live, prepare Git distribution, disclose AI generation, custom sounds and spoken camera name followed by failure mode.

## Baseline record
NDW-SRS-001 v1.0, 29 November 2026: 160 requirements, 59 agreed decisions. Final amendments included FRM-020–026, OSC-018–019, UI-021–026, SEC-012–013 and DEP-013–014; exact text unavailable. Preserve original IDs when recovered. See ../requirements/SRS.md.

## Archive policy
Append sanitised original exchanges when available. Remove personal details, private addresses, credentials and unrelated discussion before committing. Preserve chronology and distinguish user statements from AI proposals.
