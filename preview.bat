@echo off
chcp 65001 >nul
cd /d "%~dp0"
python --version >nul 2>&1
if errorlevel 1 (
  echo 没找到 Python。请去 python.org 安装，勾选 Add Python to PATH。
  pause
  exit /b
)
echo 正在生成内容……
python "build\build_content.py"
if errorlevel 1 ( pause & exit /b )
echo.
echo 预览地址：http://localhost:8080
echo 关闭「预览服务」窗口即可停止。
echo.
start "预览服务" cmd /k python -m http.server 8080 --directory "oss"
timeout /t 2 >nul
start "" http://localhost:8080
