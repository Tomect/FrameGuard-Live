# Verification record
v0.11.0: maintainer confirmed startup after correction 12c7a08. Full automated regression and physical acceptance pending. See ../../TEST-RESULTS.txt for historical v0.10.0 evidence (62 reported passing tests), not evidence of v0.11.0 compliance. Documentation-only update: no application tests executed. Record future results against exact commit and test IDs.

2026-11-30: maintainer reported incoming OSC arm/disarm, then confirmed the four follow-up commands (monitor start/stop, audio mute/unmute) work. User-reported passes, not independent execution. Other OSC acceptance cases not individually evidenced. v0.12 development tests pending.

## v0.12.0-dev regression — 2026-11-30
Maintainer-reported local macOS unittest discovery run: 77 tests in 27.429 s; 75 passed, 1 error, 1 skipped. Development branch head at investigation: 2eae43f (exact tested checkout SHA not independently supplied). All seven test_observability cases and NDI discovery assignment status passed. Error: test_alerts_previews.Features.test_spoken_failure_reasons, IndexError at playback_command()[2]; the macOS say command contains two elements (executable, spoken text). Corrected test expectations to check exact argument layout and spoken content. No application code change. Skipped: test_network_stats.StatsTests.test_dashboard_expand_logic, Node.js unavailable. Python syntax check reported no errors in the preceding chained workflow if run as instructed; separate syntax result not provided. JavaScript syntax, browser smoke, post-fix full regression and physical acceptance remain pending. This run is not a passing release gate.

### Second maintainer regression run — 2026-11-30
77 tests in 35.146 s; 76 passed, 1 failure, no skips. Spoken alert test and previously skipped Node-dependent dashboard expansion test passed according to the summary. Failure: test_armed_failure_audio_independent_of_osc observed '/fail' as the last sent OSC instead of '/restore' immediately after reading healthy state. Source inspection shows health is changed before database logging and OSC dispatch, all under the controller lock; the test read health without that lock. This is consistent with a test observation race, not proven restoration failure. Corrected test to synchronise health observation and assertions with controller transactions and verify the exact failure/restore sequence, cleared alerts and requested live output. No runtime changes. Exact tested checkout not independently supplied; branch head at investigation 43cafc0. Post-correction repeat and full suite not yet executed; separate JavaScript syntax and physical acceptance remain pending.

### Third maintainer regression run — 2026-11-30
Maintainer reported: 77 tests in 27.204 s, OK (77 passed, zero failures/errors/skips); index and remote JavaScript syntax OK. Development branch head at receipt: 9c84f2b418c326494838122af43a2bb56f8c266b; exact local checkout SHA not independently supplied. The corrected spoken-alert and synchronised audio/OSC tests passed. This is the first clean full regression run following the corrections. Second consecutive clean run recommended before baseline; browser smoke and physical macOS/NDI/QLab acceptance remain outstanding. No independent execution by ChatGPT. Main unchanged.

### Fourth maintainer regression run and baseline approval — 2026-11-30
Maintainer confirmed a second consecutive successful regression run and reported all their testing looks good; explicitly authorised merge to main. 77-test suite inferred from unchanged regression scope; exact fourth-run duration, checkout SHA, individual physical acceptance results and browser smoke output not supplied. First clean run explicitly reported 77/77 and both dashboard JavaScript syntax checks passed. Baseline v0.12.0 is a development pre-release. No independent execution by ChatGPT; version identifiers and documentation only changed after the clean runs. No claim of complete physical, endurance, distribution or production acceptance.

## CI and repository maintenance — 2026-11-30
Restored workflow and strict regression runner on maintenance branch, removed generated helper/bytecode, restored ignore rules and corrected local archive naming. CI defined but no hosted result yet verified. v0.12.0 local results above remain historical evidence; no new application behaviour is intended. No physical acceptance or production approval implied.

First hosted CI run 46460895851 (head bd61355): all four Ubuntu/macOS Python 3.10/3.13 jobs succeeded, including strict regression, syntax, hygiene and Linux Chromium smoke. Browser steps intentionally not run in the other three jobs. Maintainer flagged Node.js 20 action-runtime warnings; checkout, setup-python and setup-node pins updated to v6 revisions whose action.yml declares node24. Node.js 22 for project JS checks unchanged. Post-upgrade hosted CI results pending.

