# Security

Development build; not production-approved. Remote HTTP is disabled by default, intended only for an isolated trusted show LAN, and does not encrypt credentials, video or session tokens. Never port-forward the application or expose it to the public internet. Do not publish credentials or production configuration in issues. Report security vulnerabilities privately to the repository owner rather than posting exploit details. No public support channel or response SLA has been established.

## Local access

The full dashboard binds to IPv4 loopback. Each server generates a fresh local access token. The launcher delivers it in a URL fragment. The page removes the fragment, keeps the token in tab session storage when available and sends it in an Authorization header for local API calls, including thumbnails. Do not share the private launch link, Terminal output or browser storage. Restarting the server ends access and starts automatic actions disarmed. A restart during a show interrupts monitoring.

Public dashboard HTML and fixed static assets contain no launch secret. A per-response script nonce restricts script execution. Local processes, extensions, the browser profile, the source checkout and the operating-system account are trusted. Secure the monitoring Mac and use a dedicated browser profile. Closing a tab does not revoke copied links.

## Remote access

Keep remote access off unless the show needs it. Use a unique temporary password. Sessions last up to eight hours. Sign out when handing over a device. **Lock remote control** on the local dashboard to revoke every remote operator session and block new sign-ins. A command already dispatched cannot be recalled. A locked listener still serves viewer status and any shared previews. The lock is specific to the current listener. Stop the remote listener to end viewing. To change the password, start a fresh listener. These controls do not block incoming OSC.

LAN HTTP remains unencrypted. The remote worker limit and sign-in rate limit provide bounded handling, with no guarantee of availability under load. The server discloses camera and show names to viewers. Avoid sensitive labels, treat event logs and configuration as private, and review diagnostic ZIPs before sharing.

## Native helper

See [SDK path requirements](ndi_probe/README.md#sdk-path-security). Do not relax permissions, copy private SDK binaries into the repository or run FrameGuard as root to work around a failed build.
