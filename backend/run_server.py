from __future__ import annotations

import os
import uvicorn
from app.core.config import settings


def main() -> None:
    host = os.environ.get("CLIPFORGE_HOST", settings.host)
    port = int(os.environ.get("CLIPFORGE_PORT", str(settings.port)))
    uvicorn.run("app.main:app", host=host, port=port, reload=False)


if __name__ == "__main__":
    main()
