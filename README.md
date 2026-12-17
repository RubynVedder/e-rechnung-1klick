# E-Rechnung 1-Klick

🇬🇧 [English version](README.en.md)

[![E-Rechnung 1-Klick – Video ansehen](https://img.youtube.com/vi/hC2hPkffilI/hqdefault.jpg)](https://youtu.be/hC2hPkffilI)

**In 1½ Minuten:** einrichten, Rechnung schreiben, PDF mit eingebetteter E-Rechnung, Rechnungen prüfen (🟢/🔴) – https://youtu.be/hC2hPkffilI

Gültige **E-Rechnungen (ZUGFeRD / EN 16931)** erstellen und prüfen – **kostenlos, ohne Konto,
ohne Internet**. Für Handwerker, Selbstständige und kleine Betriebe.

Sie tippen Ihre Rechnung in ein einfaches Formular, klicken auf **„E-Rechnung erstellen“** und
bekommen eine PDF-Rechnung, die wie gewohnt aussieht – mit der maschinenlesbaren E-Rechnung
eingebettet. Buchhaltungssoftware mit ZUGFeRD-Unterstützung kann sie einlesen.

## Was es kann

- **Rechnung erstellen:** Empfänger, Positionen, fertig. Rechnungsnummer wird automatisch hochgezählt,
  Netto, Umsatzsteuer und Gesamtbetrag werden centgenau berechnet (19 %, 7 %, 0 %).
- **Kleinunternehmer (§ 19 UStG):** Ein Haken in „Meine Daten“ – dann wird keine Umsatzsteuer
  berechnet, und der Pflichthinweis steht automatisch auf der Rechnung.
- **Rechnung prüfen:** Eine erhaltene E-Rechnung (PDF oder XML) hineinziehen. Sie sehen sofort:
  🟢 gültig oder 🔴 Fehler – mit Erklärung in Klartext.
- **Ihre Daten bleiben bei Ihnen:** Alles läuft auf Ihrem Rechner. Nichts wird hochgeladen.

## Herunterladen

**👉 [Download-Seite](https://rubynvedder.github.io/e-rechnung-1klick/)**

- **Windows ohne Python:** [`E-Rechnung-1-Klick.exe`](https://github.com/RubynVedder/e-rechnung-1klick/releases/latest/download/E-Rechnung-1-Klick.exe) herunterladen und doppelklicken. Bei SmartScreen-Warnung: „Weitere Informationen“ → „Trotzdem ausführen“. Prüfsumme: `E-Rechnung-1-Klick.exe.sha256` im Release.
- **Linux / Mac / Windows mit Python:** `E-Rechnung-1-Klick.zip` herunterladen und entpacken, dann wie
  unten starten.

Alle Dateien unter [Releases](https://github.com/RubynVedder/e-rechnung-1klick/releases).

## Starten (ZIP-Version)

**Windows:** Doppelklick auf `start.bat`
**Linux / Mac:** Doppelklick auf `start.sh` (oder im Terminal `./start.sh`)

Der Browser öffnet sich mit der Oberfläche. Beim **allerersten Start** richtet sich das Programm
einmalig ein und braucht dafür kurz Internet. Danach läuft es komplett offline.
Voraussetzung: Python 3.10 oder neuer (Windows: von python.org, beim Installieren
„Add Python to PATH“ anhaken).

Beim ersten Mal unter **„Meine Daten“** einmal Name, Anschrift, Steuernummer und Bankverbindung
eintragen. Ab dann nur noch Empfänger und Positionen tippen.

Die fertigen Rechnungen liegen im Ordner `output/`.

## Geprüft

Der Selbsttest (`python selftest.py`) erzeugt Musterrechnungen, liest die eingebettete E-Rechnung
wieder aus und prüft Beträge, Pflichtangaben und den Prüfer selbst mit absichtlich kaputten
Rechnungen – 63 Prüfungen (70 mit `--offiziell`). Er läuft bei jeder Änderung automatisch unter Windows, Linux und macOS.

Mit `python selftest.py --offiziell` werden die Musterrechnungen zusätzlich mit dem unabhängigen
Open-Source-Prüfwerkzeug [Mustang](https://github.com/ZUGFeRD/mustangproject) gegengeprüft:
PDF/A-3 und alle offiziellen EN-16931-Regeln. Alle Musterrechnungen bestehen
(19 %/7 %, Kleinunternehmer, 40 Positionen auf mehreren Seiten, ohne Bankverbindung mit Leitweg-ID).

Vor der Veröffentlichung zusätzlich:
- **Über 2.200 zufällig erzeugte Rechnungen** (1–25 Positionen, Kleinunternehmer, Rundungsfallen wie 0,335 €,
  Beträge bis über 1 Mrd. €, Sonderzeichen, Käufer im Ausland), alle von Mustang als gültig bestätigt.
  Bei den 2.120 Rechnungen mit dem endgültigen Stand kam der eingebaute Prüfer jedes Mal zum selben Ergebnis wie Mustang.
- **52 fremde Test-Rechnungen** aus dem Mustang-Projekt (gültige und absichtlich fehlerhafte): Der
  eingebaute Prüfer stimmt bei allen mit Mustang überein (gültig ↔ grün, ungültig ↔ nicht grün).
  Formate, die er nicht prüfen kann (UBL, ZUGFeRD 1.0), meldet er als „nicht prüfbar“ statt als falsch.

## Gut zu wissen

- **Wer muss E-Rechnungen schreiben?** Seit 2025 müssen Firmen E-Rechnungen *empfangen* können.
  Ausstellen müssen sie größere Firmen ab 2027, fast alle ab 2028 – jeweils bei Rechnungen an andere
  Firmen. Kleinunternehmer sind vom Ausstellen ausgenommen, dürfen aber.
- **Behörden** verlangen oft das Format **XRechnung** mit einer Leitweg-ID. Dieses Werkzeug erzeugt
  ZUGFeRD im Profil EN 16931; die Leitweg-ID kann eingetragen werden. Ob eine Behörde ZUGFeRD annimmt,
  bitte dort erfragen.
- **Ohne USt-IdNr.** wird Ihre Steuernummer zusätzlich als Verkäuferkennung eingetragen, weil die Norm
  eine Kennung des Verkäufers verlangt.
- **Nicht unterstützt:** Gutschriften, Rabatte/Zuschläge auf die ganze Rechnung, Fremdwährungen.
- **Reverse Charge (§ 13b UStG) und innergemeinschaftliche Lieferung** werden seit Version 1.1.0 unterstützt:
  alle Positionen mit 0 %, die USt-IdNr. von Ihnen und vom Empfänger ist dann Pflicht.
- Der eingebaute Prüfer deckt die häufigsten Fehler ab (eingebettet, Aufbau, Pflichtangaben, Beträge),
  aber nicht jede einzelne Regel der amtlichen Prüfung.

## Ohne Gewähr

Kostenloses Werkzeug, keine Steuerberatung. Bitte prüfen Sie Ihre Rechnungen im Zweifel mit Ihrer
Steuerberatung.

## Lizenz

Freie Software unter der [MIT-Lizenz](LICENSE): kostenlos nutzbar, auch gewerblich, veränderbar und
weitergebbar. Verwendete Bibliotheken: siehe [DRITTANBIETER.txt](DRITTANBIETER.txt).

## Für Technik-Interessierte

```
python -m zugferd1click                        # Oberfläche
python -m zugferd1click pruefen rechnung.pdf   # Prüfen im Terminal (0 = grün, 1 = gelb, 2 = rot)
python -m zugferd1click erstellen daten.json   # Rechnung aus JSON
```

Aufbau: `model.py` (Berechnung mit Decimal), `xml_cii.py` (ZUGFeRD-XML, CII D16B),
`pdf_render.py` (reportlab, PDF/A-3 mit eingebetteter Schrift und sRGB-Profil, Einbettung über
[factur-x](https://github.com/akretion/factur-x)), `validate.py` (unabhängiger Prüfer),
`server.py` (lokaler Server nur auf 127.0.0.1, mit Schutz gegen Zugriffe fremder Webseiten).
Mitgeliefert: Schrift DejaVu Sans (freie Lizenz) und sRGB-Farbprofil (CC0), siehe `zugferd1click/assets/`.

---

Ideen, Konzeptionen und Umsetzungen in Zusammenarbeit mit Richel Vedder.
