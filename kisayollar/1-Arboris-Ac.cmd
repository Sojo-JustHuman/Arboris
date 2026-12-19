@echo off
chcp 65001 >nul
set PYTHONIOENCODING=utf-8
set ARBORIS_KISAYOL=1
cd /d "%~dp0.."
title Arboris
python -m dal.arayuz
if errorlevel 1 pause