macOS app development: local SDK build not run here; new lifecycle/lock regressions and hosted IP-only frozen smoke added; execution pending. Earlier maintenance matrix after Node 24 action upgrade passed four jobs and PR #3 merged. No physical package evidence yet.

Maintainer reported working remote access from native Mac app. Scope/details of the local package build and full acceptance not supplied. Dashboard branding and favicon added; HTTP allowlist regression, browser smoke assertion and frozen asset self-test authored; execution pending.

Aikido reported four low-severity potential SSRF sinks in macos/desktop.py. Inspection: self-test only, loopback URL constructed by DesktopSession, no user URL input or returned response to a remote requester. Replaced generic URL opener with direct loopback HTTPConnection, fixed paths and response validation. Added proxy and redirect regressions; no local execution or scanner rescan yet. Physical acceptance unchanged.

Aikido reported eight assertion-based checks in macos/desktop.py. Six were already removed by the loopback self-test hardening; replaced remaining sound/NDI checks and the build interpreter guard with explicit exceptions. Added missing-asset negative tests and Python -O desktop regression CI step. Execution and Aikido rescan pending; not locally verified.

## v0.14.0-dev access and confirmation pass · 15 December 2026

On an arm64 Mac, the Python 3.13.18 no-skip runner passed 103 tests, including the SDK-independent native integrity test. Both dashboard syntax checks, five shell syntax checks, compileall, Python -O desktop checks and the two-cycle rehearsal passed. The earlier 101-test revision also passed Python 3.10 and an IP-only macOS bundle build, ad-hoc signature validation and frozen self-test. pip-audit found no known advisories among the 12 resolved Python build and browser-test packages checked at this point. This does not cover native system libraries or browser binaries.

Local Chromium launch was denied by the macOS process sandbox. Hosted Chromium, Safari, native SDK hardware, real LAN/QLab operation and external scanner review are separate gates. The changes incorporate work previously tested on branches #6 and #7. No physical or release approval is implied.

## v0.14.0-dev overview pass · 15 December 2026

107 regression tests passed on Python 3.13.18, including the new scoped alert and stale worker cases. Shared and inline JavaScript, compileall, shell checks, optimised desktop tests and the two-cycle rehearsal passed. In a local in-app browser with simulated signals, all eight cameras' primary controls fit a 1280×720 viewport with two simultaneous failures. Verified Next issue, Details, one of two alerts acknowledged independently, remote login, local lock and read-only transition. Phone layouts were inspected at 390 and 375 CSS pixels. These are synthetic observations. Hardware, user-configured zoom and other browsers require independent verification.

## v0.14.0-dev preflight and incident pass · 15 December 2026

The first hosted Linux run of the scoped-acknowledgement test exposed an unstable fixture. A healthy worker could clear directly injected alerts before the test checked them. The test now uses idle simulated workers for this case. The browser rehearsal still drives failures and recoveries through the real controller using synthetic observations.

All 109 tests passed locally on arm64 macOS with Python 3.10 and 3.13.18. Compileall, three JavaScript syntax checks, five shell syntax checks, eight optimised desktop tests and a two-cycle rehearsal passed. In the in-app browser, verified four preflight findings, disabled show controls while locked, continued alert access, marker creation with two failures and one pending restoration, search, filter and confirmed unlock. Eight manual action rows stayed inside 1280×720. See the pull request for hosted results and longer rehearsal evidence.

### Issue navigation correction

Hosted Chromium on 35869c0 reached the first fault again after an operator inspected a healthy neighbour. The shared dashboard now remembers the last affected camera until it clears. The browser test checks the 2 → 3 → 7 keyboard and button sequence. Refer to the PR checks for the post-fix browser result.

After the correction, 109 tests on each of Python 3.10 and 3.13, the optimised desktop checks, compilation, JavaScript and shell syntax and the short rehearsal passed locally. A separate Node check iterated every nonempty subset of affected cameras for one to eight inputs, visiting healthy cameras between each Next issue action. All 3,586 transitions followed the expected order.
