# FrameGuard Live v0.14.0-dev — show operations and dashboard access

![FrameGuard Live](assets/branding/frameguard-live-horizontal-white.png)

## AI-generated software

**FrameGuard Live is an AI-generated application**, developed using OpenAI ChatGPT under the direction of TEC Team. Its source code, architecture, documentation and tests are AI-generated with human oversight. Independently verify suitability, security and reliability before use in live productions.

## Live controls

Start with the [operator quick guide](docs/SHOW-GUIDE.md). **Auto layout** switches to Overview when armed or in Show mode. Controls stay above diagnostics. Use **Next issue** or **Jump to…** to find a camera without changing the grid order. **Ack** clears just one displayed alert, while **Acknowledge all** covers the displayed group. The sticky bar keeps audio controls and active global fallback in reach. Remote viewers get navigation and diagnostics without write access.

Before arming, open **Preflight** on the monitoring Mac to review configuration and monitoring warnings. During a show, **Lock controls** protects this tab from accidental changes. It leaves automatic actions and other control sources running. **Mark time** bookmarks an incident without sending OSC. Find it later under **Event log → Markers only**.

## Dashboard access in v0.14.0-dev

- **On the monitoring Mac**, open the dashboard from the Dock application or the source launcher. Each launch grants the browser tab access automatically. A bare localhost bookmark cannot open private show data or issue commands. If you see **Local session unavailable**, choose **Open Dashboard** in the Dock app or press Return in the interactive source Terminal. Reloading an authorised tab normally works.
- **With `--no-browser`**, open the private Terminal link on the same Mac. Keep it out of screenshots, logs and messages. The link grants full local control until the server stops.
- **With a remote dashboard**, check the local Remote dashboard row for the number of signed-in sessions. **Lock remote control** signs out all operators and blocks sign-ins. The dashboard stays readable and shared previews remain visible. **Allow sign-ins** requires fresh authentication. Neither operation affects cameras, the incoming OSC listener or fallback. Stop remote access from the Dock app to end viewing as well.
- **Stopping monitoring** while any camera is armed or global fallback is latched requires confirmation. The incoming OSC command `/frameguard/monitor/stop` is rejected in those states. Plan this change before updating an existing cue list. Test OSC and test sound also require explicit dashboard confirmation.

This is a development build. Read [security and access limits](SECURITY.md) before enabling LAN access.

## Operational integration preview

The application supports selectable alert sounds (bundled tone, macOS system sounds, spoken camera names followed by the confirmed failure mode, or imported PCM WAV up to 1 MiB/15 seconds), and volume for afplay sounds. Save alert settings before testing; spoken alerts use macOS speech volume. Each active camera is announced separately with its confirmed failure reason (e.g. “Stage left: NDI signal lost”, “Stage right: Black video detected”). Repeating announcements use the latest confirmed reason; a reason change alone does not trigger a new alert or OSC action. Acknowledged/recovered cameras are removed from announcements. Sound output remains the system default. Custom WAVs are stored locally and not included in configuration exports. Show library saves named snapshots and loads only while disarmed and global fallback reset; current show still autosaves to show.json. Templates retain monitoring settings, not source identities or OSC action addresses. Snapshots and templates are explicit saves, not linked autosave profiles. The local dashboard includes a five-minute RTT graph, manual network test, and sanitised diagnostics ZIP (no raw logs, names, addresses or OSC payloads). Remote access remains optional.

Incoming OSC is disabled by default. Open **Incoming OSC → OSC settings**, enable the listener, save while disarmed and restart normally. The default bind/port is `127.0.0.1:53010`; LAN requires a specific private IPv4 and explicit source allowlist. CLI `--osc-listen 53010` overrides saved settings for the session; `--osc-listen 0` disables it for that session. Only exact allowed sources and argument-free messages are accepted. `/frameguard/arm`, `/frameguard/disarm`, `/frameguard/monitor/start`, `/frameguard/monitor/stop`, `/frameguard/audio/mute`, `/frameguard/audio/unmute`, `/frameguard/audio/ack`, `/frameguard/camera/<UUID-or-alias>/arm|disarm|fail|restore|reset`, `/frameguard/global/restore`, `/frameguard/global/reset`. Commands requiring confirmation are rejected rather than bypassing it; use local GUI to confirm. Optional reply port sends `/frameguard/reply` with status, command and reason; this is not confirmation of QLab execution. UDP allowlisting is not cryptographic authentication; trusted isolated LAN only.

