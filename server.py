import asyncio
import hmac
import json
import os
import re
import shutil
import subprocess
from urllib.parse import quote_plus, urlsplit

from fastapi import FastAPI
from fastapi.responses import FileResponse, JSONResponse
from playwright.async_api import async_playwright
from virtual_gamepad import create_virtual_gamepad
from virtual_gamepad import create_virtual_gamepad

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PASSWORD = os.getenv("BROWSER_PASSWORD", "")
# Conservative defaults for Render's 512 MB instance. All can be raised via env vars.
WIDTH = max(640, min(3840, int(os.getenv("BROWSER_WIDTH", "1280"))))
HEIGHT = max(360, min(2160, int(os.getenv("BROWSER_HEIGHT", "720"))))
FPS = max(5, min(120, int(os.getenv("STREAM_FPS", "60"))))

# FPS values are capture targets. Chromium emits compositor frames when it can;
# Kaggle CPU, network throughput and TV decoding determine delivered FPS.
STREAM_PROFILES = {
    "720p30":   (1280, 720, 30),
    "720p60":   (1280, 720, 60),
    "720p120":  (1280, 720, 120),
    "1080p30":  (1920, 1080, 30),
    "1080p60":  (1920, 1080, 60),
    "1080p120": (1920, 1080, 120),
    "1440p60":  (2560, 1440, 60),
    "4k30":     (3840, 2160, 30),
}

def configure_stream_profile(name):
    global WIDTH, HEIGHT, FPS
    profile = str(name or "720p60").lower()
    if profile not in STREAM_PROFILES:
        profile = "1080p60"
    WIDTH, HEIGHT, FPS = STREAM_PROFILES[profile]
    return {"profile": profile, "width": WIDTH, "height": HEIGHT, "fps": FPS}
ENABLE_AUDIO = os.getenv("ENABLE_AUDIO", "1").strip().lower() in ("1", "true", "yes", "on")
TURN_URL = os.getenv("TURN_URL", "").strip()
TURN_USER = os.getenv("TURN_USERNAME", "").strip()
TURN_SECRET = os.getenv("TURN_CREDENTIAL", "").strip()

GAMEPAD_SCRIPT = r"""
(() => {
 const state = {
  connected:false,
  axes:[0,0,0,0],
  buttons:Array(17).fill(0),
  timestamp:0,
  gamepad:null
 };

 const makeButton = () => ({value:0,pressed:false,touched:false});
 state.gamepad = {
  id:"Xbox 360 Controller (XInput STANDARD GAMEPAD)",
  index:0,
  connected:false,
  mapping:"standard",
  timestamp:0,
  axes:[0,0,0,0],
  buttons:Array.from({length:17},makeButton),
  vibrationActuator:undefined,
  hapticActuators:[]
 };

 // Keep the same Gamepad and GamepadButton objects for the whole connection.
 // Games can retain these references between navigator.getGamepads() polls.
 const refresh = () => {
  const pad=state.gamepad;
  pad.connected=state.connected;
  pad.timestamp=state.timestamp;
  for(let i=0;i<4;i++){
   const value=Number(state.axes[i] ?? 0);
   pad.axes[i]=Number.isFinite(value)?Math.max(-1,Math.min(1,value)):0;
  }
  for(let i=0;i<17;i++){
   const value=Number(state.buttons[i] ?? 0);
   const safe=Number.isFinite(value)?Math.max(0,Math.min(1,value)):0;
   pad.buttons[i].value=safe;
   pad.buttons[i].pressed=safe>0.5;
   pad.buttons[i].touched=safe>0;
  }
 };

 const getPads = () => {
  refresh();
  const pads=[];
  if(state.connected) pads[0]=state.gamepad;
  return pads;
 };

 try {
  const installGamepadGetter = name => {
   try {
    Object.defineProperty(navigator,name,{
     configurable:true,
     enumerable:true,
     value:getPads
    });
   } catch(e) {
    console.warn("[Cloud Chrome] "+name+" override failed",e);
   }
  };
  installGamepadGetter("getGamepads");
  // Older Chromium game integrations may still probe the prefixed alias.
  installGamepadGetter("webkitGetGamepads");
 } catch(e) {
  console.warn("[Cloud Chrome] Gamepad API override failed",e);
 }

 window.__cloudSetGamepad = packet => {
  const was=state.connected;
  state.connected=!!packet.connected;
  state.axes=Array.isArray(packet.axes)?packet.axes.slice(0,4):[0,0,0,0];
  state.buttons=Array.isArray(packet.buttons)?packet.buttons.slice(0,17):Array(17).fill(0);
  state.timestamp=performance.now();
  refresh();

  if(state.connected&&!was){
   const event=new Event("gamepadconnected");
   Object.defineProperty(event,"gamepad",{value:state.gamepad});
   window.dispatchEvent(event);
  } else if(!state.connected&&was){
   const event=new Event("gamepaddisconnected");
   Object.defineProperty(event,"gamepad",{value:state.gamepad});
   window.dispatchEvent(event);
  }
 };

 refresh();
 window.__cloudGamepadStatus=()=>({
  connected:state.connected,
  id:state.gamepad.id,
  mapping:state.gamepad.mapping,
  axes:state.gamepad.axes.slice(),
  buttons:state.gamepad.buttons.length
 });
})();"""

