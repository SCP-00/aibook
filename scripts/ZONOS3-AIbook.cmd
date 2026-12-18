@echo off
setlocal
title AIbook Studio - ZONOS3
set "PS1=%~dp0launch-aibook.ps1"

if not exist "%PS1%" (
  echo No se encontro el lanzador:
  echo   %PS1%
  pause
  exit /b 1
)

powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%PS1%" %*
if errorlevel 1 (
  echo.
  echo AIbook Studio termino con error.
  pause
)
