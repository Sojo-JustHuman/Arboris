@echo off
chcp 65001 >nul
set PYTHONIOENCODING=utf-8
cd /d "%~dp0.."
title Arboris arka plan durduruluyor
python -m dal.dongu dur --bekle
pause
