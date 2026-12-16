"""Erzeugt die ZUGFeRD-/Factur-X-XML (UN/CEFACT CII D16B) im Profil EN 16931 („Comfort“).
Die Reihenfolge der Elemente folgt dem XSD – sie ist dort vorgeschrieben."""
from xml.sax.saxutils import escape

PROFIL_ID = "urn:cen.eu:en16931:2017"
NS = ('xmlns:rsm="urn:un:unece:uncefact:data:standard:CrossIndustryInvoice:100" '
      'xmlns:qdt="urn:un:unece:uncefact:data:standard:QualifiedDataType:100" '
      'xmlns:ram="urn:un:unece:uncefact:data:standard:ReusableAggregateBusinessInformationEntity:100" '
      'xmlns:udt="urn:un:unece:uncefact:data:standard:UnqualifiedDataType:100"')
BEFREIUNG = "Steuerbefreit als Kleinunternehmer gemäß § 19 UStG"


def e(s):
    return escape(str(s), {'"': "&quot;"})


def datum(iso):
    return f'<udt:DateTimeString format="102">{iso.replace("-", "")}</udt:DateTimeString>'


def betrag(x):
    return f"{x:.2f}"


def satz(x):
    return f"{x:.2f}"


def partei(tag, p, verkaeufer=False):
    x = [f"<ram:{tag}>"]
    if verkaeufer and not p.ust_id and p.steuernummer:
        # BR-CO-26: ohne USt-IdNr. braucht der Verkäufer eine Kennung (BT-29) – dafür die Steuernummer
        x.append(f"<ram:ID>{e(p.steuernummer)}</ram:ID>")
    x += [f"<ram:Name>{e(p.name)}</ram:Name>",
         "<ram:PostalTradeAddress>",
         f"<ram:PostcodeCode>{e(p.plz)}</ram:PostcodeCode>",
         f"<ram:LineOne>{e(p.strasse)}</ram:LineOne>",
         f"<ram:CityName>{e(p.ort)}</ram:CityName>",
         f"<ram:CountryID>{e(p.land or 'DE')}</ram:CountryID>",
         "</ram:PostalTradeAddress>"]
    if p.email:
        x.append(f'<ram:URIUniversalCommunication><ram:URIID schemeID="EM">{e(p.email)}</ram:URIID>'
                 "</ram:URIUniversalCommunication>")
    if p.steuernummer:
        x.append(f'<ram:SpecifiedTaxRegistration><ram:ID schemeID="FC">{e(p.steuernummer)}</ram:ID>'
                 "</ram:SpecifiedTaxRegistration>")
    if p.ust_id:
        x.append(f'<ram:SpecifiedTaxRegistration><ram:ID schemeID="VA">{e(p.ust_id)}</ram:ID>'
                 "</ram:SpecifiedTaxRegistration>")
    x.append(f"</ram:{tag}>")
    return "".join(x)


