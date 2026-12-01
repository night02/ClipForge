from __future__ import annotations

import re
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import yt_dlp

from app.core.config import settings
from app.services.storage_service import unique_path


SUPPORTED_PLATFORMS = {
    "youtube": {
        "name": "YouTube",
        "patterns": [
            r"(?:https?://)?(?:www\.)?youtube\.com/watch\?v=",
            r"(?:https?://)?(?:www\.)?youtube\.com/shorts/",
            r"(?:https?://)?(?:www\.)?youtube\.com/live/",
            r"(?:https?://)?youtu\.be/",
            r"(?:https?://)?(?:www\.)?youtube\.com/embed/",
        ],
    },
    "twitch": {
        "name": "Twitch",
        "patterns": [
            r"(?:https?://)?(?:www\.)?twitch\.tv/videos/",
            r"(?:https?://)?(?:www\.)?twitch\.tv/.+/video/",
            r"(?:https?://)?clips\.twitch\.tv/",
        ],
    },
    "kick": {
        "name": "Kick",
        "patterns": [
            r"(?:https?://)?(?:www\.)?kick\.com/",
        ],
    },
}


class URLImportError(RuntimeError):
    pass


def detect_platform(url: str) -> str | None:
    """Detect the platform from a URL. Returns platform key or None."""
    for platform, info in SUPPORTED_PLATFORMS.items():
        for pattern in info["patterns"]:
            if re.search(pattern, url, re.IGNORECASE):
                return platform
    # Check if it's a generic video URL
    parsed = urlparse(url)
    if parsed.scheme in ("http", "https") and parsed.netloc:
        return "generic"
    return None


def validate_url(url: str) -> tuple[bool, str, str | None]:
    """Validate a URL. Returns (is_valid, message, platform)."""
    if not url or not url.strip():
        return False, "URL vazia.", None

    url = url.strip()
    parsed = urlparse(url)

    if parsed.scheme not in ("http", "https"):
        return False, "URL deve começar com http:// ou https://.", None

    if not parsed.netloc:
        return False, "URL inválida: domínio não encontrado.", None

    platform = detect_platform(url)
    if platform is None:
        return False, "Plataforma não reconhecida. Suportadas: YouTube, Twitch, Kick e URLs de vídeo direto.", None

    return True, f"URL válida ({SUPPORTED_PLATFORMS.get(platform, {}).get('name', platform)})", platform


def get_video_info(url: str) -> dict[str, Any]:
    """Extract video metadata without downloading."""
    ydl_opts = {
        "quiet": True,
        "no_warnings": True,
        "skip_download": True,
        "extract_flat": False,
        "retries": 3,
        "fragment_retries": 3,
    }
    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=False)
    except Exception as e:
        err_msg = str(e)
        if "page needs to be reloaded" in err_msg.lower() or "reloaded" in err_msg.lower():
            raise URLImportError(
                "YouTube mudou sua estrutura de página. O yt-dlp foi atualizado, mas pode ser necessário tentar novamente. "
                "Se o erro persistir, tente atualizar o yt-dlp: pip install --upgrade yt-dlp"
            ) from e
        if "video unavailable" in err_msg.lower() or "private video" in err_msg.lower():
            raise URLImportError("Vídeo indisponível ou privado. Verifique se o vídeo é público.") from e
        if "sign in" in err_msg.lower() or "login" in err_msg.lower():
            raise URLImportError("Este vídeo requer login. Vídeos com restrição de idade ou privados não são suportados.") from e
        raise URLImportError(f"Falha ao extrair informações: {err_msg}") from e

    if not info:
        raise URLImportError("Não foi possível obter informações do vídeo.")

    # Check for DRM or restricted content
    if info.get("is_live"):
        # Live streams are handled differently
        pass

    duration = info.get("duration")
    title = info.get("title", "video")
    thumbnail = info.get("thumbnail")
    uploader = info.get("uploader") or info.get("channel") or info.get("creator")

    # Get best format info
    formats = info.get("formats", [])
    best_video = None
    for f in formats:
        if f.get("vcodec") and f.get("vcodec") != "none":
            if best_video is None or (f.get("height") or 0) > (best_video.get("height") or 0):
                best_video = f

    return {
        "title": title,
        "duration_sec": float(duration) if duration else None,
        "thumbnail": thumbnail,
        "uploader": uploader,
        "platform": detect_platform(url),
        "width": best_video.get("width") if best_video else info.get("width"),
        "height": best_video.get("height") if best_video else info.get("height"),
        "filesize_approx": info.get("filesize_approx") or info.get("filesize"),
        "is_live": bool(info.get("is_live")),
        "webpage_url": info.get("webpage_url") or url,
    }


def download_video(url: str, dest_dir: Path, *, max_height: int = 1080, progress_callback=None) -> Path:
    """Download video from URL using yt-dlp. Returns path to downloaded file."""
    dest_dir.mkdir(parents=True, exist_ok=True)

    # Output template
    outtmpl = str(dest_dir / "%(title).100s-%(id)s.%(ext)s")

    ydl_opts = {
        "format": f"bestvideo[height<={max_height}]+bestaudio/best[height<={max_height}]/best",
        "outtmpl": outtmpl,
        "merge_output_format": "mp4",
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
        "retries": 3,
        "fragment_retries": 3,
        # Avoid DRM-protected content
        "allow_unplayable_formats": False,
    }

    if progress_callback:
        def _progress_hook(d):
            if d["status"] == "downloading":
                total = d.get("total_bytes") or d.get("total_bytes_estimate")
                downloaded = d.get("downloaded_bytes", 0)
                if total and total > 0:
                    pct = downloaded / total
                    progress_callback(pct, downloaded, total)
            elif d["status"] == "finished":
                progress_callback(1.0, d.get("downloaded_bytes", 0), d.get("total_bytes", 0))

        ydl_opts["progress_hooks"] = [_progress_hook]

    try:
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=True)
            if not info:
                raise URLImportError("Download falhou: sem informações.")
            # Get the downloaded file path
            filename = ydl.prepare_filename(info)
            # Handle merged format (mp4)
            if not Path(filename).exists():
                # Try with mp4 extension
                base = Path(filename).with_suffix("")
                for ext in [".mp4", ".mkv", ".webm"]:
                    cand = base.with_suffix(ext)
                    if cand.exists():
                        filename = str(cand)
                        break
    except Exception as e:
        raise URLImportError(f"Falha no download: {e}") from e

    downloaded_path = Path(filename)
    if not downloaded_path.exists():
        # Search for the file in dest_dir
        files = sorted(dest_dir.iterdir(), key=lambda p: p.stat().st_mtime, reverse=True)
        if files:
            downloaded_path = files[0]
        else:
            raise URLImportError("Arquivo baixado não encontrado.")

    return downloaded_path
