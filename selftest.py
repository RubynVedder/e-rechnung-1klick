"""Selbsttest:  python selftest.py  [--offiziell]

Erzeugt Musterrechnungen (19 %/7 % und Kleinunternehmer § 19 UStG), liest die eingebettete XML wieder
aus, prüft Summen und Pflichtfelder, führt den Prüfer gegen absichtlich kaputte Rechnungen und testet
die lokale Oberfläche. Mit --offiziell zusätzlich die Gegenprüfung mit dem Mustang-Validator
(PDF/A-3 + offizielle EN-16931-Regeln), falls Java und Mustang vorhanden sind.
Arbeitet in einem Temp-Ordner – Ihre echten Daten und Rechnungen werden nicht angefasst."""
import glob
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from decimal import Decimal

TMP = tempfile.mkdtemp(prefix="zf1-test-")
os.environ["ZF1_DATEN"] = TMP
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from zugferd1click import store  # noqa: E402
from zugferd1click.model import aus_dict, d, iban_ok  # noqa: E402
from zugferd1click.pdf_render import erzeuge_pdf  # noqa: E402
from zugferd1click.validate import pruefe_datei, pruefe_xml  # noqa: E402
from zugferd1click.xml_cii import build  # noqa: E402

G, R, Y, X = "\033[32m", "\033[31m", "\033[33m", "\033[0m"
ok_n = fail_n = 0


def check(name, cond, info=""):
    global ok_n, fail_n
    if cond:
        ok_n += 1
        print(f" {G}✔{X} {name}" + (f"  \033[2m({info})\033[0m" if info else ""))
    else:
        fail_n += 1
        print(f" {R}✘ {name}{X}" + (f"  ({info})" if info else ""))


def section(t):
    print(f"\n\033[1m── {t} ──\033[0m")


VERK = dict(name="Malerbetrieb Muster (fiktiv)", strasse="Hauptstraße 1", plz="12345", ort="Musterstadt",
            steuernummer="123/456/78901", email="info@example.com")
KAEUF = dict(name="Beispiel GmbH", strasse="Ring 5", plz="47533", ort="Kleve")
POS = [dict(beschreibung="Wohnzimmer streichen inkl. Abdeckarbeiten", menge="12,5", einheit="Stunde",
            einzelpreis="48,50", steuersatz=19),
       dict(beschreibung="Wandfarbe weiß 10 l", menge="3", einheit="Stück", einzelpreis="39,99", steuersatz=19),
       dict(beschreibung="Fachbuch Farbgestaltung", menge="1", einheit="Stück", einzelpreis="24,90", steuersatz=7)]


def daten(**kw):
    base = dict(nummer="2026-001", datum="2026-12-05", leistungsdatum="2026-12-01", faellig="2026-12-19",
                verkaeufer=dict(VERK), kaeufer=dict(KAEUF), iban="DE89 3704 0044 0532 0130 00", bic="COBADEFFXXX",
                positionen=[dict(p) for p in POS], kleinunternehmer=False)
    base.update(kw)
    return base


def kaputt(xml, alt, neu):
    out = xml.replace(alt.encode(), neu.encode(), 1)
    assert out != xml, alt
    return pruefe_xml(out)


def titel(erg):
    return [t for a, t, _ in erg.punkte if a != "GRUEN"]