Deferred: per-event/per-camera sound overrides, independent output-device routing, full settings inheritance, linked autosave profiles, longer history and multi-metric charts, full diagnostic log export, automatic worker restart and QLab cue verification. The verification record distinguishes current automated checks from historical results. Individual physical acceptance results, browser smoke, remote LAN, eight-camera endurance and distribution verification are not fully evidenced. This is a development pre-release, not a production-approved release.

**Not production-approved.** Functional baseline: NDW-SRS-001 v1.0, 29 November 2026. The application includes incoming OSC controls, application health diagnostics, an automatic armed view and annotated NDI discovery. It retains the previously introduced network telemetry and extended loss diagnostics. It retains global fallback, optional LAN dashboard access, audio, thumbnails and video integrity.

## Upgrade on Apple Silicon macOS

1. Stop the previous version in Terminal with Ctrl+C. Export your configuration first if desired. Keep the old folder intact.
2. Extract this ZIP to `~/Downloads/frameguard-live-v0.14.0-dev`. On first launch, the old `NDI Watchdog` data directory is copied to `FrameGuard Live` if the new directory does not already exist. The original is retained; stop the previous version first. Existing cameras retain their monitoring method, names, IDs, OSC commands and timing settings. All actions start disarmed. Do not run two instances against the same directory.
3. Double-click **Launch FrameGuard Live.command**. The launcher selects Python 3.10+ (prefers Homebrew 3.13) and builds the helper locally if needed. The official macOS NDI SDK must already be installed for the native features. No pip packages are required.
4. If the launcher fails or macOS refuses to open it, use Terminal:

```bash
cd ~/Downloads/frameguard-live-v0.14.0-dev
./ndi_probe/build.sh
/opt/homebrew/bin/python3.13 -m watchdog.server
```

Use the private launch link or press Return in the interactive source Terminal to reopen the dashboard. Keep Terminal running. Ctrl+C stops the server and its native helpers. Closing the browser does not stop monitoring. Use `--port 8081` if necessary; use `--data-dir ./test-data` for a separate test configuration. The launcher is not signed/notarised. No SDK binaries are distributed in the source ZIP. See [distribution gates](docs/DISTRIBUTION.md) and the macOS runtime staging script.

## New in v0.10.0: network statistics and loss investigation

Each enabled camera (NDI or IP) has periodic ICMP diagnostics enabled by default. Edit the camera to change the settings: 5-second ping interval (2–60s), mean RTT warning 80ms, RTT variation warning 30ms, ICMP loss warning 20%. These are provisional thresholds; calibrate to the show network. The five-minute rolling in-memory window holds up to 120 observations. Minimum samples: three replies for mean RTT, three adjacent successful-ping differences for RTT variation, five attempts for loss percentage; two consecutive timeouts also raise a warning. The latest RTT is blank after a timeout, not zero. Probe errors do not count as packet loss and are marked unavailable. History resets if monitoring stops or the camera is edited. The interval is measured after each check completes. Disarmed health monitoring still collects diagnostics. A warning is secondary; it does not cause fallback or change the primary health colour.

Use **Details** in Overview or expand **Diagnostics and statistics** on a Grid or List card to see latest/mean/min/max RTT, mean absolute RTT variation, ICMP timeout percentage, sample count, frame rate, resolution, last frame age, integrity metrics and loss checks. A new degradation warning or confirmed failure auto-expands the section. It stays open after recovery until closed. Closing it manually is respected until a new higher-severity event. Local and remote views retain independent panel choices across status refreshes. Remote viewers get the metrics but not raw IP addresses, interface names or diagnostic errors. Existing failure reasons remain visible outside the panel.

For confirmed missing frames, the original asynchronous ping check is joined by a shared NDI discovery scan (at most once per 15 seconds after completion), a short TCP connect to the exact advertised IPv4 port if present, and a macOS routing check with routed next-hop ICMP where applicable. These checks are read-only diagnostics, not a port scan, and never delay or alter fallback. Discovery may be stale, TCP may not reflect the actual transport, and ICMP can be blocked; results indicate possibilities rather than definitive root cause. Loss-specific checks stop when frames return; regular ping continues. Black/frozen-only failures do not initiate the extra loss checks. No automatic DHCP reassignment from a diagnostic scan. The existing IP monitoring ping and periodic stats are separate; during confirmed NDI loss, an extra diagnostic ping is also sent. No measurement of actual NDI packet loss, one-way delay or network throughput is claimed.

