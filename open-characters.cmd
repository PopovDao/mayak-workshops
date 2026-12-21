@echo off
setlocal
cd /d "%~dp0"
if exist "%~dp0Mayak.exe" (
    start "" "%~dp0Mayak.exe" -- --characters
    exit /b 0
)
echo Run Mayak from the portable Windows release or follow Documentation\Build.md.
exit /b 1
