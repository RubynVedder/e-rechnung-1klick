"""E-Rechnung 1-Klick

  python -m zugferd1click                     Oberfläche im Browser öffnen
  python -m zugferd1click pruefen DATEI       E-Rechnung (PDF/XML) prüfen
  python -m zugferd1click erstellen DATEN.json  Rechnung aus JSON erzeugen (Absender aus „Meine Daten“)
Rückgabewert: 0 = GRUEN, 1 = GELB, 2 = ROT bzw. Fehler"""
import json
import sys


def _utf8_ausgabe():
    """Windows nutzt bei umgeleiteter Ausgabe oft cp1252 – dort fehlen ✔ und 🟢. Immer UTF-8 schreiben,
    nicht darstellbare Zeichen ersetzen statt abzustürzen."""
    for strom in (sys.stdout, sys.stderr):
        try:
            strom.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass


def main(argv=None):
    _utf8_ausgabe()
    argv = argv if argv is not None else sys.argv[1:]
    if not argv or argv[0].startswith("--"):
        from .server import main as gui
        return gui(argv)
    cmd = argv[0]
    if cmd == "pruefen" and len(argv) == 2:
        from .validate import pruefe_datei
        try:
            with open(argv[1], "rb") as f:
                erg = pruefe_datei(f.read())
        except FileNotFoundError:
            print(f"✘ Datei nicht gefunden: {argv[1]}")
            return 2
        sym = {"GRUEN": "🟢", "GELB": "🟡", "ROT": "🔴"}
        print(f"{sym[erg.ampel]} {erg.ampel}  {argv[1]}")
        for a, t, x in erg.punkte:
            print(f"  {sym[a]} {t}" + (f"\n     {x}" if x else ""))
        return {"GRUEN": 0, "GELB": 1, "ROT": 2}[erg.ampel]
    if cmd == "erstellen" and len(argv) == 2:
        from . import store
        from .server import erstelle
        with open(argv[1], encoding="utf-8") as f:
            daten = json.load(f)
        s = store.lade()
        for k in ("verkaeufer", "iban", "bic", "kontoinhaber", "kleinunternehmer"):
            daten.setdefault(k, s[k])
        daten.setdefault("nummer", store.naechste_nummer())
        out = erstelle(daten)
        if not out["ok"]:
            print("✘ " + "\n✘ ".join(out["fehler"]))
            return 2
        print(f"✔ {out['ordner']}/{out['datei']}  ·  Prüfung: {out['pruefung']['ampel']}  ·  "
              f"brutto {out['summen']['brutto']} €")
        return {"GRUEN": 0, "GELB": 1, "ROT": 2}[out["pruefung"]["ampel"]]
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main())
