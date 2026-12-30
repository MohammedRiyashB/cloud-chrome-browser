# Cloud Chrome

Cloud-hosted Google Chrome desktop streamed to Android and Samsung Tizen browsers.

## Samsung TV target
Model UA32T4310BKXXL / UA32T4310. Native display resolution 1366x768 (HD Ready, 32-inch). The cloud desktop defaults to this native resolution.

## TV fixes
- Full Screen / Exit Full Screen toggle in the viewer, using the browser Fullscreen API with a CSS fallback.
- Full-screen mode hides the noVNC status strip and uses the full TV viewport.
- Legacy noVNC 1.0.0 viewer for older Tizen Chromium.
- Touch listeners always register, including on old browsers that misreport touch capability.
- Touch tap maps to click; vertical/horizontal swipes map to remote wheel scrolling.
- The unsupported --disable-gpu-sandbox switch has been removed.
- Chrome requests ANGLE + SwiftShader software graphics, with a CPU fallback for GL/WebGL rendering.

## GPU limitation
Render web-service plans provide CPU/RAM resources and no hardware GPU device for this app. Chrome therefore uses SwiftShader software rendering rather than physical GPU acceleration. This enables supported graphics APIs on CPU but is not equivalent to a hardware GPU.

## Architecture
Google Chrome Stable runs in Linux x86_64 with Xvfb/Fluxbox. x11vnc and websockify bind to loopback. Nginx handles HTTPS, authenticated HTTP and WebSocket streaming. Python login issues signed HttpOnly Secure session cookies.

## Render
Environment: BROWSER_USER, BROWSER_PASSWORD, SCREEN_WIDTH=1366, SCREEN_HEIGHT=768. Health check: /healthz. Free plan sleeps after inactivity and has limited CPU/RAM. A paid plan may be required for sustained smoother streaming. Mount a persistent disk at /config to retain Chrome profile data across restarts.

## Limitations
This is a remote Chrome desktop, not a browser installed on the TV. DRM media, hardware GPU acceleration, Chrome Sync, some extensions and device APIs may be limited. Touch input is translated to mouse/wheel events because VNC itself does not provide native touch events.


## Gesture crash and latency tuning (2026-12-30)
- noVNC 1.7.0 GestureHandler now safely ignores duplicate/stale touchend/touchcancel IDs rather than dereferencing an undefined touch record.
- noVNC defaults: JPEG quality 5, compression level 1, local viewport scaling and quick reconnect. These prioritize lower server CPU and quicker screen updates at some image-quality/bandwidth cost.
- x11vnc no longer disables XDamage. It uses a 10 ms polling wait, faster user-input polling and urgent update deferral.
- Chrome background renderer/timer throttling is disabled for the active remote desktop session.
- Real zero-millisecond latency is not possible: the screen still has to be captured, encoded, transferred over the network and decoded by the client. The Render Free plan has limited CPU and no hardware GPU; a larger paid instance may be needed for materially smoother sustained use.
