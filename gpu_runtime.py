"""NVIDIA-only EGL/OpenGL discovery and Chromium GPU policy.

A visible NVIDIA device or NVENC encoder is not proof that Chromium can render
through the NVIDIA driver. Startup requires a real NVIDIA EGL/OpenGL context,
then independently verifies Chromium's WebGL renderer. SwiftShader is never
selected as a fallback.
"""
from __future__ import annotations

import ctypes.util
import glob
import json
import os
import shutil
import subprocess
import sys
import tempfile


_NVIDIA_EGL_LIBRARY = "libEGL_nvidia.so.0"
_VENDOR_CANDIDATES = (
    "/usr/share/glvnd/egl_vendor.d/10_nvidia.json",
    "/usr/share/glvnd/egl_vendor.d/15_nvidia.json",
    "/etc/glvnd/egl_vendor.d/10_nvidia.json",
    "/usr/local/share/glvnd/egl_vendor.d/10_nvidia.json",
)
_LIBRARY_DIRS = (
    "/usr/lib64-nvidia",
    "/usr/lib/x86_64-linux-gnu",
    "/usr/lib/x86_64-linux-gnu/nvidia",
    "/usr/lib/x86_64-linux-gnu/nvidia/current",
    "/lib/x86_64-linux-gnu",
    "/usr/local/nvidia/lib64",
    "/usr/local/nvidia/lib",
    "/usr/lib64",
    "/usr/lib",
)

_EGL_OPENGL_PROBE = r"""
import ctypes as c
import json
import sys

result = {"ok": False}
try:
    egl = c.CDLL("libEGL.so.1")
    gl = c.CDLL("libGL.so.1")
    P, I, U = c.c_void_p, c.c_int, c.c_uint

    def bind(name, restype, argtypes):
        function = getattr(egl, name)
        function.restype = restype
        function.argtypes = argtypes
        return function

    get_display = bind("eglGetDisplay", P, [P])
    initialize = bind("eglInitialize", U, [P, c.POINTER(I), c.POINTER(I)])
    query_string = bind("eglQueryString", c.c_char_p, [P, I])
    get_error = bind("eglGetError", U, [])
    bind_api = bind("eglBindAPI", U, [U])
    choose_config = bind(
        "eglChooseConfig",
        U,
        [P, c.POINTER(I), c.POINTER(P), I, c.POINTER(I)],
    )
    create_surface = bind(
        "eglCreatePbufferSurface", P, [P, P, c.POINTER(I)]
    )
    create_context = bind(
        "eglCreateContext", P, [P, P, P, c.POINTER(I)]
    )
    make_current = bind("eglMakeCurrent", U, [P, P, P, P])

    display = get_display(None)
    if not display:
        raise RuntimeError("eglGetDisplay returned EGL_NO_DISPLAY: 0x%04x" % get_error())

    major, minor = I(), I()
    if not initialize(display, c.byref(major), c.byref(minor)):
        raise RuntimeError("eglInitialize failed: 0x%04x" % get_error())

    egl_vendor_raw = query_string(display, 0x3053)  # EGL_VENDOR
    egl_vendor = egl_vendor_raw.decode(errors="replace") if egl_vendor_raw else ""
    if "nvidia" not in egl_vendor.lower():
        raise RuntimeError("EGL vendor is not NVIDIA: " + (egl_vendor or "unknown"))

    if not bind_api(0x30A2):  # EGL_OPENGL_API
        raise RuntimeError("eglBindAPI(OpenGL) failed: 0x%04x" % get_error())

    config_attributes = (I * 9)(
        0x3033, 1,       # EGL_SURFACE_TYPE, EGL_PBUFFER_BIT
        0x3040, 8,       # EGL_RENDERABLE_TYPE, EGL_OPENGL_BIT
        0x3024, 8,       # EGL_RED_SIZE
        0x3023, 8,       # EGL_GREEN_SIZE
        0x3038,          # EGL_NONE
    )
    configs = (P * 1)()
    config_count = I()
    if not choose_config(
        display, config_attributes, configs, 1, c.byref(config_count)
    ) or config_count.value < 1:
        raise RuntimeError("eglChooseConfig failed: 0x%04x" % get_error())

    surface_attributes = (I * 5)(
        0x3057, 64,      # EGL_WIDTH
        0x3056, 64,      # EGL_HEIGHT
        0x3038,          # EGL_NONE
    )
    surface = create_surface(display, configs[0], surface_attributes)
    context = create_context(display, configs[0], None, (I * 1)(0x3038))
    if not surface or not context:
        raise RuntimeError("NVIDIA EGL pbuffer/context creation failed: 0x%04x" % get_error())
    if not make_current(display, surface, surface, context):
        raise RuntimeError("eglMakeCurrent failed: 0x%04x" % get_error())

    gl.glGetString.restype = c.c_char_p
    gl.glGetString.argtypes = [U]

    def gl_string(token):
        value = gl.glGetString(token)
        return value.decode(errors="replace") if value else ""

    opengl_vendor = gl_string(0x1F00)
    opengl_renderer = gl_string(0x1F01)
    opengl_version = gl_string(0x1F02)
    if "nvidia" not in opengl_vendor.lower():
        raise RuntimeError("OpenGL vendor is not NVIDIA: " + (opengl_vendor or "unknown"))
    if not opengl_renderer or "swiftshader" in opengl_renderer.lower():
        raise RuntimeError("OpenGL renderer is not NVIDIA hardware: " + (opengl_renderer or "unavailable"))

    result = {
        "ok": True,
        "egl_vendor": egl_vendor,
        "egl_version": "%d.%d" % (major.value, minor.value),
        "opengl_vendor": opengl_vendor,
        "opengl_renderer": opengl_renderer,
        "opengl_version": opengl_version,
    }
except Exception as exc:
    result["error"] = str(exc)[:400]

print(json.dumps(result, separators=(",", ":")))
sys.exit(0 if result.get("ok") else 1)
"""