## NDI loss network diagnostics (v0.9.1 onward)

After a confirmed missing-frame failure, the watchdog asynchronously pings the camera IPv4 address, preferring the discovered NDI address over a saved manual IP. It repeats every five seconds after the preceding check completes while frames remain missing, even when automatic actions are disarmed. No additional failure-triggered ping is sent for black/frozen-frame-only faults; periodic statistics continue. The status appears in the local and remote dashboards; remote viewers do not receive the IP or raw error details. Changes in diagnostic result are written to the event log. The current diagnostic clears when frames return (even during recovery assessment), monitoring stops or the camera is changed; the history remains in the event log.

- IP reachable: the host answered ICMP but NDI frames are missing. Investigate the NDI sender, receiver or stream path.
- No ping reply: a possible device/network outage, not proof of one. ICMP may be blocked or deprioritised.
- Check unavailable: no usable IPv4 address or an error running ping.

The diagnostic never delays, prevents or repeats OSC fallback or restoration, never substitutes for NDI health, and does not add a failure episode. It is enabled automatically for NDI cameras. The native receiver identification has been renamed. The remote dashboard remains opt-in on a trusted LAN.

## Global fallback

Open **Global settings**. Enable global fallback, select a camera count or percentage threshold, and configure the global failure OSC command and optional restore command. Both accept JSON argument arrays and a configurable IPv4 destination/port (default `127.0.0.1:53000`). The default is disabled; count 2 or percentage 50%. Only enabled, armed, running cameras with confirmed failures count. Percentage thresholds round upwards; zero armed cameras cannot trigger global fallback. Monitoring errors are not counted as confirmed camera failures. Disarming can change the percentage denominator. The dashboard displays the live count, threshold, latch and last transmission result.

When the threshold is first reached, the global failure command is transmitted once, and the global fallback becomes active and latched. Automatic individual failure/restore commands are suppressed while active, including the action from the camera that crosses the threshold. Individual actions already sent before the threshold was reached cannot be undone. Manual camera actions remain available. Camera monitoring, failure history and audible alerts continue. Suppressed actions are logged and are not replayed when global fallback ends. Cameras with outstanding suppressed transitions may display purple and require manual reconciliation. A global OSC command does not confirm the actual QLab output.

- **Global restore** requires confirmation, sends the configured restore command (if supplied) and releases suppression. With a blank restore command, the button instead acknowledges external restoration: perform it in QLab first. Global restoration does not rearm the latch.
- **Reset / rearm** requires confirmation, completed global restoration and a threshold that is no longer met. It does not transmit OSC. A latched fallback prevents changes to global settings. A send error leaves the latch active; a restore send error leaves suppression active so the operator can retry or intervene in QLab. UDP transmission remains unverified.
- Restart starts disarmed with a fresh global latch and camera histories; persistent logs and settings remain. It does not restore audience output. Verify the QLab state independently after a restart.

Use a test workspace and separate global cues that are intentionally designed to override individual fallback cues. Do not use this development release for a live show without rehearsal and verification.

## Remote dashboard

Remote access is disabled by default. The ordinary launcher binds only to `127.0.0.1`. To enable it, stop the current instance and double-click **Launch Remote Dashboard.command**. Enter the Mac's private IPv4 address on the show network (not the camera's address). Choose whether to enable operator control and share previews; both default to no. The launcher starts a separate LAN listener on the specified interface, with the same port as localhost. If control is enabled, enter a unique session password of 12–256 characters twice in Terminal (not echoed). Alternatively:

```bash
cd ~/Downloads/frameguard-live-v0.14.0-dev
# Replace the example with the monitoring Mac's IPv4 address:
./Launch\ FrameGuard\ Live.command --remote-ip 192.168.1.100
# Optional operator control and shared thumbnails:
./Launch\ FrameGuard\ Live.command --remote-ip 192.168.1.100 --remote-control --remote-previews
```

To find the Wi-Fi IP on macOS, use System Settings → Wi-Fi → Details → TCP/IP, or `ipconfig getifaddr en0` if en0 is the Wi-Fi interface. Open the URL printed in Terminal from another device on the same show network, e.g. `http://192.168.1.100:8080`. Use the numerical IP, not a hostname. The local dashboard also shows the remote URL. The macOS firewall may require allowing incoming connections to Python; Wi-Fi client isolation can prevent access. Do not disable security controls globally. Stop and relaunch to change network/preview/control settings, or to disable remote access. They are deliberately not persisted.

