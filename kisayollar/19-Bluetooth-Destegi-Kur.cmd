@echo off
chcp 65001 >nul
set PYTHONIOENCODING=utf-8
cd /d "%~dp0.."
title Arboris - Bluetooth destegi
echo Bluetooth (BLE) cihazlara baglanmak icin kucuk bir ek parca kuruluyor: bleak
echo.
python -m pip install "bleak>=0.22"
if errorlevel 1 (
  echo Kurulamadi. Internet baglantisini denetleyip yeniden dene.
) else (
  echo Tamam. Arboris aciksa kapatip yeniden ac.
)
echo.
pause
