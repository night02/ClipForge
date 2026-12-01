$ErrorActionPreference = 'Stop'
$root = Resolve-Path (Join-Path $PSScriptRoot '..')
Set-Location $root

$py = Join-Path $root '.venv\Scripts\python.exe'
if (!(Test-Path $py)) { throw 'Venv não encontrado. Rode instalar.bat primeiro.' }

Write-Host '[1/4] Build frontend...'
Push-Location frontend
npm.cmd run build
Pop-Location

Write-Host '[2/4] Build ClipForgeServer.exe...'
& $py -m PyInstaller --noconfirm --clean --onedir --name ClipForge `
  --paths "$root/backend" `
  --add-data "$root/backend;backend" `
  --add-data "$root/frontend/dist;frontend/dist" `
  --add-data "$root/VERSION;." `
  --add-data "$root/CHANGELOG.md;." `
  --hidden-import uvicorn.logging `
  --hidden-import uvicorn.loops.auto `
  --hidden-import uvicorn.protocols.http.auto `
  --hidden-import uvicorn.protocols.websockets.auto `
  --hidden-import uvicorn.lifespan.on `
  --hidden-import webview `
  --collect-all app `
  --collect-all fastapi `
  --collect-all starlette `
  --collect-all uvicorn `
  --collect-all webview `
  --collect-all sqlalchemy `
  --collect-all pydantic `
  --collect-all faster_whisper `
  --collect-all ctranslate2 `
  --collect-all onnxruntime `
  --collect-all av `
  --collect-all tokenizers `
  --collect-all huggingface_hub `
  --hidden-import faster_whisper `
  --hidden-import ctranslate2 `
  backend/desktop.py

Write-Host '[3/4] Build ClipForgeLauncher.exe...'
& $py -m PyInstaller --noconfirm --clean --onefile --name ClipForgeLauncher updater/launcher.py

Write-Host '[4/4] Empacotar zip...'
$stage = Join-Path $root 'package/ClipForge'
if (Test-Path $stage) { Remove-Item $stage -Recurse -Force }
New-Item -ItemType Directory -Force -Path $stage | Out-Null
Copy-Item dist/ClipForge/* $stage/ -Recurse -Force
$versionFile = Join-Path $root 'VERSION'
Copy-Item README.md,CHANGELOG.md,$versionFile,.env.example,instalar.bat,iniciar.bat $stage/ -ErrorAction SilentlyContinue
@('config','database','logs','storage/originals','storage/clips','storage/thumbnails','storage/audio','storage/projects','storage/temp') | ForEach-Object {
  New-Item -ItemType Directory -Force -Path (Join-Path $stage $_) | Out-Null
}
New-Item -ItemType Directory -Force -Path (Join-Path $root 'package') | Out-Null
Copy-Item dist/ClipForgeLauncher.exe (Join-Path $root 'package/')
$zip = Join-Path $root 'package/ClipForge-win64.zip'
if (Test-Path $zip) { Remove-Item $zip -Force }
Compress-Archive -Path "$stage/*" -DestinationPath $zip -Force
Write-Host "OK: $zip"
