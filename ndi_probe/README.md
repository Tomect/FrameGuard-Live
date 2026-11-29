**AI-generated software:** FrameGuard Live and its native helper were generated using OpenAI ChatGPT under TEC Team direction; verify independently before use.

# WP-00 – native NDI feasibility probe

Native receiver used by FrameGuard Live; the independent scan/monitor modes cannot send OSC. No NDI SDK binaries are included. Requires Apple Silicon, Xcode Command Line Tools (`xcode-select --install`) and the official [NDI SDK](https://ndi.video/for-developers/ndi-sdk/download/). Review its licence before use/distribution. The SDK headers and library were not available in the development environment, so compilation and runtime behaviour are unverified.

From this directory:

```sh
./build.sh
./ndi_probe scan
./ndi_probe monitor 'EXACT SOURCE NAME FROM SCAN' 60 low
```

If necessary set `NDI_SDK_DIR` or `NDI_LIB_PATH` to the actual installed locations. If macOS requests local network permission, grant it for this test. Scan waits five seconds and prints the SDK's source names and URL/address fields (not necessarily IP addresses). Monitor opens a separate receiver for one source, requesting low bandwidth by default. It prints CSV with per-report frame counts, time since last frame and frame dimensions. No frames for the entire run returns exit code 3. To compare bandwidth modes, repeat with `high`. Actual low-bandwidth behaviour is source-dependent.

Test with QLab receiving the same camera, stop/start the phone's NDI transmission without disconnecting Wi-Fi, then disconnect/reconnect Wi-Fi. Observe frame counts and recovery; compare network and CPU load using Activity Monitor. The probe does not measure actual network bitrate or guarantee QLab's reception. It does not auto-reassign sources or implement production state management.

## v0.8 integrity protocol

`./ndi_probe watch "Demo Camera (Phone)" "192.0.2.10:5963" 0 5 1 0.35` enables pixel checks with previews disabled. The final four W-report columns are mean brightness (%), continuously dark duration (s), continuously static duration (s), and mean RGB change (%). A value of -1 denotes unavailable/inactive. The arguments after source and endpoint are preview interval (0 disables), black brightness threshold (-1 disables), freeze change threshold (-1 disables), and continuity gap in seconds. The application evaluates independent failure thresholds from these durations. The existing scan/monitor commands remain unchanged.
