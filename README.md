# Cloud Chrome — Direct GeForce NOW Launcher

A lightweight launcher website for Samsung Tizen and other TV browsers.

## What it does
- Displays browser capability checks (MSE, EME, WebRTC, Gamepad API).
- Opens the official GeForce NOW web player directly at https://play.geforcenow.com/mall/.
- Does not proxy, embed, spoof, or relay GeForce NOW.

## What it does not do
A website cannot add DRM/CDM support, hardware decoding, GPU features, browser APIs, or NVIDIA device certification that the TV browser does not have. The checks are informational only; NVIDIA makes the final compatibility decision.

## Runtime
A small Nginx container. No Chromium, FFmpeg, PulseAudio, Xvfb, VNC, Python, or WebSocket media server is installed or started.

## Render
Deploy the Dockerfile as a web service. The service listens on the Render-provided PORT (default 10000).
