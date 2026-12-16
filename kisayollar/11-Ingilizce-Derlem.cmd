@echo off
chcp 65001 >nul
set PYTHONIOENCODING=utf-8
cd /d "%~dp0.."
title Arboris - Ingilizce derlem (indirme saatler surer; pencere acik kalsin)
python -m pip install -q -e ".[kod]"
python -m dal.dongu plan ingilizce
python -m dal.dongu basla
pause
