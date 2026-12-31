# WebRTC touchscreen gamepad transport

## Data path

- The phone connects to `/controller/ws` and authenticates with the TV pairing PIN.
- The phone creates a reliable WebRTC data channel named `gamepad`.
- SDP offer/answer signalling travels through the authenticated Render relay:
  phone `/controller/ws` -> Render `/agent` -> Colab aiortc peer, and back.
- Gamepad state packets travel directly over the WebRTC data channel when ICE succeeds.
- The existing authenticated WebSocket gamepad path remains active as an automatic fallback.

## Colab installation

Install the regular project requirements, then install `requirements-webrtc.txt` before starting `kaggle_agent.py`.

## Controller injection

The agent sends the same normalized 4-axis / 17-button packet to the existing browser session. The session prefers the Linux `uinput` Xbox 360-compatible device when the kernel exposes writable `/dev/uinput`; otherwise it retains the existing Chromium Gamepad API fallback.

## Network limitations

This build uses public STUN servers for direct ICE connectivity. STUN does not guarantee a direct path through every carrier-grade or symmetric NAT. When WebRTC ICE fails, touchscreen input continues over the existing WSS relay path. A TURN server with authenticated credentials is required for networks where direct ICE cannot establish; no TURN service or credentials are provisioned by this change.

WebRTC only changes the phone-to-agent input transport. It does not increase ISP bandwidth, guarantee an input latency target, or prove GeForce NOW game acceptance. Validate with the live TV session and an actual game.
