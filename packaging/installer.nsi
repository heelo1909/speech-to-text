; Local Dictation setup program: a per-user install (no admin rights) into
; %LOCALAPPDATA%\Programs\Local Dictation, with a Start menu shortcut and an uninstaller.
; Built by packaging/build_windows.ps1:  makensis /DVERSION=1.4.0 /DSOURCE=<folder> /DOUTFILE=<exe>
;
; It also updates itself: the app's updater (and Local Dictation 1.3.x's Electron updater)
; runs it as  setup.exe /S --updated [--force-run]  after the app closes. --force-run opens
; the app again when it's done.

Unicode true
SetCompressor /SOLID lzma
RequestExecutionLevel user
!include "FileFunc.nsh"
!include "LogicLib.nsh"

!define APP "Local Dictation"
!define EXE "LocalDictation.exe"
!define UNINST "Uninstall ${APP}.exe"
!define UNINST_KEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\LocalDictation"
; Local Dictation 1.3.x (the Electron app) was installed in its own folder and registered under
; this key (electron-builder derives the GUID from the app id com.localdictation.app).
!define OLD_DIR "$LOCALAPPDATA\Programs\local-dictation"
!define OLD_KEY "Software\Microsoft\Windows\CurrentVersion\Uninstall\0a9ae574-060c-5f60-a5b2-219fed17efff"

Name "${APP} ${VERSION}"
OutFile "${OUTFILE}"
InstallDir "$LOCALAPPDATA\Programs\${APP}"
; An update goes wherever the first install went.
InstallDirRegKey HKCU "${UNINST_KEY}" "InstallLocation"
Icon "${SOURCE}\_internal\assets\app.ico"
UninstallIcon "${SOURCE}\_internal\assets\app.ico"
ShowInstDetails nevershow
BrandingText "${APP} ${VERSION}"
VIProductVersion "${VERSION}.0"
VIAddVersionKey "ProductName" "${APP}"
VIAddVersionKey "FileDescription" "${APP} setup"
VIAddVersionKey "FileVersion" "${VERSION}"
VIAddVersionKey "ProductVersion" "${VERSION}"
VIAddVersionKey "LegalCopyright" "MIT License"

Page instfiles
UninstPage instfiles

Function CloseApp
  ; The app may still be closing (an update starts right as it quits): ask, then insist.
  nsExec::Exec 'taskkill /IM "${EXE}" /T'
  Sleep 1500
  nsExec::Exec 'taskkill /IM "${EXE}" /T /F'
  Sleep 500
FunctionEnd

Section "Install"
  Call CloseApp
  SetOutPath "$INSTDIR"

  ; Coming from the Electron version (1.3.x)? Remove its program folder and its entry in
  ; Installed apps. Your settings, notes and models live in %LOCALAPPDATA%\LocalDictation
  ; and are kept.
  ${If} ${FileExists} "${OLD_DIR}\resources\app.asar"
    RMDir /r "${OLD_DIR}"
  ${EndIf}
  DeleteRegKey HKCU "${OLD_KEY}"

  ; Replace the program files (an update must not leave old libraries behind).
  RMDir /r "$INSTDIR\_internal"
  File /r "${SOURCE}\*.*"
  WriteUninstaller "$INSTDIR\${UNINST}"

  CreateShortCut "$SMPROGRAMS\${APP}.lnk" "$INSTDIR\${EXE}" "" "$INSTDIR\${EXE}" 0
  ${IfNot} ${FileExists} "$DESKTOP\${APP}.lnk"
    ${GetParameters} $0
    ${GetOptions} $0 "--updated" $1
    ${If} ${Errors}
      CreateShortCut "$DESKTOP\${APP}.lnk" "$INSTDIR\${EXE}" "" "$INSTDIR\${EXE}" 0
    ${EndIf}
  ${EndIf}

  ${GetSize} "$INSTDIR" "/S=0K" $0 $1 $2
  WriteRegStr HKCU "${UNINST_KEY}" "DisplayName" "${APP}"
  WriteRegStr HKCU "${UNINST_KEY}" "DisplayVersion" "${VERSION}"
  WriteRegStr HKCU "${UNINST_KEY}" "Publisher" "Local Dictation"
  WriteRegStr HKCU "${UNINST_KEY}" "DisplayIcon" "$INSTDIR\${EXE}"
  WriteRegStr HKCU "${UNINST_KEY}" "InstallLocation" "$INSTDIR"
  WriteRegStr HKCU "${UNINST_KEY}" "UninstallString" '"$INSTDIR\${UNINST}"'
  WriteRegStr HKCU "${UNINST_KEY}" "QuietUninstallString" '"$INSTDIR\${UNINST}" /S'
  WriteRegStr HKCU "${UNINST_KEY}" "URLInfoAbout" "https://github.com/heelo1909/speech-to-text"
  WriteRegDWORD HKCU "${UNINST_KEY}" "EstimatedSize" $0
  WriteRegDWORD HKCU "${UNINST_KEY}" "NoModify" 1
  WriteRegDWORD HKCU "${UNINST_KEY}" "NoRepair" 1

  ; Start with Windows points at the program; keep it pointing at this copy.
  ReadRegStr $0 HKCU "Software\Microsoft\Windows\CurrentVersion\Run" "${APP}"
  ${If} $0 != ""
    WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Run" "${APP}" '"$INSTDIR\${EXE}" --tray'
  ${EndIf}

  ; Open the app: always after a normal install, and after an update when asked to.
  ${GetParameters} $0
  ClearErrors
  ${GetOptions} $0 "--updated" $1
  ${If} ${Errors}
    Exec '"$INSTDIR\${EXE}"'
  ${Else}
    ClearErrors
    ${GetOptions} $0 "--force-run" $1
    ${IfNot} ${Errors}
      Exec '"$INSTDIR\${EXE}"'
    ${EndIf}
  ${EndIf}
SectionEnd

Section "Uninstall"
  nsExec::Exec 'taskkill /IM "${EXE}" /T /F'
  Sleep 800
  RMDir /r "$INSTDIR\_internal"
  Delete "$INSTDIR\${EXE}"
  Delete "$INSTDIR\${UNINST}"
  RMDir "$INSTDIR"
  Delete "$SMPROGRAMS\${APP}.lnk"
  Delete "$DESKTOP\${APP}.lnk"
  DeleteRegValue HKCU "Software\Microsoft\Windows\CurrentVersion\Run" "${APP}"
  DeleteRegKey HKCU "${UNINST_KEY}"
  ; Settings, notes and downloaded models stay in %LOCALAPPDATA%\LocalDictation.
SectionEnd
