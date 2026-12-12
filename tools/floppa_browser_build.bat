@echo off
:: FLOPPA BROWSER BUILD - VERSION 1.0.0
:: Builds Floppa Browser (based on ungoogled-chromium-windows) on this PC.
:: Source and docs: https://github.com/KianFloppa/floppa-browser
setlocal EnableExtensions EnableDelayedExpansion
color 0A
set "VER=1.0.0"
title Floppa Browser build v%VER%
set "SELF_URL=https://raw.githubusercontent.com/KianFloppa/floppa-browser/main/tools/floppa_browser_build.bat"
set "UCW_URL=https://github.com/ungoogled-software/ungoogled-chromium-windows.git"

:: ---------------------------------------------------------------- admin rights
net session >nul 2>&1
if errorlevel 1 (
    echo Asking for admin rights ^(needed for the long-path setting and the build^)...
    powershell -NoProfile -Command "Start-Process -FilePath '%~f0' -ArgumentList '%*' -Verb RunAs"
    exit /b
)

:: ---------------------------------------------------------------- self-update
if /i not "%~1"=="--updated" (
    curl -fsSL "%SELF_URL%" -o "%TEMP%\floppa_browser_build_new.bat" >nul 2>&1
    if exist "%TEMP%\floppa_browser_build_new.bat" (
        for /f "tokens=7" %%v in ('findstr /b /c:":: FLOPPA BROWSER BUILD - VERSION" "%TEMP%\floppa_browser_build_new.bat"') do set "NEWVER=%%v"
        if defined NEWVER (
            powershell -NoProfile -Command "if ([version]'!NEWVER!' -gt [version]'%VER%') { exit 1 } else { exit 0 }"
            if errorlevel 1 (
                echo Updating this script from v%VER% to v!NEWVER!...
                start "" cmd /c ""timeout /t 1 /nobreak >nul & copy /y "%TEMP%\floppa_browser_build_new.bat" "%~f0" >nul & "%~f0" --updated""
                exit /b
            )
        )
    )
)

:: ---------------------------------------------------------------- keep a copy in Documents\CLAUDE AI CONSOLE
for /f "usebackq delims=" %%d in (`powershell -NoProfile -Command "[Environment]::GetFolderPath('MyDocuments')"`) do set "DOCS=%%d"
set "CONSOLE_DIR=%DOCS%\CLAUDE AI CONSOLE"
if not exist "%CONSOLE_DIR%" mkdir "%CONSOLE_DIR%"
if /i not "%~dp0"=="%CONSOLE_DIR%\" copy /y "%~f0" "%CONSOLE_DIR%\floppa_browser_build.bat" >nul

:menu
cls
echo  ==========================================================
echo     FLOPPA BROWSER BUILD   v%VER%
echo  ==========================================================
echo.
echo   1  Check this PC (nothing is changed)
echo   2  Install what is missing (asks before each step)
echo   3  Build Floppa Browser (takes several hours)
echo   4  Clean up a failed build (keeps the downloaded source)
echo   5  Open the build folder
echo   0  Exit
echo.
set "CHOICE="
set /p "CHOICE=  Choose: "
if "%CHOICE%"=="1" goto check
if "%CHOICE%"=="2" goto install
if "%CHOICE%"=="3" goto build
if "%CHOICE%"=="4" goto clean
if "%CHOICE%"=="5" goto openfolder
if "%CHOICE%"=="0" exit /b
goto menu

:: ---------------------------------------------------------------- build folder
:pickdir
if defined BUILD_DIR goto :eof
if exist "%CONSOLE_DIR%\floppa_browser_dir.txt" set /p BUILD_DIR=<"%CONSOLE_DIR%\floppa_browser_dir.txt"
if not defined BUILD_DIR set "BUILD_DIR=C:\FloppaBrowser"
echo.
echo  Build folder: %BUILD_DIR%
echo  ^(Use a short path on an NTFS SSD with 120 GB or more free.^)
set "NEWDIR="
set /p "NEWDIR=  Press Enter to keep it, or type another folder: "
if defined NEWDIR set "BUILD_DIR=%NEWDIR%"
> "%CONSOLE_DIR%\floppa_browser_dir.txt" echo %BUILD_DIR%
goto :eof

:: ---------------------------------------------------------------- 1: check
:check
call :pickdir
call :runchecks
echo.
pause
goto menu

