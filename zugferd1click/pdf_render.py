"""Sichtbare Rechnung (reportlab, eingebettete Schrift) + eingebettete ZUGFeRD-XML (factur-x)
+ sRGB-Farbprofil, damit das PDF die Anforderungen von PDF/A-3 erfüllt."""
import io
import os

from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

from .xml_cii import _de, build

ASSETS = os.path.join(os.path.dirname(__file__), "assets")
pdfmetrics.registerFont(TTFont("DV", os.path.join(ASSETS, "DejaVuSans.ttf")))
pdfmetrics.registerFont(TTFont("DVB", os.path.join(ASSETS, "DejaVuSans-Bold.ttf")))


def eur(x):
    s = f"{x:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"{s} €"


def zahl(x):
    s = f"{x.normalize():f}"
    return s.replace(".", ",")


def _wrap(text, font, size, width):
    out, line = [], ""
    for w in text.split():
        t = (line + " " + w).strip()
        if pdfmetrics.stringWidth(t, font, size) <= width:
            line = t
        else:
            if line:
                out.append(line)
            line = w
    out.append(line)
    return out


def render_visual(r):
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4, invariant=1, initialFontName="DV", initialFontSize=10)
    c.setTitle(f"Rechnung {r.nummer}")
    c.setAuthor(r.verkaeufer.name)
    W, H = A4
    L, R = 20 * mm, W - 20 * mm
    v, k = r.verkaeufer, r.kaeufer

    c.setFont("DV", 7.5)
    c.drawString(L, H - 50 * mm, f"{v.name} · {v.strasse} · {v.plz} {v.ort}")
    c.setFont("DV", 10)
    y = H - 56 * mm
    for z in (k.name, k.strasse, f"{k.plz} {k.ort}", "" if k.land in ("", "DE") else k.land):
        if z:
            c.drawString(L, y, z)
            y -= 5 * mm

    c.setFont("DVB", 11)
    c.drawRightString(R, H - 25 * mm, v.name)
    c.setFont("DV", 9)
    yy = H - 30 * mm
    for z in (v.strasse, f"{v.plz} {v.ort}", v.email):
        if z:
            c.drawRightString(R, yy, z)
            yy -= 4.5 * mm

    info = [("Rechnungsnummer", r.nummer), ("Rechnungsdatum", _de(r.datum)),
            ("Leistungsdatum", _de(r.leistungsdatum or r.datum))]
    if r.leitweg_id:
        info.append(("Ihre Referenz / Leitweg-ID", r.leitweg_id))
    y = H - 56 * mm
    for a, b in info:
        c.setFont("DV", 9)
        c.drawString(120 * mm, y, a)
        c.setFont("DVB", 9)
        c.drawRightString(R, y, b)
        y -= 5 * mm

    y = H - 95 * mm
    c.setFont("DVB", 16)
    c.drawString(L, y, f"Rechnung {r.nummer}")
    y -= 12 * mm

    cols = [L, L + 10 * mm, 118 * mm, 140 * mm, 162 * mm, R]
    c.setFont("DVB", 8.5)
    X_MENGE, X_PREIS, X_UST = 136 * mm, 154 * mm, 166 * mm
    kopf = [(cols[0], "Pos.", False), (cols[1], "Beschreibung", False), (X_MENGE, "Menge", True),
            (X_PREIS, "Einzelpreis", True), (R, "Netto", True)]
    if not r.kleinunternehmer:
        kopf.append((X_UST, "USt", True))
    for x, t, right in kopf:
        (c.drawRightString if right else c.drawString)(x, y, t)
    y -= 2.5 * mm
    c.line(L, y, R, y)
    y -= 5 * mm
    c.setFont("DV", 9)
    for i, p in enumerate(r.positionen, 1):
        lines = _wrap(p.beschreibung, "DV", 9, 108 * mm - cols[1])
        if y - 5 * mm * len(lines) < 45 * mm:
            c.showPage()
            c.setFont("DV", 9)
            y = H - 25 * mm
        c.drawString(cols[0], y, str(i))
        c.drawRightString(X_MENGE, y, f"{zahl(p.menge)} {p.einheit}")
        c.drawRightString(X_PREIS, y, eur(p.einzelpreis))
        if not r.kleinunternehmer:
            c.drawRightString(X_UST, y, f"{zahl(p.steuersatz)} %")
        c.drawRightString(R, y, eur(p.netto))
        for ln in lines:
            c.drawString(cols[1], y, ln)
            y -= 4.6 * mm
        y -= 1.5 * mm

    y -= 2 * mm
    c.line(110 * mm, y, R, y)
    y -= 6 * mm
    rows = [("Summe netto", eur(r.netto))]
    for g in r.steuergruppen():
        if not r.kleinunternehmer:
            rows.append((f"zzgl. {zahl(g['satz'])} % USt auf {eur(g['basis'])}", eur(g["steuer"])))
    for a, b in rows:
        c.drawString(110 * mm, y, a)
        c.drawRightString(R, y, b)
        y -= 5 * mm
    c.setFont("DVB", 11)
    c.drawString(110 * mm, y - 1 * mm, "Rechnungsbetrag")
    c.drawRightString(R, y - 1 * mm, eur(r.brutto))
    y -= 14 * mm

    c.setFont("DV", 9)
    texte = []
    if r.kleinunternehmer:
        from .model import KLEINUNTERNEHMER_TEXT
        texte.append(KLEINUNTERNEHMER_TEXT)
    if r.steuerart_text:
        texte.append(r.steuerart_text + (f" USt-IdNr. Empfänger: {r.kaeufer.ust_id}" if r.kaeufer.ust_id else ""))
    if r.faellig:
        texte.append(f"Bitte überweisen Sie den Betrag bis zum {_de(r.faellig)} unter Angabe der "
                     f"Rechnungsnummer {r.nummer}.")
    else:
        texte.append(f"Zahlbar sofort ohne Abzug unter Angabe der Rechnungsnummer {r.nummer}.")
    if r.hinweis:
        texte.append(r.hinweis)
    for t in texte:
        for ln in _wrap(t, "DV", 9, R - L):
            c.drawString(L, y, ln)
            y -= 4.6 * mm
        y -= 1.5 * mm

    c.line(L, 30 * mm, R, 30 * mm)
    c.setFont("DV", 7.5)
    fuss = [v.name, f"{v.strasse}, {v.plz} {v.ort}"]
    steuer = []
    if v.steuernummer:
        steuer.append(f"Steuernummer: {v.steuernummer}")
    if v.ust_id:
        steuer.append(f"USt-IdNr.: {v.ust_id}")
    bank = []
    if r.iban:
        bank.append(f"IBAN: {_iban_lesbar(r.iban)}")
    if r.bic:
        bank.append(f"BIC: {r.bic}")
    for i, block in enumerate((fuss, steuer, bank)):
        yy = 25 * mm
        for z in block:
            c.drawString(L + i * 60 * mm, yy, z)
            yy -= 3.8 * mm
    c.drawString(L, 12 * mm, "Diese Rechnung enthält die maschinenlesbare E-Rechnung (ZUGFeRD / EN 16931) als Anhang.")
    c.save()
    return buf.getvalue()


