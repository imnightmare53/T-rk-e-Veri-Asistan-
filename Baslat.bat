@echo off
rem Türkçe Veri Asistanı: çift tıklayınca uygulamayı açar (ayrıntı: kurulum\baslat.ps1).
chcp 65001 >nul
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0kurulum\baslat.ps1" %*
if errorlevel 1 (
  echo.
  echo Bir sorun oldu; yukaridaki mesaji okuyun. Kapatmak icin bir tusa basin.
  pause >nul
)
