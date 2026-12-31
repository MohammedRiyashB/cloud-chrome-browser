import asyncio
import hmac
import json
import math
import os
import re
import shutil
import subprocess
from urllib.parse import quote_plus, urlsplit

from fastapi import FastAPI
from fastapi.responses import FileResponse, JSONResponse
from playwright.async_api import async_playwright
from virtual_gamepad import get_best_backend
from gpu_runtime import build_nvidia_environment, chromium_gpu_args, is_nvidia_renderer, probe_nvidia_egl

def clean_gamepad_values(values, count, low, high):
    if not isinstance(values, (list, tuple)):
        values = []
    result = []
    for value in values[:count]:
        try:
            number = float(value)
        except (TypeError, ValueError, OverflowError):
            number = 0.0
        if not math.isfinite(number):
            number = 0.0
        result.append(max(low, min(high, number)))
    return result + [0.0] * (count - len(result))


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
 if(window.__cloudGamepadShimInstalled)return;
 const state={connected:false,axes:[0,0,0,0],buttons:Array(17).fill(0),timestamp:0,signature:"",gamepad:null};
 const makeButton=()=>({value:0,pressed:false,touched:false});
 const noopEffect=()=>Promise.resolve("complete");
 state.gamepad={
  id:"Xbox 360 Controller (XInput STANDARD GAMEPAD Vendor: 045e Product: 028e)",
  index:0,connected:false,mapping:"standard",timestamp:0,
  axes:new Float32Array(4),buttons:Array.from({length:17},makeButton),
  vibrationActuator:{type:"dual-rumble",playEffect:noopEffect,reset:noopEffect},
  hapticActuators:[]
 };
 const proto=typeof Navigator!=="undefined"?Navigator.prototype:Object.getPrototypeOf(navigator);
 const nativeGetGamepads=proto&&typeof proto.getGamepads==="function"
  ?proto.getGamepads.bind(navigator)
  :(typeof navigator.getGamepads==="function"?navigator.getGamepads.bind(navigator):null);
 const clamp=(v,lo,hi)=>{const n=Number(v);return Number.isFinite(n)?Math.max(lo,Math.min(hi,n)):0;};
 const refresh=()=>{
  const pad=state.gamepad;
  pad.connected=state.connected;
  for(let i=0;i<4;i++)pad.axes[i]=clamp(state.axes[i]??0,-1,1);
  for(let i=0;i<17;i++){
   const value=clamp(state.buttons[i]??0,0,1);
   const trigger=i===6||i===7;
   pad.buttons[i].value=value;
   pad.buttons[i].pressed=trigger?value>0.05:value>0.5;
   pad.buttons[i].touched=trigger?value>0.02:value>0.5;
  }
  pad.timestamp=state.timestamp;
 };
 const getPads=()=>{
  refresh();
  const pads=new Array(4).fill(null);
  if(state.connected)pads[0]=state.gamepad;
  if(nativeGetGamepads){
   try{
    const physical=nativeGetGamepads()||[];
    let slot=1;
    for(let i=0;i<physical.length&&slot<4;i++){
     const item=physical[i];
     if(item&&item.connected)pads[slot++]=item;
    }
   }catch(_){}
  }
  return pads;
 };
 const installGetter=name=>{
  for(const target of [proto,navigator]){
   if(!target)continue;
   try{Object.defineProperty(target,name,{configurable:true,enumerable:true,writable:true,value:getPads});return true;}catch(_){}
  }
  return false;
 };
 const apiInstalled=installGetter("getGamepads");
 installGetter("webkitGetGamepads");
 const dispatchGamepadEvent=type=>{
  let event;
  try{event=new GamepadEvent(type,{gamepad:state.gamepad});}
  catch(_){event=new Event(type);try{Object.defineProperty(event,"gamepad",{value:state.gamepad});}catch(__){}}
  window.dispatchEvent(event);
 };
 window.__cloudSetGamepad=packet=>{
  if(!packet||typeof packet!=="object")return;
  const wasConnected=state.connected;
  const nextConnected=packet.connected===true;
  const nextAxes=Array.isArray(packet.axes)?packet.axes.slice(0,4):[0,0,0,0];
  const nextButtons=Array.isArray(packet.buttons)?packet.buttons.slice(0,17):Array(17).fill(0);
  const signature=(nextConnected?"1":"0")+"|"+nextAxes.map(v=>clamp(v,-1,1).toFixed(4)).join(",")+"|"+nextButtons.map(v=>clamp(v,0,1).toFixed(4)).join(",");
  state.connected=nextConnected;
  state.axes=nextAxes;
  state.buttons=nextButtons;
  if(signature!==state.signature){state.signature=signature;state.timestamp=performance.now();}
  refresh();
  if(nextConnected&&!wasConnected)dispatchGamepadEvent("gamepadconnected");
  else if(!nextConnected&&wasConnected)dispatchGamepadEvent("gamepaddisconnected");
 };
 refresh();
 window.__cloudGamepadStatus=()=>({
  connected:state.connected,id:state.gamepad.id,index:state.gamepad.index,
  mapping:state.gamepad.mapping,axes:state.gamepad.axes.length,
  buttons:state.gamepad.buttons.length,apiInstalled,
  vendorId:"045e",productId:"028e",triggerThreshold:0.05
 });
 window.__cloudGamepadShimInstalled=true;
})();
"""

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
    missing = [name for name in ("pulseaudio", "pactl") if not shutil.which(name)]
    if missing:
        print(
            "[audio] unavailable; missing " + ", ".join(missing)
            + ". Install pulseaudio and pulseaudio-utils in the notebook runtime.",
            flush=True,
        )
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
            detail = (info.stderr or info.stdout or "pactl info failed").strip()
            print("[audio] PulseAudio server is not reachable: " + detail[:220], flush=True)
            return False
        sinks = subprocess.run(["pactl","list","short","sinks"],env=env,capture_output=True,text=True,timeout=5).stdout
        if "cloudsink" not in sinks:
            created = subprocess.run(
                ["pactl","load-module","module-null-sink","sink_name=cloudsink","sink_properties=device.description=CloudChromeAudio"],
                env=env,capture_output=True,text=True,timeout=5,check=False
            )
            if created.returncode != 0:
                detail = (created.stderr or created.stdout or "module-null-sink failed").strip()
                print("[audio] could not create virtual sink: " + detail[:220], flush=True)
        selected = subprocess.run(
            ["pactl","set-default-sink","cloudsink"],
            env=env,capture_output=True,text=True,timeout=5,check=False
        )
        if selected.returncode != 0:
            detail = (selected.stderr or selected.stdout or "set-default-sink failed").strip()
            print("[audio] could not select virtual sink: " + detail[:180], flush=True)
        sinks = subprocess.run(["pactl","list","short","sinks"],env=env,capture_output=True,text=True,timeout=5).stdout
        ready = "cloudsink" in sinks
        print(
            "[audio] PulseAudio virtual sink " + ("ready (cloudsink.monitor)" if ready else "not ready"),
            flush=True,
        )
        return ready
    except Exception as exc:
        print("[audio] unavailable:",str(exc)[:180],flush=True)
        return False

def disable_password_manager(profile_dir):
    """Disable Chromium password saving without clearing existing profile data."""
    preferences_path = os.path.join(profile_dir, "Default", "Preferences")
    os.makedirs(os.path.dirname(preferences_path), exist_ok=True)
    preferences = {}
    try:
        with open(preferences_path, "r", encoding="utf-8") as handle:
            preferences = json.load(handle)
    except (OSError, ValueError):
        pass

    preferences["credentials_enable_service"] = False
    profile = preferences.setdefault("profile", {})
    profile["password_manager_enabled"] = False
    profile["password_manager_leak_detection"] = False
    autofill = preferences.setdefault("autofill", {})
    autofill["profile_enabled"] = False
    autofill["credit_card_enabled"] = False

    temporary_path = preferences_path + ".cloud-chrome.tmp"
    with open(temporary_path, "w", encoding="utf-8") as handle:
        json.dump(preferences, handle, separators=(",", ":"))
    os.replace(temporary_path, preferences_path)
    print("[browser] password saving and password prompts disabled", flush=True)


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
        self.gamepad_bridge_logged = False
        self.gamepad_sync_task = None
        self.gamepad_sync_pending = False
        self.x11_input_logged = False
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
            return bool(await frame.evaluate(
                "(p)=>{if(typeof window.__cloudSetGamepad!==\"function\")return false;window.__cloudSetGamepad(p);const s=window.__cloudGamepadStatus?.();return !!(s&&s.apiInstalled)}",
                packet,
            ))
        except Exception:
            # A frame can detach while GeForce NOW replaces an embedded player.
            return False

    async def _apply_gamepad_page(self, page):
        if self.native_gamepad is not None:
            return
        # Browser compatibility mode only. Update embedded player frames in
        # parallel so a slow cross-origin frame cannot queue each stick packet.
        frames = list(page.frames)
        if frames:
            results = await asyncio.gather(
                *(self._apply_gamepad_frame(frame) for frame in frames),
                return_exceptions=True,
            )
            applied = sum(result is True for result in results)
            if applied and not self.gamepad_bridge_logged:
                print(
                    "[gamepad] browser Gamepad API shim active in "
                    + str(applied) + "/" + str(len(frames))
                    + " frame(s); standard mapping, 4 axes, 17 buttons",
                    flush=True,
                )
                self.gamepad_bridge_logged = True

    def _schedule_latest_gamepad_sync(self):
        # Keep only the newest controller state instead of queuing slow CDP
        # evaluations for every intermediate poll from the TV.
        self.gamepad_sync_pending = True
        if self.gamepad_sync_task is None or self.gamepad_sync_task.done():
            self.gamepad_sync_task = asyncio.create_task(self._flush_latest_gamepad_sync())

    async def _flush_latest_gamepad_sync(self):
        try:
            while self.gamepad_sync_pending and self.started and self.native_gamepad is None:
                self.gamepad_sync_pending = False
                page = self.page
                if page is not None:
                    await self._apply_gamepad_page(page)
                await asyncio.sleep(0)
        finally:
            self.gamepad_sync_task = None
            if self.gamepad_sync_pending and self.started and self.native_gamepad is None:
                self._schedule_latest_gamepad_sync()

    async def _cleanup_unlocked(self):
        if self.gamepad_sync_task and not self.gamepad_sync_task.done():
            self.gamepad_sync_task.cancel()
            await asyncio.gather(self.gamepad_sync_task, return_exceptions=True)
        self.gamepad_sync_task = None
        self.gamepad_sync_pending = False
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
        self.gamepad_packet = {
            "connected": False,
            "axes": [0.0, 0.0, 0.0, 0.0],
            "buttons": [0.0] * 17,
        }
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
                    raise RuntimeError("H.264-only mode requires CAPTURE_MODE=x11grab; legacy capture is disabled.")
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
                self.native_gamepad = get_best_backend()
                if self.native_gamepad is not None:
                    print("[gamepad] backend: native Linux uinput Xbox 360-compatible controller", flush=True)
                    self.native_gamepad.update(self.gamepad_packet)
                else:
                    print("[gamepad] backend: browser Gamepad API shim (PadShim-style; no uinput required)", flush=True)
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

                # Require an actual NVIDIA EGL/OpenGL pbuffer context before Chromium starts.
                # NVENC availability is checked separately by the notebook agent.
                gpu_probe = probe_nvidia_egl()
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
                hardware_gpu = bool(gpu_probe.get("available"))
                opengl = gpu_probe.get("opengl", {})
                print(
                    "[GPU] NVIDIA-only preflight: "
                    + ("PASS" if hardware_gpu else "FAIL")
                    + "; EGL vendor: " + str(opengl.get("egl_vendor") or "unavailable")
                    + "; OpenGL vendor: " + str(opengl.get("opengl_vendor") or "unavailable")
                    + "; OpenGL renderer: " + str(opengl.get("opengl_renderer") or "unavailable")
                    + "; NVIDIA GPU: " + (gpu_detail or "not reported by nvidia-smi")
                    + "; DRM render node: " + ("present" if has_render_node else "absent")
                    + "; NVENC device node: " + ("present" if nvenc_device else "missing"),
                    flush=True
                )
                if not hardware_gpu:
                    raise RuntimeError(
                        "NVIDIA-only rendering is required. Refusing Chromium startup: "
                        + str(gpu_probe.get("reason") or "NVIDIA EGL/OpenGL preflight failed")[:420]
                    )
                env.update(build_nvidia_environment(gpu_probe, env))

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
                    "--password-store=basic","--disable-save-password-bubble",
                    "--disable-infobars","--noerrdialogs",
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
                args += chromium_gpu_args(gpu_probe)
                print(
                    "[GPU] Chromium configured for NVIDIA EGL/ANGLE OpenGL only; "
                    "SwiftShader/software rasterizer fallback is disabled.",
                    flush=True,
                )
                # Chromium --app windows must be launched as the persistent
                # Playwright context. browser.new_context() creates a separate
                # regular Chrome window with tabs and an address bar.
                profile_dir = os.getenv(
                    "BROWSER_PROFILE_DIR",
                    cache_dir.rstrip(os.sep) + "-profile"
                )
                os.makedirs(profile_dir, exist_ok=True)
                disable_password_manager(profile_dir)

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
                try:
                    await self.context.grant_permissions(
                        ["clipboard-read", "clipboard-write"],
                        origin="https://play.geforcenow.com",
                    )
                    print(
                        "[browser] GeForce NOW clipboard read/write permissions pre-granted; browser prompts suppressed",
                        flush=True,
                    )
                except Exception as permission_exc:
                    print(
                        "[browser] clipboard permission pre-grant unavailable:",
                        str(permission_exc)[:180],
                        flush=True,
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
                # Do not override navigator.getGamepads when Chromium can
                # enumerate the native Linux uinput device.
                if self.native_gamepad is None:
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
                await self._log_chromium_gpu_info()
                capabilities = await self._log_browser_capabilities(self.current)
                renderer = capabilities.get("renderer", "") if isinstance(capabilities, dict) else ""
                if not is_nvidia_renderer(renderer):
                    detected = str(renderer or "unavailable")[:180]
                    if "swiftshader" in detected.lower():
                        raise RuntimeError(
                            "SwiftShader was detected and is forbidden in NVIDIA-only mode. "
                            "Chromium could not bind its WebGL context to the verified NVIDIA EGL/OpenGL driver. "
                            "Detected renderer: " + detected
                        )
                    raise RuntimeError(
                        "NVIDIA-only mode: Chromium WebGL did not verify an NVIDIA renderer. "
                        "Detected renderer: " + detected
                    )
                print(
                    "[GPU] VERIFIED: Chromium WebGL renderer is NVIDIA hardware: "
                    + str(renderer)[:180],
                    flush=True,
                )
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

    async def _log_chromium_gpu_info(self):
        """Log Chromium's GPU-process adapter/feature report for runtime diagnosis."""
        if not self.browser:
            return None
        cdp = None
        try:
            cdp = await self.browser.new_browser_cdp_session()
            report = await cdp.send("SystemInfo.getInfo")
            gpu = report.get("gpu", {})
            devices = [
                {
                    "vendorId": item.get("vendorId"),
                    "deviceId": item.get("deviceId"),
                    "vendorString": item.get("vendorString"),
                    "deviceString": item.get("deviceString"),
                }
                for item in gpu.get("devices", [])
            ]
            print(
                "[GPU] Chromium adapter report: "
                + json.dumps({
                    "devices": devices,
                    "featureStatus": gpu.get("featureStatus", {}),
                    "driverVersion": gpu.get("auxAttributes", {}).get("glDriverVersion"),
                }, ensure_ascii=False),
                flush=True,
            )
            return gpu
        except Exception as exc:
            print("[GPU] Chromium SystemInfo diagnostics unavailable:", str(exc)[:220], flush=True)
            return None
        finally:
            if cdp is not None:
                try:
                    await cdp.detach()
                except Exception:
                    pass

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
            return info
        except Exception as exc:
            print("[browser] capability probe failed:", str(exc)[:220], flush=True)
            return None

    def _page_opened(self,page):
        self.current = page
        self._attach_page_diagnostics(page)
        # GeForce NOW may create or navigate nested frames for its web player.
        # Restore the latest virtual controller state whenever a frame reloads.
        if self.native_gamepad is None:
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

    def _x11_mouse(self, action, x, y, button=1):
        """Send real X11 input so Chromium browser-chrome bubbles are clickable."""
        executable = shutil.which("xdotool")
        if not executable or not self.display_name:
            return False
        command = [executable, "mousemove", "--sync", str(int(x)), str(int(y))]
        if action == "click":
            command += ["click", "--clearmodifiers", str(button)]
        elif action == "down":
            command += ["mousedown", str(button)]
        elif action == "up":
            command += ["mouseup", str(button)]
        else:
            return False
        env = os.environ.copy()
        env["DISPLAY"] = self.display_name
        try:
            result = subprocess.run(
                command, env=env, stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                timeout=1.5, check=False,
            )
            return result.returncode == 0
        except (OSError, subprocess.SubprocessError):
            return False

    async def command(self,message):
        kind = message.get("command","")
        if kind == "gamepad":
            try:
                connected = message.get("connected") is True
                axes = clean_gamepad_values(message.get("axes"), 4, -1.0, 1.0)
                buttons = clean_gamepad_values(message.get("buttons"), 17, 0.0, 1.0)
                if not connected:
                    axes = [0.0] * 4
                    buttons = [0.0] * 17
                packet = {"connected": connected, "axes": axes, "buttons": buttons}
                self.gamepad_packet = packet
                if self.native_gamepad is not None:
                    self.native_gamepad.update(packet)
                    return {"ok": True, "pending": not self.started, "input": "native-uinput"}
                page = self.page
                if not self.started or not page:
                    return {"ok": True, "pending": True, "input": "browser-gamepad"}
                self._schedule_latest_gamepad_sync()
                return {"ok": True, "input": "browser-gamepad", "queued": True}
            except Exception as exc:
                return {"ok": False, "error": str(exc)[:180]}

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
                    button_index = int(message.get("button",0))
                    button = {0:"left",1:"middle",2:"right"}.get(button_index,"left")
                    x11_button = {0:1,1:2,2:3}.get(button_index,1)
                    if not self._x11_mouse(action,x,y,x11_button):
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
                    button_index = int(message.get("button",0))
                    button = {0:"left",1:"middle",2:"right"}.get(button_index,"left")
                    x11_button = {0:1,1:2,2:3}.get(button_index,1)
                    if not self._x11_mouse("click",x,y,x11_button):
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
                # Browser commands do not restart or alter the independent H.264 display capture.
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
        return {"ok":True,"tabs":await self.tabs(),"url":self.page.url if self.page else ""}

    async def close(self):
        async with self.lock:
            await self._cleanup_unlocked()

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
        "stream":"H.264 NVENC fragmented MP4 only; direct X11 capture; no JPEG fallback",
        "capture":"x11grab",
        "gamepad_backend":"native-uinput" if session.native_gamepad is not None else "browser-gamepad",
        "gamepad_protocol":"standard-17-button-4-axis",
        "gamepad_connected":bool(session.gamepad_packet.get("connected")),
        "fps_target":FPS,
        "resolution":{"width":WIDTH,"height":HEIGHT}
    })

