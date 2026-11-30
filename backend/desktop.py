"""Desktop entry point for ClipForge using PyWebView."""
from __future__ import annotations

import os
import sys
import threading
import time
from pathlib import Path

# Ensure backend is on path
if getattr(sys, "frozen", False):
    base = Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
    backend = base / "backend"
    if backend.exists() and str(backend) not in sys.path:
        sys.path.insert(0, str(backend))
    if str(base) not in sys.path:
        sys.path.insert(0, str(base))
else:
    backend = Path(__file__).resolve().parent
    if str(backend) not in sys.path:
        sys.path.insert(0, str(backend))

import uvicorn
from app.core.config import settings
# Explicit imports so PyInstaller bundles all dependencies
import app.main  # noqa: F401
import sqlalchemy  # noqa: F401
import fastapi  # noqa: F401
import starlette  # noqa: F401
import pydantic  # noqa: F401
import pydantic_settings  # noqa: F401


def _start_server():
    host = settings.host
    port = settings.port
    uvicorn.run(
        app.main.app,
        host=host,
        port=port,
        reload=False,
        log_level="warning",
    )


def run_desktop():
    import webview

    # Start server in background thread
    server_thread = threading.Thread(target=_start_server, daemon=True)
    server_thread.start()

    # Wait for server to be ready
    import urllib.request
    url = f"http://{settings.host}:{settings.port}"
    for _ in range(50):
        try:
            urllib.request.urlopen(f"{url}/api/health", timeout=2)
            break
        except Exception:
            time.sleep(0.5)
    else:
        print("Servidor não iniciou a tempo.")
        sys.exit(1)

    # Create native window
    window = webview.create_window(
        title=settings.app_name,
        url=url,
        width=1280,
        height=800,
        resizable=True,
        fullscreen=False,
        min_size=(900, 600),
        text_select=True,
    )

    # Start the GUI event loop (blocks until window closes)
    webview.start(debug=settings.debug)


if __name__ == "__main__":
    run_desktop()
