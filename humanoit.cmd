@echo off
setlocal
set "PYTHONUTF8=1"
set "python=python.exe"
if exist "%~dp0.venv\Scripts\python.exe" set "python=%~dp0.venv\Scripts\python.exe"
if exist "%~dp0Runtime\Python\python.exe" set "python=%~dp0Runtime\Python\python.exe"
"%python%" -B -X utf8 "%~dp0Characters\partners.py" companion-open
exit /b %ERRORLEVEL%
