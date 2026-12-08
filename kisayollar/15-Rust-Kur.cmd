@echo off
chcp 65001 >nul
set PYTHONIOENCODING=utf-8
cd /d "%~dp0.."
title Arboris - Rust hizlandiricilari
echo Rust hizlandiricilari (istege bagli): kod cozucunun yorumlayicisi ve aritmetik icadi.
echo Kurulu degilse Arboris ayni sonuclari Python ile, daha yavas uretir. Hicbir ozellik eksik kalmaz.
echo.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0rust-kur.ps1"
echo.
pause