Viewers can see camera names, health, arming state, failure reason, basic frame diagnostics and global fallback status; they cannot modify anything. Previews are only shared if `--remote-previews` is explicitly enabled and capture is enabled for that camera. All LAN viewers can then see those images. Remote operator login enables arm/disarm, manual fail/restore, reset history, global restore/reset, start/stop monitoring, mute and acknowledge. Configuration, discovery, test OSC, import/export and detailed logs remain local-only. Camera and global actions require confirmation. Audio mute and acknowledgement are immediate. Remote actions are logged with source IP. Session cookies are HttpOnly and SameSite=Strict; exact Host and Origin checks guard browser writes. Sessions expire after eight hours and are revoked at logout, local lock or listener shutdown. Login attempts are rate-limited; the password is not stored on disk. Remote clients have no access to the local configuration endpoint.

**HTTP is not encrypted.** Anyone able to intercept traffic may see camera status, shared thumbnails, passwords and session cookies, and may impersonate an operator. Use a dedicated, isolated show network with trusted devices; never port-forward or expose the listener to the internet. Source IPs and HTTP origin checks are not cryptographic authentication. The server binds only to the explicitly supplied RFC1918 address. HTTPS and more comprehensive security/load testing remain future work. The remote interface is browser-based and mobile-friendly, but Safari/iOS and real LAN operation are not verified in this environment.

## Discover and monitor an NDI source

1. Start NDICamPro transmission. Click **Scan NDI**; discovery takes about five seconds. The list shows exact NDI names and network endpoints, including the port when available.
2. Click **Add camera** to create a new camera or select an existing camera and click **Assign**. Assignment opens the editor so you can preserve/change the human name and settings. Set monitoring method to **NDI video frames**; retain the discovered endpoint. Save. For IP-only monitoring select **IP reachability** and enter an IPv4 address.
3. A disarmed camera with a unique matching NDI source name and changed endpoint is updated automatically on a manual scan. An armed camera is never automatically reassigned; use Assign, then save and explicitly confirm. Any changed camera is disarmed and its operational state reset. Duplicate source names are not automatically reassigned.
4. The dashboard displays source, frame rate estimate, resolution, time since last frame and receiver diagnostics. Native receiver uses low-bandwidth mode and a separate process per camera. Receiver loss or exit is retried. It does not substitute ping for NDI. Missing helper is a monitoring error and prevents arming NDI cameras; IP mode remains available if explicitly selected. The helper-ready label means executable found, not that the SDK has successfully loaded.
5. Set the failure/restore OSC addresses and test with a dedicated QLab workspace. Then arm individually or use **Arm continuous**. Test failure by stopping NDI transmission while leaving Wi-Fi active. Reconnect and confirm stable recovery and restoration. Repeat three times with stable recovery between episodes; expect purple and no automatic restore on the third recovery. Test rotation and camera covering.

**Warning:** Test fail/restore and manual Fail/Restore send real OSC even when disarmed. OSC UDP is unverified. Use harmless test cues, not live show cues. NDI monitoring is independent of QLab's receiver; healthy reception here does not prove QLab is displaying video.

## New: audible alerts

Open **Alert settings** on the dashboard and select Off (default), One-off per failure, or Repeat until acknowledged or recovered. The repeat interval is 2–120 seconds (default 10). Each camera has an **Audible alerts for this camera** checkbox, enabled by default; global mode remains off until explicitly enabled. Use **Test sound** to check the output first, even if mode is Off. Sounds play through the macOS default audio output using `/usr/bin/afplay` and a bundled original tone. No browser permission is needed, and sound continues with the browser closed. Ensure the Mac's output is not routed into the theatre PA. Muting and acknowledgement affect only audio, not OSC, monitoring or the restoration latch. Acknowledgement clears outstanding alerts; recovery or disarming removes that camera from outstanding alerts. New automatic failure actions trigger a new alert; closely spaced sounds may be coalesced. Muted one-off alerts are not replayed on unmute; outstanding repeating alerts resume. Mute/acknowledgement are session-only. Audio is triggered by confirmed armed camera failures, not manually invoking Fail, test OSC or disarmed health changes. Audio errors appear in the dashboard. No real audio-device testing was possible in development.

## New: thumbnails

