@echo off
setlocal EnableExtensions
cd /d "%~dp0"

echo ==========================================
echo   ClipForge - Instalacao (Windows)
echo ==========================================

where python >nul 2>nul
if errorlevel 1 (
  echo [ERRO] Python nao encontrado no PATH. Instale Python 3.11+ e marque "Add to PATH".
  exit /b 1
)

where ffmpeg >nul 2>nul
if errorlevel 1 (
  echo [AVISO] FFmpeg nao encontrado no PATH. Instale FFmpeg e adicione ao PATH.
  echo         Download: https://www.gyan.dev/ffmpeg/builds/
)

where ffprobe >nul 2>nul
if errorlevel 1 (
  echo [AVISO] FFprobe nao encontrado no PATH.
)

where node >nul 2>nul
if errorlevel 1 (
  echo [ERRO] Node.js nao encontrado no PATH. Instale Node.js 20+.
  exit /b 1
)

where npm.cmd >nul 2>nul
if errorlevel 1 (
  echo [ERRO] npm.cmd nao encontrado. Verifique instalacao do Node.js.
  exit /b 1
)

if not exist .venv (
  echo [1/5] Criando ambiente virtual...
  python -m venv .venv
  if errorlevel 1 goto :fail
) else (
  echo [1/5] Ambiente virtual ja existe.
)

echo [2/5] Instalando dependencias Python...
.\.venv\Scripts\python.exe -m pip install --upgrade pip
if errorlevel 1 goto :fail
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
if errorlevel 1 goto :fail

echo [3/5] Instalando dependencias Frontend...
pushd frontend
call npm.cmd install
if errorlevel 1 (popd & goto :fail)
echo [4/5] Build do frontend...
call npm.cmd run build
if errorlevel 1 (popd & goto :fail)
popd

echo [5/5] Preparando diretorios...
if not exist storage\originals mkdir storage\originals
if not exist storage\clips mkdir storage\clips
if not exist storage\thumbnails mkdir storage\thumbnails
if not exist storage\audio mkdir storage\audio
if not exist storage\projects mkdir storage\projects
if not exist storage\temp mkdir storage\temp
if not exist database mkdir database
if not exist logs mkdir logs
if not exist config mkdir config

echo.
echo Instalacao concluida. Use iniciar.bat para rodar o ClipForge.
exit /b 0

:fail
echo.
echo [ERRO] Falha na instalacao. Verifique as mensagens acima.
exit /b 1
