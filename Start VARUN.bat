@echo off
setlocal
cd /d "%~dp0"

set "PYTHON_EXE="
set "PYTHON_ARGS="

rem Find an installed Python from the current Windows user's Python registry.
for /f "tokens=1,2,*" %%A in ('reg query "HKCU\Software\Python\PythonCore" /s /v ExecutablePath 2^>nul ^| findstr /i "ExecutablePath"') do (
    if /i "%%A"=="ExecutablePath" if exist "%%C" set "PYTHON_EXE=%%C"
)

rem Fall back to the standard Python Launcher, if this PC has it.
if not defined PYTHON_EXE (
    for /f "delims=" %%P in ('where.exe py 2^>nul') do if not defined PYTHON_EXE set "PYTHON_EXE=%%P"
    if defined PYTHON_EXE set "PYTHON_ARGS=-3"
)

if not defined PYTHON_EXE (
    echo Could not find an installed Python interpreter.
    echo VARUN needs Python and the packages listed in requirements.txt.
    pause
    exit /b 1
)

"%PYTHON_EXE%" %PYTHON_ARGS% --version >nul 2>&1
if errorlevel 1 (
    echo Python was found but could not be started:
    echo "%PYTHON_EXE%"
    pause
    exit /b 1
)

rem If VARUN is already responding, just open it instead of starting a duplicate.
powershell.exe -NoProfile -Command "$u='http://127.0.0.1:8765/'; try { $r=Invoke-WebRequest -UseBasicParsing -Uri $u -TimeoutSec 2; if ($r.StatusCode -eq 200) { Start-Process $u; exit 0 } } catch {}; exit 1"
if not errorlevel 1 exit /b 0

start "VARUN Local Server" cmd.exe /k ""%PYTHON_EXE%" %PYTHON_ARGS% "%~dp0varun_v4_server.py""

powershell.exe -NoProfile -Command "$u='http://127.0.0.1:8765/'; $end=(Get-Date).AddSeconds(20); do { try { $r=Invoke-WebRequest -UseBasicParsing -Uri $u -TimeoutSec 1; if ($r.StatusCode -eq 200) { Start-Process $u; exit 0 } } catch {}; Start-Sleep -Milliseconds 300 } while ((Get-Date) -lt $end); exit 1"
if errorlevel 1 (
    echo VARUN did not start. Check the VARUN Local Server window for the error.
    pause
    exit /b 1
)

exit /b 0
