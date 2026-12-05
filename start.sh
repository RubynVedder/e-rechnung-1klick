#!/bin/sh
# E-Rechnung 1-Klick starten (Linux / macOS). Beim ersten Start wird einmalig eingerichtet.
cd "$(dirname "$0")" || exit 1
if [ ! -x .venv/bin/python ]; then
  echo "Erster Start: richte einmalig ein (braucht dafür kurz Internet) …"
  python3 -m venv .venv && .venv/bin/pip install -q -r requirements.txt || { echo "Einrichtung fehlgeschlagen."; exit 1; }
fi
exec .venv/bin/python -m zugferd1click "$@"
