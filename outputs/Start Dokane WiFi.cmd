@echo off
cd /d "%~dp0"
setlocal
set "PGROOT=%~dp0..\work\postgres"
set "PGCTL=%PGROOT%\node_modules\@embedded-postgres\windows-x64\native\bin\pg_ctl.exe"
if exist ".env.pg-local" (
    "%PGCTL%" -D "%PGROOT%\data" status >nul 2>&1
    if errorlevel 1 "%PGCTL%" -D "%PGROOT%\data" -l "%PGROOT%\server.log" -o "-p 55432 -h 127.0.0.1" -w start
    if errorlevel 1 goto failed
)
powershell.exe -NoProfile -Command "$wifi = @(Get-NetIPAddress -InterfaceAlias 'Wi-Fi' -AddressFamily IPv4 -AddressState Preferred); if ($wifi.Count -ne 1) { throw 'Connect this laptop to Wi-Fi first.' }; python -u lan.py ($wifi[0].IPAddress + '/' + $wifi[0].PrefixLength); exit $LASTEXITCODE"
if not errorlevel 1 exit /b 0
:failed
pause
exit /b 1
