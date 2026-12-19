@echo off
cd /d "%~dp0"
if exist ".env.pg-local" (
    setlocal
    call :localdb
    if errorlevel 1 (
        pause
        exit /b 1
    )
)
python pilot.py
if errorlevel 1 pause
exit /b

:localdb
set "PGROOT=%~dp0..\work\postgres"
set "PGCTL=%PGROOT%\node_modules\@embedded-postgres\windows-x64\native\bin\pg_ctl.exe"
"%PGCTL%" -D "%PGROOT%\data" status >nul 2>&1
if not errorlevel 1 exit /b 0
"%PGCTL%" -D "%PGROOT%\data" -l "%PGROOT%\server.log" -o "-p 55432 -h 127.0.0.1" -w start
exit /b %errorlevel%