Edit an NDI camera, enable **NDI thumbnail capture**, set the interval (1–60 seconds; default 5), then save. The receiver restarts and the changed camera becomes disarmed, so set this up before arming. The dashboard **Show thumbnails** checkbox only changes browser visibility; disable per-camera capture to remove preview processing overhead. IP mode has no preview. Each thumbnail is sampled from the existing low-bandwidth NDI receiver, with a maximum dimension of 160 pixels, preserving aspect ratio. Preview mode requests BGRX/BGRA frames and progressive output instead of the default fastest format; this may increase CPU usage. The latest thumbnail is kept in memory, not recorded to disk; missing frames, expired thumbnails and offline engine state hide the preview. This is a periodic image, not a continuous view or proof of QLab output. Use a new locally compiled helper, not an older executable. Native preview capture requires real SDK and camera verification on macOS.

## New in v0.9: video integrity

In **Edit camera**, select NDI video frames and enable **Detect black video**, **Detect frozen video**, or both. Existing cameras have both checks disabled by default. Save before arming: changing camera settings restarts and disarms that camera. Each enabled check has an independent timeout and either confirmed check is sufficient to invoke the configured failure action. No additional missing-frame timeout is applied to a newly confirmed content fault during normal armed operation. The existing re-arm/forced-restore reassessment timer still applies. All enabled conditions must be healthy for the configured recovery period before automatic restore. Anti-flapping, alerts, OSC and history use the existing failure state machine.

| Setting | Default | Valid range |
|---|---:|---:|
| Black-frame timeout | 3 s | 0.5–3600 s |
| Mean brightness threshold | 5% | 0–100% |
| Frozen-frame timeout | 5 s | 0.5–3600 s |
| Allowed image change | 1% | 0–100% |

The existing low-bandwidth receiver samples a 24×24 grid of BGRX/BGRA pixels from each received frame. Black detection uses weighted mean RGB brightness as a percentage of full scale; freeze detection uses mean absolute RGB change relative to a reference frame (not just the immediately previous frame). A change above the configured tolerance resets the frozen interval and establishes a new reference. Missing frames and resolution changes reset pixel-analysis continuity. This is a heuristic, not a camera fault diagnosis: genuine blackouts, dim scenes, a covered lens and deliberately static shots may trigger failure; noise, overlays or small motion may mask or imitate freezing. Calibrate with the real camera, lighting and show cues. Both checks operate independently of thumbnail capture and request RGB-compatible progressive video, which may increase CPU overhead. IP-only cameras cannot enable these checks. Unsupported pixel data with incoming frames is reported as an integrity-data fault after the ordinary failure timeout; no silent downgrade. The dashboard displays the failure reason and sampled brightness/dark/static durations. A live dark or frozen preview remains visible with the failure status; no-frame failures hide stale previews.

## New in v0.9: flashing failure indication

A confirmed camera health failure causes its dashboard card outline to pulse on/off once per second (one complete cycle every two seconds), with a NEW label, for up to 30 seconds from confirmation. It stops earlier if the camera achieves confirmed recovery, or monitoring stops. A camera that remains failed stays solid red; a new distinct failure starts a fresh window. This applies to disarmed health monitoring as well, but does not authorise OSC or audio actions. Manual Fail of a healthy camera does not simulate a health fault. Flashing is local to the browser; it does not modify the actual video or send a new OSC command. Use **Flash new failures** to disable the pulse; OS reduced-motion preferences replace pulsing with a steady outline. The browser remembers the preference. The timer is backend monotonic time, not restarted by browser refresh.

## Behaviour

- Default failure timeout 2s; recovery 5s; amber 120s; anti-flapping 3 failures in 120s. Per-camera overrides. The NDI helper reports about every 100ms; the Python engine uses last-frame age rather than adding a second failure timer. A reception gap exceeding the internal continuity tolerance (350ms, or half the configured failure timeout if smaller) resets recovery stability; the configured failure timeout controls confirmed failure. A brief recovery that does not reach stability does not count as a new failure episode. Timing precision is not yet verified on macOS.
- Green healthy; amber recently recovered; red confirmed failure; purple restoration pending; blue initialising; grey stopped/error. Arming indication independent of colour. Resolution changes are logged and do not by themselves trigger failure. Rotation-induced loss can still cause fallback. Covered lens is not a missing-frame failure.
- Restore clears the inhibit but not operational history. Reset history clears counters only. Forced restore while failed requires confirmation and restarts failure assessment. Manual failure latches inhibit. Disarming a failed camera sends failure only if not previously requested. Stop monitoring terminates receivers and disarms. Configuration changes while armed require confirmation.
- OSC defaults to `127.0.0.1:53000`, optional arguments use JSON arrays such as `[1, 0.5, "test", true]`. A blank command sends nothing.

