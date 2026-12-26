@echo off
cd /d "%~dp0"
py -m pip install -r requirements.txt
if errorlevel 1 goto fail
py civilization.py
if errorlevel 1 goto fail
exit /b 0
:fail
echo Installation or launch failed. See README.md and the error above.
pause
exit /b 1
