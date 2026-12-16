@echo off
chcp 65001 >nul 2>&1
setlocal

set "REG_KEY=HKCU\Software\Microsoft\Command Processor"
set "INSTALL_DIR=%LOCALAPPDATA%\Mark303"
set "OLD_INSTALL_DIR=%LOCALAPPDATA%\MarkItDown"
set "INIT_FILE=%INSTALL_DIR%\m303init.cmd"
set "OLD_INIT_FILE=%INSTALL_DIR%\mdinit.cmd"
set "AUTORUN_CHECK=%TEMP%\mark303-autorun-%RANDOM%.txt"

for /f %%A in ('echo prompt $E ^| cmd') do set "ESC=%%A"
set "ACCENT=%ESC%[38;2;228;196;119m"
set "MUTED=%ESC%[38;2;183;169;117m"
set "SUCCESS=%ESC%[1;38;2;228;196;119m"
set "RESET=%ESC%[0m"

echo.
echo %ACCENT%              [M303]  M A R K 3 0 3%RESET%
echo %ACCENT%  ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━%RESET%
echo.
echo %ACCENT%  * 01%RESET%  %MUTED%Uninstall Mark303 and its app environment%RESET%

reg query "%REG_KEY%" /v AutoRun > "%AUTORUN_CHECK%" 2>nul
if not errorlevel 1 (
    findstr /i /c:"m303init.cmd" "%AUTORUN_CHECK%" >nul
    if errorlevel 1 findstr /i /c:"mdinit.cmd" "%AUTORUN_CHECK%" >nul
    if not errorlevel 1 reg delete "%REG_KEY%" /v AutoRun /f >nul
)
del "%AUTORUN_CHECK%" >nul 2>&1

for /f "delims=" %%I in ('where uv 2^>nul') do (
    "%%I" tool uninstall mark303 >nul 2>&1
    "%%I" tool uninstall markitdown >nul 2>&1
    goto :uv_done
)
if exist "%LOCALAPPDATA%\Programs\uv\uv.exe" (
    "%LOCALAPPDATA%\Programs\uv\uv.exe" tool uninstall mark303 >nul 2>&1
    "%LOCALAPPDATA%\Programs\uv\uv.exe" tool uninstall markitdown >nul 2>&1
)
:uv_done

echo %ACCENT%  * 02%RESET%  %MUTED%Remove the Mark303 command shortcuts%RESET%
doskey m303=
doskey md=
doskey Md=
doskey MD=
if exist "%INIT_FILE%" del "%INIT_FILE%"
if exist "%OLD_INIT_FILE%" del "%OLD_INIT_FILE%"
if exist "%INSTALL_DIR%" rmdir "%INSTALL_DIR%" >nul 2>&1
if exist "%OLD_INSTALL_DIR%\mdinit.cmd" del "%OLD_INSTALL_DIR%\mdinit.cmd"
if exist "%OLD_INSTALL_DIR%" rmdir "%OLD_INSTALL_DIR%" >nul 2>&1
echo %ACCENT%  * 03%RESET%  %MUTED%Clean Mark303 shell configuration%RESET%
echo %SUCCESS%  [OK]  Uninstalling Mark303 and dependencies%RESET%
echo.
echo %SUCCESS%  ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━%RESET%
echo %SUCCESS%               MARK303 UNINSTALLED%RESET%
echo %MUTED%         App and command setup removed.%RESET%
echo %SUCCESS%  ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━%RESET%
echo.
endlocal
