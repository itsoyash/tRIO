@echo off
cd /d "%~dp0"
set "PYTHONPATH=%~dp0..\work\qr-lib;%PYTHONPATH%"
python -u share_shop.py
if errorlevel 1 pause
