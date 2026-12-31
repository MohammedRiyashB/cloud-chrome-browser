"""Minimal Render control-plane shell for the Windows Cloud PC project.

This service intentionally exposes only health/status and the two static clients.
It does not proxy desktop pixels, accept keyboard/mouse events, or control QEMU.
Those capabilities remain disabled until an authenticated desktop gateway exists.
"""
from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse

ROOT = Path(__file__).resolve().parent
TV_PAGE = ROOT / "web" / "tv" / "index.html"
PHONE_PAGE = ROOT / "web" / "phone" / "index.html"

app = FastAPI(
    title="Windows 11 Cloud PC",
    version="2.0.0",
    docs_url=None,
    redoc_url=None,
)


@app.get("/healthz")
def health() -> dict[str, object]:
    """Render health check; healthy means the control-plane process is alive."""
    return {
        "ok": True,
        "service": "windows-11-cloud-pc",
        "control_plane": "available",
        "desktop_gateway": "not_implemented",
    }


@app.get("/api/status")
def status() -> dict[str, object]:
    """Report implementation boundaries without implying a live desktop."""
    return {
        "product": "Windows 11 Cloud PC",
        "stage": "foundation",
        "vm_boot": False,
        "desktop_stream": False,
        "tv_mouse_input": False,
        "phone_keyboard_input": False,
    }


@app.get("/", include_in_schema=False)
@app.get("/tv", include_in_schema=False)
def tv_client() -> FileResponse:
    return FileResponse(TV_PAGE, media_type="text/html")


@app.get("/phone", include_in_schema=False)
def phone_client() -> FileResponse:
    return FileResponse(PHONE_PAGE, media_type="text/html")