def get_ice_servers():
    servers = [RTCIceServer(urls="stun:stun.l.google.com:19302")]
    if TURN_URL and TURN_USER and TURN_SECRET:
        urls = [item.strip() for item in TURN_URL.split(",") if item.strip()]
        if urls:
            servers.append(RTCIceServer(urls=urls, username=TURN_USER, credential=TURN_SECRET))
    return servers

def public_ice_servers():
    result = [{"urls":"stun:stun.l.google.com:19302"}]
    if TURN_URL and TURN_USER and TURN_SECRET:
        result.append({
            "urls":[item.strip() for item in TURN_URL.split(",") if item.strip()],
            "username":TURN_USER,
            "credential":TURN_SECRET
        })
    return result

def pulse_env():
    env = os.environ.copy()
    env["PULSE_ALLOW_RUNNING_AS_ROOT"] = "1"
    env["PULSE_SERVER"] = "unix:/run/pulse/native"
    return env

async def start_audio():
    if not shutil.which("pulseaudio") or not shutil.which("pactl") or not shutil.which("parec"):
        return False
    env = pulse_env()
    os.makedirs("/run/pulse", exist_ok=True)
    try:
        subprocess.run(
            ["pulseaudio","--system","--daemonize=yes","--disallow-exit","--exit-idle-time=-1","--log-target=stderr"],
            env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=8, check=False
        )
        info = subprocess.run(["pactl","info"],env=env,capture_output=True,text=True,timeout=5)
        if info.returncode != 0:
            return False
        sinks = subprocess.run(["pactl","list","short","sinks"],env=env,capture_output=True,text=True,timeout=5).stdout
        if "cloudsink" not in sinks:
            subprocess.run(
                ["pactl","load-module","module-null-sink","sink_name=cloudsink","sink_properties=device.description=CloudChromeAudio"],
                env=env,capture_output=True,text=True,timeout=5,check=False
            )
        subprocess.run(["pactl","set-default-sink","cloudsink"],env=env,capture_output=True,text=True,timeout=5,check=False)
        sinks = subprocess.run(["pactl","list","short","sinks"],env=env,capture_output=True,text=True,timeout=5).stdout
        return "cloudsink" in sinks
    except Exception as exc:
        print("[audio] unavailable:",str(exc)[:180],flush=True)
        return False

