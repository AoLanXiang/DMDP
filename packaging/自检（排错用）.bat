@echo off
cd /d "%~dp0"
"runtime\python.exe" "app\dmdp.py" --selftest
echo.
pause
