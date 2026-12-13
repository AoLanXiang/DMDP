@echo off
cd /d "%~dp0"
"runtime\python.exe" "app\dmdp.py"
echo.
echo 如果窗口闪退，上面就是报错信息。
pause
