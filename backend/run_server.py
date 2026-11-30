from __future__ import annotations

import os
import sys
from pathlib import Path

# Ensure backend package is importable when frozen by PyInstaller
if getattr(sys, "frozen", False):
    base = Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent))
    backend = base / "backend"
    if backend.exists() and str(backend) not in sys.path:
        sys.path.insert(0, str(backend))
    # Also try root
    if str(base) not in sys.path:
        sys.path.insert(0, str(base))

import uvicorn
from app.core.config import settings
# Explicit import so PyInstaller bundles app.main and its dependencies (fastapi, etc.)
import app.main  # noqa: F401

def main() -> None:
    host = os.environ.get("CLIPFORGE_HOST", settings.host)
    port = int(os.environ.get("CLIPFORGE_PORT", str(settings.port)))
    uvicorn.run(app.main.app, host=host, port=port, reload=False)


if __name__ == "__main__":
    main()
