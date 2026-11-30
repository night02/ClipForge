@echo off
setlocal EnableExtensions
cd /d "%~dp0"

set HOST=127.0.0.1
set PORT=8765

echo ==========================================
echo   ClipForge - Iniciar
echo ==========================================

if not exist .venv\Scripts\python.exe (
  echo [ERRO] Ambiente virtual nao encontrado. Execute instalar.bat primeiro.
  pause
  exit /b 1
)

if not exist frontend\dist\index.html (
  if not exist ClipForgeServer.exe (
    echo [ERRO] Frontend nao buildado. Execute instalar.bat primeiro.
    pause
    exit /b 1
  )
)

for /f "tokens=5" %%a in ('netstat -ano ^| findstr /R /C:":%PORT% .*LISTENING"') do (
  echo [ERRO] Porta %PORT% ja esta em uso (PID %%a). Feche o processo ou altere CLIPFORGE_PORT.
  pause
  exit /b 1
)

echo Iniciando backend em http://%HOST%:%PORT% ...
if exist ClipForgeServer.exe (
  start "ClipForge Backend" cmd /k "cd /d \"%~dp0\" && ClipForgeServer.exe"
) else (
  start "ClipForge Backend" cmd /k "cd /d \"%~dp0\" && set PYTHONPATH=backend && .\.venv\Scripts\python.exe -m uvicorn app.main:app --host %HOST% --port %PORT%"
)

timeout /t 2 /nobreak >nul
start "" "http://%HOST%:%PORT%"

echo.
echo ClipForge iniciado. A janela "ClipForge Backend" mostra os logs.
echo Para encerrar, feche a janela do backend.
exit /b 0
