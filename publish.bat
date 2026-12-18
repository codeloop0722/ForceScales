@echo off
chcp 65001 >nul
rem ── 改这两行 ─────────────────────────────
set BUCKET=改成你的bucket名
set OSSUTIL=C:\duanlin\ossutil.exe
rem ───────────────────────────────────────
set LOCAL=%~dp0oss
"%OSSUTIL%" cp -r -f "%LOCAL%" "oss://%BUCKET%/"
echo.
echo 上传完成。若套了 CDN，请到 CDN 控制台刷新 content.js
pause
