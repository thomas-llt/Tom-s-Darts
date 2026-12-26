; Installateur de Tom's Darts. Installe pour la personne connectée, sans droits administrateur.
; /S : sans fenêtre   /RELANCER : relance l'application à la fin (mise à jour)
Unicode true
!include MUI2.nsh
!include FileFunc.nsh
!include LogicLib.nsh

!define NOM "Tom's Darts"
!define CLE "Software\Microsoft\Windows\CurrentVersion\Uninstall\TomsDarts"

Name "${NOM}"
OutFile "${EXE}"
InstallDir "$LOCALAPPDATA\Programs\TomsDarts"
RequestExecutionLevel user
SetCompressor /SOLID lzma
BrandingText "${NOM} bêta ${NUMERO}"
VIProductVersion "${NUMERO4}"
VIAddVersionKey "ProductName" "${NOM}"
VIAddVersionKey "FileDescription" "Installateur de ${NOM}"
VIAddVersionKey "FileVersion" "${NUMERO}"
VIAddVersionKey "LegalCopyright" ""

!define MUI_ICON "${CONTENU}/application/toms-darts.ico"
!define MUI_UNICON "${CONTENU}/application/toms-darts.ico"
!define MUI_WELCOMEPAGE_TITLE "Installer ${NOM}"
!define MUI_WELCOMEPAGE_TEXT "Une icône sera ajoutée sur le bureau.$\r$\n$\r$\nTes joueurs et tes réglages sont conservés d'une version à l'autre."
!define MUI_FINISHPAGE_RUN
!define MUI_FINISHPAGE_RUN_TEXT "Lancer ${NOM}"
!define MUI_FINISHPAGE_RUN_FUNCTION Lancer
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "French"

!macro Arreter
  ${If} ${FileExists} "$INSTDIR\python\python.exe"
    nsExec::Exec '"$INSTDIR\python\python.exe" -E -s "$INSTDIR\application\serveur.py" --arreter'
    Pop $0
  ${EndIf}
!macroend

Function Lancer
  SetOutPath "$INSTDIR"
  Exec '"$INSTDIR\python\pythonw.exe" -E -s -X utf8 "$INSTDIR\application\serveur.py" --auto-arret'
FunctionEnd

Section "Application"
  !insertmacro Arreter
  ; L'ancienne version est retirée avant la copie. Windows garde parfois un fichier un instant.
  StrCpy $1 0
  ${Do}
    ClearErrors
    ${If} ${FileExists} "$INSTDIR\python\*.*"
      RMDir /r "$INSTDIR\python"
    ${EndIf}
    ${IfNot} ${Errors}
      ${ExitDo}
    ${EndIf}
    IntOp $1 $1 + 1
    Sleep 500
  ${LoopUntil} $1 >= 20
  RMDir /r "$INSTDIR\application"

  SetOutPath "$INSTDIR"
  File /r "${CONTENU}/*"
  WriteUninstaller "$INSTDIR\Desinstaller.exe"

  CreateShortcut "$DESKTOP\${NOM}.lnk" "$INSTDIR\python\pythonw.exe" '-E -s -X utf8 "$INSTDIR\application\serveur.py" --auto-arret' "$INSTDIR\application\toms-darts.ico"
  CreateShortcut "$SMPROGRAMS\${NOM}.lnk" "$INSTDIR\python\pythonw.exe" '-E -s -X utf8 "$INSTDIR\application\serveur.py" --auto-arret' "$INSTDIR\application\toms-darts.ico"

  WriteRegStr HKCU "${CLE}" "DisplayName" "${NOM}"
  WriteRegStr HKCU "${CLE}" "DisplayVersion" "bêta ${NUMERO}"
  WriteRegStr HKCU "${CLE}" "DisplayIcon" "$INSTDIR\application\toms-darts.ico"
  WriteRegStr HKCU "${CLE}" "UninstallString" '"$INSTDIR\Desinstaller.exe"'
  WriteRegDWORD HKCU "${CLE}" "NoModify" 1
  WriteRegDWORD HKCU "${CLE}" "NoRepair" 1

  ${GetParameters} $0
  ClearErrors
  ${GetOptions} $0 "/RELANCER" $1
  ${IfNot} ${Errors}
    Exec '"$INSTDIR\python\pythonw.exe" -E -s -X utf8 "$INSTDIR\application\serveur.py" --auto-arret --apres-maj'
  ${EndIf}
SectionEnd

Section "Uninstall"
  !insertmacro Arreter
  Delete "$DESKTOP\${NOM}.lnk"
  Delete "$SMPROGRAMS\${NOM}.lnk"
  RMDir /r "$INSTDIR\python"
  RMDir /r "$INSTDIR\application"
  Delete "$INSTDIR\Nouveautes.txt"
  Delete "$INSTDIR\Desinstaller.exe"
  RMDir "$INSTDIR"
  DeleteRegKey HKCU "${CLE}"
  ; Les joueurs et les réglages restent dans %LOCALAPPDATA%\TomsDarts.
SectionEnd
