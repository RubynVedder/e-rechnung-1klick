@echo off
REM E-Rechnung 1-Klick starten (Windows). Beim ersten Start wird einmalig eingerichtet.
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
  echo Erster Start: richte einmalig ein ^(braucht dafuer kurz Internet^) ...
  py -3 -m venv .venv || python -m venv .venv
  .venv\Scripts\pip install -q -r requirements.txt
)
.venv\Scripts\python -m zugferd1click %*
pause
