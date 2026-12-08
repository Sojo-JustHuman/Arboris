@echo off
chcp 65001 >nul
cd /d "%~dp0.."
title Arboris - GitHub'a gonder
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0github.ps1"
pause
