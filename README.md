# ClipForge

Plataforma local para edição automática de vídeos com IA (MVP em desenvolvimento ativo).

## Download (Windows, auto-atualizável)

- Baixe o **`ClipForgeSetup.exe`** (instalador) ou **`ClipForgeLauncher.exe`** na [Release mais recente](https://github.com/night02/ClipForge/releases/latest).
- O instalador cria atalhos e registra o app para desinstalação. Ele instala apenas o launcher; a aplicação é baixada/atualizada automaticamente pelo próprio launcher a cada release.
- Dados/instalação ficam em `%LOCALAPPDATA%\ClipForge\`. Desinstalar remove o app, mas **preserva** `database/`, `storage/` e `logs/`.
- O launcher instala FFmpeg/FFprobe automaticamente se não estiverem no PATH.

## Qualidade e privacidade

- **CI**: `.github/workflows/ci.yml` roda os testes e o build do frontend em todo push/PR.
- **Smoke test**: antes de publicar uma release, o workflow executa o `.exe` empacotado e valida upload → transcrição → render de um vídeo real.
- **Logs**: `%LOCALAPPDATA%\ClipForge\logs\clipforge.log` (rotação, no máximo ~20 MB). Chaves e tokens são removidos antes de qualquer log.
- **Relatórios de erro**: arquivos `crash-*.json` na mesma pasta. Nada é enviado pela rede; use **Configurações → Diagnóstico** para listar/limpar.
- **Segredos**: chaves de IA e tokens sociais são criptografados com DPAPI do Windows (somente o seu usuário consegue ler).

## Configuração de IA
Configure provedores em **Configurações > IA**. Sem chave, o app usa seleção local offline (transcrição + energia de áudio).

## Redes sociais
Em **Publicações**, configure `client_id`/`client_secret` por plataforma e use **Conectar via OAuth** (PKCE). O botão **Testar** faz uma chamada real à API e mostra a conta encontrada. Também é possível colar tokens manualmente.

## Release automático

O workflow `.github/workflows/release.yml` builda no Windows e publica:
- `ClipForge-win64.zip` (app empacotado)
- `ClipForgeLauncher.exe` (launcher com auto-update)
- `ClipForgeSetup.exe` (instalador)

Para publicar nova versão:
```bat
git tag v0.3.18
git push origin v0.3.18
```

### Assinatura digital (opcional, recomendado)
Configure os secrets do repositório:
- `SIGNING_CERT_B64`: certificado `.pfx` em Base64
- `SIGNING_PASSWORD`: senha do certificado

Com eles, o workflow assina `ClipForge.exe`, `ClipForgeLauncher.exe` e `ClipForgeSetup.exe` com timestamp SHA-256, reduzindo avisos do SmartScreen. Sem os secrets, o build continua normal (apenas não assinado).

## Desenvolvimento local

### Requisitos
- Windows 11
- Python 3.11+ (testado com 3.12)
- Node.js 20+
- FFmpeg no PATH (libx264, aac recomendados)

### Instalar
```bat
instalar.bat
```

### Iniciar
```bat
iniciar.bat
```
App: http://127.0.0.1:8765

### Testes
```bat
set PYTHONPATH=backend
.venv\Scripts\python.exe -m pytest
```

## Estado
Consulte `docs/STATUS.md` para funcionalidades, testes e limitações.
