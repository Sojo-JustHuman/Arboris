@echo off
chcp 65001 >nul
set PYTHONIOENCODING=utf-8
cd /d "%~dp0.."
title Arboris - kart destegi
echo Kendi yaptigin karta (ESP32, Arduino) USB ile baglanmak icin kucuk bir ek parca kuruluyor: pyserial
echo.
python -m pip install "pyserial>=3.5"
if errorlevel 1 (
  echo Kurulamadi. Internet baglantisini denetleyip yeniden dene.
) else (
  echo Tamam. Arboris aciksa kapatip yeniden ac.
)
echo.
pause
