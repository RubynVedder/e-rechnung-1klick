# E-Rechnung 1-Klick (e-invoice in one click)

🇩🇪 [Deutsche Fassung](README.md)

[![E-Rechnung 1-Klick – watch the video](https://img.youtube.com/vi/hC2hPkffilI/hqdefault.jpg)](https://youtu.be/hC2hPkffilI)

**In 1½ minutes:** set up, write an invoice, PDF with embedded e-invoice, check invoices (🟢/🔴) – https://youtu.be/hC2hPkffilI

Create and validate **e-invoices (ZUGFeRD / EN 16931)** – **free, no account, no internet**.
Built for tradespeople, freelancers and small businesses in Germany.

You type your invoice into a simple form, click **“E-Rechnung erstellen”** and get a PDF invoice that looks
as usual – with the machine-readable e-invoice embedded. Accounting software with ZUGFeRD support can import it.

> The app and the invoices are in German, because the German e-invoicing mandate is its use case.

## What it does

- **Create invoices:** recipient, line items, done. Invoice numbers count up automatically; net, VAT and
  total are calculated to the cent (19 %, 7 %, 0 %).
- **Small-business exemption (§ 19 UStG):** one checkbox in “Meine Daten” – no VAT is charged and the
  mandatory notice is printed on the invoice automatically.
- **Validate invoices:** drop in a received e-invoice (PDF or XML). You immediately see
  🟢 valid or 🔴 error – with a plain-language explanation.
- **Your data stays with you:** everything runs on your computer. Nothing is uploaded.

## Download

**👉 [Download page](https://rubynvedder.github.io/e-rechnung-1klick/)**

- **Windows without Python:** download [`E-Rechnung-1-Klick.exe`](https://github.com/RubynVedder/e-rechnung-1klick/releases/latest/download/E-Rechnung-1-Klick.exe) and double-click it. On a SmartScreen warning: “More info” → “Run anyway”. Checksum: `E-Rechnung-1-Klick.exe.sha256` in the release.
- **Linux / Mac / Windows with Python:** download and unzip `E-Rechnung-1-Klick.zip`, then start as below.

All files under [Releases](https://github.com/RubynVedder/e-rechnung-1klick/releases).

## Starting (ZIP version)

**Windows:** double-click `start.bat`
**Linux / Mac:** double-click `start.sh` (or run `./start.sh` in a terminal)

The browser opens with the UI. On the **very first start** the program sets itself up once and briefly
needs internet for that. After that it runs completely offline.
Requirement: Python 3.10 or newer (Windows: from python.org, tick “Add Python to PATH” during installation).

The first time, enter your name, address, tax number and bank details once under **“Meine Daten”**.
From then on you only type recipient and line items.

Finished invoices are stored in the `output/` folder.

## Verified

The self-test (`python selftest.py`) generates sample invoices, reads the embedded e-invoice back and checks
amounts, mandatory fields and the validator itself with deliberately broken invoices – 63 checks (70 with `--offiziell`). It runs
automatically on every change on Windows, Linux and macOS.

With `python selftest.py --offiziell` the sample invoices are additionally cross-checked with the independent
open-source validator [Mustang](https://github.com/ZUGFeRD/mustangproject): PDF/A-3 and all official
EN 16931 rules. All sample invoices pass (19 %/7 %, small business, 40 line items across several pages,
without bank details but with a Leitweg-ID).

Before release, additionally:
- **More than 2,200 randomly generated invoices** (1–25 line items, small business, rounding traps such as
  €0.335, amounts above €1 billion, special characters, buyers abroad), all confirmed valid by Mustang.
  For the 2,120 invoices produced by the final version, the built-in validator reached the same result as
  Mustang every single time.
- **52 third-party test invoices** from the Mustang project (valid and deliberately broken): the built-in
  validator agrees with Mustang on all of them (valid ↔ green, invalid ↔ not green). Formats it cannot check
  (UBL, ZUGFeRD 1.0) are reported as “not checkable” rather than wrong.

## Good to know

- **Who has to issue e-invoices?** Since 2025, German businesses must be able to *receive* e-invoices.
  Larger companies must issue them from 2027, almost all from 2028 – for invoices to other businesses.
  Small businesses under § 19 UStG are exempt from issuing, but may do so.
- **Public authorities** often require the **XRechnung** format with a Leitweg-ID. This tool produces
  ZUGFeRD in the EN 16931 profile; the Leitweg-ID can be entered. Please ask the authority whether it
  accepts ZUGFeRD.
- **Without a VAT ID** your tax number is additionally entered as the seller identifier, because the
  standard requires one.
- **Not supported:** credit notes, document-level discounts/charges, foreign currencies.
- **Reverse charge (§ 13b UStG) and intra-community supplies** are supported since version 1.1.0: all line items
  at 0 %, and the VAT IDs of both you and the recipient are mandatory.
- The built-in validator covers the most common errors (embedding, structure, mandatory fields, amounts),
  but not every single rule of the official validation.

## No warranty

Free tool, not tax advice. If in doubt, please have your invoices checked by your tax advisor.

## License

Free software under the [MIT license](LICENSE): free to use, including commercially, to modify and to
redistribute. Libraries used: see [DRITTANBIETER.txt](DRITTANBIETER.txt).

## For the technically curious

```
python -m zugferd1click                        # UI
python -m zugferd1click pruefen rechnung.pdf   # validate in the terminal (0 = green, 1 = yellow, 2 = red)
python -m zugferd1click erstellen daten.json   # invoice from JSON
```

Structure: `model.py` (calculation with Decimal), `xml_cii.py` (ZUGFeRD XML, CII D16B),
`pdf_render.py` (reportlab, PDF/A-3 with embedded font and sRGB profile, embedding via
[factur-x](https://github.com/akretion/factur-x)), `validate.py` (independent validator),
`server.py` (local server on 127.0.0.1 only, protected against requests from other websites).
Bundled: DejaVu Sans font (free license) and sRGB colour profile (CC0), see `zugferd1click/assets/`.

---

Ideas, concepts and implementations in collaboration with Richel Vedder.
