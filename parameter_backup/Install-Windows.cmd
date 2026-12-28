@echo off
cd /d "%~dp0"
py -3 sync.py --install
if errorlevel 1 (echo Setup failed. Check Python 3 and the error above.) else (echo Installed. Check %USERPROFILE%\EMA-Backups)
pause
