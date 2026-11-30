from __future__ import annotations

import json
from typing import Any

import httpx

from app.schemas.settings import AIProviderConfig


class AIServiceError(RuntimeError):
    pass


def _build_chat_url(cfg: AIProviderConfig) -> str:
    base = (cfg.base_url or "").rstrip("/")
    if not base:
        # sensible defaults for known providers; user can override
        if cfg.provider == "openai":
            base = "https://api.openai.com/v1"
        elif cfg.provider == "groq":
            base = "https://api.groq.com/openai/v1"
        elif cfg.provider == "openrouter":
            base = "https://openrouter.ai/api/v1"
        elif cfg.provider == "opencode-zen":
            base = "https://opencode.ai/zen/v1"
        elif cfg.provider == "ollama":
            base = "http://127.0.0.1:11434/v1"
        else:
            raise AIServiceError("Base URL da IA não configurada.")
    if base.endswith("/chat/completions"):
        return base
    return base + "/chat/completions"


def _headers(cfg: AIProviderConfig) -> dict[str, str]:
    h = {"Content-Type": "application/json"}
    if cfg.api_key:
        # OpenCode Zen uses x-api-key header
        if cfg.provider == "opencode-zen":
            h["x-api-key"] = cfg.api_key
        else:
            h["Authorization"] = f"Bearer {cfg.api_key}"
    # OpenRouter recommends these headers; harmless otherwise
    if cfg.provider == "openrouter":
        h.setdefault("HTTP-Referer", "http://localhost:8765")
        h.setdefault("X-Title", "ClipForge")
    return h


def _extract_json(text: str) -> Any:
    text = text.strip()
    if text.startswith("```"):
        # strip fenced block
        lines = text.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        text = "\n".join(lines).strip()
    # try direct
    try:
        return json.loads(text)
    except Exception:
        pass
    # find first object/array
    for start_char, end_char in [("{", "}"), ("[", "]")]:
        s = text.find(start_char)
        e = text.rfind(end_char)
        if s != -1 and e != -1 and e > s:
            try:
                return json.loads(text[s : e + 1])
            except Exception:
                continue
    raise AIServiceError("Resposta da IA não é JSON válido.")


def chat_completion_json(cfg: AIProviderConfig, system: str, user: str) -> Any:
    if not cfg.model:
        raise AIServiceError("Modelo de IA não configurado.")
    url = _build_chat_url(cfg)
    body: dict[str, Any] = {
        "model": cfg.model,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        "temperature": cfg.temperature if cfg.temperature is not None else 0.3,
    }
    if cfg.max_tokens:
        body["max_tokens"] = cfg.max_tokens
    # Ask for JSON when supported; harmless if ignored.
    body["response_format"] = {"type": "json_object"}

    with httpx.Client(timeout=cfg.timeout) as client:
        resp = client.post(url, headers=_headers(cfg), json=body)
        if resp.status_code >= 400:
            # retry once without response_format (some providers reject it)
            body.pop("response_format", None)
            resp2 = client.post(url, headers=_headers(cfg), json=body)
            if resp2.status_code >= 400:
                detail = resp2.text[:500]
                raise AIServiceError(f"Erro IA ({resp2.status_code}): {detail}")
            resp = resp2
        data = resp.json()

    try:
        content = data["choices"][0]["message"]["content"]
    except Exception as e:
        raise AIServiceError(f"Resposta IA inesperada: {str(data)[:500]}") from e
    if isinstance(content, list):
        # some providers return structured parts
        content = "\n".join([p.get("text", "") if isinstance(p, dict) else str(p) for p in content])
    return _extract_json(str(content))


CLIP_SYSTEM_PROMPT = """Você é um editor especialista em cortes virais para redes sociais.
Retorne SOMENTE JSON válido. Não inclua markdown, comentários ou texto fora do JSON.
Formato obrigatório:
{
  "clips": [
    {
      "start_sec": number,
      "end_sec": number,
      "title": string,
      "description": string,
      "category": string,
      "rationale": string,
      "score": number,
      "transcript_text": string
    }
  ]
}
Regras:
- Use apenas timestamps dentro da duração real do vídeo e baseados nos segmentos fornecidos.
- Não invente falas; transcript_text deve refletir o trecho real.
- score de 0 a 100 (estimativa editorial, não garantia).
- start_sec < end_sec.
- Prefira trechos com contexto completo, sem cortar no meio de palavras/frases.
"""


def suggest_clips(cfg: AIProviderConfig, *, transcript_payload: dict[str, Any], video_duration: float, max_clips: int = 5, min_dur: float = 15, max_dur: float = 60) -> list[dict[str, Any]]:
    user = json.dumps({
        "task": "Selecione os melhores momentos para cortes curtos.",
        "video_duration_sec": video_duration,
        "max_clips": max_clips,
        "min_duration_sec": min_dur,
        "max_duration_sec": max_dur,
        "transcript": transcript_payload,
    }, ensure_ascii=False)

    last_err = None
    for attempt in range(2):
        try:
            raw = chat_completion_json(cfg, CLIP_SYSTEM_PROMPT, user if attempt == 0 else user + "\nIMPORTANTE: responda apenas JSON válido no formato exigido.")
            clips = raw.get("clips") if isinstance(raw, dict) else raw
            if not isinstance(clips, list):
                raise AIServiceError("Campo 'clips' ausente ou inválido.")
            cleaned = []
            for c in clips:
                if not isinstance(c, dict):
                    continue
                try:
                    start = float(c.get("start_sec"))
                    end = float(c.get("end_sec"))
                except Exception:
                    continue
                if not (0 <= start < end <= video_duration + 0.5):
                    continue
                dur = end - start
                if dur < max(3, min_dur * 0.5) or dur > max_dur * 1.5:
                    # allow mild flexibility but reject absurd
                    if dur < 3 or dur > max_dur * 2:
                        continue
                score = c.get("score", 0)
                try:
                    score = float(score)
                except Exception:
                    score = 0.0
                score = max(0.0, min(100.0, score))
                cleaned.append({
                    "start_sec": round(max(0.0, start), 3),
                    "end_sec": round(min(video_duration, end), 3),
                    "title": str(c.get("title") or "Corte sugerido")[:300],
                    "description": str(c.get("description") or "")[:2000],
                    "category": str(c.get("category") or "geral")[:100],
                    "rationale": str(c.get("rationale") or "")[:2000],
                    "score": score,
                    "transcript_text": str(c.get("transcript_text") or "")[:4000],
                })
            # dedupe/sort
            cleaned.sort(key=lambda x: x["score"], reverse=True)
            return cleaned[:max_clips]
        except Exception as e:
            last_err = e
    raise AIServiceError(f"Falha ao obter cortes da IA: {last_err}")
