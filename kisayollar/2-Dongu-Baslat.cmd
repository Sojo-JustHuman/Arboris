@echo off
chcp 65001 >nul
set PYTHONIOENCODING=utf-8
cd /d "%~dp0.."
title Arboris dongusu (bu pencere acik kaldikca calisir)
python -m dal.dongu basla
pause