:runchecks
set "MISSING=0"
echo.
echo  ---- Checking this PC ----
:: free disk space on the build drive
set "DRIVE=%BUILD_DIR:~0,1%"
for /f "usebackq delims=" %%f in (`powershell -NoProfile -Command "[math]::Floor((Get-PSDrive %DRIVE%).Free/1GB)"`) do set "FREEGB=%%f"
for /f "usebackq delims=" %%f in (`powershell -NoProfile -Command "(Get-Volume -DriveLetter %DRIVE%).FileSystem"`) do set "FS=%%f"
if !FREEGB! GEQ 120 (echo  [OK]      Free space on %DRIVE%: !FREEGB! GB) else (echo  [MISSING] Free space on %DRIVE%: !FREEGB! GB, needs 120 GB & set "MISSING=1")
if /i "!FS!"=="NTFS" (echo  [OK]      %DRIVE%: is NTFS) else (echo  [MISSING] %DRIVE%: is !FS!, needs NTFS & set "MISSING=1")
:: RAM and CPU
for /f "usebackq delims=" %%r in (`powershell -NoProfile -Command "[math]::Round((Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory/1GB)"`) do set "RAMGB=%%r"
echo  [INFO]    RAM: !RAMGB! GB, CPU threads: %NUMBER_OF_PROCESSORS%
:: Visual Studio 2026 with C++ and MFC/ATL
set "VSPATH="
set "VSWHERE=%ProgramFiles(x86)%\Microsoft Visual Studio\Installer\vswhere.exe"
del "%TEMP%\floppa_browser_vs.txt" >nul 2>&1
if exist "%VSWHERE%" "%VSWHERE%" -version "[18.0,)" -products * -requires Microsoft.VisualStudio.Workload.NativeDesktop Microsoft.VisualStudio.Component.VC.ATLMFC -property installationPath > "%TEMP%\floppa_browser_vs.txt" 2>nul
if exist "%TEMP%\floppa_browser_vs.txt" set /p VSPATH=<"%TEMP%\floppa_browser_vs.txt"
if defined VSPATH (echo  [OK]      Visual Studio 2026: !VSPATH!) else (echo  [MISSING] Visual Studio 2026 with "Desktop development with C++" and "MFC/ATL support" & set "MISSING=1")
:: Windows SDK and debugging tools
set "KITS=%ProgramFiles(x86)%\Windows Kits\10"
if exist "%KITS%\Include\10.0.28000.0" (echo  [OK]      Windows 11 SDK 10.0.28000) else (echo  [MISSING] Windows 11 SDK 10.0.28000 & set "MISSING=1")
if exist "%KITS%\Debuggers\x64\cdb.exe" (echo  [OK]      SDK Debugging Tools) else (echo  [MISSING] SDK Debugging Tools ^(Windows Software Development Kit, Change, Debugging Tools^) & set "MISSING=1")
:: Python 3.11+ as python3, plus modules
set "PYOK=0"
python3 -c "import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)" >nul 2>&1 && set "PYOK=1"
if "!PYOK!"=="1" (echo  [OK]      Python 3.11 or newer as python3) else (echo  [MISSING] Python 3.11+ reachable as python3 & set "MISSING=1")
if "!PYOK!"=="1" (
    python3 -c "import httplib2, clang" >nul 2>&1 && (echo  [OK]      Python modules httplib2 and clang) || (echo  [MISSING] Python modules httplib2 0.22.0 and clang 21.1.7 & set "MISSING=1")
)
:: git and 7-Zip
where git >nul 2>&1 && (echo  [OK]      Git) || (echo  [MISSING] Git & set "MISSING=1")
if exist "%ProgramFiles%\7-Zip\7z.exe" (echo  [OK]      7-Zip) else (echo  [MISSING] 7-Zip & set "MISSING=1")
:: long paths
reg query "HKLM\SYSTEM\CurrentControlSet\Control\FileSystem" /v LongPathsEnabled 2>nul | find "0x1" >nul && (echo  [OK]      Long paths allowed) || (echo  [MISSING] Long paths ^(MAX_PATH limit^) & set "MISSING=1")
echo.
if "!MISSING!"=="0" (echo  Everything is ready to build.) else (echo  Something is missing: use option 2.)
goto :eof

