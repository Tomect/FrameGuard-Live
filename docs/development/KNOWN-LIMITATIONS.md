# Known limitations

## Historical v0.12.0 baseline
Two consecutive successful regression runs and satisfactory local testing reported by maintainer. Detailed physical acceptance, browser smoke, remote LAN and endurance evidence outstanding. Native runtime packaging and public distribution licence not approved. Incoming OSC uses UDP allowlisting, not cryptographic authentication; confirmation-required commands rejected. Audio uses default output; speech uses system speech volume. Per-event/per-camera sounds, output routing, full inheritance, linked autosave profiles, extended graphs and full log export incomplete. Custom WAV limited to 1 MiB/15 seconds. ICMP loss is not NDI packet loss. Independent receiver cannot confirm QLab rendering. GitHub Actions workflow restored in the maintenance branch; first hosted run passed all four matrix jobs. Node.js 24 action-runtime update pending repeat CI; branch-protection enforcement not verified. Compiled helper and Python caches removed from the current tracked tree in the maintenance change. Historical copies remain; review Git history before public distribution. Original requirements transcript not yet recovered.

v0.12.0: settings require restart; no automatic worker restart, live memory/system-wide CPU, native-helper resource accounting or QLab delivery verification. Reply is command handling status only. Incoming counters/history are session-only.

macOS app candidate: actual native SDK bundle and clean-target operation unverified; macOS 15+ arm64 initial target; ad-hoc signature only, no distribution authorisation. Python/third-party licence notice inventory, signing/notarisation and application icon remain outstanding. Older releases do not honour the new data-directory lock.

## v0.14 development

- Local links grant access until restart. Session storage may be unavailable in restricted browsers. Reopen from the app or launcher. Browser extensions and compromised local accounts remain outside the trust boundary.
- Remote lock affects control only, including authenticated alert actions. Read-only status and shared previews remain public on the selected LAN. The listener uses HTTP. No TLS, per-operator identity or remote Internet deployment is provided.
- Existing OSC cue lists that stop monitoring while armed or latched require operator review. Confirmation now requires a dashboard.
- Source SDK path validation uses POSIX ownership and mode checks. It cannot evaluate arbitrary ACLs or establish vendor authenticity. Clean-target, SDK, hardware and endurance acceptance remain outstanding.

Overview prioritises manual controls over inline previews. Image area and full diagnostics follow the grid. Card size depends on text length, font, zoom and screen width. Select Grid or List for inline imagery. Network and stale-worker warnings are advisory. Timed-out command requests may already have taken effect. Verify actual output before repeating them. Only an authorised dashboard receives audio episode identifiers.

The tab lock prevents accidental clicks only. It cannot secure an unattended Mac or block other tabs, OSC or remote devices. Preflight cannot establish cue delivery, physical video, correct audio routing or show readiness. Event filters only cover the latest 100 entries across shows in the current data directory. Marker names can identify a show. Exported event logs are private.