def _iban_lesbar(iban):
    return " ".join(iban[i:i + 4] for i in range(0, len(iban), 4))


def _output_intent(pdf_bytes):
    """sRGB-Farbprofil als OutputIntent ergänzen (Pflicht für PDF/A)."""
    from pypdf import PdfReader, PdfWriter
    from pypdf.generic import ArrayObject, DictionaryObject, NameObject, NumberObject, StreamObject, TextStringObject
    w = PdfWriter(clone_from=PdfReader(io.BytesIO(pdf_bytes)))
    with open(os.path.join(ASSETS, "sRGB.icc"), "rb") as f:
        icc = StreamObject()
        icc.set_data(f.read())
    icc[NameObject("/N")] = NumberObject(3)
    oi = DictionaryObject({
        NameObject("/Type"): NameObject("/OutputIntent"), NameObject("/S"): NameObject("/GTS_PDFA1"),
        NameObject("/OutputConditionIdentifier"): TextStringObject("sRGB"),
        NameObject("/Info"): TextStringObject("sRGB IEC61966-2.1"),
        NameObject("/DestOutputProfile"): w._add_object(icc)})
    w._root_object[NameObject("/OutputIntents")] = ArrayObject([w._add_object(oi)])
    out = io.BytesIO()
    w.write(out)
    return out.getvalue()


def erzeuge_pdf(r):
    """Gibt (pdf_bytes, xml_bytes) zurück. Wirft ValueError bei Eingabefehlern."""
    fehler = r.pruefe_eingabe()
    if fehler:
        raise ValueError("; ".join(fehler))
    import facturx
    xml = build(r)
    facturx.xml_check_xsd(xml, flavor="factur-x", level="en16931")
    visual = _output_intent(render_visual(r))
    pdf = facturx.generate_from_binary(
        visual, xml, flavor="factur-x", level="en16931", check_xsd=True, lang="de-DE",
        pdf_metadata={"author": r.verkaeufer.name, "keywords": "Rechnung, ZUGFeRD, Factur-X",
                      "title": f"Rechnung {r.nummer}", "subject": f"Rechnung {r.nummer} von {r.verkaeufer.name}"})
    return pdf, xml