def build(r):
    x = ['<?xml version="1.0" encoding="UTF-8"?>', f"<rsm:CrossIndustryInvoice {NS}>",
         "<rsm:ExchangedDocumentContext><ram:GuidelineSpecifiedDocumentContextParameter>"
         f"<ram:ID>{PROFIL_ID}</ram:ID></ram:GuidelineSpecifiedDocumentContextParameter>"
         "</rsm:ExchangedDocumentContext>",
         "<rsm:ExchangedDocument>", f"<ram:ID>{e(r.nummer)}</ram:ID>", "<ram:TypeCode>380</ram:TypeCode>",
         f"<ram:IssueDateTime>{datum(r.datum)}</ram:IssueDateTime>"]
    if r.kleinunternehmer:
        from .model import KLEINUNTERNEHMER_TEXT
        x.append(f"<ram:IncludedNote><ram:Content>{e(KLEINUNTERNEHMER_TEXT)}</ram:Content></ram:IncludedNote>")
    if r.steuerart_text:
        x.append(f"<ram:IncludedNote><ram:Content>{e(r.steuerart_text)}</ram:Content></ram:IncludedNote>")
    if r.hinweis:
        x.append(f"<ram:IncludedNote><ram:Content>{e(r.hinweis)}</ram:Content></ram:IncludedNote>")
    x += ["</rsm:ExchangedDocument>", "<rsm:SupplyChainTradeTransaction>"]

    for i, p in enumerate(r.positionen, 1):
        kat = r.kategorie(p.steuersatz)
        x += ["<ram:IncludedSupplyChainTradeLineItem>",
              f"<ram:AssociatedDocumentLineDocument><ram:LineID>{i}</ram:LineID></ram:AssociatedDocumentLineDocument>",
              f"<ram:SpecifiedTradeProduct><ram:Name>{e(p.beschreibung)}</ram:Name></ram:SpecifiedTradeProduct>",
              "<ram:SpecifiedLineTradeAgreement><ram:NetPriceProductTradePrice>"
              f"<ram:ChargeAmount>{p.einzelpreis.normalize():f}</ram:ChargeAmount>"
              "</ram:NetPriceProductTradePrice></ram:SpecifiedLineTradeAgreement>",
              f'<ram:SpecifiedLineTradeDelivery><ram:BilledQuantity unitCode="{p.einheit_code}">'
              f"{p.menge.normalize():f}</ram:BilledQuantity></ram:SpecifiedLineTradeDelivery>",
              "<ram:SpecifiedLineTradeSettlement><ram:ApplicableTradeTax><ram:TypeCode>VAT</ram:TypeCode>"
              f"<ram:CategoryCode>{kat}</ram:CategoryCode>"
              f"<ram:RateApplicablePercent>{satz(p.steuersatz)}</ram:RateApplicablePercent>"
              "</ram:ApplicableTradeTax><ram:SpecifiedTradeSettlementLineMonetarySummation>"
              f"<ram:LineTotalAmount>{betrag(p.netto)}</ram:LineTotalAmount>"
              "</ram:SpecifiedTradeSettlementLineMonetarySummation></ram:SpecifiedLineTradeSettlement>",
              "</ram:IncludedSupplyChainTradeLineItem>"]

    x.append("<ram:ApplicableHeaderTradeAgreement>")
    if r.leitweg_id:
        x.append(f"<ram:BuyerReference>{e(r.leitweg_id)}</ram:BuyerReference>")
    x += [partei("SellerTradeParty", r.verkaeufer, verkaeufer=True), partei("BuyerTradeParty", r.kaeufer),
          "</ram:ApplicableHeaderTradeAgreement>",
          "<ram:ApplicableHeaderTradeDelivery>"
          + (f"<ram:ShipToTradeParty><ram:PostalTradeAddress><ram:CountryID>{e(r.kaeufer.land or 'DE')}"
             "</ram:CountryID></ram:PostalTradeAddress></ram:ShipToTradeParty>"
             if r.steuerart == "K" and not r.kleinunternehmer else "")  # BR-IC-12: Lieferland Pflicht
          + "<ram:ActualDeliverySupplyChainEvent>"
          f"<ram:OccurrenceDateTime>{datum(r.leistungsdatum or r.datum)}</ram:OccurrenceDateTime>"
          "</ram:ActualDeliverySupplyChainEvent></ram:ApplicableHeaderTradeDelivery>",
          "<ram:ApplicableHeaderTradeSettlement>",
          f"<ram:PaymentReference>{e(r.nummer)}</ram:PaymentReference>",
          f"<ram:InvoiceCurrencyCode>{r.waehrung}</ram:InvoiceCurrencyCode>"]
    if r.iban:
        x += ["<ram:SpecifiedTradeSettlementPaymentMeans><ram:TypeCode>58</ram:TypeCode>",
              "<ram:PayeePartyCreditorFinancialAccount>", f"<ram:IBANID>{e(r.iban)}</ram:IBANID>"]
        if r.kontoinhaber:
            x.append(f"<ram:AccountName>{e(r.kontoinhaber)}</ram:AccountName>")
        x.append("</ram:PayeePartyCreditorFinancialAccount>")
        if r.bic:
            x.append("<ram:PayeeSpecifiedCreditorFinancialInstitution>"
                     f"<ram:BICID>{e(r.bic)}</ram:BICID></ram:PayeeSpecifiedCreditorFinancialInstitution>")
        x.append("</ram:SpecifiedTradeSettlementPaymentMeans>")
    else:
        x.append("<ram:SpecifiedTradeSettlementPaymentMeans><ram:TypeCode>1</ram:TypeCode>"
                 "</ram:SpecifiedTradeSettlementPaymentMeans>")
    for g in r.steuergruppen():
        x += ["<ram:ApplicableTradeTax>", f"<ram:CalculatedAmount>{betrag(g['steuer'])}</ram:CalculatedAmount>",
              "<ram:TypeCode>VAT</ram:TypeCode>"]
        if g["kategorie"] == "E":
            x.append(f"<ram:ExemptionReason>{e(BEFREIUNG)}</ram:ExemptionReason>")
        elif g["kategorie"] in ("AE", "K"):  # BR-AE-10 / BR-IC-10: Befreiungsgrund Pflicht
            x.append(f"<ram:ExemptionReason>{e(r.steuerart_text)}</ram:ExemptionReason>")
        x += [f"<ram:BasisAmount>{betrag(g['basis'])}</ram:BasisAmount>",
              f"<ram:CategoryCode>{g['kategorie']}</ram:CategoryCode>",
              f"<ram:RateApplicablePercent>{satz(g['satz'])}</ram:RateApplicablePercent>",
              "</ram:ApplicableTradeTax>"]
    if r.faellig:
        x.append("<ram:SpecifiedTradePaymentTerms><ram:Description>Zahlbar ohne Abzug bis "
                 f"{e(_de(r.faellig))}</ram:Description><ram:DueDateDateTime>{datum(r.faellig)}"
                 "</ram:DueDateDateTime></ram:SpecifiedTradePaymentTerms>")
    else:  # BR-CO-25: bei offenem Betrag ist eine Zahlungsbedingung Pflicht
        x.append("<ram:SpecifiedTradePaymentTerms><ram:Description>Zahlbar sofort ohne Abzug."
                 "</ram:Description></ram:SpecifiedTradePaymentTerms>")
    x += ["<ram:SpecifiedTradeSettlementHeaderMonetarySummation>",
          f"<ram:LineTotalAmount>{betrag(r.netto)}</ram:LineTotalAmount>",
          f"<ram:TaxBasisTotalAmount>{betrag(r.netto)}</ram:TaxBasisTotalAmount>",
          f'<ram:TaxTotalAmount currencyID="{r.waehrung}">{betrag(r.steuer)}</ram:TaxTotalAmount>',
          f"<ram:GrandTotalAmount>{betrag(r.brutto)}</ram:GrandTotalAmount>",
          f"<ram:DuePayableAmount>{betrag(r.brutto)}</ram:DuePayableAmount>",
          "</ram:SpecifiedTradeSettlementHeaderMonetarySummation>",
          "</ram:ApplicableHeaderTradeSettlement>", "</rsm:SupplyChainTradeTransaction>",
          "</rsm:CrossIndustryInvoice>"]
    return "\n".join(x).encode("utf-8")


def _de(iso):
    j, m, t = iso.split("-")
    return f"{t}.{m}.{j}"
