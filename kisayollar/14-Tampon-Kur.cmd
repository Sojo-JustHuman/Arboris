@echo off
chcp 65001 >nul
set PYTHONIOENCODING=utf-8
cd /d "%~dp0.."
title Arboris - tampon model kurulumu
echo Tampon model: Arboris kendi modeli hazir olana kadar gecici sohbet katmani.
echo Yalnizca bu bilgisayarda calisir (Ollama, 127.0.0.1). Ayrinti: Arboris ekraninda ust cubuktaki "tampon".
echo.
set "OLLAMA=%LOCALAPPDATA%\Programs\Ollama\ollama.exe"
if not exist "%OLLAMA%" (
  where ollama >nul 2>nul && set "OLLAMA=ollama"
)
if not exist "%OLLAMA%" if not "%OLLAMA%"=="ollama" (
  echo 1/3  Ollama kuruluyor...
  winget install -e --id Ollama.Ollama --accept-package-agreements --accept-source-agreements
  set "OLLAMA=%LOCALAPPDATA%\Programs\Ollama\ollama.exe"
)
echo 2/3  Model indiriliyor (qwen3:4b-instruct-2507, yaklasik 2.5 GB; Apache 2.0 lisansli; dusunmeyen surum)...
"%OLLAMA%" pull qwen3:4b-instruct-2507-q4_K_M
if errorlevel 1 (
  echo Model indirilemedi. Ollama yeni kurulduysa bilgisayari yeniden baslatip bu kisayolu tekrar calistir.
  pause
  exit /b 1
)
echo 3/3  Tampon aciliyor...
python -c "from dal.ayarlar import oku, yaz; a = oku(); a.setdefault('tampon', {})['acik'] = True; yaz(a); print('Tampon acik. Kapatmak icin Arboris ekraninda tampon dugmesi.')"
echo.
echo Arboris aciksa sayfayi yenile.
"%OLLAMA%" list 2>nul | findstr /b /c:"qwen3:4b " >nul && (
  echo.
  echo Not: eski qwen3:4b artik kullanilmiyor ^(dusunen surum, cevap yerine dusunce yaziyordu^).
  echo Yer acmak istersen:  ollama rm qwen3:4b
)
pause