def main():
    t0 = time.time()
    mustang = "--offiziell" in sys.argv
    muster = {}

    section("1 · Rechnen centgenau")
    r = aus_dict(daten())
    check("Netto 751,12 · USt 139,72 · Brutto 890,84 (von Hand nachgerechnet)",
          (r.netto, r.steuer, r.brutto) == (Decimal("751.12"), Decimal("139.72"), Decimal("890.84")))
    check("USt je Steuersatz gerundet: 19 % auf 726,22 = 137,98 · 7 % auf 24,90 = 1,74",
          [(g["satz"], g["basis"], g["steuer"]) for g in r.steuergruppen()] ==
          [(19, Decimal("726.22"), Decimal("137.98")), (7, Decimal("24.90"), Decimal("1.74"))])
    r2 = aus_dict(daten(positionen=[dict(beschreibung="x", menge="3", einheit="Stück", einzelpreis="0,335",
                                         steuersatz=19)]))
    check("Kaufmännische Rundung: 3 × 0,335 = 1,01 (nicht 1,00)", r2.netto == Decimal("1.01"), str(r2.netto))
    check("Eingaben „1.234,50“, „12,5“ und „7.5“ werden richtig gelesen",
          (d("1.234,50"), d("12,5"), d("7.5")) == (Decimal("1234.50"), Decimal("12.5"), Decimal("7.5")))
    check("Tausenderpunkt ohne Komma: „1.234“ = 1234, „12.500“ = 12500, „1,234.50“ = 1234.50",
          (d("1.234"), d("12.500"), d("1,234.50"), d("0.335")) ==
          (Decimal("1234"), Decimal("12500"), Decimal("1234.50"), Decimal("0.335")))
    check("IBAN-Prüfziffer: gültige erkannt, Zahlendreher abgelehnt",
          iban_ok("DE89370400440532013000") and not iban_ok("DE89370400440532013001"))

    section("2 · Musterrechnungen erzeugen und wieder auslesen")
    import facturx
    for name, kw in (("19 % und 7 %", {}), ("Kleinunternehmer § 19", dict(kleinunternehmer=True))):
        r = aus_dict(daten(**kw))
        pdf, xml = erzeuge_pdf(r)
        muster[name] = pdf
        fname, ext = facturx.get_xml_from_pdf(io.BytesIO(pdf), check_xsd=False)
        check(f"[{name}] XML als factur-x.xml im PDF eingebettet", fname == "factur-x.xml")
        check(f"[{name}] ausgelesene XML ist identisch mit der erzeugten", ext == xml)
        erg = pruefe_datei(pdf)
        check(f"[{name}] eigener Prüfer: GRUEN", erg.ampel == "GRUEN", "; ".join(titel(erg)))
        from pypdf import PdfReader as _R
        txt = "\n".join(pg.extract_text() or "" for pg in _R(io.BytesIO(pdf)).pages)
        if True:
            soll = "751,12 €" if kw else "890,84 €"
            check(f"[{name}] sichtbarer Rechnungsbetrag {soll} steht im PDF", soll in txt)
            if kw:
                check("[Kleinunternehmer] Hinweis § 19 UStG steht im PDF und in der XML",
                      "§ 19 UStG" in txt and "§ 19 UStG".encode() in xml)
    xk = build(aus_dict(daten(kleinunternehmer=True)))
    check("Kleinunternehmer: Steuerkategorie E mit Befreiungsgrund, Steuer 0,00",
          b"<ram:CategoryCode>E</ram:CategoryCode>" in xk and b"ExemptionReason" in xk
          and b"<ram:TaxTotalAmount currencyID=\"EUR\">0.00<" in xk)
    rc_v = dict(VERK, ust_id="DE123456789")
    rc_k = dict(KAEUF, land="AT", ust_id="ATU12345678")
    rc_pos = [dict(p, steuersatz=0) for p in POS]
    for code, wort in (("AE", "13b"), ("K", "6a")):
        r = aus_dict(daten(steuerart=code, verkaeufer=rc_v, kaeufer=rc_k, positionen=rc_pos))
        check(f"[{code}] Eingabe ohne Fehler, Steuer 0,00", not r.pruefe_eingabe() and r.steuer == 0,
              "; ".join(r.pruefe_eingabe()))
        pdf, xml = erzeuge_pdf(r)
        muster[f"Steuerart {code}"] = pdf
        erg = pruefe_datei(pdf)
        check(f"[{code}] Kategorie {code} mit Befreiungsgrund, Hinweis in XML, Prüfer GRUEN",
              f"<ram:CategoryCode>{code}</ram:CategoryCode>".encode() in xml and wort.encode() in xml
              and b"ExemptionReason" in xml and erg.ampel == "GRUEN", "; ".join(titel(erg)))
    r = aus_dict(daten(steuerart="AE", kaeufer=dict(KAEUF), positionen=rc_pos))
    check("Reverse-Charge ohne USt-IdNr. von Käufer/Verkäufer → Eingabefehler",
          sum("USt-IdNr." in f for f in r.pruefe_eingabe()) == 2)
    r = aus_dict(daten(steuerart="AE", verkaeufer=rc_v, kaeufer=rc_k))
    check("Reverse-Charge mit 19-%-Positionen → Eingabefehler",
          any("alle Positionen 0 %" in f for f in r.pruefe_eingabe()))
    check("Ohne USt-IdNr. steht die Steuernummer als Verkäuferkennung (BR-CO-26)",
          b"<ram:ID>123/456/78901</ram:ID>" in xk)
    xv = build(aus_dict(daten(verkaeufer=dict(VERK, steuernummer="", ust_id="DE123456789"))))
    check("Mit USt-IdNr.: als VA-Kennung, keine zusätzliche Kennung", b'schemeID="VA">DE123456789' in xv
          and b"<ram:SellerTradeParty><ram:ID>" not in xv.replace(b"\n", b""))
    sonder = aus_dict(daten(kaeufer=dict(KAEUF, name='Müller & Söhne <"Bau"> GmbH')))
    pdf, xml = erzeuge_pdf(sonder)
    check("Sonderzeichen (& < > \" ä ö ü) werden sauber maskiert, Rechnung GRUEN",
          b"M\xc3\xbcller &amp; S\xc3\xb6hne &lt;&quot;Bau&quot;&gt;" in xml and pruefe_datei(pdf).ampel == "GRUEN")
    viele = [dict(beschreibung=f"Position {i} " + "mit langer Beschreibung " * 4, menge=str(i), einheit="Stunde",
                  einzelpreis="17,33", steuersatz=19 if i % 2 else 7) for i in range(1, 41)]
    pdf, _ = erzeuge_pdf(aus_dict(daten(positionen=viele)))
    from pypdf import PdfReader
    seiten = len(PdfReader(io.BytesIO(pdf)).pages)
    check("40 Positionen mit langen Texten: mehrseitig und GRUEN", seiten > 1 and pruefe_datei(pdf).ampel == "GRUEN",
          f"{seiten} Seiten")
    muster["40 Positionen"] = pdf
    pdf, xml = erzeuge_pdf(aus_dict(daten(faellig="")))
    check("Ohne Zahlungsziel: „Zahlbar sofort“ als Zahlungsbedingung (BR-CO-25), GRUEN",
          "Zahlbar sofort".encode() in xml and pruefe_datei(pdf).ampel == "GRUEN")
    muster["ohne Zahlungsziel"] = pdf
    pdf, _ = erzeuge_pdf(aus_dict(daten(iban="", bic="", leitweg_id="04011000-12345-67",
                                        kaeufer=dict(KAEUF, land="AT"))))
    check("Ohne Bankverbindung, mit Leitweg-ID, Käufer in Österreich: GRUEN", pruefe_datei(pdf).ampel == "GRUEN")
    muster["ohne IBAN, Leitweg"] = pdf

    section("3 · Prüfer erkennt kaputte Rechnungen")
    xml = build(aus_dict(daten()))
    e = kaputt(xml, "<ram:GrandTotalAmount>890.84", "<ram:GrandTotalAmount>890.85")
    check("Brutto um 1 Cent falsch → ROT „Beträge stimmen nicht“", e.ampel == "ROT" and "Beträge stimmen nicht" in titel(e))
    e = kaputt(xml, "<ram:CalculatedAmount>137.98", "<ram:CalculatedAmount>137.99")
    check("Steuerbetrag einer Gruppe falsch → ROT", e.ampel == "ROT")
    e = kaputt(xml, "<ram:LineTotalAmount>606.25", "<ram:LineTotalAmount>606.20")
    check("Positionsbetrag passt nicht zu Menge × Preis → mindestens GELB, Summe der Positionen → ROT",
          "Hinweise zu den Positionen" in titel(e) and e.ampel == "ROT")
    e = kaputt(xml, "<ram:Name>Beispiel GmbH</ram:Name>", "")
    check("Käufername fehlt → ROT (XSD bzw. Pflichtangabe)", e.ampel == "ROT")
    e = kaputt(xml, "<ram:ID>123/456/78901</ram:ID>", "")
    check("Verkäuferkennung fehlt → ROT (BR-CO-26)", "Kennung des Verkäufers fehlt" in titel(e))
    xk = build(aus_dict(daten(kleinunternehmer=True)))
    e = kaputt(xk, "<ram:ExemptionReason>Steuerbefreit als Kleinunternehmer gemäß § 19 UStG</ram:ExemptionReason>", "")
    check("Kleinunternehmer ohne Befreiungsgrund → ROT (BR-E-10)", "Begründung der Steuerbefreiung fehlt" in titel(e))
    e = kaputt(xml, "urn:cen.eu:en16931:2017", "urn:factur-x.eu:1p0:minimum")
    check("Profil MINIMUM → keine vollständige E-Rechnung (nicht GRUEN)", e.ampel != "GRUEN")
    e = pruefe_xml(b"<Invoice xmlns='urn:oasis:names:specification:ubl:schema:xsd:Invoice-2'/>")
    check("UBL-Datei → „nicht prüfbar“ (GELB), nicht fälschlich ungültig", e.ampel == "GELB" and "UBL" in titel(e)[0])
    bom = b"\xef\xbb\xbf" + build(aus_dict(daten()))
    check("XML mit BOM am Anfang wird erkannt und GRUEN", pruefe_xml(bom[3:]).ampel == "GRUEN"
          and pruefe_datei(bom).ampel == "GRUEN")
    e = pruefe_xml(b"<rsm:CrossIndustryInvoice")
    check("Kaputte XML → ROT mit Erklärung", e.ampel == "ROT")
    from reportlab.pdfgen import canvas
    b = io.BytesIO()
    c = canvas.Canvas(b)
    c.drawString(100, 700, "Rechnung")
    c.save()
    e = pruefe_datei(b.getvalue())
    check("Normales PDF ohne XML → ROT „Keine E-Rechnung im PDF“", "Keine E-Rechnung im PDF" in titel(e))
    check("Zufällige Bytes → ROT, kein Absturz", pruefe_datei(os.urandom(500)).ampel == "ROT")
    check("Defektes PDF → ROT, kein Absturz", pruefe_datei(b"%PDF-1.4 kaputt").ampel == "ROT")
    xxe = (b'<?xml version="1.0"?><!DOCTYPE r [<!ENTITY x SYSTEM "file:///etc/passwd">]>'
           b'<rsm:CrossIndustryInvoice xmlns:rsm="urn:un:unece:uncefact:data:standard:CrossIndustryInvoice:100">'
           b'&x;</rsm:CrossIndustryInvoice>')
    e = pruefe_xml(xxe)
    check("Präparierte XML (XXE) liest keine lokalen Dateien", "root:" not in json.dumps(e.to_dict()))

    section("4 · Eingabefehler, Nummern, Dateien")
    f = aus_dict(daten(verkaeufer=dict(VERK, steuernummer=""), kaeufer=dict(KAEUF, name=""))).pruefe_eingabe()
    check("Fehlende Steuernummer und Käufername → verständliche Meldungen",
          any("Steuernummer" in x for x in f) and any("Empfängers" in x for x in f), "; ".join(f))
    try:
        aus_dict(daten(kleinunternehmer=True, positionen=[dict(POS[0])]))
        f = aus_dict(dict(daten(kleinunternehmer=True), positionen=[dict(POS[0])])).pruefe_eingabe()
        check("Kleinunternehmer: Steuersatz wird automatisch 0 (keine USt ausweisbar)", not f)
    except ValueError as ex:
        check("Kleinunternehmer: Steuersatz wird automatisch 0", False, str(ex))
    f = aus_dict(daten(iban="DE89370400440532013001")).pruefe_eingabe()
    check("Falsche IBAN → Meldung", any("IBAN" in x for x in f))
    try:
        aus_dict(daten(positionen=[dict(POS[0], menge="zwei")]))
        check("„zwei“ als Menge → klare Fehlermeldung", False)
    except ValueError as ex:
        check("„zwei“ als Menge → klare Fehlermeldung", "keine gültige Zahl" in str(ex), str(ex))
    f = aus_dict(daten(datum="05.12.2026")).pruefe_eingabe()
    check("Datum im falschen Format → Meldung", any("Rechnungsdatum" in x for x in f))
    check("Leere Formularzeilen werden ignoriert",
          len(aus_dict(daten(positionen=[dict(POS[0]), dict(beschreibung="", einzelpreis="")])).positionen) == 1)
    check("Dateiname aus Rechnungsnummer ist sicher („../x/2026 001“)",
          store.dateiname("../x/2026 001") == "Rechnung_x_2026_001.pdf", store.dateiname("../x/2026 001"))
    store.speichere({"verkaeufer": VERK, "iban": "DE89370400440532013000", "kleinunternehmer": False})
    import datetime
    jahr = datetime.date.today().year
    check("Erste Nummer im Jahr: JJJJ-001", store.naechste_nummer() == f"{jahr}-001")
    from zugferd1click.server import erstelle
    out = erstelle(daten(nummer=f"{jahr}-001"))
    check("Rechnung wird in output/ gespeichert", out["ok"] and os.path.isfile(os.path.join(store.AUSGABE, out["datei"])))
    check("Nächste Nummer wird hochgezählt: JJJJ-002", out["naechste_nummer"] == f"{jahr}-002", out["naechste_nummer"])
    out2 = erstelle(daten(nummer=f"{jahr}-001"))
    check("Doppelte Rechnungsnummer wird abgelehnt, nichts überschrieben",
          not out2["ok"] and "schon vergeben" in out2["fehler"][0])
    check("Einstellungen liegen als lesbare JSON-Datei vor",
          json.load(open(store.DATEI, encoding="utf-8"))["verkaeufer"]["name"] == VERK["name"])

    probe = os.path.join(TMP, "probe.pdf")
    with open(probe, "wb") as fh:
        fh.write(muster["19 % und 7 %"])
    lauf = subprocess.run([sys.executable, "-m", "zugferd1click", "pruefen", probe], capture_output=True,
                          cwd=os.path.dirname(os.path.abspath(__file__)),
                          env=dict(os.environ, PYTHONIOENCODING="cp1252"))
    check("Ausgabe in alte Windows-Zeichentabelle (cp1252) umgeleitet: kein Absturz",
          lauf.returncode == 0 and b"GRUEN" in lauf.stdout, f"rc={lauf.returncode}")

    section("5 · Lokale Oberfläche")
    port = None
    proc = subprocess.Popen([sys.executable, "-u", "-m", "zugferd1click", "--kein-browser"], cwd=os.path.dirname(
        os.path.abspath(__file__)), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
        env=dict(os.environ, ZF1_DATEN=TMP))
    try:
        zeile = proc.stdout.readline()
        m = re.search(r"http://127\.0\.0\.1:(\d+)/", zeile)
        port = m and m.group(1)
        check("Startet nur auf 127.0.0.1", bool(port), zeile.strip())
        base = f"http://127.0.0.1:{port}"

        def req(path, body=None, headers=None):
            rq = urllib.request.Request(base + path, data=body, headers=headers or {})
            try:
                with urllib.request.urlopen(rq, timeout=30) as resp:
                    return resp.status, resp.read()
            except urllib.error.HTTPError as ex:
                return ex.code, ex.read()
        st, html = req("/")
        check("Seite lädt", st == 200 and "E-Rechnung erstellen".encode() in html)
        st, _ = req("/api/einstellungen", b"{}", {"Content-Type": "application/json"})
        check("POST ohne Schutz-Kopf (fremde Webseite) → 403", st == 403)
        st, _ = req("/api/start", headers={"Host": "boese.example"})
        check("Fremder Host-Name (DNS-Rebinding) → 403", st == 403)
        H = {"Content-Type": "application/json", "X-ZF1": "1"}
        st, b = req("/api/erstellen", json.dumps(daten(nummer=f"{jahr}-050")).encode(), H)
        res = json.loads(b)
        check("Rechnung über die Oberfläche erstellt und GRUEN", res.get("ok") and res["pruefung"]["ampel"] == "GRUEN")
        st, b = req("/output/" + res.get("datei", "x"))
        check("PDF lässt sich öffnen", st == 200 and b[:5] == b"%PDF-")
        st, _ = req("/output/..%2F..%2Fdaten%2Feinstellungen.json")
        check("Kein Zugriff auf andere Dateien über die Adresse", st == 404)
        st, b = req("/api/pruefen", muster["19 % und 7 %"], {"X-ZF1": "1"})
        check("Prüfen-Reiter: hochgeladene Rechnung → GRUEN", json.loads(b)["ampel"] == "GRUEN")
    finally:
        proc.terminate()
        proc.wait(5)

    section("6 · Offizielle Gegenprüfung (Mustang: PDF/A-3 + EN-16931-Regeln)")
    java = shutil.which("java") or os.environ.get("ZF1_JAVA")
    jar = sorted(glob.glob(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".tools", "mustang", "*.jar")))
    if not mustang:
        print(f" {Y}–{X} übersprungen (mit --offiziell starten)")
    elif not (java and jar):
        print(f" {Y}–{X} übersprungen: Java oder Mustang-CLI fehlt")
    else:
        for name, pdf in muster.items():
            p = os.path.join(TMP, re.sub(r"\W+", "_", name) + ".pdf")
            with open(p, "wb") as fh:
                fh.write(pdf)
            out = subprocess.run([java, "-jar", jar[-1], "--action", "validate", "--source", p, "--no-notices"],
                                 capture_output=True, text=True, timeout=600).stdout
            pdfa = "isCompliant=true" in out
            gesamt = out.strip().endswith("</validation>") and '<summary status="valid"/>\n</validation>' in out
            fehler = re.findall(r"\[(BR-[A-Z0-9-]+)\]", out)
            check(f"[{name}] PDF/A-3 gültig und EN 16931 bestanden", pdfa and gesamt and not fehler,
                  ", ".join(sorted(set(fehler))) or "valid")

    shutil.rmtree(TMP, ignore_errors=True)
    farbe = G if not fail_n else R
    print(f"\n\033[1m{farbe}{ok_n}/{ok_n + fail_n} Prüfungen bestanden{X}  ({time.time() - t0:.1f} s)")
    return 1 if fail_n else 0


if __name__ == "__main__":
    sys.exit(main())
