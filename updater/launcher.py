from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import zipfile
from pathlib import Path
from urllib.request import Request, urlopen

REPO = "night02/ClipForge"
ASSET_NAME = "ClipForge-win64.zip"
APP_DIR_NAME = "ClipForge"
API_LATEST = f"https://api.github.com/repos/{REPO}/releases/latest"


def base_dir() -> Path:
    # When frozen by PyInstaller, store app data next to exe or in LOCALAPPDATA
    local = os.environ.get("LOCALAPPDATA")
    if local:
        p = Path(local) / APP_DIR_NAME
    else:
        p = Path.home() / f".{APP_DIR_NAME.lower()}"
    p.mkdir(parents=True, exist_ok=True)
    return p


def current_version_file() -> Path:
    return base_dir() / "installed_version.txt"


def read_installed_version() -> str:
    p = current_version_file()
    if p.exists():
        try:
            return p.read_text(encoding="utf-8").strip()
        except Exception:
            return ""
    return ""


def write_installed_version(v: str) -> None:
    current_version_file().write_text(v.strip(), encoding="utf-8")


def http_get_json(url: str) -> dict:
    req = Request(url, headers={"User-Agent": "ClipForge-Updater", "Accept": "application/vnd.github+json"})
    with urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))


def download_file(url: str, dest: Path) -> None:
    req = Request(url, headers={"User-Agent": "ClipForge-Updater"})
    with urlopen(req, timeout=120) as resp, dest.open("wb") as f:
        shutil.copyfileobj(resp, f)


def find_asset(release: dict) -> dict | None:
    for a in release.get("assets", []):
        if a.get("name") == ASSET_NAME:
            return a
    return None


def install_release(zip_path: Path, version: str) -> Path:
    app_root = base_dir() / "app"
    staging = base_dir() / "staging"
    backup = base_dir() / "backup"
    if staging.exists():
        shutil.rmtree(staging, ignore_errors=True)
    staging.mkdir(parents=True, exist_ok=True)

    with zipfile.ZipFile(zip_path, "r") as z:
        z.extractall(staging)

    # zip may contain a single top-level folder
    entries = list(staging.iterdir())
    src = entries[0] if len(entries) == 1 and entries[0].is_dir() else staging

    if backup.exists():
        shutil.rmtree(backup, ignore_errors=True)
    if app_root.exists():
        app_root.rename(backup)
    try:
        src.rename(app_root)
    except Exception:
        shutil.copytree(src, app_root, dirs_exist_ok=True)
    # cleanup staging remnants
    if staging.exists():
        shutil.rmtree(staging, ignore_errors=True)
    write_installed_version(version)
    return app_root


def get_latest_release() -> dict | None:
    try:
        return http_get_json(API_LATEST)
    except Exception as e:
        print(f"[updater] Falha ao consultar releases: {e}")
        return None


def ensure_updated() -> tuple[Path | None, str]:
    installed = read_installed_version()
    release = get_latest_release()
    if not release:
        app_root = base_dir() / "app"
        return (app_root if app_root.exists() else None, installed)

    tag = (release.get("tag_name") or "").lstrip("v").strip()
    asset = find_asset(release)
    if not asset:
        print(f"[updater] Release {tag} sem asset {ASSET_NAME}.")
        app_root = base_dir() / "app"
        return (app_root if app_root.exists() else None, installed)

    if tag and tag == installed and (base_dir() / "app").exists():
        print(f"[updater] Versão atual: {installed}")
        return base_dir() / "app", installed

    print(f"[updater] Atualizando {installed or 'nenhuma'} -> {tag} ...")
    tmp = Path(tempfile.gettempdir()) / f"clipforge-{tag}-{int(time.time())}.zip"
    try:
        download_file(asset["browser_download_url"], tmp)
        app_root = install_release(tmp, tag)
        print(f"[updater] Atualizado para {tag}")
        return app_root, tag
    except Exception as e:
        print(f"[updater] Falha na atualização: {e}")
        app_root = base_dir() / "app"
        return (app_root if app_root.exists() else None, installed)
    finally:
        try:
            tmp.unlink(missing_ok=True)
        except Exception:
            pass


def run_app(app_root: Path) -> int:
    # Prefer packaged exe, then iniciar.bat, then python backend
    exe = app_root / "ClipForgeServer.exe"
    bat = app_root / "iniciar.bat"
    if exe.exists():
        cmd = [str(exe)]
        cwd = str(app_root)
    elif bat.exists():
        cmd = ["cmd.exe", "/c", str(bat)]
        cwd = str(app_root)
    else:
        # Dev fallback: run uvicorn from source layout
        py = app_root / ".venv" / "Scripts" / "python.exe"
        if not py.exists():
            py = Path(sys.executable)
        cmd = [str(py), "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8765"]
        cwd = str(app_root / "backend") if (app_root / "backend").exists() else str(app_root)
        env = os.environ.copy()
        env["PYTHONPATH"] = str(app_root / "backend")
        print("[updater] Iniciando servidor...")
        return subprocess.call(cmd, cwd=cwd, env=env)

    print(f"[updater] Iniciando: {' '.join(cmd)}")
    return subprocess.call(cmd, cwd=cwd)


def main() -> int:
    print("ClipForge Launcher - auto update")
    app_root, ver = ensure_updated()
    if not app_root or not app_root.exists():
        print("[updater] Nenhuma instalação encontrada e não foi possível baixar release.")
        print(f"Verifique releases em https://github.com/{REPO}/releases")
        return 1
    return run_app(app_root)


if __name__ == "__main__":
    raise SystemExit(main())
