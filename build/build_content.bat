@echo off
chcp 65001 >nul
cd /d "%~dp0.."
python --version >nul 2>&1
if errorlevel 1 (
  echo 没找到 Python。请去 python.org 安装，安装时勾选 Add Python to PATH。
  pause
  exit /b
)
python "build\build_content.py"
pause