class BrowserSession:
    def __init__(self):
        self.lock = asyncio.Lock()
        self.playwright = None
        self.browser = None
        self.context = None
        self.current = None
        self.started = False
        self.audio_enabled = False
        self.zoom = 1.0
        self.display_process = None
        self.display_name = None
        self.diag_frame_count = 0
        self.navigation_started = False
        self.navigation_task = None
        self.native_gamepad = None
        self.touch_cdp = None
        self.touch_page = None
        self.gamepad_packet = {
            "connected": False,
            "axes": [0, 0, 0, 0],
            "buttons": [0] * 17,
        }

    def _schedule_gamepad_sync(self, frame):
        try:
            asyncio.get_running_loop().create_task(self._apply_gamepad_frame(frame))
        except RuntimeError:
            pass

    async def _apply_gamepad_frame(self, frame):
        packet = {
            "connected": bool(self.gamepad_packet.get("connected")),
            "axes": list(self.gamepad_packet.get("axes", [])),
            "buttons": list(self.gamepad_packet.get("buttons", [])),
        }
        try:
            await frame.evaluate(
                "(p)=>{if(window.__cloudSetGamepad)window.__cloudSetGamepad(p)}",
                packet,
            )
        except Exception:
            # A frame can detach while GeForce NOW replaces an embedded player.
            pass

    async def _apply_gamepad_page(self, page):
        # Update the top page and every embedded player frame concurrently.
        # Serial Playwright evaluations across several cross-origin frames can
        # queue controller packets for seconds and make the sticks feel frozen.
        frames = list(page.frames)
        if not frames:
            return
        await asyncio.gather(
            *(self._apply_gamepad_frame(frame) for frame in frames),
            return_exceptions=True,
        )

    async def _cleanup_unlocked(self):
        if self.navigation_task and not self.navigation_task.done():
            self.navigation_task.cancel()
            await asyncio.gather(self.navigation_task, return_exceptions=True)
        if self.touch_cdp is not None:
            try:
                await self.touch_cdp.send("Input.dispatchTouchEvent", {
                    "type": "touchCancel", "touchPoints": []
                })
                await self.touch_cdp.detach()
            except Exception:
                pass
        self.touch_cdp = None
        self.touch_page = None
        context_closed = False
        if self.context:
            try:
                await self.context.close()
                context_closed = True
            except Exception:
                pass
        if self.browser and not context_closed:
            try:
                await self.browser.close()
            except Exception:
                pass
        try:
            if self.playwright:
                await self.playwright.stop()
        except Exception:
            pass
        process = self.display_process
        if process is not None and process.returncode is None:
            try:
                process.terminate()
                await asyncio.wait_for(process.wait(), timeout=3)
            except asyncio.TimeoutError:
                try:
                    process.kill()
                except ProcessLookupError:
                    pass
                try:
                    await process.wait()
                except Exception:
                    pass
            except ProcessLookupError:
                pass
        if self.native_gamepad is not None:
            try:
                self.native_gamepad.close()
            except Exception as exc:
                print("[gamepad] native device cleanup:", str(exc)[:160], flush=True)
            self.native_gamepad = None
        self.display_process = None
        self.display_name = None
        self.started = False
        self.navigation_started = False
        self.navigation_task = None
        self.browser = self.context = self.current = self.playwright = None
        self.audio_enabled = False
        self.zoom = 1.0

    async def start(self):
        async with self.lock:
            if self.started:
                return
            try:
                # Prefer an explicitly configured browser, then a system browser,
                # and finally the Chromium binary installed by Playwright itself.
                self.playwright = await async_playwright().start()
                executable = (
                    os.getenv("CHROMIUM_PATH")
                    or shutil.which("chromium")
                    or shutil.which("chromium-browser")
                    or self.playwright.chromium.executable_path
                )
                if not os.path.isfile(executable):
                    await self.playwright.stop()
                    self.playwright = None
                    raise RuntimeError(f"Chromium executable not found: {executable}")
                # H.264-only streaming captures Xvfb directly with FFmpeg x11grab.
                capture_preference = os.getenv("CAPTURE_MODE", "x11grab").strip().lower()
                if capture_preference not in ("display", "x11", "x11grab"):
                    raise RuntimeError("H.264-only mode requires CAPTURE_MODE=x11grab; JPEG/CDP capture is disabled.")
                requested_headless = os.getenv("BROWSER_HEADLESS", "1").strip().lower() in ("1", "true", "yes", "on")
                browser_headless = False
                if requested_headless:
                    print("[display] overriding BROWSER_HEADLESS=1 because direct X11 capture requires Xvfb.", flush=True)
                if not shutil.which("Xvfb"):
                    raise RuntimeError("Xvfb is not installed; direct X11 H.264 capture cannot start.")
                display_num = 100 + (os.getpid() % 500)
                self.display_name = f":{display_num}"
                self.display_process = await asyncio.create_subprocess_exec(
                    "Xvfb", self.display_name, "-screen", "0",
                    str(WIDTH)+"x"+str(HEIGHT)+"x24",
                    "-ac", "+extension", "RANDR",
                    stdout=subprocess.DEVNULL, stderr=subprocess.PIPE
                )
                display_socket = f"/tmp/.X11-unix/X{display_num}"
                display_deadline = asyncio.get_running_loop().time() + 10
                while not os.path.exists(display_socket):
                    if self.display_process.returncode is not None:
                        error = await self.display_process.stderr.read()
                        raise RuntimeError("Xvfb failed: " + error.decode(errors="replace")[:300])
                    if asyncio.get_running_loop().time() >= display_deadline:
                        raise RuntimeError("Xvfb display socket did not become ready within 10 seconds.")
                    await asyncio.sleep(0.1)
                if self.native_gamepad is None:
                    self.native_gamepad, gamepad_reason = create_virtual_gamepad()
                    if self.native_gamepad is not None:
                        print("[gamepad] backend: native Linux uinput Xbox 360-compatible controller", flush=True)
                    else:
                        print("[gamepad] backend: browser Gamepad API fallback; " + gamepad_reason, flush=True)
                # PulseAudio is optional; ENABLE_AUDIO defaults to on and can be set to 0 to skip capture.
                self.audio_enabled = await start_audio() if ENABLE_AUDIO else False
                env = os.environ.copy()
                if self.display_name:
                    env["DISPLAY"] = self.display_name
                else:
                    env.pop("DISPLAY", None)
                if self.audio_enabled:
                    env.update(pulse_env())
                    if self.display_name:
                        env["DISPLAY"] = self.display_name

                # Only enable the hardware path when a real device is visible to Colab.
                gpu_detail = ""
                try:
                    probe = subprocess.run(
                        ["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader"],
                        capture_output=True, text=True, timeout=5, check=False
                    )
                    if probe.returncode == 0:
                        gpu_detail = probe.stdout.strip().replace("\n", "; ")
                except Exception:
                    pass
                has_render_node = os.path.exists("/dev/dri/renderD128")
                nvenc_device = os.path.exists("/dev/nvidia0")
                nvidia_egl_vendor_file = os.getenv(
                    "NVIDIA_EGL_VENDOR_FILE",
                    "/usr/share/glvnd/egl_vendor.d/10_nvidia.json"
                )
                nvidia_egl_available = nvenc_device and os.path.isfile(nvidia_egl_vendor_file)
                force_nvidia_egl = os.getenv("FORCE_NVIDIA_EGL", "1").strip().lower() in ("1", "true", "yes", "on")
                explicit_drm_gpu = has_render_node and os.getenv("ENABLE_HARDWARE_GPU", "0").strip().lower() in ("1", "true", "yes", "on")
                # Colab T4 exposes NVIDIA EGL even when its container has no /dev/dri/renderD128.
                # Prefer that real NVIDIA EGL path instead of incorrectly forcing SwiftShader.
                hardware_gpu = nvidia_egl_available and (force_nvidia_egl or explicit_drm_gpu)
                if hardware_gpu:
                    env["__EGL_VENDOR_LIBRARY_FILENAMES"] = nvidia_egl_vendor_file
                    env["__GLX_VENDOR_LIBRARY_NAME"] = "nvidia"
                    env.pop("LIBGL_ALWAYS_SOFTWARE", None)
                print(
                    "[GPU] Chromium renderer: " + (
                        "FORCED NVIDIA EGL (renderer verification follows)" if hardware_gpu
                        else "software fallback (NVIDIA EGL device/vendor config unavailable)"
                    ) +
                    "; NVIDIA device: " + ("present" if nvenc_device else "not detected") +
                    "; DRM render node: " + ("present" if has_render_node else "absent") +
                    "; NVENC device: " + ("present" if nvenc_device else "not detected"),
                    flush=True
                )

                cache_dir = os.getenv(
                    "BROWSER_CACHE_DIR",
                    "/content/.cloud-chrome-cache" if os.path.isdir("/content") else "/tmp/cloud-chrome-cache"
                )
                os.makedirs(cache_dir, exist_ok=True)
                geforce_now_url = "https://play.geforcenow.com/"
                configured_start_url = os.getenv("START_URL", "").strip()
                start_url = geforce_now_url
                if configured_start_url:
                    parsed_start_url = urlsplit(configured_start_url)
                    if parsed_start_url.scheme == "https" and parsed_start_url.hostname == "play.geforcenow.com":
                        start_url = configured_start_url
                    else:
                        print("[browser] ignoring non-GeForce NOW START_URL; locked to GeForce NOW", flush=True)

                args = [
                    "--disable-dev-shm-usage","--no-first-run",
                    "--no-default-browser-check","--disable-background-networking",
                    "--disable-background-timer-throttling","--disable-renderer-backgrounding",
                    "--disable-backgrounding-occluded-windows","--disable-extensions",
                    "--disable-sync","--disable-default-apps","--disable-popup-blocking",
                    "--disable-component-update","--disable-breakpad","--disable-crash-reporter",
                    "--disable-domain-reliability",
                    "--autoplay-policy=no-user-gesture-required","--enable-webgl",
                    "--password-store=basic","--disable-infobars","--noerrdialogs",
                    # Playwright app-window mode. The persistent context below
                    # owns this chromeless window; do not create a second normal tab.
                    "--app=data:text/html,","--kiosk","--start-fullscreen",
                    "--start-maximized",
                    "--window-size="+str(WIDTH)+","+str(HEIGHT),
                    "--disk-cache-dir="+cache_dir,
                    "--disk-cache-size=268435456",
                    "--media-cache-size=67108864",
                    "--renderer-process-limit=4"
                ]
                # Chromium's sandbox works for non-root processes. Notebook runtimes
                # commonly run as root, where Chromium refuses to start with its
                # sandbox enabled; keep the exception explicit and visible.
                if getattr(os, "geteuid", lambda: 1)() == 0:
                    args.insert(0, "--no-sandbox")
                    print(
                        "[security] Chromium sandbox disabled because the agent runs as root.",
                        flush=True,
                    )
                else:
                    print("[security] Chromium sandbox remains enabled for non-root execution.", flush=True)
                if hardware_gpu:
                    args += [
                        "--use-gl=egl",
                        "--use-angle=gl",
                        "--ignore-gpu-blocklist",
                        "--enable-gpu-rasterization",
                        "--enable-gpu-compositing",
                        "--enable-accelerated-2d-canvas",
                        "--enable-zero-copy",
                        "--disable-software-rasterizer"
                    ]
                else:
                    args += ["--use-gl=angle", "--use-angle=swiftshader"]
                    # This opt-in weakens Chromium's WebGL security boundary. Keep it
                    # disabled unless the user explicitly enables it for a trusted test.
                    if os.getenv("ALLOW_UNSAFE_SWIFTSHADER", "0").strip() == "1":
                        args += ["--use-angle=swiftshader-webgl", "--enable-unsafe-swiftshader"]
                # Chromium --app windows must be launched as the persistent
                # Playwright context. browser.new_context() creates a separate
                # regular Chrome window with tabs and an address bar.
                profile_dir = os.getenv(
                    "BROWSER_PROFILE_DIR",
                    cache_dir.rstrip(os.sep) + "-profile"
                )
                os.makedirs(profile_dir, exist_ok=True)

                browser_version = "131.0.0.0"
                try:
                    version_probe = subprocess.run(
                        [executable, "--version"],
                        capture_output=True, text=True, timeout=5, check=False
                    )
                    version_text = (version_probe.stdout or "") + " " + (version_probe.stderr or "")
                    version_match = re.search(r"(\d+\.\d+\.\d+\.\d+)", version_text)
                    if version_match:
                        browser_version = version_match.group(1)
                except (OSError, subprocess.TimeoutExpired):
                    print("[browser] could not read Chromium version; using compatibility UA", flush=True)

                desktop_ua = (
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    f"Chrome/{browser_version} Safari/537.36"
                )

                self.context = await self.playwright.chromium.launch_persistent_context(
                    profile_dir,
                    executable_path=executable,
                    headless=browser_headless,
                    args=args,
                    env=env,
                    viewport={"width":WIDTH,"height":HEIGHT},
                    device_scale_factor=1,
                    accept_downloads=True,
                    user_agent=desktop_ua,
                    locale="en-US",
                    is_mobile=False,
                    has_touch=False
                )
                self.browser = self.context.browser
                if self.browser is None:
                    raise RuntimeError("Chromium persistent app context did not expose its browser connection.")
                await self.context.add_init_script(script="""
                    Object.defineProperty(navigator, "platform", {
                        configurable: true, get: () => "Win32"
                    });
                    Object.defineProperty(navigator, "vendor", {
                        configurable: true, get: () => "Google Inc."
                    });
                """)
                await self.context.add_init_script(script=GAMEPAD_SCRIPT)
                self.context.on("page",self._page_opened)
                existing_pages = self.context.pages
                if not existing_pages:
                    raise RuntimeError("Chromium did not create its chromeless app page; refusing to open a normal Chrome window.")
                self.current = existing_pages[0]
                self._page_opened(self.current)
                print("[browser] opening GeForce NOW chromeless app window:", start_url, flush=True)
                try:
                    await self.current.goto(start_url, wait_until="domcontentloaded", timeout=60000)
                except Exception as exc:
                    print("[browser] GeForce NOW navigation did not finish:", str(exc)[:220], flush=True)
                    # Never replace the requested GFN page with about:blank on a
                    # timeout. If navigation did not commit, retry the same URL with
                    # the lighter "commit" condition and keep the browser on GFN.
                    try:
                        if not self.current.is_closed() and self.current.url != start_url:
                            await self.current.goto(start_url, wait_until="commit", timeout=30000)
                    except Exception as retry_exc:
                        print("[browser] GeForce NOW navigation retry failed; keeping current page:",
                              str(retry_exc)[:180], flush=True)
                # Native headless Chromium has no operating-system window to fullscreen.
                if not browser_headless:
                    try:
                        browser_cdp = await self.browser.new_browser_cdp_session()
                        try:
                            window_info = await browser_cdp.send("Browser.getWindowForTarget")
                            await browser_cdp.send("Browser.setWindowBounds", {
                                "windowId": window_info["windowId"],
                                "bounds": {"windowState": "fullscreen"}
                            })
                        finally:
                            await browser_cdp.detach()
                        await self.current.bring_to_front()
                        print("[browser] fullscreen kiosk window enforced", flush=True)
                    except Exception as fullscreen_exc:
                        print("[browser] CDP fullscreen fallback unavailable:", str(fullscreen_exc)[:180], flush=True)
                await self._log_browser_capabilities(self.current)
                self.started = True
                # A phone can pair while Chromium is still starting. Replay the
                # latest queued controller state as soon as the page is ready.
                await self._apply_gamepad_page(self.current)

            except BaseException:
                await self._cleanup_unlocked()
                raise

    def _attach_page_diagnostics(self, page):
        def on_console(message):
            if message.type == "error" or "[CC_DIAG]" in message.text:
                print(f"[browser:{message.type}] {message.text[:320]}", flush=True)
        def on_page_error(error):
            print("[browser:pageerror]", str(error)[:320], flush=True)
        def on_request_failed(request):
            url = request.url.lower()
            if any(token in url for token in ("geforcenow", "nvidia", "webrtc", "media", "widevine")):
                print("[browser:request-failed]", url[:220], request.failure, flush=True)
        page.on("console", on_console)
        page.on("pageerror", on_page_error)
        page.on("requestfailed", on_request_failed)

    async def _log_browser_capabilities(self, page):
        try:
            info = await page.evaluate("""() => {
                const canvas = document.createElement('canvas');
                const gl = canvas.getContext('webgl2') || canvas.getContext('webgl');
                let renderer = 'unavailable', vendor = 'unavailable';
                if (gl) {
                    const ext = gl.getExtension('WEBGL_debug_renderer_info');
                    if (ext) {
                        renderer = gl.getParameter(ext.UNMASKED_RENDERER_WEBGL);
                        vendor = gl.getParameter(ext.UNMASKED_VENDOR_WEBGL);
                    }
                    const lose = gl.getExtension('WEBGL_lose_context');
                    if (lose) lose.loseContext();
                }
                const video = document.createElement('video');
                let codecs = [];
                try {
                    codecs = (window.RTCRtpReceiver && RTCRtpReceiver.getCapabilities('video') ?
                        RTCRtpReceiver.getCapabilities('video').codecs : [])
                        .map(x => x.mimeType + (x.sdpFmtpLine ? ';' + x.sdpFmtpLine : ''));
                } catch (_) {}
                return {
                    platform: navigator.platform,
                    cores: navigator.hardwareConcurrency || null,
                    memoryHintGB: navigator.deviceMemory || null,
                    webgl: !!gl, renderer, vendor,
                    h264: video.canPlayType('video/mp4; codecs="avc1.42E01E"'),
                    vp9: video.canPlayType('video/webm; codecs="vp9"'),
                    av1: video.canPlayType('video/mp4; codecs="av01.0.05M.08"'),
                    webrtcVideoCodecs: codecs.slice(0, 12)
                };
            }""")
            print("[browser] media/GPU capabilities: " + json.dumps(info, ensure_ascii=False), flush=True)
        except Exception as exc:
            print("[browser] capability probe failed:", str(exc)[:220], flush=True)

    def _page_opened(self,page):
        self.current = page
        self._attach_page_diagnostics(page)
        # GeForce NOW may create or navigate nested frames for its web player.
        # Restore the latest virtual controller state whenever a frame reloads.
        page.on("framenavigated", self._schedule_gamepad_sync)
        page.on("domcontentloaded", lambda: self._schedule_gamepad_sync(page.main_frame))
        for frame in list(page.frames):
            self._schedule_gamepad_sync(frame)

    @property
    def page(self):
        if self.current is not None and not self.current.is_closed():
            return self.current
        if self.context and self.context.pages:
            self.current = self.context.pages[-1]
            return self.current
        return None

    async def start_screencast(self):
        page = self.page
        if not page or page.is_closed() or not self.context:
            return False
        if self.stream_cdp is not None and self.stream_page is page:
            return True
        await self.stop_screencast()
        cdp = await self.context.new_cdp_session(page)
        queue = asyncio.Queue(maxsize=1)
        loop = asyncio.get_running_loop()

        def on_frame(event):
            # Keep only the newest frame; never build a seconds-long backlog.
            self.diag_frame_count += 1
            if self.diag_frame_count <= 3:
                print(
                    "[capture] CDP frame", self.diag_frame_count,
                    "base64_chars=", len(event.get("data", "")),
                    "metadata=", json.dumps(event.get("metadata", {})),
                    flush=True
                )
            if queue.full():
                try:
                    queue.get_nowait()
                except asyncio.QueueEmpty:
                    pass
            try:
                queue.put_nowait(event.get("data", ""))
            except asyncio.QueueFull:
                pass

            async def acknowledge():
                try:
                    await cdp.send("Page.screencastFrameAck", {"sessionId": event["sessionId"]})
                except Exception:
                    pass

            loop.create_task(acknowledge())

        cdp.on("Page.screencastFrame", on_frame)
        self.stream_cdp = cdp
        self.stream_page = page
        self.stream_queue = queue
        await cdp.send("Page.enable")
        # A 120 FPS target is experimental; virtual displays may top out near 60.
        every_nth = max(1, round(60 / max(1, FPS)))
        await cdp.send("Page.startScreencast", {
            "format": "jpeg",
            "quality": QUALITY,
            "maxWidth": WIDTH,
            "maxHeight": HEIGHT,
            "everyNthFrame": every_nth,
        })
        return True

    async def next_screencast_frame(self):
        if self.stream_queue is None:
            return None
        return await self.stream_queue.get()

    async def stop_screencast(self):
        cdp = self.stream_cdp
        self.stream_cdp = None
        self.stream_page = None
        self.stream_queue = None
        if cdp is not None:
            try:
                await cdp.send("Page.stopScreencast")
            except Exception:
                pass
            try:
                await cdp.detach()
            except Exception:
                pass

    async def tabs(self):
        result = []
        if not self.context:
            return result
        for index,page in enumerate(self.context.pages):
            try:
                title = await page.title()
            except Exception:
                title = "New tab"
            result.append({
                "index":index,"title":(title or page.url or "New tab")[:38],
                "url":page.url,"active":page == self.page
            })
        return result

    async def command(self,message):
        kind = message.get("command","")
        if kind == "gamepad":
            try:
                packet = {
                    "connected":bool(message.get("connected")),
                    "axes":[max(-1,min(1,float(v))) for v in message.get("axes",[])[:8]],
                    "buttons":[max(0,min(1,float(v))) for v in message.get("buttons",[])[:32]]
                }
                self.gamepad_packet = packet
                page = self.page
                if not self.started or not page:
                    return {"ok":True,"pending":True,"input":"gamepad"}
                await self._apply_gamepad_page(page)
                return {"ok":True,"input":"gamepad"}
            except Exception as exc:
                return {"ok":False,"error":str(exc)[:180]}

        if not self.started or not self.page:
            return {"ok":False,"error":"Browser is not ready."}
        page = self.page
        try:
            if kind == "navigate":
                raw = str(message.get("url","")).strip()
                if not raw:
                    return {"ok":False,"error":"Enter an address or search term."}
                parsed = urlsplit(raw)
                if not parsed.scheme:
                    host = raw.split("/",1)[0]
                    if "." in host or host.lower() == "localhost":
                        raw = "https://"+raw
                    else:
                        raw = "https://html.duckduckgo.com/html/?q="+quote_plus(raw)
                if urlsplit(raw).scheme not in ("http","https"):
                    return {"ok":False,"error":"Only HTTP and HTTPS addresses are supported."}
                await page.goto(raw,wait_until="domcontentloaded",timeout=35000)
            elif kind == "back":
                await page.go_back(wait_until="domcontentloaded",timeout=12000)
            elif kind == "forward":
                await page.go_forward(wait_until="domcontentloaded",timeout=12000)
            elif kind == "reload":
                await page.reload(wait_until="domcontentloaded",timeout=25000)
            elif kind == "newtab":
                if len(self.context.pages) >= 2:
                    return {"ok":False,"error":"Maximum 2 tabs on the low-memory server."}
                self.current = await self.context.new_page()
            elif kind == "switchtab":
                index = int(message.get("index",0))
                pages = self.context.pages
                if 0 <= index < len(pages):
                    self.current = pages[index]
            elif kind == "closetab":
                pages = self.context.pages
                if len(pages) > 1:
                    index = pages.index(page)
                    await page.close()
                    remaining = self.context.pages
                    self.current = remaining[min(index,len(remaining)-1)]
                else:
                    await page.goto("about:blank")
            elif kind == "touch":
                x = max(0, min(WIDTH - 1, float(message.get("x", 0)) * WIDTH))
                y = max(0, min(HEIGHT - 1, float(message.get("y", 0)) * HEIGHT))
                action = str(message.get("action", ""))
                if action == "start":
                    if self.touch_cdp is not None:
                        try:
                            await self.touch_cdp.send("Input.dispatchTouchEvent", {
                                "type": "touchCancel", "touchPoints": []
                            })
                            await self.touch_cdp.detach()
                        except Exception:
                            pass
                    self.touch_cdp = await self.context.new_cdp_session(page)
                    self.touch_page = page
                    await self.touch_cdp.send("Emulation.setTouchEmulationEnabled", {
                        "enabled": True, "maxTouchPoints": 1
                    })
                    await self.touch_cdp.send("Input.dispatchTouchEvent", {
                        "type": "touchStart",
                        "touchPoints": [{"x": x, "y": y, "id": 1, "force": 1}]
                    })
                elif action == "move" and self.touch_cdp is not None and self.touch_page is page:
                    await self.touch_cdp.send("Input.dispatchTouchEvent", {
                        "type": "touchMove",
                        "touchPoints": [{"x": x, "y": y, "id": 1, "force": 1}]
                    })
                elif action in ("end", "cancel") and self.touch_cdp is not None:
                    try:
                        await self.touch_cdp.send("Input.dispatchTouchEvent", {
                            "type": "touchEnd" if action == "end" else "touchCancel",
                            "touchPoints": []
                        })
                        await self.touch_cdp.send("Emulation.setTouchEmulationEnabled", {
                            "enabled": False
                        })
                    finally:
                        try:
                            await self.touch_cdp.detach()
                        except Exception:
                            pass
                        self.touch_cdp = None
                        self.touch_page = None
            elif kind == "pointer":
                x = max(0,min(WIDTH-1,float(message.get("x",0))*WIDTH))
                y = max(0,min(HEIGHT-1,float(message.get("y",0))*HEIGHT))
                action = message.get("action")
                if action == "move":
                    await page.mouse.move(x,y)
                elif action in ("down","up"):
                    button = {0:"left",1:"middle",2:"right"}.get(int(message.get("button",0)),"left")
                    await page.mouse.move(x,y)
                    if action == "down":
                        await page.mouse.down(button=button)
                    else:
                        await page.mouse.up(button=button)
                elif action == "wheel":
                    dx = max(-2400,min(2400,float(message.get("deltaX",0))))
                    dy = max(-3600,min(3600,float(message.get("deltaY",0))))
                    await page.mouse.move(x,y)
                    # Playwright dispatches a Chromium mouseWheel event at the
                    # current pointer position without creating a CDP session per tick.
                    await page.mouse.wheel(dx,dy)
                elif action == "click":
                    button = {0:"left",1:"middle",2:"right"}.get(int(message.get("button",0)),"left")
                    await page.mouse.click(x,y,button=button)
            elif kind == "keydown":
                key = str(message.get("key",""))[:60]
                if key:
                    await page.keyboard.down(key)
            elif kind == "keyup":
                key = str(message.get("key",""))[:60]
                if key:
                    await page.keyboard.up(key)
            elif kind == "text":
                value = str(message.get("text",""))[:4096]
                if value:
                    await page.keyboard.insert_text(value)
            elif kind in ("pointer", "keydown", "keyup", "text"):
                # Allow the post-command active-tab check to reattach screencast
                # when a click opens a popup or a new browser tab.
                pass
            elif kind == "zoom":
                self.zoom = max(0.5,min(2.0,self.zoom+float(message.get("delta",0))))
                await page.evaluate("(v)=>{document.documentElement.style.zoom=String(v)}",self.zoom)
            elif kind == "resize":
                width = max(640,min(3840,int(message.get("width",WIDTH))))
                height = max(360,min(2160,int(message.get("height",HEIGHT))))
                await page.set_viewport_size({"width":width,"height":height})
            else:
                return {"ok":False,"error":"Unknown browser command."}
        except Exception as exc:
            return {"ok":False,"error":str(exc)[:180]}
        if self.stream_cdp is not None and self.stream_page is not self.page:
            await self.start_screencast()
        return {"ok":True,"tabs":await self.tabs(),"url":self.page.url if self.page else ""}

    async def close(self):
        async with self.lock:
            await self._cleanup_unlocked()

