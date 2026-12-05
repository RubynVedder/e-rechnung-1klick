"""Deterministischer Prüfer für ZUGFeRD-/Factur-X-Rechnungen (PDF mit eingebetteter XML oder reine
CII-XML). Prüft unabhängig vom Erzeuger: eingebettet? XSD gültig? Pflichtfelder EN 16931? Rechnen die
Summen centgenau? Ergebnis: GRUEN / GELB / ROT mit Erklärung in Klartext.

Das ersetzt nicht die vollständige offizielle Prüfung (Schematron der KoSIT), deckt aber die
häufigsten Fehler ab."""
from decimal import Decimal, InvalidOperation

from lxml import etree

from .model import cent

NS = {"rsm": "urn:un:unece:uncefact:data:standard:CrossIndustryInvoice:100",
      "ram": "urn:un:unece:uncefact:data:standard:ReusableAggregateBusinessInformationEntity:100",
      "udt": "urn:un:unece:uncefact:data:standard:UnqualifiedDataType:100"}
VOLL = ("en16931", "extended")
TOL = Decimal("0.01")


class Ergebnis:
    def __init__(self):
        self.punkte = []      # (ampel, titel, erklaerung)
        self.info = {}

    def add(self, ampel, titel, text=""):
        self.punkte.append((ampel, titel, text))

    @property
    def ampel(self):
        a = [p[0] for p in self.punkte]
        return "ROT" if "ROT" in a else "GELB" if "GELB" in a else "GRUEN"

    def to_dict(self):
        return {"ampel": self.ampel, "info": self.info,
                "punkte": [{"ampel": a, "titel": t, "erklaerung": x} for a, t, x in self.punkte]}


def _t(root, path):
    r = root.xpath(path, namespaces=NS)
    if not r:
        return None
    v = r[0] if isinstance(r[0], str) else r[0].text
    return v.strip() if v and v.strip() else None


def _n(s):
    try:
        return Decimal(s) if s is not None else None
    except InvalidOperation:
        return None


def pruefe_datei(data, dateiname=""):
    """data: Bytes einer PDF- oder XML-Datei."""
    erg = Ergebnis()
    if data[:3] == b"\xef\xbb\xbf":  # unsichtbare UTF-8-Markierung (BOM) am Anfang
        data = data[3:]
    if data[:5] == b"%PDF-":
        import io

        import facturx
        try:
            name, xml = facturx.get_xml_from_pdf(io.BytesIO(data), check_xsd=False)
        except Exception as ex:  # defekte PDF
            erg.add("ROT", "PDF nicht lesbar", f"Die Datei lässt sich nicht als PDF öffnen ({ex}).")
            return erg
        if not xml:
            erg.add("ROT", "Keine E-Rechnung im PDF",
                    "Im PDF ist keine ZUGFeRD-/Factur-X-XML eingebettet. Das ist eine normale PDF-Rechnung, "
                    "keine E-Rechnung.")
            return erg
        erg.add("GRUEN", "XML im PDF eingebettet", f"Gefunden: {name}")
        erg.info["eingebettet_als"] = name
    elif data.lstrip()[:1] == b"<":
        xml = data
        erg.info["eingebettet_als"] = None
    else:
        erg.add("ROT", "Unbekanntes Dateiformat", "Bitte eine PDF- oder XML-Datei auswählen.")
        return erg
    return pruefe_xml(xml, erg)


