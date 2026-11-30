# Architecture overview
Recovered logical architecture; not a code-level audit.
- Browser dashboard → local Python HTTP server → controller → per-camera state machines and workers.
- Native C++ NDI receiver → frame metadata, integrity and optional preview → monitoring workers. IP mode uses ICMP independently.
- Network diagnostic workers → rolling RTT/loss and failure investigation; do not block OSC fallback.
- Controller → UDP OSC destination (typically QLab); independent receiver does not verify QLab rendering.
- Optional incoming OSC listener → allowlist and command dispatch → existing confirmation gates.
- Alert worker → macOS afplay or say; default audio output.
- Configuration and SQLite event history → local application data directory; named snapshots/templates.
- Optional LAN HTTP dashboard → read-only or authenticated controls; separate trust boundary, no public internet exposure.

Review concurrency, authentication, local API trust, input validation, runtime dependencies and data redaction before production release.

v0.12: Local OSCService owns persisted settings and optional listener, bounded in-memory receive history; local-only configuration API uses existing Origin/Host guards. Health snapshot observes current worker threads and timestamps, outgoing send counts and cached process resource metrics. Remote projection omits these local diagnostics.