def _ldconfig_nvidia_egl_paths() -> list[str]:
    executable = shutil.which("ldconfig")
    if not executable:
        return []
    try:
        result = subprocess.run(
            [executable, "-p"],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return []
    paths = []
    for line in result.stdout.splitlines():
        if "libEGL_nvidia.so" in line and "=>" in line:
            candidate = line.rsplit("=>", 1)[-1].strip()
            if candidate:
                paths.append(candidate)
    return paths


def find_nvidia_egl_library(environ: dict | None = None) -> str | None:
    env = os.environ if environ is None else environ
    explicit = str(env.get("NVIDIA_EGL_LIBRARY", "")).strip()
    if explicit and (os.path.isfile(explicit) or "/" not in explicit):
        return os.path.realpath(explicit) if os.path.isfile(explicit) else explicit

    candidates = []
    found = ctypes.util.find_library("EGL_nvidia")
    if found:
        candidates.append(found)
    candidates.extend(_ldconfig_nvidia_egl_paths())
    for directory in _LIBRARY_DIRS:
        candidates.extend(glob.glob(os.path.join(directory, "libEGL_nvidia.so*")))
    for pattern in (
        "/usr/lib/nvidia-*/libEGL_nvidia.so*",
        "/usr/local/nvidia/lib*/libEGL_nvidia.so*",
    ):
        candidates.extend(glob.glob(pattern))
    for candidate in candidates:
        if os.path.isabs(candidate) and os.path.isfile(candidate):
            return os.path.realpath(candidate)
        if candidate == _NVIDIA_EGL_LIBRARY:
            return candidate
    return None


def _vendor_manifest_library(path: str) -> str | None:
    try:
        with open(path, "r", encoding="utf-8") as source:
            manifest = json.load(source)
        library = manifest.get("ICD", {}).get("library_path")
        if isinstance(library, str) and "nvidia" in library.lower():
            if os.path.isabs(library):
                return library if os.path.isfile(library) else None
            if library == _NVIDIA_EGL_LIBRARY and find_nvidia_egl_library():
                return library
    except (OSError, ValueError, TypeError):
        return None
    return None


def _write_vendor_manifest(library: str, directory: str | None = None) -> str:
    """Create a private GLVND vendor manifest when the driver library exists."""
    root = directory or os.path.join(tempfile.gettempdir(), "cloud-chrome-egl-vendor")
    os.makedirs(root, mode=0o755, exist_ok=True)
    target = os.path.join(root, "10_nvidia.json")
    temporary = target + ".tmp"
    payload = {
        "file_format_version": "1.0.0",
        "ICD": {"library_path": library},
    }
    with open(temporary, "w", encoding="utf-8") as output:
        json.dump(payload, output, separators=(",", ":"))
    os.replace(temporary, target)
    return target


def build_nvidia_environment(probe: dict, environ: dict | None = None) -> dict:
    """Build a child-process environment for the NVIDIA surfaceless EGL path."""
    env = dict(os.environ if environ is None else environ)
    library = str(probe.get("library") or "").strip()
    if library and os.path.isabs(library):
        library_dir = os.path.dirname(library)
        current = [item for item in env.get("LD_LIBRARY_PATH", "").split(":") if item]
        if library_dir not in current:
            env["LD_LIBRARY_PATH"] = ":".join([library_dir] + current)
    vendor_file = str(probe.get("vendor_file") or "").strip()
    if vendor_file:
        env["__EGL_VENDOR_LIBRARY_FILENAMES"] = vendor_file
    env["__GLX_VENDOR_LIBRARY_NAME"] = "nvidia"
    # This is the platform that successfully creates a real T4 OpenGL context
    # in Colab; Xvfb remains the visible X11 capture/display server.
    env["EGL_PLATFORM"] = "surfaceless"
    env.pop("LIBGL_ALWAYS_SOFTWARE", None)
    return env


def probe_nvidia_opengl(environ: dict | None = None) -> dict:
    """Create a real NVIDIA EGL pbuffer/OpenGL context in a child process."""
    env = dict(os.environ if environ is None else environ)
    try:
        result = subprocess.run(
            [sys.executable, "-c", _EGL_OPENGL_PROBE],
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
            env=env,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return {"ok": False, "error": "NVIDIA EGL/OpenGL probe could not run: " + str(exc)[:240]}
    output = (result.stdout or "").strip()
    if output:
        try:
            details = json.loads(output.splitlines()[-1])
            if isinstance(details, dict):
                if result.returncode != 0 and details.get("ok"):
                    details["ok"] = False
                return details
        except (ValueError, TypeError):
            pass
    detail = (result.stderr or output or "no diagnostic output").strip()
    return {
        "ok": False,
        "error": "NVIDIA EGL/OpenGL probe failed: " + detail[-400:],
    }


def probe_nvidia_egl(environ: dict | None = None) -> dict:
    """Require device access, a usable GLVND manifest and a real NVIDIA GL context."""
    env = os.environ if environ is None else environ
    device_nodes = {
        path: {
            "present": os.path.exists(path),
            "readable": os.access(path, os.R_OK),
            "writable": os.access(path, os.W_OK),
        }
        for path in ("/dev/nvidia0", "/dev/nvidiactl")
    }
    gpu_device = device_nodes["/dev/nvidia0"]["present"]
    control_device = device_nodes["/dev/nvidiactl"]["present"]
    library = find_nvidia_egl_library(env)

    vendor_file = None
    configured = str(env.get("NVIDIA_EGL_VENDOR_FILE", "")).strip()
    candidates = ([configured] if configured else []) + list(_VENDOR_CANDIDATES)
    for pattern in (
        "/usr/share/glvnd/egl_vendor.d/*nvidia*.json",
        "/etc/glvnd/egl_vendor.d/*nvidia*.json",
        "/usr/local/share/glvnd/egl_vendor.d/*nvidia*.json",
    ):
        candidates.extend(glob.glob(pattern))
    for candidate in candidates:
        if candidate and os.path.isfile(candidate):
            configured_library = _vendor_manifest_library(candidate)
            if configured_library:
                vendor_file = candidate
                library = configured_library
                break

    manifest_generated = False
    if vendor_file is None and library:
        try:
            vendor_file = _write_vendor_manifest(library)
            manifest_generated = True
        except OSError:
            vendor_file = None

    reasons = []
    if not gpu_device:
        reasons.append("/dev/nvidia0 is missing")
    if not control_device:
        reasons.append("/dev/nvidiactl is missing")
    for path, details in device_nodes.items():
        if details["present"] and not details["readable"]:
            reasons.append(path + " is not readable by the notebook process")
        if details["present"] and not details["writable"]:
            reasons.append(path + " is not writable by the notebook process")
    if not library:
        reasons.append("NVIDIA libEGL driver was not found (including /usr/lib64-nvidia)")
    if not vendor_file:
        reasons.append("no usable NVIDIA GLVND EGL vendor manifest could be found or generated")

    device_accessible = all(
        details["present"] and details["readable"] and details["writable"]
        for details in device_nodes.values()
    )
    prerequisites = bool(device_accessible and library and vendor_file)
    opengl = {"ok": False, "error": "NVIDIA EGL prerequisites are incomplete"}
    if prerequisites:
        driver_env = build_nvidia_environment(
            {"library": library, "vendor_file": vendor_file}, env
        )
        opengl = probe_nvidia_opengl(driver_env)
        if not opengl.get("ok"):
            reasons.append(str(opengl.get("error") or "NVIDIA OpenGL context test failed"))

    available = bool(prerequisites and opengl.get("ok"))
    return {
        "available": available,
        "nvidia_device_present": gpu_device,
        "nvenc_device_present": gpu_device,
        "device_nodes": device_nodes,
        "library": library,
        "vendor_file": vendor_file,
        "manifest_generated": manifest_generated,
        "opengl": opengl,
        "reason": "NVIDIA EGL/OpenGL hardware context verified" if available else "; ".join(reasons),
    }


def chromium_gpu_args(probe: dict) -> list[str]:
    """Return NVIDIA-only Chromium flags; never permit a SwiftShader fallback."""
    if not probe.get("available"):
        raise RuntimeError(
            "NVIDIA-only rendering is required, but the NVIDIA EGL/OpenGL hardware probe failed: "
            + str(probe.get("reason") or "unknown NVIDIA GPU probe failure")
        )
    return [
        "--enable-gpu",
        "--use-gl=egl",
        "--use-angle=gl",
        "--ignore-gpu-blocklist",
        "--enable-webgl",
        "--enable-gpu-rasterization",
        "--enable-gpu-compositing",
        "--enable-accelerated-2d-canvas",
        "--enable-zero-copy",
        "--disable-vulkan",
        "--disable-features=Vulkan",
        "--disable-software-rasterizer",
    ]


def is_nvidia_renderer(renderer: object) -> bool:
    value = str(renderer or "").lower()
    return "nvidia" in value and "swiftshader" not in value