def pruefe_xml(xml, erg=None):
    erg = erg or Ergebnis()
    try:
        root = etree.fromstring(xml, parser=etree.XMLParser(resolve_entities=False, no_network=True))
    except etree.XMLSyntaxError as ex:
        erg.add("ROT", "XML fehlerhaft", f"Die XML-Datei ist kaputt: {ex}")
        return erg
    q = etree.QName(root)
    fremd = {"Invoice": "UBL (z. B. XRechnung im UBL-Format)", "CreditNote": "UBL-Gutschrift",
             "CrossIndustryDocument": "ZUGFeRD 1.0 (veraltet)",
             "SCRDMCCBDACIOMessageStructure": "Order-X (Bestellung, keine Rechnung)"}
    if q.localname in fremd:
        erg.info["nicht_pruefbar"] = True
        erg.add("GELB", f"Format nicht prüfbar: {fremd[q.localname]}",
                "Dieses Werkzeug prüft ZUGFeRD 2.x / Factur-X / XRechnung im CII-Format. Über diese Datei "
                "kann es keine Aussage machen – sie ist damit weder als gültig noch als ungültig bewertet.")
        return erg
    if root.tag != f"{{{NS['rsm']}}}CrossIndustryInvoice":
        erg.add("ROT", "Keine E-Rechnung erkannt",
                "Die Datei ist weder ZUGFeRD/Factur-X noch XRechnung (Wurzelelement unbekannt).")
        return erg

    import facturx
    profil_id = _t(root, "//rsm:ExchangedDocumentContext/ram:GuidelineSpecifiedDocumentContextParameter/ram:ID")
    erg.info["profil_id"] = profil_id
    try:
        level = facturx.get_level(root, "factur-x")
    except Exception:
        level = None
    erg.info["profil"] = level
    if "xrechnung" in (profil_id or "").lower():
        erg.add("GELB", "XRechnung: Zusatzregeln nicht geprüft",
                "Die deutschen Zusatzregeln der XRechnung (z. B. Leitweg-ID, Kontaktangaben) prüft dieses Werkzeug "
                "nicht. Geprüft werden Aufbau, Pflichtangaben und Beträge nach EN 16931.")
    if level is None:
        erg.add("ROT", "Profil unbekannt", f"Profilkennung „{profil_id}“ ist nicht bekannt.")
        return erg
    if level not in VOLL and not (profil_id or "").startswith("urn:cen.eu:en16931:2017#compliant#urn:xeinkauf"):
        erg.add("GELB", f"Profil „{level}“ ist keine vollständige E-Rechnung",
                "Die Profile MINIMUM und BASIC WL enthalten keine Rechnungspositionen und gelten in Deutschland "
                "nicht als E-Rechnung. Nötig ist mindestens EN 16931 (Comfort) oder BASIC.")
    try:
        facturx.xml_check_xsd(xml, flavor="factur-x", level=level if level in
                              ("minimum", "basicwl", "basic", "en16931", "extended") else "autodetect")
        erg.add("GRUEN", "Aufbau gültig (XSD)", f"Die XML entspricht dem Schema des Profils {level}.")
    except Exception as ex:
        msg = str(ex).split("\n")[-1][:300]
        erg.add("ROT", "Aufbau ungültig (XSD)", f"Die XML entspricht nicht dem vorgeschriebenen Schema: {msg}")

    _pflichtfelder(root, erg, level)
    _summen(root, erg)
    return erg


PFLICHT = [
    ("BT-1", "Rechnungsnummer", "//rsm:ExchangedDocument/ram:ID"),
    ("BT-2", "Rechnungsdatum", "//rsm:ExchangedDocument/ram:IssueDateTime/udt:DateTimeString"),
    ("BT-3", "Rechnungsart", "//rsm:ExchangedDocument/ram:TypeCode"),
    ("BT-5", "Währung", "//ram:ApplicableHeaderTradeSettlement/ram:InvoiceCurrencyCode"),
    ("BT-27", "Name des Verkäufers", "//ram:SellerTradeParty/ram:Name"),
    ("BT-40", "Land des Verkäufers", "//ram:SellerTradeParty/ram:PostalTradeAddress/ram:CountryID"),
    ("BT-44", "Name des Käufers", "//ram:BuyerTradeParty/ram:Name"),
    ("BT-55", "Land des Käufers", "//ram:BuyerTradeParty/ram:PostalTradeAddress/ram:CountryID"),
    ("BT-109", "Summe netto", "//ram:SpecifiedTradeSettlementHeaderMonetarySummation/ram:TaxBasisTotalAmount"),
    ("BT-112", "Rechnungsbetrag brutto", "//ram:SpecifiedTradeSettlementHeaderMonetarySummation/ram:GrandTotalAmount"),
    ("BT-115", "Zahlbetrag", "//ram:SpecifiedTradeSettlementHeaderMonetarySummation/ram:DuePayableAmount"),
]
PFLICHT_VOLL = [
    ("BT-106", "Summe der Positionen", "//ram:SpecifiedTradeSettlementHeaderMonetarySummation/ram:LineTotalAmount"),
    ("BT-35..38", "Anschrift des Verkäufers (PLZ/Ort)", "//ram:SellerTradeParty/ram:PostalTradeAddress/ram:CityName"),
]


