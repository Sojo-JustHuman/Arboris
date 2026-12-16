@echo off
chcp 65001 >nul
cd /d "%~dp0.."
title Arboris - haftalik yayin (GitHub)
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0github.ps1"
pause
