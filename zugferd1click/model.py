"""Rechnungsdaten und Berechnung. Alles mit Decimal und kaufmännischer Rundung auf Cent,
damit Netto + USt = Brutto immer centgenau stimmt."""
from dataclasses import dataclass, field
import re
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

CENT = Decimal("0.01")

# Einheiten: Anzeige → UN/ECE-Code (Recommendation 20), wie EN 16931 es verlangt
EINHEITEN = {
    "Stück": "C62", "Stunde": "HUR", "Tag": "DAY", "Pauschal": "LS", "Kilogramm": "KGM",
    "Meter": "MTR", "Quadratmeter": "MTK", "Kubikmeter": "MTQ", "Liter": "LTR", "Monat": "MON",
    "Kilometer": "KMT",
}
STEUERSAETZE = (Decimal("19"), Decimal("7"), Decimal("0"))
KLEINUNTERNEHMER_TEXT = "Gemäß § 19 UStG wird keine Umsatzsteuer berechnet."
# Steuerart für 0-%-Positionen (ohne Kleinunternehmer): Code → (Hinweis auf Rechnung / Befreiungsgrund)
STEUERARTEN = {
    "": None,  # normal: 0 % = Z (Nullsatz, z. B. PV-Anlage § 12 Abs. 3 UStG)
    "AE": "Steuerschuldnerschaft des Leistungsempfängers (Reverse-Charge, § 13b UStG).",
    "K": "Steuerfreie innergemeinschaftliche Lieferung (§ 4 Nr. 1b i. V. m. § 6a UStG).",
}


def d(x, name="Wert"):
    """Zahl aus Eingabe (auch „1.234,50“ oder „12,5“) sicher in Decimal umwandeln."""
    if isinstance(x, Decimal):
        return x
    s = str(x).strip().replace(" ", "").replace("\u00a0", "")
    if "," in s and "." in s:
        # beide Trenner: der letzte ist das Dezimalzeichen („1.234,50“ oder „1,234.50“)
        s = s.replace(".", "").replace(",", ".") if s.rfind(",") > s.rfind(".") else s.replace(",", "")
    elif "," in s:
        s = s.replace(",", ".")
    elif re.fullmatch(r"[+-]?[1-9]\d{0,2}(\.\d{3})+", s):
        s = s.replace(".", "")  # deutscher Tausenderpunkt: „1.234“ = 1234, nicht 1,234
    try:
        return Decimal(s)
    except InvalidOperation:
        raise ValueError(f"{name}: „{x}“ ist keine gültige Zahl")


def cent(x):
    return x.quantize(CENT, rounding=ROUND_HALF_UP)


@dataclass
class Partei:
    name: str
    strasse: str
    plz: str
    ort: str
    land: str = "DE"
    email: str = ""
    ust_id: str = ""        # USt-IdNr., z. B. DE123456789
    steuernummer: str = ""  # Steuernummer beim Finanzamt


@dataclass
class Position:
    beschreibung: str
    menge: Decimal
    einheit: str
    einzelpreis: Decimal   # netto
    steuersatz: Decimal

    @property
    def einheit_code(self):
        return EINHEITEN.get(self.einheit, self.einheit if self.einheit in EINHEITEN.values() else "C62")

    @property
    def netto(self):
        return cent(self.menge * self.einzelpreis)


