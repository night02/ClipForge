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
FFMPEG_URL = "https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip"


def base_dir() -> Path:
    local = os.environ.get("LOCALAPPDATA")
    if local:
        p = Path(local) / APP_DIR_NAME
    else:
        p = Path.home() / f".{APP_DIR_NAME.lower()}"
    p.mkdir(parents=True, exist_ok=True)
    return p


def deps_dir() -> Path:
    p = base_dir() / "deps"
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


def download_file(url: str, dest: Path, label: str = "download") -> None:
    req = Request(url, headers={"User-Agent": "ClipForge-Updater"})
    with urlopen(req, timeout=300) as resp, dest.open("wb") as f:
        total = resp.headers.get("Content-Length")
        total = int(total) if total and total.isdigit() else None
        read = 0
        last_pct = -1
        while True:
            chunk = resp.read(1024 * 1024)
            if not chunk:
                break
            f.write(chunk)
            read += len(chunk)
            if total:
                pct = int(read * 100 / total)
                if pct >= last_pct + 10:
                    print(f"[updater] {label}: {pct}% ({read // (1024*1024)}MB/{total // (1024*1024)}MB)")
                    last_pct = pct
        if total and last_pct < 100:
            print(f"[updater] {label}: 100%")


def find_asset(release: dict) -> dict | None:
    for a in release.get("assets", []):
        if a.get("name") == ASSET_NAME:
            return a
    return None


def _kill_running_app() -> None:
    """Stop a running app before replacing its files (Windows locks loaded exes)."""
    if os.name != "nt":
        return
    try:
        subprocess.run(
            ["taskkill", "/IM", "ClipForge.exe", "/F"],
            capture_output=True,
            timeout=15,
        )
        time.sleep(1.5)
    except Exception:
        pass


def install_release(zip_path: Path, version: str) -> Path:
    _kill_running_app()
    app_root = base_dir() / "app"
    staging = base_dir() / "staging"
    backup = base_dir() / "backup"
    if staging.exists():
        shutil.rmtree(staging, ignore_errors=True)
    staging.mkdir(parents=True, exist_ok=True)

    with zipfile.ZipFile(zip_path, "r") as z:
        z.extractall(staging)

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
        download_file(asset["browser_download_url"], tmp, label=f"ClipForge {tag}")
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


def _find_ffmpeg_bin(root: Path) -> Path | None:
    for name in ("ffmpeg.exe", "ffmpeg"):
        for p in root.rglob(name):
            if p.is_file():
                b = p.parent
                probe = b / ("ffprobe.exe" if os.name == "nt" else "ffprobe")
                if probe.exists():
                    return b
    return None


def ensure_ffmpeg() -> str | None:
    """Ensure ffmpeg/ffprobe available; install to LOCALAPPDATA deps if missing. Returns bin dir added."""
    if shutil.which("ffmpeg") and shutil.which("ffprobe"):
        print("[deps] FFmpeg encontrado no PATH.")
        return None

    ff_dir = deps_dir() / "ffmpeg"
    existing_bin = _find_ffmpeg_bin(ff_dir) if ff_dir.exists() else None
    if existing_bin:
        os.environ["PATH"] = str(existing_bin) + os.pathsep + os.environ.get("PATH", "")
        print(f"[deps] FFmpeg encontrado em {existing_bin}")
        return str(existing_bin)

    if os.name != "nt":
        print("[deps] FFmpeg não encontrado. Instale ffmpeg/ffprobe pelo gerenciador de pacotes do sistema.")
        return None

    print("[deps] FFmpeg não encontrado. Baixando instalação automática (essentials)...")
    tmp = Path(tempfile.gettempdir()) / f"ffmpeg-essentials-{int(time.time())}.zip"
    staging = deps_dir() / "ffmpeg_staging"
    try:
        download_file(FFMPEG_URL, tmp, label="FFmpeg")
        if staging.exists():
            shutil.rmtree(staging, ignore_errors=True)
        staging.mkdir(parents=True, exist_ok=True)
        with zipfile.ZipFile(tmp, "r") as z:
            z.extractall(staging)
        bin_dir = _find_ffmpeg_bin(staging)
        if not bin_dir:
            raise RuntimeError("ffmpeg.exe não encontrado no pacote baixado")
        # move extracted tree into deps/ffmpeg
        if ff_dir.exists():
            shutil.rmtree(ff_dir, ignore_errors=True)
        # Prefer moving the top-level extracted folder
        top = list(staging.iterdir())
        src = top[0] if len(top) == 1 and top[0].is_dir() else staging
        shutil.move(str(src), str(ff_dir))
        bin_dir = _find_ffmpeg_bin(ff_dir)
        if not bin_dir:
            raise RuntimeError("Falha ao localizar bin do FFmpeg após instalação")
        os.environ["PATH"] = str(bin_dir) + os.pathsep + os.environ.get("PATH", "")
        print(f"[deps] FFmpeg instalado em {bin_dir}")
        return str(bin_dir)
    except Exception as e:
        print(f"[deps] Falha ao instalar FFmpeg automaticamente: {e}")
        print("[deps] Instale manualmente: https://www.gyan.dev/ffmpeg/builds/ e adicione ao PATH.")
        return None
    finally:
        try:
            tmp.unlink(missing_ok=True)
        except Exception:
            pass
        try:
            if staging.exists():
                shutil.rmtree(staging, ignore_errors=True)
        except Exception:
            pass


def run_app(app_root: Path) -> int:
    exe = app_root / "ClipForge.exe"
    bat = app_root / "iniciar.bat"
    env = os.environ.copy()  # includes PATH possibly updated by ensure_ffmpeg
    if exe.exists():
        cmd = [str(exe)]
        cwd = str(app_root)
    elif bat.exists():
        cmd = ["cmd.exe", "/c", str(bat)]
        cwd = str(app_root)
    else:
        py = app_root / ".venv" / "Scripts" / "python.exe"
        if not py.exists():
            py = Path(sys.executable)
        env["PYTHONPATH"] = str(app_root / "backend")
        cmd = [str(py), "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8765"]
        cwd = str(app_root / "backend") if (app_root / "backend").exists() else str(app_root)

    print(f"[updater] Iniciando: {' '.join(cmd)}")
    return subprocess.call(cmd, cwd=cwd, env=env)


def main() -> int:
    print("ClipForge Launcher - auto update")
    try:
        ensure_ffmpeg()
    except Exception as e:
        print(f"[deps] Aviso: verificação de dependências falhou: {e}")
    app_root, _ver = ensure_updated()
    if not app_root or not app_root.exists():
        print("[updater] Nenhuma instalação encontrada e não foi possível baixar release.")
        print(f"Verifique releases em https://github.com/{REPO}/releases")
        return 1
    return run_app(app_root)


if __name__ == "__main__":
    raise SystemExit(main())
