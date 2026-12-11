@echo off
setlocal
title CollabIQ - setup
cd /d "%~dp0"
set "ROOT=%~dp0"
set "VPY=%ROOT%.venv\Scripts\python.exe"
set "VPYW=%ROOT%.venv\Scripts\pythonw.exe"
set "CHECK=import fastapi, uvicorn, jwt, sklearn, numpy, pypdf, docx, pptx, dotenv, cryptography"

rem ---- Fast path: everything is installed -> open the app window and close this one ----
if not exist "%VPYW%" goto setup
if not exist "%ROOT%backend\.env" goto setup
if not exist "%ROOT%.venv\collabiq-ready.txt" goto setup
start "" "%VPYW%" "%ROOT%backend\run.py" --app
exit /b 0

:setup
echo.
echo   =====================================================
echo      CollabIQ  -  first time setup (only once)
echo   =====================================================
echo.

rem ---- 1. Python ----
if exist "%VPY%" goto have_venv
set "BASEPY="
python -c "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>&1 && set "BASEPY=python"
if not defined BASEPY py -3 -c "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>&1 && set "BASEPY=py -3"
if defined BASEPY goto make_venv
echo   [X] Python 3.10 or newer was not found.
echo       Install it from https://www.python.org/downloads/
echo       and tick "Add python.exe to PATH" on the first setup screen.
echo       Then double-click this file again.
echo.
pause
exit /b 1
:make_venv
echo   [1/4] Creating the Python environment...
%BASEPY% -m venv "%ROOT%.venv"
if exist "%VPY%" goto have_venv
echo   [X] Could not create the .venv folder. Move CollabIQ to a normal folder ^(for example Documents^) and try again.
echo.
pause
exit /b 1
:have_venv

rem ---- 2. Libraries ----
"%VPY%" -c "%CHECK%" >nul 2>&1
if not errorlevel 1 goto libs_ok
echo   [2/4] Installing libraries ^(needs internet, takes 2-5 minutes^)...
"%VPY%" -m pip install --disable-pip-version-check -q --upgrade pip >nul 2>&1
"%VPY%" -m pip install --disable-pip-version-check -q -r "%ROOT%backend\requirements.txt"
"%VPY%" -c "%CHECK%" >nul 2>&1
if not errorlevel 1 goto libs_ok
echo   [X] Libraries could not be installed. Check your internet and double-click this file again.
echo.
pause
exit /b 1
:libs_ok
echo   [2/4] Libraries ready.

rem ---- 3. Settings file backend\.env (random secret) + optional Gemini key ----
if exist "%ROOT%backend\.env" goto env_ok
"%VPY%" -c "import secrets,pathlib; d=pathlib.Path(r'%ROOT%backend'); t=(d/'.env.example').read_text(encoding='utf-8'); (d/'.env').write_text(t.replace('JWT_SECRET=change-me','JWT_SECRET='+secrets.token_hex(32)),encoding='utf-8')"
echo   [3/4] Settings file created ^(backend\.env^).
"%VPY%" "%ROOT%backend\setup_gemini.py"
:env_ok

rem ---- 4. Desktop + Start Menu icons ----
echo ready> "%ROOT%.venv\collabiq-ready.txt"
call "%ROOT%create-desktop-shortcut.bat" quiet
echo   [4/4] "CollabIQ" icon added to your Desktop and Start Menu.
echo.
echo   All set! CollabIQ opens in its own window now.
echo   Next time just double-click the "CollabIQ" icon on your Desktop.
echo   If Windows Firewall asks about Python, click "Allow" ^(so teammates on your WiFi can join^).
echo.
start "" "%VPYW%" "%ROOT%backend\run.py" --app
timeout /t 8 >nul
exit /b 0
