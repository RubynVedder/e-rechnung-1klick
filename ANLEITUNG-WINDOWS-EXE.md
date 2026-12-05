# Auftrag für Claude Code unter Windows: .exe bauen, testen, hochladen

**So startet Rubyn den Auftrag:** Claude Code unter Windows öffnen und schreiben:
> Klone https://github.com/RubynVedder/e-rechnung-1klick, lies die Datei ANLEITUNG-WINDOWS-EXE.md
> und führe sie Schritt für Schritt aus.

Claude: Lies diese Datei **direkt aus dem Repo** (nicht aus einem kopierten Chat-Text – dort können
Befehle umgebrochen sein). Ziel: `E-Rechnung-1-Klick.exe` bauen, testen und an das GitHub-Release
`v1.0.0` anhängen.

## Regeln

- **Nichts am Quellcode ändern.** Schlägt ein Schritt fehl: anhalten, Ausgabe zeigen, nichts hochladen.
- **Alle Befehle in derselben PowerShell-Sitzung** ausführen (Variablen wie `$env:ZF1_DATEN` gelten nur dort).
- **Windows Defender:** Mit PyInstaller gebaute Dateien werden gelegentlich fälschlich als Virus
  erkannt. Wenn Defender die .exe blockiert oder löscht: **anhalten und Rubyn melden. Keine Ausnahme
  selbst setzen, Defender nicht abschalten.**
- **Schritt 5 macht Rubyn selbst** (Klicken im Browser kann Claude Code nicht). Vor Schritt 7 auf
  Rubyns ausdrückliche Bestätigung warten.
- Hochladen (Schritt 7) nur, wenn **alle** Schritte grün sind und Rubyn Schritt 5 bestätigt hat.

## 0 · Voraussetzungen

```powershell
git --version
gh --version
gh auth status
py -3.12 --version
```
- `gh auth status` muss den Account **RubynVedder** zeigen. Falls nicht: Rubyn bitten, `gh auth login`
  selbst auszuführen (Anmeldung macht Rubyn, nicht Claude).
- Fehlt Python 3.12: `winget install -e --id Python.Python.3.12`, danach neue PowerShell öffnen.

## 1 · Repo holen

```powershell
cd $HOME\Desktop
git clone https://github.com/RubynVedder/e-rechnung-1klick.git
cd e-rechnung-1klick
git checkout v1.0.0
```

## 2 · Umgebung und Selbsttest

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt pyinstaller==6.16.0
$env:PYTHONIOENCODING = "utf-8"
.\.venv\Scripts\python selftest.py
```
**Richtig ist genau:** letzte Zeile `55/55 Prüfungen bestanden`. Davor steht im Abschnitt 6 die Zeile
`– übersprungen (mit --offiziell starten)` – das ist gewollt und zählt nicht mit. Jede andere
Zahl (z. B. 54/55) = anhalten und melden.

## 3 · .exe bauen

Ein einziger Befehl (die Rückstriche ` am Zeilenende sind PowerShell-Zeilenfortsetzungen):
```powershell
.\.venv\Scripts\pyinstaller --noconfirm --onefile --name E-Rechnung-1-Klick `
  --add-data "zugferd1click/ui.html;zugferd1click" `
  --add-data "zugferd1click/assets;zugferd1click/assets" `
  --collect-data facturx --collect-data iso4217 run.py
