@echo off
chcp 65001 >nul
set PYTHONIOENCODING=utf-8
cd /d "%~dp0.."
title Arboris - telifi dusmus romanlari indir
python -m dal.derlem.romanlar --hedef D:\dal\veri\romanlar
pause
