# ClipForge - Status de Implementação

Data: 2026-12-01
Versão atual: 0.3.17

## Implementado (funcional)

- **Desktop app (PyWebView)** com auto-updater (launcher) e instalador NSIS.
- **Backend FastAPI** com SQLite/SQLAlchemy, CORS, lifespan, serving do frontend buildado.
- **Configuração centralizada** em `backend/app/core/config.py`.
- **Modelos DB**: Project, VideoAsset, Job, Clip, Transcript/TranscriptSegment, Setting, SocialAccount, Batch, LiveSession, Preset, PublishJob.
- **API**: health, settings/ai, projects, videos (upload, URL import), transcripts (diarização), jobs (geração de cortes, cancelamento cooperativo), clips (render, trim, split, frames, subtítulos), editor (stream com range, info), media (arquivo, biblioteca), social (contas, OAuth/PKCE, refresh, teste), batch, live, face, subtitles, presets, publish (fila, run, retry, cancel), system (resources, crash-reports, whats-new).
- **Pipeline**: transcrição Faster-Whisper (cache, VAD fallback), IA configurável (OpenAI/Gemini/Groq/OpenRouter/Ollama/OpenCode Zen/custom) ou seleção local offline (transcrição + energia de áudio via PCM), render FFmpeg com legendas ASS, face tracking.
- **Frontend React+TS+Vite+Tailwind** dark premium, PT-BR: Dashboard (métricas), Novo projeto, Meus vídeos, Cortes gerados (render, presets, publicação), Editor (player, timeline, trim, split, transcrição com busca/click-to-seek, preview), Biblioteca de mídia, Processamento em lote, Lives, Publicações (contas + OAuth + fila), Configurações (IA, diagnóstico, whats-new), Assistente de primeira execução.
- **Segurança**: DPAPI para chaves/tokens, redação em logs, crash reports locais.
- **Logs**: rotação, máscara de segredos, relatórios de erro.
- **CI/CD**: testes + build frontend em push/PR; release automático em tags v* (smoke test do .exe).
- **Testes**: 73+ passando (backend).

## Funcionalidades parciais / em evolução
- **Publicação automática**: YouTube (upload resumável) implementado; TikTok/Instagram/X marcados como não suportados (honesto).
- **Editor visual**: timeline básica, split, trim; legendas animadas avançadas e marca d'água pendentes.
- **Lives**: captura e análise implementadas; UI básica.

## Como iniciar
1. `instalar.bat`
2. `iniciar.bat` (ou `python backend/desktop.py`)
3. Abrir `http://127.0.0.1:8765`

## Testes
- `pytest` — 73+ passed
- `npm run build` — sucesso
