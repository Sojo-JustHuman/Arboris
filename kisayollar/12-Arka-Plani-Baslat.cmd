@echo off
chcp 65001 >nul
set PYTHONIOENCODING=utf-8
cd /d "%~dp0.."
title Arboris arka plan - bu pencereyi kapatma (simge durumuna kucultebilirsin)
echo Arboris arka plan egitimleri: A5 (kendi anlama modeli) ve B1 (350 milyonluk model).
echo Ilerlemeyi Arboris ekranindaki "Arka plan" dugmesinden gorebilirsin.
echo Verinin nereye yazilacagini Arboris ekraninda "Arka plan" - "Depolama yerleri"nden sec.
echo Bilgisayari kapatmadan once 13-Arka-Plani-Durdur.cmd calistir; acinca kendiliginden surer.
echo.
python -m pip install -q -e ".[kod]"
python -m dal.dongu plan a5
python -m dal.dongu plan b1
python -m dal.dongu baslangica-ekle
python -m dal.dongu basla
pause
