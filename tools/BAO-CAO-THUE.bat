@echo off
chcp 65001 >nul
set PYTHONIOENCODING=utf-8
cd /d "%~dp0.."
python tools\cong_suat_doanh_thu.py %*
if errorlevel 1 (pause & exit /b 1)
for /f "delims=" %%f in ('dir /b /od bao_cao\cong-suat-doanh-thu-*.xlsx') do set F=%%f
start "" "bao_cao\%F%"
pause
