@echo off
cd /d "%~dp0"
python pilot.py
if errorlevel 1 pause
