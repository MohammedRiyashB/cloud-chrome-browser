# GeForce NOW Cloud Stream (noVNC-free)

The remote Linux Chromium opens GeForce NOW. A single authenticated WebSocket carries fragmented MP4 (H.264/AAC) desktop video to a Media Source Extensions player and carries keyboard, pointer and gamepad events back to xdotool. There is no VNC server, noVNC client, or VNC protocol.

## Render environment
Required: BROWSER_PASSWORD (strong password). BROWSER_USER defaults to browser.
Optional: SCREEN_WIDTH=1366, SCREEN_HEIGHT=768, VIDEO_BITRATE=3500k.

## Important
This is a software-rendered Linux Chromium desktop. Render Free has no dedicated GPU; encoding is CPU-based and this design adds capture/encode/decode latency. The target TV browser must support WebSocket, MSE fragmented MP4 with H.264/AAC, and autoplay after user interaction. NVIDIA may not support or permit this Linux Chromium environment. No performance or GeForce NOW certification is guaranteed.