class BrowserVideoTrack(MediaStreamTrack):
    kind = "video"
    def __init__(self,session):
        super().__init__()
        self.session = session
        self.count = 0
        self.interval = 1.0/FPS

    async def recv(self):
        loop = asyncio.get_running_loop()
        started = loop.time()
        page = self.session.page
        try:
            if page and not page.is_closed():
                data = await page.screenshot(type="jpeg",quality=QUALITY,animations="disabled",timeout=8000)
                image = Image.open(BytesIO(data)).convert("RGB")
            else:
                image = Image.new("RGB",(WIDTH,HEIGHT),(10,12,16))
        except Exception:
            image = Image.new("RGB",(WIDTH,HEIGHT),(10,12,16))
        frame = av.VideoFrame.from_ndarray(np.asarray(image),format="rgb24")
        frame.pts = int(self.count*90000/FPS)
        frame.time_base = Fraction(1,90000)
        self.count += 1
        await asyncio.sleep(max(0,self.interval-(loop.time()-started)))
        return frame

class BrowserAudioTrack(MediaStreamTrack):
    kind = "audio"
    @classmethod
    async def create(cls):
        process = await asyncio.create_subprocess_exec(
            "parec","--device=cloudsink.monitor","--format=s16le",
            "--rate=48000","--channels=2","--raw",
            stdout=asyncio.subprocess.PIPE,stderr=asyncio.subprocess.DEVNULL,env=pulse_env()
        )
        track = cls()
        track.process = process
        track.samples = 0
        return track

    async def recv(self):
        payload = await self.process.stdout.readexactly(960*2*2)
        frame = av.AudioFrame(format="s16",layout="stereo",samples=960)
        frame.planes[0].update(payload)
        frame.sample_rate = 48000
        frame.pts = self.samples
        frame.time_base = Fraction(1,48000)
        self.samples += 960
        return frame

    def stop(self):
        super().stop()
        process = getattr(self,"process",None)
        if process and process.returncode is None:
            try:
                process.terminate()
            except ProcessLookupError:
                pass

