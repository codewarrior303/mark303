@echo off
setlocal DisableDelayedExpansion

set "REG_KEY=HKCU\Software\Microsoft\Command Processor"
set "WORK_DIR=%TEMP%\mark303-install-%RANDOM%"
set "UV_EXE="
set "UV_TOOL_BIN_DIR=%USERPROFILE%\.local\bin"

echo.
echo   +------------------------------------------------+
echo   ^|  [[M303]]  MARK303                            ^|
echo   ^|          DOCUMENT CONVERSION                 ^|
echo   +------------------------------------------------+
echo.
echo   [1/5]  Preparing the Python runtime

rem Preserve an existing CMD AutoRun configuration. Reinstall is safe when our loader is already registered.
set "AUTORUN_CHECK=%TEMP%\mark303-autorun-%RANDOM%.txt"
reg query "%REG_KEY%" /v AutoRun > "%AUTORUN_CHECK%" 2>nul
if not errorlevel 1 (
    findstr /i /c:"m303init.cmd" "%AUTORUN_CHECK%" >nul
    if errorlevel 1 findstr /i /c:"mdinit.cmd" "%AUTORUN_CHECK%" >nul
    if errorlevel 1 (
        del "%AUTORUN_CHECK%" >nul 2>&1
        echo An existing CMD AutoRun setting was found. It was left unchanged.
        echo Add the Mark303 command loader to that setting before installing m303.
        goto :fail
    )
)
del "%AUTORUN_CHECK%" >nul 2>&1

for /f "delims=" %%I in ('where uv 2^>nul') do if not defined UV_EXE set "UV_EXE=%%I"
if defined UV_EXE goto :have_uv

set "UV_ASSET="
if /i "%PROCESSOR_ARCHITECTURE%"=="ARM64" set "UV_ASSET=uv-aarch64-pc-windows-msvc.zip"
if /i "%PROCESSOR_ARCHITECTURE%"=="AMD64" set "UV_ASSET=uv-x86_64-pc-windows-msvc.zip"
if /i "%PROCESSOR_ARCHITECTURE%"=="x86" set "UV_ASSET=uv-i686-pc-windows-msvc.zip"
if not defined UV_ASSET (
    echo This Windows CPU architecture is not supported by the installer.
    goto :fail
)

mkdir "%WORK_DIR%\uv" 2>nul
mkdir "%WORK_DIR%\uv-extracted" 2>nul
set "UV_ARCHIVE=%WORK_DIR%\uv.zip"
curl.exe --fail --location --silent --show-error "https://github.com/astral-sh/uv/releases/latest/download/%UV_ASSET%" --output "%UV_ARCHIVE%"
if errorlevel 1 goto :fail
tar -xf "%UV_ARCHIVE%" -C "%WORK_DIR%\uv-extracted"
if errorlevel 1 (
    echo Could not extract uv. Windows tar.exe is required.
    goto :fail
)

for /r "%WORK_DIR%\uv-extracted" %%I in (uv.exe) do if not defined UV_EXE set "UV_EXE=%%I"
if not defined UV_EXE (
    echo uv.exe was not found in the downloaded archive.
    goto :fail
)

set "UV_INSTALL_DIR=%LOCALAPPDATA%\Programs\uv"
if not exist "%UV_INSTALL_DIR%" mkdir "%UV_INSTALL_DIR%"
copy /y "%UV_EXE%" "%UV_INSTALL_DIR%\uv.exe" >nul
if errorlevel 1 goto :fail
set "UV_EXE=%UV_INSTALL_DIR%\uv.exe"

