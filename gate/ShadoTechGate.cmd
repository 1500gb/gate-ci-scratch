@echo off
setlocal
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0run.ps1" %*
echo.
echo Finished. The folder opens below.
start "" "%TEMP%\shado-gate"
pause
