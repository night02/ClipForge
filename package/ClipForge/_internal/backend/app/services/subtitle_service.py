from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from app.models.clip import Clip
from app.models.transcript import Transcript, TranscriptSegment
from app.models.video import VideoAsset
from app.services.storage_service import storage_path


# ---------------------------------------------------------------------------
# ASS style definitions
# ---------------------------------------------------------------------------

# Each style: (name, primary, secondary, outline, bold, outline_size, shadow, fontsize_base, karaoke)
# Colors in ASS BGR: &HAABBGGRR
STYLES = {
    "classic": {
        "font": "Arial",
        "primary": "&H00FFFFFF",
        "secondary": "&H00FFFFFF",
        "outline": "&H00000000",
        "bold": 0,
        "outline_size": 2,
        "shadow": 1,
        "fontsize_base": 50,
        "karaoke": False,
        "fade": False,
    },
    "viral": {
        "font": "Arial",
        "primary": "&H00FFFFFF",
        "secondary": "&H0000FFFF",  # yellow highlight
        "outline": "&H00000000",
        "bold": -1,
        "outline_size": 3,
        "shadow": 0,
        "fontsize_base": 56,
        "karaoke": True,
        "fade": False,
    },
    "neon": {
        "font": "Arial",
        "primary": "&H00FFFFFF",
        "secondary": "&H00FF80FF",  # light purple highlight
        "outline": "&H00FF00FF",  # purple outline (glow)
        "bold": -1,
        "outline_size": 4,
        "shadow": 0,
        "fontsize_base": 54,
        "karaoke": True,
        "fade": False,
    },
    "minimalist": {
        "font": "Arial",
        "primary": "&H00FFFFFF",
        "secondary": "&H00FFFFFF",
        "outline": "&H00000000",
        "bold": 0,
        "outline_size": 0,
        "shadow": 0,
        "fontsize_base": 40,
        "karaoke": False,
        "fade": False,
    },
    "dynamic": {
        "font": "Arial",
        "primary": "&H00FFFFFF",
        "secondary": "&H0000FFFF",  # yellow highlight
        "outline": "&H00000000",
        "bold": -1,
        "outline_size": 3,
        "shadow": 2,
        "fontsize_base": 52,
        "karaoke": True,
        "fade": True,
    },
}


def _ass_time(seconds: float) -> str:
    """Convert seconds to ASS time format H:MM:SS.cc"""
    seconds = max(0.0, seconds)
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = seconds % 60
    whole = int(s)
    frac = int(round((s - whole) * 100))
    if frac >= 100:
        frac = 99
    return f"{h}:{m:02d}:{whole:02d}.{frac:02d}"


def _escape_ass_text(text: str) -> str:
    """Escape special characters for ASS text."""
    text = text.replace("\\", "\\\\")
    text = text.replace("{", "\\{")
    text = text.replace("}", "\\}")
    # Replace newlines with ASS line break
    text = text.replace("\n", "\\N")
    return text


def _font_size(style: dict, width: int) -> int:
    base = style["fontsize_base"]
    scale = width / 1080.0
    return max(16, int(base * scale))


