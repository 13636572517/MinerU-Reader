#!/usr/bin/env python3
"""Launch the Magazine Reader: builds frontend and starts the API server."""
import os
import subprocess
import sys
from pathlib import Path

import uvicorn
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

ROOT = Path(__file__).parent
FRONTEND_DIR = ROOT / "frontend"
STATIC_DIR = ROOT / "magazine_reader" / "static"
WORK_DIR = os.environ.get("MAGAZINE_WORK_DIR", str(ROOT / ".magazine_work"))


def build_frontend():
    if not (FRONTEND_DIR / "node_modules").exists():
        print("Installing frontend dependencies...")
        subprocess.run(["npm", "install"], cwd=FRONTEND_DIR, check=True)
    print("Building frontend...")
    subprocess.run(["npm", "run", "build"], cwd=FRONTEND_DIR, check=True)
    print(f"Frontend built to {STATIC_DIR}")


def create_server_app():
    from magazine_reader.api import create_app

    app = create_app(work_dir=WORK_DIR)

    if STATIC_DIR.exists():
        assets_dir = STATIC_DIR / "assets"
        if assets_dir.exists():
            app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

        @app.get("/{full_path:path}", include_in_schema=False)
        async def serve_frontend(full_path: str):
            index = STATIC_DIR / "index.html"
            return FileResponse(str(index))

    return app


if __name__ == "__main__":
    skip_build = "--no-build" in sys.argv
    if not skip_build:
        build_frontend()

    port = int(os.environ.get("MAGAZINE_PORT", "8765"))
    print(f"\nMagazine Reader running at http://localhost:{port}\n")

    uvicorn.run(
        create_server_app(),
        host="0.0.0.0",
        port=port,
        log_level="info",
    )
