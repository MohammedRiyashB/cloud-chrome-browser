"""NVIDIA EGL discovery and Chromium GPU command-line policy.

NVENC presence is intentionally not treated as proof that Chromium can render
through the NVIDIA driver. This module verifies the driver device nodes,
NVIDIA EGL library and GLVND vendor configuration independently.
"""
from __future__ import annotations

import ctypes.util
import glob
import json
import os
import shutil
import subprocess
import tempfile


_NVIDIA_EGL_LIBRARY = "libEGL_nvidia.so.0"
_VENDOR_CANDIDATES = (
    "/usr/share/glvnd/egl_vendor.d/10_nvidia.json",
    "/usr/share/glvnd/egl_vendor.d/15_nvidia.json",
    "/etc/glvnd/egl_vendor.d/10_nvidia.json",
    "/usr/local/share/glvnd/egl_vendor.d/10_nvidia.json",
)
_LIBRARY_DIRS = (
    "/usr/lib/x86_64-linux-gnu",
    "/usr/lib/x86_64-linux-gnu/nvidia",
    "/usr/lib/x86_64-linux-gnu/nvidia/current",
    "/lib/x86_64-linux-gnu",
    "/usr/local/nvidia/lib64",
    "/usr/local/nvidia/lib",
    "/usr/lib64",
    "/usr/lib",
)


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
        if _NVIDIA_EGL_LIBRARY in line and "=>" in line:
            candidate = line.rsplit("=>", 1)[-1].strip()
            if candidate:
                paths.append(candidate)
    return paths


def find_nvidia_egl_library(environ: dict | None = None) -> str | None:
    env = os.environ if environ is None else environ
    explicit = str(env.get("NVIDIA_EGL_LIBRARY", "")).strip()
    if explicit and (os.path.isfile(explicit) or "/" not in explicit):
        return explicit

    candidates = []
    found = ctypes.util.find_library("EGL_nvidia")
    if found:
        candidates.append(found)
    candidates.extend(_ldconfig_nvidia_egl_paths())
    for directory in _LIBRARY_DIRS:
        for name in (_NVIDIA_EGL_LIBRARY, "libEGL_nvidia.so"):
            candidates.extend(glob.glob(os.path.join(directory, name)))
    for pattern in (
        "/usr/lib/nvidia-*/libEGL_nvidia.so*",
        "/usr/local/nvidia/lib*/libEGL_nvidia.so*",
    ):
        candidates.extend(glob.glob(pattern))
    for candidate in candidates:
        if os.path.isabs(candidate):
            if os.path.isfile(candidate):
                return os.path.realpath(candidate)
        elif candidate == _NVIDIA_EGL_LIBRARY:
            # find_library() only returns a SONAME when the dynamic linker can
            # resolve it; GLVND accepts that SONAME in its vendor manifest.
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


def probe_nvidia_egl(environ: dict | None = None) -> dict:
    """Return actionable NVIDIA/EGL availability details without assuming DRM."""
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
        reasons.append("libEGL_nvidia.so.0 was not found by the dynamic linker or in standard NVIDIA library paths")
    if not vendor_file:
        reasons.append("no usable NVIDIA GLVND EGL vendor manifest could be found or generated")

    device_accessible = all(
        details["present"] and details["readable"] and details["writable"]
        for details in device_nodes.values()
    )
    available = bool(device_accessible and library and vendor_file)
    return {
        "available": available,
        "nvidia_device_present": gpu_device,
        "nvenc_device_present": gpu_device,
        "device_nodes": device_nodes,
        "library": library,
        "vendor_file": vendor_file,
        "manifest_generated": manifest_generated,
        "reason": "NVIDIA EGL prerequisites are present" if available else "; ".join(reasons),
    }


def chromium_gpu_args(probe: dict, allow_unsafe_swiftshader: bool = False) -> list[str]:
    """Build GPU flags; never force SwiftShader over an available NVIDIA EGL stack."""
    if probe.get("available"):
        return [
            "--use-gl=egl",
            "--use-angle=gl",
            "--ignore-gpu-blocklist",
            "--enable-gpu-rasterization",
            "--enable-gpu-compositing",
            "--enable-accelerated-2d-canvas",
            "--enable-zero-copy",
            "--disable-software-rasterizer",
        ]
    if allow_unsafe_swiftshader:
        return [
            "--use-gl=angle",
            "--use-angle=swiftshader-webgl",
            "--enable-unsafe-swiftshader",
        ]
    # Leave GL backend selection to Chromium. The old forced SwiftShader flags
    # prevented it from discovering a usable NVIDIA driver in some runtimes.
    return []


def is_nvidia_renderer(renderer: object) -> bool:
    return isinstance(renderer, str) and "nvidia" in renderer.lower()