def generate_ass(
    db: Session,
    clip: Clip,
    *,
    style_name: str = "classic",
    width: int = 1080,
    height: int = 1920,
) -> str:
    """Generate ASS subtitle content for a clip.

    Uses word-level timing from transcript if available.
    Returns the ASS content as a string.
    """
    style = STYLES.get(style_name, STYLES["classic"])
    video = db.get(VideoAsset, clip.video_id) if clip.video_id else None
    transcript = None
    if video:
        transcript = db.query(Transcript).filter(Transcript.video_id == video.id).first()

    clip_start = clip.start_sec
    clip_end = clip.end_sec
    clip_duration = clip_end - clip_start

    fs = _font_size(style, width)

    # Build ASS header
    lines = []
    lines.append("[Script Info]")
    lines.append("Title: ClipForge Subtitles")
    lines.append("ScriptType: v4.00+")
    lines.append("WrapStyle: 0")
    lines.append("ScaledBorderAndShadow: yes")
    lines.append("YCbCr Matrix: TV.601")
    lines.append(f"PlayResX: {width}")
    lines.append(f"PlayResY: {height}")
    lines.append("")

    lines.append("[V4+ Styles]")
    lines.append(
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, "
        "OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, "
        "ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, "
        "MarginL, MarginR, MarginV, Encoding"
    )
    border_style = 1 if style["outline_size"] > 0 else 3
    lines.append(
        f"Style: Default,{style['font']},{fs},{style['primary']},{style['secondary']},"
        f"{style['outline']},&H00000000,{style['bold']},0,0,0,100,100,0,0,"
        f"{border_style},{style['outline_size']},{style['shadow']},2,20,20,60,1"
    )
    lines.append("")

    lines.append("[Events]")
    lines.append(
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text"
    )

    # Collect dialogue lines from transcript
    dialogues = _build_dialogues(transcript, clip_start, clip_end, style)

    for d in dialogues:
        start = _ass_time(d["start"])
        end = _ass_time(d["end"])
        text = d["text"]
        effect = d.get("effect", "")
        lines.append(f"Dialogue: 0,{start},{end},Default,,0,0,0,{effect},{text}")

    return "\n".join(lines) + "\n"


def _build_dialogues(transcript, clip_start, clip_end, style) -> list[dict[str, Any]]:
    """Build list of dialogue entries with timing and text."""
    dialogues = []

    if not transcript or not transcript.segments:
        return dialogues

    karaoke = style["karaoke"]
    fade = style["fade"]

    for seg in transcript.segments:
        # Segment time relative to clip
        seg_start = max(clip_start, seg.start_sec)
        seg_end = min(clip_end, seg.end_sec)
        if seg_end <= seg_start:
            continue

        rel_start = seg_start - clip_start
        rel_end = seg_end - clip_start

        # Try word-level timing
        words = []
        if seg.words_json:
            try:
                import json

                wdata = json.loads(seg.words_json)
                for w in wdata:
                    w_start = max(clip_start, float(w.get("start", seg.start_sec)))
                    w_end = min(clip_end, float(w.get("end", seg.end_sec)))
                    if w_end <= w_start:
                        continue
                    word_text = str(w.get("word", "")).strip()
                    if not word_text:
                        continue
                    words.append({
                        "start": w_start - clip_start,
                        "end": w_end - clip_start,
                        "text": word_text,
                    })
            except Exception:
                words = []

        if karaoke and words:
            # Build karaoke text with \k tags
            text_parts = []
            for i, w in enumerate(words):
                # duration in centiseconds for this word
                dur_cs = int(round((w["end"] - w["start"]) * 100))
                dur_cs = max(1, dur_cs)
                text_parts.append(f"{{\\k{dur_cs}}}{_escape_ass_text(w['text'])}")
            text = " ".join(text_parts)
            # Adjust end time to last word end
            if words:
                rel_end = max(rel_end, words[-1]["end"])
            effect = "\\fad(200,0)" if fade else ""
            if effect:
                text = f"{{{effect}}}{text}"
            dialogues.append({
                "start": rel_start,
                "end": rel_end,
                "text": text,
                "effect": "",
            })
        else:
            # Whole segment at once
            text = _escape_ass_text(seg.text.strip())
            if not text:
                continue
            effect = "\\fad(200,0)" if fade else ""
            if effect:
                text = f"{{{effect}}}{text}"
            dialogues.append({
                "start": rel_start,
                "end": rel_end,
                "text": text,
                "effect": "",
            })

    # Merge overlapping/adjacent dialogues for same time (optional)
    # For simplicity, keep as-is

    return dialogues


def save_ass_file(content: str, path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return path


def generate_ass_for_clip(
    db: Session,
    clip: Clip,
    *,
    style_name: str = "classic",
    width: int = 1080,
    height: int = 1920,
    output_dir: Path | None = None,
) -> Path:
    """Generate an ASS file for a clip and save it. Returns the file path."""
    content = generate_ass(db, clip, style_name=style_name, width=width, height=height)
    if output_dir is None:
        output_dir = storage_path("temp")
    filename = f"clip_{clip.id}_{style_name}.ass"
    path = output_dir / filename
    save_ass_file(content, path)
    return path
