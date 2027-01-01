@echo off
setlocal
set "EMA_MODE=%~1"
set "EMA_SOURCE=%~dp0"
powershell.exe -NoProfile -NonInteractive -Command - < "%~dp0Windows.ps1"
set "result=%errorlevel%"
if /i "%EMA_MODE%"=="sync" exit /b %result%
if %result% neq 0 echo Setup failed. Check sync.log.
pause
exit /b %result%
