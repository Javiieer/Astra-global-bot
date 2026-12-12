@echo off
cd /d "%~dp0"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File ".\services\lab\santiago-runner.ps1" -RunPilot -VisibleClient -FreshCampaign -FullTutorialToBridge -FromPosition 31976,32277,7 -LightProfile -LabLowRam500 -NewScout
if errorlevel 1 echo Consulta el reporte y los mensajes anteriores.
pause
