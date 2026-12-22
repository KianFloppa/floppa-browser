; FloppaBrowserSetup.exe: runs Chromium's own installer for the browser, then adds the bundled extensions,
; the first-start settings and the automatic updates. Everything is per user, no admin rights needed.
; makensis /DVERSION=1.0.0 /DSTAGE=<folder with the files> /DUBOL_VERSION=... /DCWS_VERSION=... setup.nsi
Unicode true
!include LogicLib.nsh
!include FileFunc.nsh
Name "Floppa Browser"
OutFile "${STAGE}\FloppaBrowserSetup.exe"
Icon "floppa.ico"
RequestExecutionLevel user
SetCompressor zlib
SetCompress off
ShowInstDetails nevershow
AutoCloseWindow true
BrandingText "Floppa Browser ${VERSION}"
VIProductVersion "${VERSION}.0"
VIAddVersionKey "ProductName" "Floppa Browser"
VIAddVersionKey "CompanyName" "KianFloppa"
VIAddVersionKey "FileDescription" "Floppa Browser Setup"
VIAddVersionKey "FileVersion" "${VERSION}"
VIAddVersionKey "ProductVersion" "${VERSION}"
VIAddVersionKey "LegalCopyright" "KianFloppa, The Chromium Authors"

!define APP "$LOCALAPPDATA\Floppa Browser\Application"
!define UPD "$LOCALAPPDATA\FloppaBrowserUpdater"
!define KEY "Software\FloppaBrowser"
!define TASK "Floppa Browser Updates"

Page instfiles

Section
  InitPluginsDir
  SetOutPath "$PLUGINSDIR"
  File "${STAGE}\FloppaUpdate.exe"
  File "${STAGE}\mini_installer.exe"

  ; files of a running browser can't be replaced
  check:
  ExecWait '"$PLUGINSDIR\FloppaUpdate.exe" --is-running' $0
  ${If} $0 <> 0
    IfSilent 0 +3
      SetErrorLevel 2
      Quit
    MessageBox MB_RETRYCANCEL|MB_ICONINFORMATION "Please close Floppa Browser first, then click Retry." IDRETRY check
    SetErrorLevel 2
    Quit
  ${EndIf}

  DetailPrint "Installing Floppa Browser ${VERSION}..."
  ExecWait '"$PLUGINSDIR\mini_installer.exe" --do-not-launch-chrome' $0
  ${IfNot} ${FileExists} "${APP}\chrome.exe"
    StrCpy $0 1
  ${EndIf}
  ${If} $0 <> 0
    MessageBox MB_OK|MB_ICONSTOP "Floppa Browser could not be installed (code $0)." /SD IDOK
    SetErrorLevel 1
    Quit
  ${EndIf}

  ; settings for a new profile (search engine, theme); an existing profile keeps its own
  SetOutPath "${APP}"
  File "initial_preferences"

  SetOutPath "${UPD}\extensions"
  File "${STAGE}\ublock-origin-lite.crx"
  File "${STAGE}\chromium-web-store.crx"
  WriteRegStr HKCU "${KEY}\Extensions\ddkjiahejlhfcafbddmgiahcphecmpfh" "path" "${UPD}\extensions\ublock-origin-lite.crx"
  WriteRegStr HKCU "${KEY}\Extensions\ddkjiahejlhfcafbddmgiahcphecmpfh" "version" "${UBOL_VERSION}"
  WriteRegStr HKCU "${KEY}\Extensions\ocaahdebbfolfmndjeplogmgcagdmblk" "path" "${UPD}\extensions\chromium-web-store.crx"
  WriteRegStr HKCU "${KEY}\Extensions\ocaahdebbfolfmndjeplogmgcagdmblk" "version" "${CWS_VERSION}"

  ; the updater may be the one that started this setup, and a running exe can only be renamed
  SetOutPath "${UPD}"
  Delete "${UPD}\FloppaUpdate.old.exe"
  Rename "${UPD}\FloppaUpdate.exe" "${UPD}\FloppaUpdate.old.exe"
  File "${STAGE}\FloppaUpdate.exe"
  File "THIRD_PARTY.txt"
  CreateShortcut "$SMPROGRAMS\${TASK}.lnk" "${UPD}\FloppaUpdate.exe"

  ; check every 30 minutes; the program ends after each check
  FileOpen $1 "$PLUGINSDIR\task.xml" w
  FileWriteUTF16LE /BOM $1 '<?xml version="1.0" encoding="UTF-16"?><Task version="1.2" xmlns="http://schemas.microsoft.com/windows/2004/02/mit/task"><RegistrationInfo><Description>Keeps Floppa Browser up to date.</Description></RegistrationInfo>'
  FileWriteUTF16LE $1 '<Triggers><TimeTrigger><Repetition><Interval>PT30M</Interval></Repetition><StartBoundary>2026-01-01T00:07:00</StartBoundary><Enabled>true</Enabled></TimeTrigger></Triggers>'
  FileWriteUTF16LE $1 '<Settings><MultipleInstancesPolicy>IgnoreNew</MultipleInstancesPolicy><DisallowStartIfOnBatteries>false</DisallowStartIfOnBatteries><StopIfGoingOnBatteries>false</StopIfGoingOnBatteries><StartWhenAvailable>true</StartWhenAvailable><RunOnlyIfNetworkAvailable>true</RunOnlyIfNetworkAvailable><ExecutionTimeLimit>PT2H</ExecutionTimeLimit><Priority>7</Priority></Settings>'
  FileWriteUTF16LE $1 '<Actions><Exec><Command>"${UPD}\FloppaUpdate.exe"</Command><Arguments>--background</Arguments></Exec></Actions></Task>'
  FileClose $1
  nsExec::Exec 'schtasks /Create /F /TN "${TASK}" /XML "$PLUGINSDIR\task.xml"'
  Pop $0
  WriteRegStr HKCU "${KEY}" "Version" "${VERSION}"
  DeleteRegValue HKCU "${KEY}" "Tried"

  IfSilent done
  SetOutPath "${APP}"
  Exec '"${APP}\chrome.exe"'
  done:
SectionEnd
