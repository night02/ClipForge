; ClipForge installer. The launcher keeps the app itself up to date; this
; installer only places the launcher, shortcuts and the uninstall entry.
; User data (%LOCALAPPDATA%\ClipForge\database, storage, logs) is preserved.

!define PRODUCT_NAME "ClipForge"
!define PUBLISHER "ClipForge"
!ifndef VERSION
!define VERSION "0.0.0"
!endif

Name "${PRODUCT_NAME} ${VERSION}"
OutFile "..\package\ClipForgeSetup.exe"
InstallDir "$LOCALAPPDATA\ClipForge"
RequestExecutionLevel user
SetCompressor /SOLID lzma
ShowInstDetails show

Page Directory
Page InstFiles

UninstPage UninstConfirm
UninstPage InstFiles

Section "Instalar"
  SetOutPath "$INSTDIR"
  File "..\package\ClipForgeLauncher.exe"

  CreateDirectory "$SMPROGRAMS\ClipForge"
  CreateShortcut "$SMPROGRAMS\ClipForge\ClipForge.lnk" "$INSTDIR\ClipForgeLauncher.exe"
  CreateShortcut "$DESKTOP\ClipForge.lnk" "$INSTDIR\ClipForgeLauncher.exe"

  WriteUninstaller "$INSTDIR\uninstall.exe"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\ClipForge" "DisplayName" "ClipForge ${VERSION}"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\ClipForge" "DisplayVersion" "${VERSION}"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\ClipForge" "Publisher" "${PUBLISHER}"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\ClipForge" "UninstallString" "$INSTDIR\uninstall.exe"
SectionEnd

Section "Desinstalar"
  Delete "$INSTDIR\ClipForgeLauncher.exe"
  Delete "$INSTDIR\uninstall.exe"
  ; Remove only the managed app copy; keep database/, storage/ and logs/.
  RMDir /r "$INSTDIR\app"
  RMDir /r "$INSTDIR\staging"
  RMDir /r "$INSTDIR\backup"
  Delete "$SMPROGRAMS\ClipForge\ClipForge.lnk"
  Delete "$DESKTOP\ClipForge.lnk"
  RMDir "$SMPROGRAMS\ClipForge"
  DeleteRegKey HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\ClipForge"
SectionEnd
