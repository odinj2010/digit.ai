; Digit's installer. build.py runs this with STAGE, OUT, VERSION and SIZE.
; With RUNTIME it makes Digit-Update, a small one that only changes Digit's own files and needs that runtime.
; Digit itself runs either with /UPDATE (digit/updates.py): then it asks nothing, waits until Digit is closed, shows
; how far it is, and starts Digit again.
; Installs for the current user only, so Windows never asks for an administrator.
Unicode true
!include MUI2.nsh
!include LogicLib.nsh
!include WinVer.nsh
!include x64.nsh
!include FileFunc.nsh

!define KEY "Software\Digit.AI"
!define UNINSTALL "Software\Microsoft\Windows\CurrentVersion\Uninstall\Digit.AI"
!define RUN "Software\Microsoft\Windows\CurrentVersion\Run"

Name "Digit"
OutFile "${OUT}"
InstallDir "$LOCALAPPDATA\Programs\Digit"
InstallDirRegKey HKCU "${KEY}" "Folder"
RequestExecutionLevel user
!ifdef FAST
  SetCompressor zlib
!else
  SetCompressor /SOLID lzma
  SetCompressorDictSize 64
!endif
BrandingText "Digit ${VERSION}"
VIProductVersion "${VERSION}.0"
VIAddVersionKey "ProductName" "Digit"
VIAddVersionKey "FileDescription" "Digit Setup"
VIAddVersionKey "FileVersion" "${VERSION}"
VIAddVersionKey "LegalCopyright" "MIT License"

!define MUI_ICON "${STAGE}\digit.ico"
!define MUI_UNICON "${STAGE}\digit.ico"
!define MUI_ABORTWARNING
!define MUI_WELCOMEPAGE_TITLE "Meet Digit"
!define MUI_WELCOMEPAGE_TEXT "Digit is a little robot that lives on your desktop. It walks around, chats with you and comments on your screen.$\r$\n$\r$\nDigit's AI model runs on your own computer. The first time Digit starts, it offers to download it (about 2 GB), and Ollama, which runs it, if you don't have that yet (another 2 GB).$\r$\n$\r$\nClick Next to continue."
!define MUI_FINISHPAGE_TITLE "Digit is installed"
!define MUI_FINISHPAGE_TEXT "Start it any time from the desktop or the Start menu."
!define MUI_FINISHPAGE_RUN "$INSTDIR\python\pythonw.exe"
!define MUI_FINISHPAGE_RUN_PARAMETERS "$\"$INSTDIR\main.py$\""
!define MUI_FINISHPAGE_RUN_TEXT "Wake Digit up now"

Var Updating ; 1 with /UPDATE
Var Waited

!define MUI_PAGE_CUSTOMFUNCTION_PRE SkipPage
!insertmacro MUI_PAGE_WELCOME
!define MUI_PAGE_CUSTOMFUNCTION_PRE SkipPage
!define MUI_PAGE_CUSTOMFUNCTION_LEAVE CheckFolder
!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_INSTFILES
!define MUI_PAGE_CUSTOMFUNCTION_PRE SkipPage
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "English"

Function .onInit
  ${IfNot} ${RunningX64}
  ${OrIfNot} ${AtLeastWin10}
    MessageBox MB_OK|MB_ICONSTOP "Digit needs a 64-bit version of Windows 10 or 11." /SD IDOK
    SetErrorLevel 2
    Quit
  ${EndIf}

  StrCpy $Updating 0
  ${GetParameters} $0
  ClearErrors
  ${GetOptions} $0 "/UPDATE" $1
  ${IfNot} ${Errors}
    StrCpy $Updating 1
  ${EndIf}

  !ifdef RUNTIME
    StrCpy $1 ""
    ClearErrors
    FileOpen $0 "$INSTDIR\python\runtime.txt" r
    ${IfNot} ${Errors}
      FileRead $0 $1 12
      FileClose $0
    ${EndIf}
    ${If} $1 != "${RUNTIME}"
      MessageBox MB_OK|MB_ICONSTOP "This small update doesn't fit the Digit on this computer. Please get Digit-Setup.exe instead." /SD IDOK
      SetErrorLevel 4
      Quit
    ${EndIf}
  !endif
FunctionEnd

Function SkipPage
  ${If} $Updating = 1
    Abort
  ${EndIf}
FunctionEnd

Function .onInstSuccess
  ${If} $Updating = 1
    SetOutPath "$INSTDIR"
    Exec '"$INSTDIR\python\pythonw.exe" "$INSTDIR\main.py"'
  ${EndIf}