@dataclass
class Rechnung:
    nummer: str
    datum: str              # JJJJ-MM-TT
    leistungsdatum: str
    faellig: str            # Zahlungsziel als Datum
    verkaeufer: Partei
    kaeufer: Partei
    positionen: list
    kleinunternehmer: bool = False
    steuerart: str = ""     # "" | "AE" (Reverse-Charge) | "K" (innergemeinschaftlich), nur für 0-%-Positionen
    iban: str = ""
    bic: str = ""
    kontoinhaber: str = ""
    leitweg_id: str = ""    # Käuferreferenz (bei Behörden: Leitweg-ID)
    waehrung: str = "EUR"
    hinweis: str = ""
    fehler: list = field(default_factory=list)

    def steuergruppen(self):
        """Je Steuersatz: Basis und Steuerbetrag (Steuer je Gruppe gerundet, wie EN 16931 es rechnet)."""
        gruppen = {}
        for p in self.positionen:
            gruppen.setdefault(p.steuersatz, Decimal("0"))
            gruppen[p.steuersatz] += p.netto
        out = []
        for satz in sorted(gruppen, reverse=True):
            basis = cent(gruppen[satz])
            out.append({"satz": satz, "basis": basis, "steuer": cent(basis * satz / 100),
                        "kategorie": self.kategorie(satz)})
        return out

    def kategorie(self, satz):
        if self.kleinunternehmer:
            return "E"          # steuerbefreit (Kleinunternehmer)
        if satz > 0:
            return "S"
        return self.steuerart or "Z"

    @property
    def steuerart_text(self):
        return None if self.kleinunternehmer else STEUERARTEN.get(self.steuerart)

    @property
    def netto(self):
        return cent(sum((p.netto for p in self.positionen), Decimal("0")))

    @property
    def steuer(self):
        return cent(sum((g["steuer"] for g in self.steuergruppen()), Decimal("0")))

    @property
    def brutto(self):
        return self.netto + self.steuer

    def pruefe_eingabe(self):
        """Verständliche Fehler, bevor überhaupt etwas erzeugt wird."""
        f = []
        need = [(self.nummer, "Rechnungsnummer"), (self.datum, "Rechnungsdatum"),
                (self.verkaeufer.name, "Ihr Name/Firma"), (self.verkaeufer.strasse, "Ihre Straße"),
                (self.verkaeufer.plz, "Ihre PLZ"), (self.verkaeufer.ort, "Ihr Ort"),
                (self.kaeufer.name, "Name des Empfängers"), (self.kaeufer.strasse, "Straße des Empfängers"),
                (self.kaeufer.plz, "PLZ des Empfängers"), (self.kaeufer.ort, "Ort des Empfängers")]
        f += [f"{n} fehlt" for v, n in need if not str(v).strip()]
        if not (self.verkaeufer.ust_id or self.verkaeufer.steuernummer):
            f.append("Steuernummer oder USt-IdNr. fehlt (Pflichtangabe auf jeder Rechnung)")
        if not self.positionen:
            f.append("Mindestens eine Position ist nötig")
        for i, p in enumerate(self.positionen, 1):
            if not p.beschreibung.strip():
                f.append(f"Position {i}: Beschreibung fehlt")
            if p.menge <= 0:
                f.append(f"Position {i}: Menge muss größer als 0 sein")
            if p.einzelpreis < 0:
                f.append(f"Position {i}: negativer Preis – Gutschriften werden nicht unterstützt")
            if self.kleinunternehmer and p.steuersatz != 0:
                f.append(f"Position {i}: Als Kleinunternehmer darf keine Umsatzsteuer ausgewiesen werden")
            if not self.kleinunternehmer and p.steuersatz not in STEUERSAETZE:
                f.append(f"Position {i}: Steuersatz {p.steuersatz} % ist unüblich (erlaubt: 19, 7, 0)")
        for wert, name in ((self.datum, "Rechnungsdatum"), (self.leistungsdatum, "Leistungsdatum"),
                           (self.faellig, "Zahlungsziel")):
            if wert and not _iso(wert):
                f.append(f"{name}: bitte als Datum angeben (z. B. 2026-12-05)")
        if self.steuerart not in STEUERARTEN:
            f.append(f"Unbekannte Steuerart „{self.steuerart}“")
        elif self.steuerart and not self.kleinunternehmer:
            if any(p.steuersatz != 0 for p in self.positionen):
                f.append("Bei Reverse-Charge / innergemeinschaftlicher Lieferung müssen alle Positionen 0 % haben")
            if not self.kaeufer.ust_id:
                f.append("USt-IdNr. des Empfängers fehlt (Pflicht bei Reverse-Charge / EU-Lieferung)")
            if not self.verkaeufer.ust_id:
                f.append("Ihre USt-IdNr. fehlt (Pflicht bei Reverse-Charge / EU-Lieferung)")
        if self.iban and not iban_ok(self.iban):
            f.append("IBAN ist ungültig (Prüfziffer stimmt nicht)")
        return f


def _iso(s):
    import datetime
    try:
        datetime.date.fromisoformat(s)
        return True
    except ValueError:
        return False


def iban_ok(iban):
    s = iban.replace(" ", "").upper()
    if len(s) < 15 or not s[:2].isalpha() or not s.isalnum():
        return False
    n = "".join(str(int(c, 36)) for c in s[4:] + s[:4])
    return int(n) % 97 == 1


def aus_dict(data):
    """Formular-/JSON-Daten → Rechnung."""
    def partei(x):
        return Partei(**{k: str(x.get(k, "") or "").strip() for k in Partei.__dataclass_fields__})
    ku = bool(data.get("kleinunternehmer"))
    pos = []
    for i, p in enumerate(data.get("positionen", []), 1):
        if not str(p.get("beschreibung", "")).strip() and not str(p.get("einzelpreis", "")).strip():
            continue  # leere Zeile im Formular
        pos.append(Position(str(p.get("beschreibung", "")).strip(), d(p.get("menge", 1), f"Position {i} Menge"),
                            p.get("einheit", "Stück"), d(p.get("einzelpreis", 0), f"Position {i} Preis"),
                            Decimal("0") if ku else d(p.get("steuersatz", 19), f"Position {i} Steuersatz")))
    return Rechnung(
        nummer=str(data.get("nummer", "")).strip(), datum=data.get("datum", ""),
        leistungsdatum=data.get("leistungsdatum", "") or data.get("datum", ""),
        faellig=data.get("faellig", ""), verkaeufer=partei(data.get("verkaeufer", {})),
        kaeufer=partei(data.get("kaeufer", {})), positionen=pos, kleinunternehmer=ku,
        steuerart="" if ku else str(data.get("steuerart", "") or "").strip().upper(),
        iban=str(data.get("iban", "")).replace(" ", "").upper(), bic=str(data.get("bic", "")).strip(),
        kontoinhaber=str(data.get("kontoinhaber", "") or data.get("verkaeufer", {}).get("name", "")).strip(),
        leitweg_id=str(data.get("leitweg_id", "")).strip(), hinweis=str(data.get("hinweis", "")).strip())
