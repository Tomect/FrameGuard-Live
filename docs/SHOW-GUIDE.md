# FrameGuard Live · operator quick guide

Development build for rehearsal. FrameGuard observes its own receiver or IP probe. It cannot tell you what QLab is rendering. Check audience output independently.

## Before doors

1. Launch from the Mac app or source launcher. Confirm the show name, camera identities, destinations and expected monitoring count. Startup is disarmed. Monitoring can still be running.
2. Choose **Fixed order** for stable camera positions. **Auto layout** uses Grid during setup and Overview when armed or in Show mode. Choose an explicit layout to keep it through arming. The remote screen starts in Overview.
3. Open **Preflight** on the monitoring Mac. Review missing OSC addresses, stopped or failed cameras, network warnings, audio settings, listener availability and the global threshold. **View camera** jumps to an affected card. Preflight reads existing observations without arming cameras or sending commands. Check System health and Incoming OSC from **Jump to…**. Confirm the correct listener and sources. Use a dedicated rehearsal workspace for output tests. Test buttons send real commands. Check audio routing before playing a test.
4. Keep remote access off unless needed. Use only an isolated, trusted show LAN. The LAN page uses unencrypted HTTP. Shared previews are available to every viewer.
5. Arm only the intended cameras. **Arm continuous** excludes cameras configured for external arming. Verify each ARMED label separately from health. An IP check cannot verify video.

## During the show

| Operator need | Control and effect |
|---|---|
| Protect a local screen | **Lock controls** disables camera, monitoring, listener, remote access and configuration changes in this tab. Audio mute, acknowledgements, navigation and Mark time stay available. **Unlock this tab** asks for confirmation. |
| Mark an incident | **Mark time** records the Mac timestamp, show, armed count, failed and pending cameras, stopped or errored enabled cameras and global state in the local log. A tick and time confirm the write. |
| Find a fault | **Next issue** cycles through failures, monitor faults or stopped enabled cameras, pending restoration or output errors, then network warnings. Each affected camera counts once. Checking a healthy neighbour preserves your place in the cycle. The grid order is unchanged. |
| Reach a specific camera | **Jump to…** selects its card. When the card itself has focus, Left/Right move through display order and Home/End reach the first/last card. These keys never send commands. |
| See diagnostics | **Details** opens that camera below Overview. **Back to camera** returns to its controls. Grid and List keep diagnostics inline. New failure or degradation expands diagnostics. Thumbnails appear below Overview when enabled. |
| Silence one alert | **Ack** clears that camera's displayed alert. Its failure and output state remain. Further failures can alert again. |
| Silence several | **Acknowledge all** clears the alerts shown at the time of the click. An event which arrives later is separate. If an alert changed, check the list again. **Mute** silences playback until unmuted. |
| Check the engine | The sticky bar shows connection status. On the local screen **System** appears for health warnings. A stale monitor warning indicates missing observations even if the previous state was healthy. |
| Change output | **Fail** requests fallback. **Restore** requests the live path and clears restoration inhibition. Verify the selected camera and audience output. A request or unverified send is no guarantee of cue execution. |
| Hand over remote access | **Lock remote control** on the monitoring Mac signs out all remote operators. Viewing and shared previews continue. **Allow sign-ins** requires a fresh login. |

### Handovers and review

The tab lock prevents accidental clicks. It has no password. It leaves automatic actions, other tabs, incoming OSC and remote operators unchanged. It normally survives a reload of that tab. Use **Lock remote control** separately if needed, before locking the local tab.

Choose **Jump to… → Event log**. Use **Markers only** and search by show, camera, timestamp or message. This view covers the latest 100 events across shows in the data directory. Older markers remain in the SQLite log. **Export visible log** saves the filtered rows as JSON when setup controls are available. Keep this file private, as event messages can include device addresses and OSC commands.

### Global fallback

Select **Global ACTIVE** to reach the global panel. Individual automatic actions are suppressed while active. Verify the real output before **Global restore** or **Acknowledge external restore**. Reconcile affected cameras manually. Suppressed requests are never replayed blindly. Once the threshold has cleared, use **Reset / rearm** to clear the latch. **Reset history** on a camera only clears its counters.

### If a screen stops updating

Do not rely on stale colours. Check the monitoring Mac and the independent output. A lost command response is ambiguous, so verify what happened before repeating any command. The dashboard does not retry control requests automatically.

If a local tab loses its session, use **Open Dashboard** in the Dock app or press Return in the interactive launcher Terminal. Never share the private launch link. Avoid restarting the engine during a show. Restarting interrupts monitoring and starts disarmed.

## Rehearse without hardware

From the source checkout run `python3 scripts/rehearse.py`. The two default cycles use temporary data, eight simulated probes, loopback dashboards and a recording sender. They exercise single-camera recovery and latched global fallback without real OSC. See the [test plan](testing/TEST-PLAN.md) and [physical acceptance checklist](testing/ACCEPTANCE-TESTS.md).