FunctionEnd

; A folder with a main.py that this installer didn't put there is somebody's own copy of Digit, or another program
Function CheckFolder
  ${If} ${FileExists} "$INSTDIR\main.py"
  ${AndIfNot} ${FileExists} "$INSTDIR\Uninstall Digit.exe"
    MessageBox MB_OK|MB_ICONEXCLAMATION "This folder already has a program in it that wasn't installed with this installer. Please choose another folder." /SD IDOK
    Abort
  ${EndIf}
FunctionEnd

; Digit keeps digit.lock open while it runs, so Windows won't delete it then
!macro WaitForDigit LOCK PATIENCE ; PATIENCE: half seconds until it asks
  StrCpy $Waited 0
  ${DoWhile} ${FileExists} "$INSTDIR\${LOCK}"
    ClearErrors
    Delete "$INSTDIR\${LOCK}"
    ${IfNot} ${Errors}
      ${ExitDo}
    ${EndIf}
    ${If} $Waited < ${PATIENCE}
      IntOp $Waited $Waited + 1
      Sleep 500
      ${Continue}
    ${EndIf}
    MessageBox MB_RETRYCANCEL|MB_ICONEXCLAMATION "Digit is running. Right-click Digit, choose Close, then click Retry." /SD IDCANCEL IDRETRY +3
    SetErrorLevel 3
    Quit
  ${Loop}
!macroend

; Everything the installer puts in, and nothing that is the user's
!macro RemoveProgram
  RMDir /r "$INSTDIR\python"
  RMDir /r "$INSTDIR\models"
  !insertmacro RemoveDigit
!macroend

!macro RemoveDigit
  RMDir /r "$INSTDIR\digit"
  RMDir /r "$INSTDIR\assets"
  RMDir /r "$INSTDIR\campaigns"
  RMDir /r "$INSTDIR\piper_tts" ; This and the next few are from the first test build
  RMDir /r "$INSTDIR\speech_model"
  RMDir /r "$INSTDIR\chess_model"
  RMDir /r "$INSTDIR\__pycache__"
  RMDir /r "$INSTDIR\characters\animations"
  RMDir /r "$INSTDIR\characters\digit"
  RMDir /r "$INSTDIR\characters\tank"
  RMDir /r "$INSTDIR\sprites"
  RMDir /r "$INSTDIR\web"
  RMDir /r "$INSTDIR\web-src"
  Delete "$INSTDIR\*.py"
  Delete "$INSTDIR\LICENSE"
  Delete "$INSTDIR\README.md"
  Delete "$INSTDIR\GEMINI.md"
  Delete "$INSTDIR\THIRD-PARTY.txt"
  Delete "$INSTDIR\requirements.txt"
  Delete "$INSTDIR\digit.ico"
!macroend

Section
  Call CheckFolder ; Again, for a silent install
  StrCpy $3 0
  ${If} $Updating = 1
    SetAutoClose true
    StrCpy $3 120 ; Digit is just closing
  ${EndIf}
  !insertmacro WaitForDigit "data\digit.lock" $3
  !insertmacro WaitForDigit "digit.lock" 0 ; The first test build

  StrCpy $1 0 ; 1 when this updates an installed Digit
  ${If} ${FileExists} "$INSTDIR\Uninstall Digit.exe"
    StrCpy $1 1
    DetailPrint "Removing the old version. Digit's memories and settings stay."
    !ifdef RUNTIME
      !insertmacro RemoveDigit
    !else
      !insertmacro RemoveProgram
    !endif
  ${EndIf}

  ; Written first, so a half-finished install can be repeated or removed
  SetOutPath "$INSTDIR"
  WriteUninstaller "$INSTDIR\Uninstall Digit.exe"
  WriteRegStr HKCU "${KEY}" "Folder" "$INSTDIR"
  WriteRegStr HKCU "${UNINSTALL}" "DisplayName" "Digit"
  WriteRegStr HKCU "${UNINSTALL}" "DisplayVersion" "${VERSION}"
  WriteRegStr HKCU "${UNINSTALL}" "DisplayIcon" "$INSTDIR\digit.ico"
  WriteRegStr HKCU "${UNINSTALL}" "InstallLocation" "$INSTDIR"
  WriteRegStr HKCU "${UNINSTALL}" "UninstallString" '"$INSTDIR\Uninstall Digit.exe"'
  WriteRegStr HKCU "${UNINSTALL}" "QuietUninstallString" '"$INSTDIR\Uninstall Digit.exe" /S'
  !ifndef RUNTIME
    WriteRegDWORD HKCU "${UNINSTALL}" "EstimatedSize" ${SIZE}
  !endif
  WriteRegDWORD HKCU "${UNINSTALL}" "NoModify" 1
  WriteRegDWORD HKCU "${UNINSTALL}" "NoRepair" 1

  File /r "${STAGE}/*"

  CreateShortcut "$SMPROGRAMS\Digit.lnk" "$INSTDIR\python\pythonw.exe" '"$INSTDIR\main.py"' "$INSTDIR\digit.ico" 0 SW_SHOWNORMAL "" "Start Digit"
  ; A shortcut that is already there belongs to another copy of Digit, unless an earlier install made it.
  ; On an update, a missing one was deleted by the user.
  ReadRegDWORD $0 HKCU "${KEY}" "DesktopShortcut"
  ${If} ${FileExists} "$DESKTOP\Digit.lnk"
    ${If} $0 = 1
      StrCpy $2 1
    ${Else}
      StrCpy $2 0
    ${EndIf}
  ${ElseIf} $1 = 1
    StrCpy $2 0
  ${Else}
    StrCpy $2 1
  ${EndIf}
  ${If} $2 = 1
    CreateShortcut "$DESKTOP\Digit.lnk" "$INSTDIR\python\pythonw.exe" '"$INSTDIR\main.py"' "$INSTDIR\digit.ico" 0 SW_SHOWNORMAL "" "Start Digit"
    WriteRegDWORD HKCU "${KEY}" "DesktopShortcut" 1
  ${EndIf}
