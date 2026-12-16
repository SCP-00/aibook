@echo off
setlocal
title ZONOS3-Mini - AIbook Studio
set "PS1=C:\Users\andyh\Documents\Projects\TTS\scripts\start-zonos.ps1"

if not exist "%PS1%" (
  echo No se encontro el script de ZONOS3:
  echo   %PS1%
  pause
  exit /b 1
)

netstat -ano | findstr /r /c:":9931 .*LISTENING" >nul
if %errorlevel%==0 (
  echo ZONOS3-Mini ya esta activo en http://127.0.0.1:9931
  echo Abre AIbook Studio en http://127.0.0.1:5173/studio
  pause
  exit /b 0
)

echo Activando ZONOS3-Mini en http://127.0.0.1:9931 ...
echo Deja esta ventana abierta mientras uses las voces.
echo.
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%PS1%"

if errorlevel 1 (
  echo.
  echo ZONOS3-Mini se detuvo con error.
  pause
)
