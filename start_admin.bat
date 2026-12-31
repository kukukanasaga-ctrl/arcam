@echo off
set PYTHONPATH=%~dp0.venv\Lib\site-packages
cd /d %~dp0
C:\Python315\python.exe admin_server.py
pause