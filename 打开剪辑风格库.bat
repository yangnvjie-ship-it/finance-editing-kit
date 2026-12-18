@echo off
chcp 65001 >nul
set "ROOT_DIR=%~dp0"
if "%ROOT_DIR:~-1%"=="\" set "ROOT_DIR=%ROOT_DIR:~0,-1%"
set "SERVER_SCRIPT=%ROOT_DIR%\风格库\server.py"
set "PORT=8791"
set "URL=http://127.0.0.1:%PORT%/%%E9%%A3%%8E%%E6%%A0%%BC%%E5%%BA%%93/index.html"

echo 正在启动剪辑风格库工作台...
start /b python "%SERVER_SCRIPT%" --host 127.0.0.1 --port %PORT% --root "%ROOT_DIR%"
timeout /t 2 /nobreak >nul
start "" "%URL%"
echo 剪辑风格库工作台已打开：%URL%
pause