:: ---------------------------------------------------------------- 2: install
:install
call :pickdir
call :runchecks
echo.
echo  ---- Installing what is missing ----
where git >nul 2>&1 || call :ask "Install Git with winget" && winget install --id Git.Git -e --accept-package-agreements --accept-source-agreements
if not exist "%ProgramFiles%\7-Zip\7z.exe" call :ask "Install 7-Zip with winget" && winget install --id 7zip.7zip -e --accept-package-agreements --accept-source-agreements
if "!PYOK!"=="0" (
    call :ask "Install Python 3.12 with winget" && winget install --id Python.Python.3.12 -e --accept-package-agreements --accept-source-agreements
    echo  After Python is installed: turn off the python.exe and python3.exe entries in
    echo  Settings ^> Apps ^> Advanced app settings ^> App execution aliases, then run this script again.
)
if "!PYOK!"=="1" (
    python3 -c "import httplib2, clang" >nul 2>&1 || (call :ask "Install the Python modules httplib2 0.22.0 and clang 21.1.7" && python3 -m pip install httplib2==0.22.0 clang==21.1.7)
)
reg query "HKLM\SYSTEM\CurrentControlSet\Control\FileSystem" /v LongPathsEnabled 2>nul | find "0x1" >nul || (call :ask "Allow long paths in Windows (needed by the build scripts)" && reg add "HKLM\SYSTEM\CurrentControlSet\Control\FileSystem" /v LongPathsEnabled /t REG_DWORD /d 1 /f >nul && echo  Long paths allowed.)
if not defined VSPATH (
    echo.
    echo  Visual Studio 2026 has to be installed by hand:
    echo    1. Download Visual Studio 2026 Community from visualstudio.microsoft.com
    echo    2. In the installer tick "Desktop development with C++"
    echo    3. On the right, also tick "C++ MFC" and "C++ ATL" for the newest build tools
    call :ask "Open the Visual Studio download page now" && start "" "https://visualstudio.microsoft.com/downloads/"
)
if not exist "%ProgramFiles(x86)%\Windows Kits\10\Include\10.0.28000.0" (
    echo.
    echo  The Windows 11 SDK 10.0.28000 is installed from the Visual Studio Installer:
    echo    Modify, Individual components, search "Windows 11 SDK", tick 10.0.28000.
    echo  Then: Control Panel, Programs and Features, Windows Software Development Kit,
    echo    Change, tick "Debugging Tools for Windows".
)
echo.
echo  Done. Run option 1 again to check.
pause
goto menu

:ask
set "YN="
set /p "YN=  %~1? (Y/N): "
if /i "%YN%"=="Y" exit /b 0
exit /b 1

