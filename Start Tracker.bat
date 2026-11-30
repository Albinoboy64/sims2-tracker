@echo off
rem Double-click to start the Sims 2 Tracker. Close this window to stop it.
cd /d "%~dp0"
if not exist careers.json py build_tables.py
py server.py %*
pause
