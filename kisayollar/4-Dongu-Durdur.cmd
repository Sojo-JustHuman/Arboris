@echo off
chcp 65001 >nul
set PYTHONIOENCODING=utf-8
cd /d "%~dp0.."
python -m dal.dongu dur
timeout /t 5 >nul