def _pflichtfelder(root, erg, level):
    fehlt = [f"{bt} {name}" for bt, name, p in PFLICHT + (PFLICHT_VOLL if level in VOLL + ("basic",) else [])
             if _t(root, p) is None]
    if fehlt:
        erg.add("ROT", "Pflichtangaben fehlen", "Es fehlen: " + ", ".join(fehlt))
    else:
        erg.add("GRUEN", "Pflichtangaben vorhanden", "Nummer, Datum, Verkäufer, Käufer, Währung und Summen sind da.")
    erg.info["nummer"] = _t(root, PFLICHT[0][2])
    erg.info["verkaeufer"] = _t(root, PFLICHT[4][2])
    erg.info["kaeufer"] = _t(root, PFLICHT[6][2])
    if _t(root, "//ram:ExchangedDocument/ram:TypeCode") not in (None, "380", "381", "384", "389", "875", "876", "877"):
        erg.add("GELB", "Ungewöhnliche Rechnungsart", f"TypeCode {_t(root, '//ram:ExchangedDocument/ram:TypeCode')}")
    st = root.xpath("//ram:SellerTradeParty/ram:SpecifiedTaxRegistration/ram:ID", namespaces=NS)
    kats = {k.text for k in root.xpath("//ram:ApplicableHeaderTradeSettlement/ram:ApplicableTradeTax/ram:CategoryCode",
                                       namespaces=NS)}
    if not st and kats & {"S", "Z", "E", "AE", "K", "G", "L", "M"}:
        erg.add("ROT", "Steuernummer/USt-IdNr. des Verkäufers fehlt",
                "Bei Umsatzsteuer oder Steuerbefreiung muss die Steuernummer oder USt-IdNr. des Verkäufers "
                "angegeben sein (EN 16931, Regeln BR-S-02 / BR-E-02).")
    if level in VOLL and not root.xpath("//ram:SellerTradeParty[ram:ID or ram:GlobalID or "
                                        "ram:SpecifiedLegalOrganization/ram:ID or "
                                        "ram:SpecifiedTaxRegistration/ram:ID[@schemeID='VA']]", namespaces=NS):
        erg.add("ROT", "Kennung des Verkäufers fehlt",
                "Der Verkäufer braucht eine USt-IdNr., eine Registernummer oder eine eigene Kennung, damit der "
                "Empfänger ihn automatisch zuordnen kann (Regel BR-CO-26).")
    if "E" in kats and not root.xpath("//ram:ApplicableHeaderTradeSettlement/ram:ApplicableTradeTax"
                                      "[ram:CategoryCode='E']/ram:ExemptionReason|"
                                      "//ram:ApplicableHeaderTradeSettlement/ram:ApplicableTradeTax"
                                      "[ram:CategoryCode='E']/ram:ExemptionReasonCode", namespaces=NS):
        erg.add("ROT", "Begründung der Steuerbefreiung fehlt",
                "Bei steuerbefreiten Beträgen (z. B. Kleinunternehmer) muss ein Befreiungsgrund angegeben sein "
                "(Regel BR-E-10).")
    due = _n(_t(root, PFLICHT[10][2]))
    if due and due > 0 and not (_t(root, "//ram:SpecifiedTradePaymentTerms/ram:DueDateDateTime/udt:DateTimeString")
                                or _t(root, "//ram:SpecifiedTradePaymentTerms/ram:Description")):
        if root.xpath("//ram:SpecifiedTradePaymentTerms", namespaces=NS):
            erg.add("GELB", "Zahlungsbedingung ist leer",
                    "Das Feld für Zahlungsbedingungen ist vorhanden, aber leer. Formal ausreichend, für den Empfänger "
                    "aber ohne Aussage (BR-CO-25).")
        else:
            erg.add("ROT", "Zahlungsziel fehlt",
                    "Bei offenem Zahlbetrag muss ein Fälligkeitsdatum oder eine Zahlungsbedingung angegeben sein "
                    "(BR-CO-25).")
    leer = [etree.QName(el).localname for el in root.iter() if isinstance(el.tag, str) and len(el) == 0
            and not (el.text or "").strip()]
    if leer:
        erg.add("GELB", "Leere Felder in der XML",
                "Diese Felder sind vorhanden, aber leer: " + ", ".join(sorted(set(leer))[:10]) +
                ". Manche Empfänger (z. B. über Peppol) lehnen das ab.")