:have_uv
if not exist "%UV_TOOL_BIN_DIR%" mkdir "%UV_TOOL_BIN_DIR%"
echo   [2/5]  Resolving and downloading Mark303
mkdir "%WORK_DIR%\source" 2>nul
set "SOURCE_ARCHIVE=%WORK_DIR%\source.zip"
curl.exe --fail --location --silent --show-error "https://github.com/codewarrior303/mark303/archive/refs/heads/main.zip" --output "%SOURCE_ARCHIVE%"
if errorlevel 1 goto :fail
tar -xf "%SOURCE_ARCHIVE%" -C "%WORK_DIR%\source"
if errorlevel 1 (
    echo Could not extract the Mark303 source archive. Windows tar.exe is required.
    goto :fail
)

for /d %%I in ("%WORK_DIR%\source\mark303-*") do if exist "%%I\mark303\pyproject.toml" set "PROJECT_DIR=%%I\mark303"
if not defined PROJECT_DIR (
    echo The Mark303 package source was not found in the downloaded archive.
    goto :fail
)

echo   [3/5]  Installing the app and dependencies
"%UV_EXE%" tool install --upgrade --from "%PROJECT_DIR%" mark303 > "%WORK_DIR%\install.log" 2>&1
if errorlevel 1 (
    type "%WORK_DIR%\install.log"
    goto :fail
)

set "MARK303_EXE=%UV_TOOL_BIN_DIR%\m303.exe"
if not exist "%MARK303_EXE%" (
    echo m303.exe was not installed at "%MARK303_EXE%".
    goto :fail
)

rem Remove the previous package version after the replacement is installed.
"%UV_EXE%" tool uninstall markitdown >nul 2>&1
if exist "%LOCALAPPDATA%\MarkItDown\mdinit.cmd" del "%LOCALAPPDATA%\MarkItDown\mdinit.cmd"
if exist "%LOCALAPPDATA%\MarkItDown" rmdir "%LOCALAPPDATA%\MarkItDown" >nul 2>&1

set "INSTALL_DIR=%LOCALAPPDATA%\Mark303"
echo   [4/5]  Setting up the m303 command
if not exist "%INSTALL_DIR%" mkdir "%INSTALL_DIR%"
if exist "%INSTALL_DIR%\mdinit.cmd" del "%INSTALL_DIR%\mdinit.cmd"
set "INIT_FILE=%INSTALL_DIR%\m303init.cmd"
> "%INIT_FILE%" echo @echo off
set "INIT_SHORT="
for %%I in ("%INIT_FILE%") do set "INIT_SHORT=%%~sI"
echo(%INIT_SHORT%| findstr " " >nul
if not errorlevel 1 (
    echo Could not create a short path for the CMD command loader.
    goto :fail
)

>> "%INIT_FILE%" echo doskey m303="%MARK303_EXE%" $*
reg add "%REG_KEY%" /v AutoRun /t REG_SZ /d "call %INIT_SHORT%" /f >nul
if errorlevel 1 goto :fail

call "%INIT_FILE%"
echo   [5/5]  Preparing Documents\Mark303 output folders
set "OUTPUT_DIR=%USERPROFILE%\Documents\Mark303"
if not exist "%OUTPUT_DIR%" (
    mkdir "%OUTPUT_DIR%"
    if errorlevel 1 goto :fail
)
for %%D in (PDF Word Excel PowerPoint HTML CSV JSON XML ZIP) do (
    if not exist "%OUTPUT_DIR%\%%D" (
        mkdir "%OUTPUT_DIR%\%%D"
        if errorlevel 1 goto :fail
    )
)
if not exist "%OUTPUT_DIR%\Plain text" (
    mkdir "%OUTPUT_DIR%\Plain text"
    if errorlevel 1 goto :fail
)
echo.
echo   +------------------------------------------------+
echo   ^|  [OK] MARK303 IS READY                         ^|
echo   ^|       Your documents are ready to convert.      ^|
echo   +------------------------------------------------+
echo   Open a new Command Prompt and run m303 to start.
echo.
rmdir /s /q "%WORK_DIR%" >nul 2>&1
endlocal
exit /b 0

:fail
if defined WORK_DIR rmdir /s /q "%WORK_DIR%" >nul 2>&1
endlocal
exit /b 1
