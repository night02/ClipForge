# ClipForge

Plataforma local para edição automática de vídeos com IA (MVP em desenvolvimento ativo).

## Download (Windows, auto-atualizável)

- Baixe o **`ClipForgeLauncher.exe`** na [Release mais recente](https://github.com/night02/ClipForge/releases/latest).
- Execute o launcher: ele consulta a release mais recente no GitHub, baixa/atualiza `ClipForge-win64.zip` quando houver nova versão e inicia o ClipForge como **aplicativo desktop** (janela nativa, não navegador).
- Dados/instalação ficam em `%LOCALAPPDATA%\ClipForge\`.

> Requer FFmpeg/FFprobe no PATH para processamento real de vídeo. O launcher atualiza o app; dependências do sistema (FFmpeg) são externas.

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

## Release automático

O workflow `.github/workflows/release.yml` builda no Windows e publica:
- `ClipForge-win64.zip` (app empacotado)
- `ClipForgeLauncher.exe` (launcher com auto-update)

Para publicar nova versão:
```bat
git tag v0.1.1
git push origin v0.1.1
```

## Configuração de IA
Configure provedores em **Configurações > IA**. Chaves são armazenadas localmente e mascaradas em logs/respostas.

## Estado
Consulte `docs/STATUS.md` para funcionalidades, testes e limitações.
