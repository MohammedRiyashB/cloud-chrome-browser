# Cloud Chrome

Cloud Chrome runs Chromium in a Google Colab or Kaggle notebook and streams the browser to a TV through a Render WebSocket relay. GeForce NOW is the default startup page.

## Architecture

- **Kaggle** runs Chromium under Xvfb.
- **Capture** uses Chromium DevTools Protocol (CDP) screencast frames instead of repeatedly taking Playwright screenshots.
- **Render** forwards the newest JPEG frame and drops stale frames when the TV link is slower, preventing a seconds-long video backlog.
- **TV** displays the stream and sends mouse, keyboard, click, wheel and native touch events back to Chromium.
- **Phone controller** connects with the six-digit PIN and exposes a virtual Gamepad API with analog sticks, buttons, a swipeable D-pad and reconnect support.

Video transport is WebSocket JPEG, not WebRTC. A fixed frame rate is not guaranteed.

## Stream profiles

| Profile | Resolution | Capture target | Notes |
|---|---:|---:|---|
| 720p 60 | 1280 × 720 | 60 FPS | Smooth / lower bandwidth |
| 1080p 60 | 1920 × 1080 | 60 FPS | Default balance |
| 720p 120 | 1280 × 720 | 120 FPS | Experimental |
| 1080p 120 | 1920 × 1080 | 120 FPS | Very high load |
| 1080p 30 | 1920 × 1080 | 30 FPS | Higher JPEG quality |
| 1440p 60 | 2560 × 1440 | 60 FPS | High load |
| 4K 30 | 3840 × 2160 | 30 FPS | Extreme CPU / bandwidth use |

These are capture targets, not guaranteed delivered frame rates. Chromium's virtual display, Kaggle CPU limits, page complexity, Render relay, home internet and TV decoding determine the real result. 120 FPS is experimental and may run below 60 FPS. Internet round-trip time also remains.

## Render configuration

Configure these environment variables on the Render service:

- `BROWSER_PASSWORD`: password used to sign in on the TV.
- `RELAY_SECRET`: shared secret used by the Kaggle agent.

Render supplies `PORT` automatically. Deploy the Docker service from this repository's `Dockerfile`.

## Fresh Kaggle notebook

Use the fresh-notebook setup cell supplied in ChatGPT. It downloads the current `main` source ZIP, installs requirements, Xvfb, Chromium and Playwright system dependencies, then starts `kaggle_agent.py`.

Set `RENDER_URL` to the Render service URL and `RELAY_SECRET` to the same secret configured on Render. Keep the cell running while using the TV.

## Phone controller

1. Open the TV site and sign in with `BROWSER_PASSWORD`.
2. Copy the six-digit PIN shown on the TV.
3. Open `https://YOUR-RENDER-HOST/controller` on the phone and enter the PIN.
4. Drag the analog sticks; swipe across the D-pad to change direction without lifting.
5. A restarted TV session generates a new PIN.

The virtual gamepad is software-emulated. Some sites require a physical USB/Bluetooth controller or native browser/OS APIs and may not accept it.

## GPU and GeForce NOW compatibility

The notebook does not gain extra RAM or GPU power from a browser flag. The code checks for an NVIDIA GPU or a DRM render device and logs the detected renderer and browser media codecs. In Colab, select **Runtime > Change runtime type > T4 GPU** when available, then confirm that `nvidia-smi` detects it. GPU availability depends on the account's current Colab quota.

When no GPU device is exposed, Chromium uses the CPU-based SwiftShader renderer. It can be adequate for ordinary browsing but is not equivalent to a gaming GPU and cannot guarantee game-stream decoding or smooth 3D rendering. The optional `ALLOW_UNSAFE_SWIFTSHADER=1` setting opts into Chromium's explicitly unsafe software-WebGL mode; leave it off for normal browsing unless you understand the security trade-off.

NVIDIA's current requirements list browser playback for Chrome on Windows, macOS and ChromeOS. Its Linux section specifies the native app and a compatible GPU/video-codec stack, not a Linux Chrome browser. Therefore GeForce NOW inside a Colab Linux browser is experimental and may reach the game menu but still show a black game stream. RAM tuning cannot fix missing hardware video decoding or unsupported client platforms.

Start with 720p60 for notebook-based streaming. These are capture targets, not guaranteed delivered FPS. Colab sessions and free cloud services are temporary and resource-limited.