def _summen(root, erg):
    S = "//ram:SpecifiedTradeSettlementHeaderMonetarySummation/ram:"
    line_total = _n(_t(root, S + "LineTotalAmount"))
    basis = _n(_t(root, S + "TaxBasisTotalAmount"))
    steuer = _n(_t(root, S + "TaxTotalAmount"))
    brutto = _n(_t(root, S + "GrandTotalAmount"))
    zahl = _n(_t(root, S + "DuePayableAmount"))
    zuschlag = _n(_t(root, S + "ChargeTotalAmount")) or Decimal("0")
    abzug = _n(_t(root, S + "AllowanceTotalAmount")) or Decimal("0")
    vorab = _n(_t(root, S + "TotalPrepaidAmount")) or Decimal("0")
    rund = _n(_t(root, S + "RoundingAmount")) or Decimal("0")
    erg.info.update(netto=str(basis) if basis is not None else None, steuer=str(steuer) if steuer is not None else None,
                    brutto=str(brutto) if brutto is not None else None)
    fehler = []

    # Unterpositionen (ParentLineID, nur EXTENDED) zählen nicht zur Summe der Positionen
    lines = root.xpath("//ram:IncludedSupplyChainTradeLineItem[not(ram:AssociatedDocumentLineDocument/"
                       "ram:ParentLineID)]", namespaces=NS)
    hinweise = []
    unterpositionen = bool(root.xpath("//ram:AssociatedDocumentLineDocument/ram:ParentLineID", namespaces=NS))
    if unterpositionen:
        hinweise.append("Rechnung mit Unterpositionen: Steuergruppen wurden nicht je Position nachgerechnet")
    if lines:
        summe = Decimal("0")
        for li in lines:
            lid = _t(li, "ram:AssociatedDocumentLineDocument/ram:LineID") or "?"
            lt = _n(_t(li, ".//ram:SpecifiedTradeSettlementLineMonetarySummation/ram:LineTotalAmount"))
            menge = _n(_t(li, ".//ram:BilledQuantity"))
            preis = _n(_t(li, ".//ram:NetPriceProductTradePrice/ram:ChargeAmount"))
            bq = _n(_t(li, ".//ram:NetPriceProductTradePrice/ram:BasisQuantity")) or Decimal("1")
            if lt is None:
                fehler.append(f"Position {lid}: Nettobetrag fehlt")
                continue
            summe += lt
            hat_zu_ab = li.xpath(".//ram:SpecifiedLineTradeSettlement/ram:SpecifiedTradeAllowanceCharge", namespaces=NS)
            if menge is not None and preis is not None and not hat_zu_ab and abs(cent(menge * preis / bq) - lt) > TOL:
                hinweise.append(f"Position {lid}: Menge × Preis = {cent(menge * preis / bq)}, angegeben {lt} "
                                "(formal erlaubt, bitte nachprüfen)")
        if line_total is not None and summe != line_total:
            fehler.append(f"Summe der Positionen {summe} ≠ angegebene Positionssumme {line_total} (BR-CO-10)")
    if None not in (line_total, basis) and line_total - abzug + zuschlag != basis:
        fehler.append(f"Netto {basis} ≠ Positionen {line_total} − Abzüge {abzug} + Zuschläge {zuschlag} (BR-CO-13)")
    if None not in (basis, brutto):
        if basis + (steuer or Decimal("0")) != brutto:
            fehler.append(f"Netto {basis} + USt {steuer or 0} = {basis + (steuer or 0)}, Brutto ist aber {brutto} (BR-CO-15)")
    if None not in (brutto, zahl) and brutto - vorab + rund != zahl:
        fehler.append(f"Zahlbetrag {zahl} ≠ Brutto {brutto} − Anzahlung {vorab} + Rundung {rund} (BR-CO-16)")

    gruppen = root.xpath("//ram:ApplicableHeaderTradeSettlement/ram:ApplicableTradeTax", namespaces=NS)
    if not gruppen:
        fehler.append("Keine Umsatzsteuer-Aufschlüsselung vorhanden (BG-23)")
    summe_steuer = Decimal("0")
    for g in gruppen:
        kat = _t(g, "ram:CategoryCode")
        satz = _n(_t(g, "ram:RateApplicablePercent")) or Decimal("0")
        gb = _n(_t(g, "ram:BasisAmount"))
        gs = _n(_t(g, "ram:CalculatedAmount"))
        if gb is None or gs is None:
            fehler.append(f"Steuergruppe {kat} {satz} %: Basis oder Betrag fehlt")
            continue
        summe_steuer += gs
        if abs(cent(gb * satz / 100) - gs) > TOL:
            fehler.append(f"Steuergruppe {kat} {satz} %: {gb} × {satz} % = {cent(gb * satz / 100)}, angegeben {gs}")
        if lines:
            pos = sum((_n(_t(li, ".//ram:LineTotalAmount")) or Decimal("0") for li in lines
                       if _t(li, ".//ram:SpecifiedLineTradeSettlement/ram:ApplicableTradeTax/ram:CategoryCode") == kat
                       and (_n(_t(li, ".//ram:SpecifiedLineTradeSettlement/ram:ApplicableTradeTax/"
                                      "ram:RateApplicablePercent")) or Decimal("0")) == satz), Decimal("0"))
            hat_kopf_zu_ab = root.xpath("//ram:ApplicableHeaderTradeSettlement/ram:SpecifiedTradeAllowanceCharge",
                                        namespaces=NS)
            if not hat_kopf_zu_ab and not unterpositionen and pos != gb:
                fehler.append(f"Steuergruppe {kat} {satz} %: Basis {gb}, aber Positionen ergeben {pos}")
        if kat in ("E", "Z", "AE", "K", "G", "O") and gs != 0:
            fehler.append(f"Steuergruppe {kat}: steuerfrei, aber Steuerbetrag {gs}")
    if steuer is not None and gruppen and summe_steuer != steuer:
        fehler.append(f"Summe der Steuergruppen {summe_steuer} ≠ Steuer gesamt {steuer} (BR-CO-14)")

    if hinweise:
        erg.add("GELB", "Hinweise zu den Positionen", " · ".join(hinweise))
    if fehler:
        erg.add("ROT", "Beträge stimmen nicht", " · ".join(fehler))
    else:
        erg.add("GRUEN", "Beträge centgenau stimmig",
                f"Netto {_de(basis)} + USt {_de(steuer or 0)} = Brutto {_de(brutto)}; "
                "Positionen und Steuergruppen passen.")


def _de(x):
    if x is None:
        return "–"
    return f"{Decimal(x):,.2f} €".replace(",", "X").replace(".", ",").replace("X", ".")
