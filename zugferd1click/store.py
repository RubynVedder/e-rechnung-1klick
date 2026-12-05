"""Absenderdaten und Rechnungsnummern lokal in einer JSON-Datei. Nichts verlässt den Rechner."""
import datetime
import json
import os
import re

import sys


def _basis():
    if os.environ.get("ZF1_DATEN"):
        return os.environ["ZF1_DATEN"]
    if getattr(sys, "frozen", False):  # als .exe: Daten neben der .exe, sonst unter Dokumente
        neben = os.path.dirname(sys.executable)
        try:
            probe = os.path.join(neben, ".schreibtest")
            with open(probe, "w") as f:
                f.write("x")
            os.remove(probe)
            return neben
        except OSError:
            return os.path.join(os.path.expanduser("~"), "Documents", "E-Rechnung 1-Klick")
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


BASIS = _basis()
DATEN = os.path.join(BASIS, "daten")
AUSGABE = os.path.join(BASIS, "output")
DATEI = os.path.join(DATEN, "einstellungen.json")

LEER = {"verkaeufer": {"name": "", "strasse": "", "plz": "", "ort": "", "land": "DE", "email": "",
                       "steuernummer": "", "ust_id": ""},
        "iban": "", "bic": "", "kontoinhaber": "", "kleinunternehmer": False, "zahlungsziel_tage": 14,
        "nummer_muster": "{jahr}-{nr:03d}", "letzte_nr": 0, "letztes_jahr": None}


def lade():
    try:
        with open(DATEI, encoding="utf-8") as f:
            data = json.load(f)
    except FileNotFoundError:
        return json.loads(json.dumps(LEER))
    out = json.loads(json.dumps(LEER))
    out.update({k: v for k, v in data.items() if k in LEER})
    out["verkaeufer"] = {**LEER["verkaeufer"], **data.get("verkaeufer", {})}
    return out


def speichere(data):
    os.makedirs(DATEN, exist_ok=True)
    alt = lade()
    for k in LEER:
        if k in data:
            alt[k] = data[k]
    alt["verkaeufer"] = {**LEER["verkaeufer"], **{k: str(v).strip() for k, v in alt["verkaeufer"].items()
                                                  if k in LEER["verkaeufer"]}}
    try:
        alt["zahlungsziel_tage"] = max(0, int(alt.get("zahlungsziel_tage") or 0))
    except (TypeError, ValueError):
        alt["zahlungsziel_tage"] = 14
    tmp = DATEI + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(alt, f, indent=1, ensure_ascii=False)
    os.replace(tmp, DATEI)
    return alt


def naechste_nummer(heute=None):
    s = lade()
    jahr = (heute or datetime.date.today()).year
    nr = s["letzte_nr"] + 1 if s.get("letztes_jahr") == jahr else 1
    while True:
        kandidat = s["nummer_muster"].format(jahr=jahr, nr=nr)
        if not os.path.exists(pdf_pfad(kandidat)):
            return kandidat
        nr += 1


def merke_nummer(nummer, heute=None):
    """Nach erfolgreicher Erstellung: Zähler hochsetzen, falls die Nummer dem Muster folgt."""
    s = lade()
    jahr = (heute or datetime.date.today()).year
    m = re.fullmatch(re.escape(s["nummer_muster"]).replace(r"\{jahr\}", str(jahr))
                     .replace(r"\{nr:03d\}", r"(\d+)"), nummer)
    if m:
        nr = int(m.group(1))
        if s.get("letztes_jahr") != jahr or nr > s["letzte_nr"]:
            speichere({"letzte_nr": nr, "letztes_jahr": jahr})


def dateiname(nummer):
    return "Rechnung_" + re.sub(r"[^A-Za-z0-9._-]+", "_", nummer).strip("._") + ".pdf"


def pdf_pfad(nummer):
    return os.path.join(AUSGABE, dateiname(nummer))
