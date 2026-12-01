"""Smoke test the packaged desktop exe: upload -> transcribe -> render.

Usage: python scripts/e2e_smoke.py [path/to/ClipForge.exe]
Exits non-zero if any stage fails. Safe to run in CI or locally.
"""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import httpx

EXE = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("dist/ClipForge/ClipForge.exe")
PORT = 8766
BASE = f"http://127.0.0.1:{PORT}/api"


def fail(message: str, log: Path) -> None:
    print(f"SMOKE FAIL: {message}")
    if log.exists():
        print("--- app log (tail) ---")
        print("\n".join(log.read_text(encoding="utf-8", errors="replace").splitlines()[-40:]))
    raise SystemExit(2)


def main() -> None:
    if not EXE.exists():
        fail(f"Executável não encontrado: {EXE}", Path("nada"))
    tmp = Path(tempfile.mkdtemp(prefix="clipforge-smoke-"))
    log = tmp / "app.log"
    env = os.environ.copy()
    env.update({
        "CLIPFORGE_PORT": str(PORT),
        "CLIPFORGE_DATABASE_URL": f"sqlite:///{tmp / 'clipforge.db'}",
        "CLIPFORGE_STORAGE_DIR": str(tmp / "storage"),
        "CLIPFORGE_WHISPER_MODEL": "tiny",
    })
    handle = log.open("wb")
    proc = subprocess.Popen([str(EXE)], env=env, stdout=handle, stderr=subprocess.STDOUT)
    try:
        client = httpx.Client(timeout=120)
        health = None
        for _ in range(90):
            try:
                r = client.get(f"{BASE}/health", timeout=2)
                if r.status_code == 200:
                    health = r.json()
                    break
            except Exception:
                pass
            time.sleep(1)
        if not health:
            fail("app não ficou saudável em 90s", log)
        print("SMOKE HEALTH:", health)

        video = tmp / "sample.mp4"
        ffmpeg = shutil.which("ffmpeg") or "ffmpeg"
        gen = subprocess.run([
            ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
            "-f", "lavfi", "-i", "testsrc=size=640x360:rate=24",
            "-f", "lavfi", "-i", "sine=frequency=440:duration=20",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-c:a", "aac",
            "-shortest", str(video),
        ], capture_output=True, text=True, timeout=180)
        if gen.returncode != 0:
            fail(f"ffmpeg gerou vídeo de teste: {gen.stderr[-500:]}", log)

        project = client.post(f"{BASE}/projects", json={
            "name": "smoke", "source_type": "upload", "target_aspect": "9:16",
        }).json()
        with video.open("rb") as f:
            up = client.post(
                f"{BASE}/videos/upload",
                data={"project_id": str(project["id"])},
                files={"file": (video.name, f, "video/mp4")},
            )
        if up.status_code >= 400:
            fail(f"upload HTTP {up.status_code}: {up.text[:300]}", log)
        v = up.json()
        job = client.post(f"{BASE}/jobs/generate-clips", json={
            "project_id": project["id"], "video_id": v["id"],
            "max_clips": 1, "min_duration_sec": 5, "max_duration_sec": 10,
            "aspect": "9:16",
        }).json()

        final = None
        deadline = time.time() + 300
        while time.time() < deadline:
            j = client.get(f"{BASE}/jobs/{job['id']}").json()
            if j["status"] in ("completed", "failed", "canceled"):
                final = j
                break
            time.sleep(2)
        if not final:
            fail("job não terminou em 300s", log)
        print("SMOKE JOB:", final["status"], final.get("message"), final.get("error"))
        if final["status"] != "completed":
            fail(f"job terminou como {final['status']}: {final.get('error')}", log)

        clips = client.get(f"{BASE}/clips?project_id={project['id']}").json()
        ready = [c for c in clips if c["status"] == "ready"]
        if not ready:
            fail("nenhum corte foi renderizado", log)
        print(f"SMOKE PASS: {len(clips)} corte(s), {len(ready)} renderizado(s) -> {ready[0].get('output_path')}")
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=15)
        except subprocess.TimeoutExpired:
            proc.kill()
        handle.close()
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
