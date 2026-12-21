@echo off
setlocal
set "PYTHONUTF8=1"
set "python=python.exe"
if exist "%~dp0.venv\Scripts\python.exe" set "python=%~dp0.venv\Scripts\python.exe"
cd /d "%~dp0"
codex.cmd -c "mcp_servers.mayak.command='%python%'" -c "mcp_servers.mayak.args=['-B','-X','utf8','%~dp0Characters\server.py']" -c "mcp_servers.mayak.startup_timeout_sec=35" -c "mcp_servers.mayak.tool_timeout_sec=480" -c "mcp_servers.humanoit.command='%python%'" -c "mcp_servers.humanoit.args=['-B','-X','utf8','%~dp0Characters\partners.py','mcp']" -c "mcp_servers.humanoit.startup_timeout_sec=35" %*
