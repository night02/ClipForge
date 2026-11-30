from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import cv2
import numpy as np

from app.core.config import settings


class FaceTrackingError(RuntimeError):
    pass


def _load_cascade() -> cv2.CascadeClassifier:
    # Try OpenCV's built-in cascade first
    cascade_path = cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
    cascade = cv2.CascadeClassifier(cascade_path)
    if cascade.empty():
        raise FaceTrackingError(f"Não foi possível carregar cascade: {cascade_path}")
    return cascade


def detect_faces_in_frame(frame: np.ndarray, cascade: cv2.CascadeClassifier) -> list[tuple[int, int, int, int]]:
    """Return list of (x, y, w, h) face bounding boxes."""
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    gray = cv2.equalizeHist(gray)
    faces = cascade.detectMultiScale(
        gray,
        scaleFactor=1.1,
        minNeighbors=5,
        minSize=(30, 30),
        flags=cv2.CASCADE_SCALE_IMAGE,
    )
    if len(faces) == 0:
        return []
    return [(int(x), int(y), int(w), int(h)) for (x, y, w, h) in faces]


def analyze_video_faces(
    video_path: str | Path,
    start_sec: float = 0.0,
    end_sec: float | None = None,
    sample_interval: float = 0.5,
    max_samples: int = 60,
) -> dict[str, Any]:
    """Analyze face positions in a video segment.

    Returns dict with:
    - faces_found: bool
    - face_count: total faces detected across samples
    - avg_center_x: average horizontal center (0-1 normalized)
    - avg_center_y: average vertical center (0-1 normalized)
    - face_size_ratio: average face area / frame area
    - tracking_points: list of {time, center_x, center_y, face_count}
    - recommended_crop_x: suggested horizontal crop offset (0-1)
    """
    path = Path(video_path)
    if not path.exists():
        raise FaceTrackingError(f"Arquivo não encontrado: {path}")

    cap = cv2.VideoCapture(str(path))
    if not cap.isOpened():
        raise FaceTrackingError(f"Não foi possível abrir vídeo: {path}")

    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)

    if width == 0 or height == 0:
        cap.release()
        raise FaceTrackingError("Dimensões de vídeo inválidas")

    if end_sec is None:
        end_sec = total_frames / fps if total_frames > 0 else 0.0
    end_sec = min(end_sec, total_frames / fps if total_frames > 0 else end_sec)

    cascade = _load_cascade()

    # Calculate sample times
    duration = end_sec - start_sec
    if duration <= 0:
        cap.release()
        return {"faces_found": False, "face_count": 0, "tracking_points": []}

    num_samples = min(max_samples, max(1, int(duration / sample_interval)))
    sample_times = [start_sec + (i * duration / num_samples) for i in range(num_samples)]

    tracking_points = []
    all_centers_x = []
    all_centers_y = []
    total_face_count = 0

    for t in sample_times:
        frame_idx = int(t * fps)
        cap.set(cv2.CAP_PROP_POS_FRAMES, frame_idx)
        ret, frame = cap.read()
        if not ret or frame is None:
            continue

        faces = detect_faces_in_frame(frame, cascade)
        face_count = len(faces)

        if face_count > 0:
            # Use the largest face (main subject)
            largest = max(faces, key=lambda f: f[2] * f[3])
            x, y, w, h = largest
            center_x = (x + w / 2) / width
            center_y = (y + h / 2) / height
            face_area_ratio = (w * h) / (width * height)
            total_face_count += face_count
            all_centers_x.append(center_x)
            all_centers_y.append(center_y)
        else:
            center_x = 0.5
            center_y = 0.5
            face_area_ratio = 0.0

        tracking_points.append({
            "time": round(t, 3),
            "center_x": round(center_x, 4),
            "center_y": round(center_y, 4),
            "face_count": face_count,
            "face_area_ratio": round(face_area_ratio, 4),
        })

    cap.release()

    faces_found = len(all_centers_x) > 0

    if faces_found:
        avg_cx = float(np.mean(all_centers_x))
        avg_cy = float(np.mean(all_centers_y))
    else:
        avg_cx = 0.5
        avg_cy = 0.5

    # Recommended crop X: center the crop window on the average face position
    # For 9:16 from 16:9, crop width is ~56.25% of original
    crop_width_ratio = 9 / 16 / (width / height) if (width / height) > (9 / 16) else 1.0
    # Clamp to valid range
    crop_width_ratio = min(1.0, max(0.3, crop_width_ratio))
    # Center crop on face
    half_crop = crop_width_ratio / 2
    crop_x = max(half_crop, min(1.0 - half_crop, avg_cx))
    recommended_crop_x = crop_x - half_crop  # left edge as fraction

    return {
        "faces_found": faces_found,
        "face_count": total_face_count,
        "avg_center_x": round(avg_cx, 4),
        "avg_center_y": round(avg_cy, 4),
        "tracking_points": tracking_points,
        "recommended_crop_x": round(recommended_crop_x, 4),
        "crop_width_ratio": round(crop_width_ratio, 4),
        "video_width": width,
        "video_height": height,
        "sample_count": len(tracking_points),
    }


def compute_smart_crop_filter(
    analysis: dict[str, Any],
    target_w: int,
    target_h: int,
) -> str:
    """Build an FFmpeg crop filter string based on face analysis.

    Uses a fixed crop offset centered on the average face position.
    Falls back to center crop if no faces found.
    """
    if not analysis.get("faces_found"):
        # Center crop fallback
        return f"scale={target_w}:{target_h}:force_original_aspect_ratio=increase,crop={target_w}:{target_h},setsar=1"

    crop_x_frac = analysis["recommended_crop_x"]
    crop_width_ratio = analysis["crop_width_ratio"]
    src_w = analysis["video_width"]
    src_h = analysis["video_height"]

    # Calculate pixel crop values
    crop_w = int(src_w * crop_width_ratio)
    crop_w = crop_w - (crop_w % 2)  # ensure even
    crop_x = int(src_w * crop_x_frac)
    crop_x = max(0, min(src_w - crop_w, crop_x))

    # Scale to target
    return (
        f"crop={crop_w}:{src_h}:{crop_x}:0,"
        f"scale={target_w}:{target_h}:force_original_aspect_ratio=increase,"
        f"crop={target_w}:{target_h},setsar=1"
    )


def save_analysis(analysis: dict[str, Any], path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(analysis, indent=2, ensure_ascii=False), encoding="utf-8")
    return path
