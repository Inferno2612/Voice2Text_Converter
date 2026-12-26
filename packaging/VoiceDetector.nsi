Unicode true
SetCompressor /SOLID lzma
ManifestDPIAware true

!define APP_NAME "Voice Detector"
!define APP_EXE "VoiceDetector.exe"
!define APP_VERSION "0.2.0"
!define APP_ID "VoiceDetector"
!define ROOT_DIR ".."

Name "${APP_NAME}"
OutFile "${ROOT_DIR}\dist\VoiceDetector-Setup-${APP_VERSION}.exe"
InstallDir "$LOCALAPPDATA\Programs\Voice Detector"
RequestExecutionLevel user
BrandingText "${APP_NAME} ${APP_VERSION}"

!include "MUI2.nsh"
!define MUI_ICON "app.ico"
!define MUI_UNICON "app.ico"
!define MUI_ABORTWARNING
!define MUI_FINISHPAGE_RUN "$INSTDIR\${APP_EXE}"
!define MUI_FINISHPAGE_RUN_TEXT "Запустить голосовую панель"

!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_COMPONENTS
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH

!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "Russian"

VIProductVersion "${APP_VERSION}.0"
VIAddVersionKey "ProductName" "${APP_NAME}"
VIAddVersionKey "ProductVersion" "${APP_VERSION}"
VIAddVersionKey "FileDescription" "Установщик локальной голосовой панели"
VIAddVersionKey "FileVersion" "${APP_VERSION}"

Section "Голосовая панель (обязательно)" SEC_MAIN
    SectionIn RO
    SetOutPath "$INSTDIR"
    File /r "${ROOT_DIR}\dist\VoiceDetector\*"

    WriteUninstaller "$INSTDIR\Uninstall.exe"
    WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\${APP_ID}" "DisplayName" "${APP_NAME}"
    WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\${APP_ID}" "DisplayVersion" "${APP_VERSION}"
    WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\${APP_ID}" "DisplayIcon" "$INSTDIR\${APP_EXE}"
    WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\${APP_ID}" "InstallLocation" "$INSTDIR"
    WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\${APP_ID}" "UninstallString" '"$INSTDIR\Uninstall.exe"'
    WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\${APP_ID}" "QuietUninstallString" '"$INSTDIR\Uninstall.exe" /S'
    WriteRegDWORD HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\${APP_ID}" "NoModify" 1
    WriteRegDWORD HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\${APP_ID}" "NoRepair" 1

    CreateDirectory "$SMPROGRAMS\Voice Detector"
    CreateShortCut "$SMPROGRAMS\Voice Detector\Voice Detector.lnk" "$INSTDIR\${APP_EXE}"
    CreateShortCut "$SMPROGRAMS\Voice Detector\Удалить Voice Detector.lnk" "$INSTDIR\Uninstall.exe"
SectionEnd

Section "Запускать фоном при входе в Windows" SEC_STARTUP
    WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Run" "${APP_ID}" '"$INSTDIR\${APP_EXE}" --background'
SectionEnd

!insertmacro MUI_FUNCTION_DESCRIPTION_BEGIN
    !insertmacro MUI_DESCRIPTION_TEXT ${SEC_MAIN} "Программа, горячие клавиши и локальное распознавание речи."
    !insertmacro MUI_DESCRIPTION_TEXT ${SEC_STARTUP} "После входа в Windows панель будет ждать хоткей в системном трее, не открывая окно."
!insertmacro MUI_FUNCTION_DESCRIPTION_END

Section "Uninstall"
    DeleteRegValue HKCU "Software\Microsoft\Windows\CurrentVersion\Run" "${APP_ID}"
    DeleteRegKey HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\${APP_ID}"
    Delete "$SMPROGRAMS\Voice Detector\Voice Detector.lnk"
    Delete "$SMPROGRAMS\Voice Detector\Удалить Voice Detector.lnk"
    RMDir "$SMPROGRAMS\Voice Detector"
    RMDir /r "$INSTDIR"
SectionEnd