app = FastAPI(title="Cloud Chrome",docs_url=None,redoc_url=None)
session = BrowserSession()
active_lock = asyncio.Lock()
active_ws = None

@app.get("/")
async def home():
    return FileResponse(os.path.join(BASE_DIR,"login.html"),headers={"Cache-Control":"no-store"})

@app.get("/healthz")
async def health():
    return JSONResponse({
        "ok":True,"password_configured":bool(PASSWORD),
        "chromium_available":bool(shutil.which("chromium") or shutil.which("chromium-browser")),
        "browser_started":session.started,
        "turn_configured":bool(TURN_URL and TURN_USER and TURN_SECRET),
        "stream":"H.264 NVENC fragmented MP4 when supported; JPEG compatibility fallback",
        "fps_target":FPS,
        "resolution":{"width":WIDTH,"height":HEIGHT}
    })

@app.websocket("/ws")
async def websocket_endpoint(ws:WebSocket):
    global active_ws
    await ws.accept()
    pc = video = audio = None
    reserved = False
    try:
        if not PASSWORD:
            await ws.send_json({"type":"error","message":"Set BROWSER_PASSWORD in Render environment variables."})
            await ws.close(code=1011)
            return
        try:
            auth = await asyncio.wait_for(ws.receive_json(),timeout=20)
        except Exception:
            await ws.close(code=1008)
            return
        supplied = str(auth.get("password","")) if isinstance(auth,dict) else ""
        if not hmac.compare_digest(supplied,PASSWORD):
            await ws.send_json({"type":"error","message":"Incorrect browser password."})
            await ws.close(code=1008)
            return
        previous_ws = None
        async with active_lock:
            previous_ws = active_ws
            active_ws = ws
            reserved = True
        if previous_ws is not None and previous_ws is not ws:
            try:
                await previous_ws.close(code=4001, reason="Replaced by the newest connection")
            except Exception:
                pass

        await ws.send_json({"type":"progress","message":"Starting cloud Chromium…"})
        print("[ws] starting cloud browser",flush=True)
        await session.start()
        print("[ws] cloud browser ready",flush=True)
        pc = RTCPeerConnection(RTCConfiguration(iceServers=get_ice_servers()))
        video = BrowserVideoTrack(session)
        pc.addTrack(video)
        audio_enabled = False
        if session.audio_enabled:
            try:
                audio = await BrowserAudioTrack.create()
                pc.addTrack(audio)
                audio_enabled = True
            except Exception as exc:
                print("[audio] track unavailable:",str(exc)[:180],flush=True)
        await ws.send_json({
            "type":"authenticated","tabs":await session.tabs(),
            "iceServers":public_ice_servers(),"audio":audio_enabled,
            "turnConfigured":bool(TURN_URL and TURN_USER and TURN_SECRET),
            "resolution":{"width":WIDTH,"height":HEIGHT},"fps":FPS
        })
        while True:
            message = await ws.receive_json()
            if not isinstance(message,dict):
                continue
            if message.get("type") == "offer":
                await pc.setRemoteDescription(RTCSessionDescription(sdp=message.get("sdp",""),type="offer"))
                answer = await pc.createAnswer()
                await pc.setLocalDescription(answer)
                await ws.send_json({"type":"answer","sdp":pc.localDescription.sdp,"descriptionType":pc.localDescription.type})
            elif message.get("type") == "command":
                result = await session.command(message)
                await ws.send_json({"type":"command-result",**result})
                await ws.send_json({"type":"tabs","tabs":await session.tabs(),"url":session.page.url if session.page else ""})
            elif message.get("type") == "ping":
                await ws.send_json({"type":"pong"})
            elif message.get("type") == "close":
                break
    except WebSocketDisconnect:
        pass
    except Exception as exc:
        print("[ws] session error:",repr(exc)[:350],flush=True)
        try:
            await ws.send_json({"type":"error","message":"Browser session error: "+str(exc)[:160]})
        except Exception:
            pass
    finally:
        if pc:
            try:
                await pc.close()
            except Exception:
                pass
        if video:
            video.stop()
        if audio:
            audio.stop()
        should_close_browser = False
        if reserved:
            async with active_lock:
                if active_ws is ws:
                    active_ws = None
                    should_close_browser = True
        # Release Chromium/Xvfb as soon as the viewer disconnects.
        # A replacement connection owns the shared session and must not be closed here.
        if should_close_browser:
            await session.close()
        try:
            await ws.close()
        except Exception:
            pass

@app.on_event("shutdown")
async def shutdown():
    await session.close()
