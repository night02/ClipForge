# ClipForge - Status de Implementação (MVP inicial)

Data: 2026-11-30

## Implementado (funcional neste workspace)

- **Estrutura base do projeto** em `ClipForge/` com backend/frontend/storage/database/tests/scripts/config.
- **Backend FastAPI** com SQLite/SQLAlchemy, CORS, lifespan, serving do frontend buildado (`frontend/dist`).
- **Configuração centralizada** em `backend/app/core/config.py` (nome do app, host/porta, storage, DB, CORS, defaults IA/whisper).
- **Modelos DB**: Project, VideoAsset, Job, Clip, Transcript/TranscriptSegment, Setting.
- **API implementada**:
  - `GET /api/health`
  - `GET/PUT /api/settings/ai` (API key mascarada na resposta)
  - `POST /api/settings/ai/test` (testa conexão com provedor configurado)
  - `GET/POST /api/projects`
  - `GET /api/videos`, `POST /api/videos/upload` (valida extensão, salva, ffprobe)
  - `GET /api/videos/{id}/transcript`
  - `GET/POST /api/jobs`, `GET /api/jobs/{id}`, `POST /api/jobs/generate-clips`, `POST /api/jobs/{id}/cancel` (cancelamento cooperativo limitado)
  - `GET/PATCH /api/clips`, `POST /api/clips/{id}/render`
  - `GET /api/media/file?path=...` (restrito ao storage)
- **Pipeline MVP real** (`generate_clips`): transcreve com Faster-Whisper (cache por vídeo), chama IA configurável para sugerir cortes em JSON validado (timestamps dentro da duração), cria clips no DB e renderiza o primeiro corte via FFmpeg (crop central por aspect ratio). Outros cortes ficam como `suggested` e podem ser renderizados sob demanda.
- **Frontend React+TS+Vite+Tailwind** com tema escuro premium, sidebar completa, Dashboard, Novo projeto (upload), Meus vídeos (lista vídeos/jobs, dispara geração), Cortes gerados (listar/renderizar/abrir arquivo), Configurações IA (salvar/testar; chave mascarada), placeholders honestos para módulos avançados.
- **Scripts Windows**: `instalar.bat`, `iniciar.bat` (localhost:8765).
- **Testes automatizados**: health, settings masking, criação projeto+upload com ffprobe, rejeição de extensão inválida. Todos passando.

## Funcionalidades parciais / MVP

- **IA para cortes**: funcional se provedor/modelo/chave forem configurados; valida JSON e timestamps, mas heurística/qualidade depende do modelo. Sem garantia de viralização.
- **Renderização**: FFmpeg real com crop central e presets básicos; sem legendas queimadas avançadas, sem tracking facial, sem editor timeline completo.
- **Fila/jobs**: execução em background via ThreadPoolExecutor; progresso por etapas; cancelamento apenas para jobs em fila (cooperativo em execução pendente).
- **Importação por URL**: UI aceita campo, mas backend ainda não implementa download/validação completa YouTube/Twitch/Kick (requer yt-dlp/integradores e políticas por plataforma).

## Depende de configuração externa / não concluído

- **Provedores IA**: OpenAI/Gemini/Groq/OpenRouter/Anthropic/Ollama exigem URL/modelo/chave conforme provedor. Teste de conexão disponível; listagem de modelos por provedor ainda não implementada.
- **Integrações sociais (YouTube/TikTok/Instagram)**: não implementadas. Requer OAuth, credenciais de app, permissões/aprovação de plataforma. Não há simulação de publicação.
- **Lives**: não implementado (buffer circular, captura, detecção em tempo real).
- **Editor visual completo**: timeline, split, legendas animadas palavra-por-palavra, enquadramento inteligente, música/fundo/marca d’água.
- **Agendamentos/publicações/criadores/biblioteca**: placeholders.

## Limitações conhecidas

- Faster-Whisper baixa modelo na primeira execução (pode exigir internet/espaço). Configurar `CLIPFORGE_WHISPER_MODEL` e tamanho conforme máquina.
- Sem diarização real de falantes (campo existe no schema, não preenchido).
- Cancelamento de job em execução não interrompe subprocessos FFmpeg/Whisper em andamento.
- Sem autenticação multiusuário; destinado a uso local.
- `starlette.testclient` emite DeprecationWarning via dependências (não afeta funcionalidade).

## Como iniciar

1. `instalar.bat`
2. `iniciar.bat`
3. Abrir `http://127.0.0.1:8765`
4. Configurar IA em **Configurações** (para geração de cortes)
5. Criar projeto em **Novo projeto**, depois **Meus vídeos > Gerar cortes**

## Testes executados

- `pytest tests/test_health_and_settings.py tests/test_projects_upload.py -q` — **4 passed** (1 warning de dependência). Ambiente: Python 3.12.10 venv, FFmpeg presente.
- `frontend/npm.cmd run build` — **sucesso** (Vite build).