:: ---------------------------------------------------------------- 3: build
:build
call :pickdir
call :runchecks
if not "!MISSING!"=="0" (
    echo.
    echo  Can't build yet: something is missing ^(see above^). Use option 2.
    pause
    goto menu
)
if not exist "%BUILD_DIR%" mkdir "%BUILD_DIR%"
if not exist "%BUILD_DIR%\logs" mkdir "%BUILD_DIR%\logs"
set "SRC=%BUILD_DIR%\ucw"
echo.
echo  ---- Getting the newest ungoogled-chromium-windows release ----
if not exist "%SRC%\.git" (
    git clone --recurse-submodules "%UCW_URL%" "%SRC%" || goto failed
)
pushd "%SRC%"
git fetch --tags --force origin || (popd & goto failed)
set "TAG="
for /f "usebackq delims=" %%t in (`git tag --sort=-creatordate`) do if not defined TAG set "TAG=%%t"
echo  Newest release: !TAG!
git checkout --force --recurse-submodules "!TAG!" || (popd & goto failed)
git submodule update --init --recursive || (popd & goto failed)
popd
echo.
echo  Optional: a Microsoft Defender exclusion for %BUILD_DIR% makes the build much faster,
echo  because Defender otherwise scans every one of the millions of files the build writes.
echo  Only that folder is excluded, and option 4 can remove the exclusion again.
call :ask "Add the Defender exclusion for %BUILD_DIR%" && powershell -NoProfile -Command "Add-MpPreference -ExclusionPath '%BUILD_DIR%'" && echo  Exclusion added.
for /f "usebackq delims=" %%s in (`powershell -NoProfile -Command "Get-Date -Format yyyyMMdd_HHmm"`) do set "STAMP=%%s"
set "LOG=%BUILD_DIR%\logs\build_!STAMP!.log"
set "REPORT=%BUILD_DIR%\logs\report_!STAMP!.txt"
for /f "usebackq delims=" %%s in (`powershell -NoProfile -Command "[DateTimeOffset]::Now.ToUnixTimeSeconds()"`) do set "T0=%%s"
echo.
echo  ---- Building !TAG! ----
echo  This takes several hours. The PC is kept awake while it runs.
echo  Log: !LOG!
echo.
:: keep the PC awake (not the screen) only while the build runs
set "AWAKE_FLAG=%BUILD_DIR%\logs\building.flag"
> "!AWAKE_FLAG!" echo building
start "" /min powershell -NoProfile -WindowStyle Hidden -Command "Add-Type -Name P -Namespace W -MemberDefinition '[DllImport(\"kernel32.dll\")] public static extern uint SetThreadExecutionState(uint f);'; [W.P]::SetThreadExecutionState(0x80000001) | Out-Null; while (Test-Path -LiteralPath '!AWAKE_FLAG!') { Start-Sleep 20 }"
call "!VSPATH!\Common7\Tools\VsDevCmd.bat" -arch=amd64 -host_arch=amd64 >nul
pushd "%SRC%"
python3 build.py > "!LOG!" 2>&1
set "BUILD_RC=!errorlevel!"
if "!BUILD_RC!"=="0" (python3 package.py >> "!LOG!" 2>&1 & set "BUILD_RC=!errorlevel!")
popd
del "!AWAKE_FLAG!" >nul 2>&1
for /f "usebackq delims=" %%s in (`powershell -NoProfile -Command "[DateTimeOffset]::Now.ToUnixTimeSeconds()"`) do set "T1=%%s"
set /a "MINS=(T1-T0)/60"
for /f "usebackq delims=" %%g in (`powershell -NoProfile -Command "[math]::Round(((Get-ChildItem -LiteralPath '%BUILD_DIR%' -Recurse -Force -ErrorAction SilentlyContinue | Measure-Object Length -Sum).Sum)/1GB,1)"`) do set "USEDGB=%%g"
(
  echo Floppa Browser build report
  echo Script version: %VER%
  echo ungoogled-chromium-windows release: !TAG!
  echo Result: exit code !BUILD_RC!
  echo Build time: !MINS! minutes
  echo Disk used by the build folder: !USEDGB! GB
  echo RAM: !RAMGB! GB, CPU threads: %NUMBER_OF_PROCESSORS%
  echo Build folder: %BUILD_DIR%
  echo Output:
  dir /b "%SRC%\build\*.zip" "%SRC%\build\*.exe" 2^>nul
  echo.
  echo Last 40 lines of the log:
  powershell -NoProfile -Command "Get-Content -LiteralPath '!LOG!' -Tail 40"
) > "!REPORT!"
echo.
type "!REPORT!"
echo.
if "!BUILD_RC!"=="0" (
    echo  Build finished. The installer and zip are in %SRC%\build
) else (
    echo  The build stopped with an error. Send the report file to Claude:
)
echo  Report: !REPORT!
pause
goto menu

:failed
echo.
echo  Getting the source failed. Check your internet connection and try again.
pause
goto menu

:: ---------------------------------------------------------------- 4: clean
:clean
call :pickdir
set "SRC=%BUILD_DIR%\ucw"
if not exist "%SRC%\build" (
    echo  Nothing to clean.
    pause
    goto menu
)
echo  This deletes everything in %SRC%\build except download_cache ^(the downloaded source^).
call :ask "Delete the failed build files" || goto menu
for /d %%d in ("%SRC%\build\*") do if /i not "%%~nxd"=="download_cache" rmdir /s /q "%%d"
for %%f in ("%SRC%\build\*") do del /q "%%f"
echo  Cleaned. You can start option 3 again.
powershell -NoProfile -Command "if ((Get-MpPreference).ExclusionPath -contains '%BUILD_DIR%') { exit 1 }"
if errorlevel 1 call :ask "Also remove the Defender exclusion for %BUILD_DIR%" && powershell -NoProfile -Command "Remove-MpPreference -ExclusionPath '%BUILD_DIR%'" && echo  Exclusion removed.
pause
goto menu

:openfolder
call :pickdir
if exist "%BUILD_DIR%" (start "" explorer "%BUILD_DIR%") else (echo  %BUILD_DIR% doesn't exist yet. & pause)
goto menu