## Data

The current show autosaves to `~/Library/Application Support/FrameGuard Live/show.json`; persistent SQLite logs in `events.sqlite3`. Export/import JSON and retain separate show files; full named-profile manager, templates and settings inheritance are not yet implemented. Logs show/export the latest 100 events; no automatic retention. Configuration updates retain camera IDs, but operational state resets for changed cameras. The full configuration UI remains localhost-only. Optional remote monitoring and operator control are described above.

## Independent native probe

```bash
cd ndi_probe
./build.sh
./ndi_probe scan
./ndi_probe monitor "Demo Camera (Phone)" 60 low
# continuous machine-readable mode (Ctrl+C to stop):
./ndi_probe watch "Demo Camera (Phone)" "192.0.2.10:5963"
```

The v0.5 probe's `p_ndi_recv_name` correction is included. The original scan and monitor modes are retained; new watch mode connects using saved source identity/endpoint and emits flushed reports. After DHCP changes use Scan NDI. Name-only connection, if the endpoint is unavailable, depends on SDK resolution and is not verified. Loss diagnostics perform read-only rediscovery; reassignment still requires a manual Scan NDI.

## Verification and limitations

Run `python3 scripts/run_tests.py` and `python3 scripts/rehearse.py` from the project folder. See the [verification record](docs/testing/TEST-RESULTS.md). Tests use simulated helper output and actual local OSC/HTTP sockets; original probe was validated by the user on macOS, but the thumbnail mode, integrated browser UI, LAN dashboard and audible playback have not been tested on macOS. The development environment has no official NDI SDK. The source archive requires local helper compilation. The optional local runtime staging script is unverified on macOS. No verified eight-NDI-camera capacity, QLab concurrent bandwidth or timing evidence. Frame rate is an estimate, not a measured source bitrate. Black/frozen analysis is optional; synthetic pixel and simulated receiver tests pass, but actual SDK pixel capture and threshold calibration remain unverified. Incoming OSC is experimental; OSC verification/retries, HTTPS, settings inheritance, full profile management, retention, update check and public distribution licence remain outstanding. Global fallback and remote access are implemented but require real QLab, Safari/iOS and LAN acceptance testing. No silent IP fallback. Use orientation lock where feasible. Do not deploy in a live show before rehearsal testing.

## Source repository preparation

See [distribution checklist](docs/DISTRIBUTION.md), [Git setup](docs/GIT-RELEASE.md), [change log](CHANGELOG.md) and [contribution guidance](CONTRIBUTING.md). GitHub Actions verifies source without SDK binaries. Application licence and distribution authorisation remain pending. The source is maintained on GitHub. Public binary distribution remains unapproved.


## Engineering documentation
See [documentation index](docs/README.md), [recovered requirements](docs/requirements/SRS.md), [elicitation archive](docs/elicitation/2026-11-29-requirements-elicitation.md) and [AI development instructions](AGENTS.md). The original baseline remains authoritative; recovered summaries are not verbatim transcripts.

## v0.12.0 — OSC and application health
Incoming OSC settings persist separately from the show. Save while disarmed and restart to apply. Session-only Stop listening / Resume listening is available without restart; confirmation is required while armed or global fallback latched. Camera monitoring, arming and outgoing OSC continue unchanged. Counters and last 50 messages are retained during stop/resume and reset at restart. Camera aliases supplement UUIDs; copy command references from the local dashboard. System health reports process CPU, peak RSS, disk space, worker liveness and observation age, audio, database and incoming/outgoing OSC counts. No automatic restart or rearm. Any armed camera switches the dashboard into a camera-first view, hiding setup controls and collapsing supplementary panels. Mute, acknowledgement and operational controls remain available. Disarming all restores setup. NDI scans distinguish actively monitored, assigned but not monitored, ambiguous and unassigned sources.

Verification: see [test results](docs/testing/TEST-RESULTS.md). Development pre-release, not production-approved.


## Native macOS app packaging (development branch)
See [macOS app build instructions](macos/README.md). The native Dock application retains the browser dashboard and bundles Python; the full local build stages the installed NDI runtime and notices. No proprietary SDK runtime or package is committed. The source launcher remains available. Clean-target testing and distribution approval are outstanding. The previously verified baseline is v0.12.0, not this candidate.
