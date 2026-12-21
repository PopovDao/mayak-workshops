@echo off
setlocal
set "PYTHONUTF8=1"
set "python=python.exe"
if exist "%~dp0.venv\Scripts\python.exe" set "python=%~dp0.venv\Scripts\python.exe"
"%python%" -B -X utf8 "%~dp0Characters\server.py"
exit /b %ERRORLEVEL%