```
Ergebnis: `dist\E-Rechnung-1-Klick.exe`, etwa 25–45 MB. Wichtig: `--collect-data iso4217` darf
nicht fehlen (sonst stürzt die .exe beim Erstellen einer Rechnung ab).

## 4 · .exe testen – Kommandozeile

```powershell
$env:ZF1_DATEN = "$env:TEMP\zf1-exe-test"
Remove-Item -Recurse -Force $env:ZF1_DATEN -ErrorAction SilentlyContinue
.\dist\E-Rechnung-1-Klick.exe erstellen beispiel\beispiel_rechnung.json
"Exitcode: $LASTEXITCODE"
```
Richtig: Zeile beginnt mit `✔`, enthält `Prüfung: GRUEN` und `brutto 890.84 €`; Exitcode `0`.

```powershell
.\dist\E-Rechnung-1-Klick.exe pruefen "$env:ZF1_DATEN\output\Rechnung_BEISPIEL-001.pdf"
"Exitcode: $LASTEXITCODE"
```
Richtig: erste Zeile `🟢 GRUEN …`, vier grüne Punkte; Exitcode `0`.

Gegenprobe – kaputte Datei muss ROT sein:
```powershell
Set-Content -Encoding ascii "$env:TEMP\kaputt.xml" "<x/>"
.\dist\E-Rechnung-1-Klick.exe pruefen "$env:TEMP\kaputt.xml"
"Exitcode: $LASTEXITCODE"
```
Richtig: `🔴 ROT`; Exitcode `2`.

## 5 · Oberfläche – **macht Rubyn selbst**

Claude: Kopiere die .exe in einen frischen Ordner und sage Rubyn Bescheid:
```powershell
New-Item -ItemType Directory -Force C:\Temp\exe-test | Out-Null
Copy-Item dist\E-Rechnung-1-Klick.exe C:\Temp\exe-test\
```
Dann Rubyn diese Liste zeigen und **warten, bis Rubyn „Schritt 5 ok“ schreibt**:

1. Im Explorer `C:\Temp\exe-test\E-Rechnung-1-Klick.exe` doppelklicken. Ein schwarzes Fenster zeigt
   „E-Rechnung 1-Klick läuft …“, der Browser öffnet sich. (Falls Windows „Unbekannter Herausgeber“
   zeigt: „Weitere Informationen“ → „Trotzdem ausführen“.)
2. „Meine Daten“: fiktive Daten eintragen (z. B. Test GmbH, Teststraße 1, 12345 Teststadt,
   Steuernummer 123/456/78901, IBAN DE89370400440532013000) → Speichern.
3. „Neue Rechnung“: Empfänger + 2 Positionen (eine mit 19 %, eine mit 7 %) → „E-Rechnung erstellen“
   → grüne Ampel, „PDF öffnen“ zeigt die Rechnung.
4. „Meine Daten“: Haken Kleinunternehmer → Speichern → noch eine Rechnung → grün, keine USt,
   Hinweis § 19 UStG im PDF.
5. „Rechnung prüfen“: eine der erzeugten PDFs hineinziehen → grün.
6. Neben der .exe gibt es jetzt die Ordner `daten` und `output`.
7. Schwarzes Fenster schließen, .exe erneut starten: Daten noch da, Rechnungsnummer zählt weiter.

## 6 · Offizielle Gegenprüfung mit Mustang (empfohlen)

Nur wenn Java vorhanden ist (`java -version`; sonst Rubyn fragen, ob
`winget install -e --id EclipseAdoptium.Temurin.21.JRE` installiert werden darf). Variable neu setzen,
falls die Sitzung inzwischen gewechselt hat:
```powershell
$env:ZF1_DATEN = "$env:TEMP\zf1-exe-test"
gh release download core-2.26.0 -R ZUGFeRD/mustangproject -p "Mustang-CLI-2.26.0.jar" -D $env:TEMP --clobber
java -jar "$env:TEMP\Mustang-CLI-2.26.0.jar" --action validate --no-notices `
  --source "$env:ZF1_DATEN\output\Rechnung_BEISPIEL-001.pdf"
```
Richtig: in der Ausgabe `isCompliant=true` und als letzte Zusammenfassung `<summary status="valid"/>`.
(`--no-notices` ist in Mustang 2.26.0 vorhanden und blendet nur Hinweise aus.)

## 7 · Hochladen – nur nach „Schritt 5 ok“ und wenn 2, 4, 6 grün

```powershell
$h = (Get-FileHash dist\E-Rechnung-1-Klick.exe -Algorithm SHA256).Hash.ToLower()
"$h  E-Rechnung-1-Klick.exe" | Set-Content -Encoding ascii dist\E-Rechnung-1-Klick.exe.sha256
gh release upload v1.0.0 dist\E-Rechnung-1-Klick.exe dist\E-Rechnung-1-Klick.exe.sha256 -R RubynVedder/e-rechnung-1klick
gh release view v1.0.0 -R RubynVedder/e-rechnung-1klick
```
Prüfen, dass der Link die .exe liefert (Statuscode 200 nach Weiterleitung):
```powershell
(Invoke-WebRequest -Method Head -MaximumRedirection 5 https://github.com/RubynVedder/e-rechnung-1klick/releases/latest/download/E-Rechnung-1-Klick.exe).StatusCode
```

## 8 · Rückmeldung an Rubyn

Kurz zusammenfassen: Selbsttest (55/55?), Größe und SHA-256 der .exe, Ergebnis Schritt 4 und 6,
Rubyns Bestätigung zu Schritt 5, Link zum Release. Rubyn gibt das an Claude Code (Linux) weiter; dort
wird die Download-Seite auf „Windows-Version verfügbar“ umgestellt.
