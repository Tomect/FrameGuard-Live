#!/bin/bash
cd "$(dirname "$0")" || exit 1
printf '%s\n' 'FrameGuard Live — optional trusted-LAN dashboard' 'HTTP is unencrypted. Do not use on public Wi-Fi or expose to the internet.' 'Stop any running watchdog first.'
read -r -p 'IPv4 address of this Mac on the show network: ' ip
if [[ -z "$ip" ]]; then echo 'No address entered; exiting.'; exit 1; fi
args=(--remote-ip "$ip")
read -r -p 'Enable password-authenticated remote control? [y/N] ' control
if [[ "$control" =~ ^[Yy]$ ]]; then args+=(--remote-control); fi
read -r -p 'Share enabled camera previews with all LAN viewers? [y/N] ' previews
if [[ "$previews" =~ ^[Yy]$ ]]; then args+=(--remote-previews); fi
exec ./Launch\ FrameGuard\ Live.command "${args[@]}"