SectionEnd

Section "Uninstall"
  ${IfNot} ${FileExists} "$INSTDIR\main.py"
  ${AndIfNot} ${FileExists} "$INSTDIR\python\pythonw.exe"
    Abort "Digit isn't in this folder."
  ${EndIf}
  !insertmacro WaitForDigit "data\digit.lock" 0
  !insertmacro WaitForDigit "digit.lock" 0 ; The first test build
  !insertmacro RemoveProgram
  Delete "$INSTDIR\setup.pending"
  Delete "$INSTDIR\data\digit.call"
  Delete "$INSTDIR\data\digit.log"
  Delete "$INSTDIR\data\vision_cache.png"
  Delete "$INSTDIR\digit.call" ; The first test build had no data folder
  Delete "$INSTDIR\digit.log"
  Delete "$INSTDIR\vision_cache.png"

  MessageBox MB_YESNO|MB_ICONQUESTION|MB_DEFBUTTON2 "Also delete what Digit remembers about you, and its settings?$\r$\n$\r$\nChoose No if you may install Digit again." /SD IDNO IDNO keep
  RMDir /r "$INSTDIR\data"
  Delete "$INSTDIR\config.json"
  Delete "$INSTDIR\pet_state.json"
  Delete "$INSTDIR\system_history.csv"
  Delete "$INSTDIR\tidy_undo.json"
  Delete "$INSTDIR\planner.json"
  Delete "$INSTDIR\planner.json.broken"
  Delete "$INSTDIR\tricks.json"
  nsExec::Exec 'cmdkey /delete:"Digit online brain"' ; The key for online_brain.py
  Pop $R9
  Delete "$INSTDIR\tricks.json.broken"
  Delete "$INSTDIR\chess_game.json"
  Delete "$INSTDIR\chess_games.pgn"
  Delete "$INSTDIR\*.json.new" ; Half-saved files
  RMDir /r "$INSTDIR\memory_db"
  RMDir /r "$INSTDIR\core_memory"
  RMDir /r "$INSTDIR\chess_core"
keep:

  ReadRegDWORD $0 HKCU "${KEY}" "DesktopShortcut"
  ${If} $0 = 1
    Delete "$DESKTOP\Digit.lnk"
  ${EndIf}
  Delete "$SMPROGRAMS\Digit.lnk"

  ; "Start with Windows" may belong to another copy of Digit
  ReadRegStr $0 HKCU "${RUN}" "Digit"
  StrLen $1 '"$INSTDIR\'
  StrCpy $0 $0 $1
  ${If} $0 == '"$INSTDIR\'
    DeleteRegValue HKCU "${RUN}" "Digit"
  ${EndIf}

  DeleteRegKey HKCU "${UNINSTALL}"
  DeleteRegKey HKCU "${KEY}"
  Delete "$INSTDIR\Uninstall Digit.exe"
  RMDir "$INSTDIR\characters" ; These two only go if they are empty
  RMDir "$INSTDIR"
SectionEnd
