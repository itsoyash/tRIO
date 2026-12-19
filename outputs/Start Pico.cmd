@echo off
cd /d "%~dp0"
python -c "import urllib.request,json,webbrowser; u='http://127.0.0.1:8765'; assert json.load(urllib.request.urlopen(u+'/api/status',timeout=2))['app']=='Pico'; webbrowser.open(u)" 2>nul
if not errorlevel 1 exit /b
python pico.py --open
if errorlevel 1 pause
