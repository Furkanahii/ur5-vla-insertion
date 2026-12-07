#!/bin/bash
set -euo pipefail
run="/explorer/sessions/$EXPLORER_JOB"
mkdir -p "$run/x11"
LD_LIBRARY_PATH=/explorer/bin/lib /explorer/bin/Xvnc :77 -geometry 1280x800 -depth 24 -fp built-ins -SecurityTypes VncAuth -PasswordFile "$run/vnc-auth" -rfbport 5977 -AlwaysShared -nolisten tcp -auth "$run/Xauthority" > "$run/vnc.log" 2>&1 &
vnc_pid=$!
trap 'kill "$vnc_pid" 2>/dev/null || true' EXIT
for attempt in {1..20}; do
    if ! kill -0 "$vnc_pid" 2>/dev/null; then cat "$run/vnc.log"; exit 1; fi
    [[ -S /tmp/.X11-unix/X77 ]] && break
    sleep 1
done
/workspace/isaaclab/isaaclab.sh -p /explorer/explore_ur5.py --enable_cameras --livestream 0 --output "$run" --kit_args="--/app/window/width=1280 --/app/window/height=800"
