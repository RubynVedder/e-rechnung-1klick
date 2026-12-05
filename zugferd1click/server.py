"""Lokale Oberfläche: läuft nur auf 127.0.0.1, ohne Internet, ohne Konto.
Start:  python -m zugferd1click   (öffnet den Browser automatisch)"""
import datetime
import json
import os
import socket
import sys
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import unquote, urlparse

from . import store
from .model import EINHEITEN, aus_dict
from .pdf_render import erzeuge_pdf
from .validate import pruefe_datei

MAX = 25 * 1024 * 1024
HTML = os.path.join(os.path.dirname(__file__), "ui.html")


def erstelle(daten):
    """Formular-Daten → PDF in output/ + Prüfergebnis. Gibt dict für die Oberfläche zurück."""
    try:
        r = aus_dict(daten)
    except ValueError as e:
        return {"ok": False, "fehler": [str(e)]}
    fehler = r.pruefe_eingabe()
    if fehler:
        return {"ok": False, "fehler": fehler}
    pfad = store.pdf_pfad(r.nummer)
    if os.path.exists(pfad):
        return {"ok": False, "fehler": [f"Die Rechnungsnummer {r.nummer} ist schon vergeben "
                                        f"({os.path.basename(pfad)}). Jede Nummer darf nur einmal vorkommen."]}
    pdf, _ = erzeuge_pdf(r)
    erg = pruefe_datei(pdf)
    os.makedirs(store.AUSGABE, exist_ok=True)
    tmp = pfad + ".tmp"
    with open(tmp, "wb") as f:
        f.write(pdf)
    os.replace(tmp, pfad)
    store.merke_nummer(r.nummer)
    return {"ok": True, "datei": os.path.basename(pfad), "ordner": store.AUSGABE,
            "summen": {"netto": f"{r.netto:.2f}", "steuer": f"{r.steuer:.2f}", "brutto": f"{r.brutto:.2f}"},
            "pruefung": erg.to_dict(), "naechste_nummer": store.naechste_nummer()}


class Handler(BaseHTTPRequestHandler):
    server_version = "zugferd1click"

    def log_message(self, *a):
        pass

    def _host_ok(self):
        host = (self.headers.get("Host") or "").split(":")[0]
        return host in ("127.0.0.1", "localhost")

    def _send(self, code, body, typ="application/json; charset=utf-8", extra=None):
        if isinstance(body, (dict, list)):
            body = json.dumps(body, ensure_ascii=False).encode("utf-8")
        elif isinstance(body, str):
            body = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", typ)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'self'; style-src 'self' 'unsafe-inline'; "
                         "script-src 'self' 'unsafe-inline'; frame-ancestors 'none'")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if not self._host_ok():
            return self._send(403, {"fehler": "nur lokal"})
        pfad = urlparse(self.path).path
        if pfad == "/":
            with open(HTML, encoding="utf-8") as f:
                return self._send(200, f.read(), "text/html; charset=utf-8")
        if pfad == "/api/start":
            heute = datetime.date.today()
            s = store.lade()
            return self._send(200, {"einstellungen": s, "naechste_nummer": store.naechste_nummer(),
                                    "heute": heute.isoformat(),
                                    "faellig": (heute + datetime.timedelta(days=s["zahlungsziel_tage"])).isoformat(),
                                    "einheiten": list(EINHEITEN), "ordner": store.AUSGABE})
        if pfad.startswith("/output/"):
            name = os.path.basename(unquote(pfad[len("/output/"):]))
            datei = os.path.join(store.AUSGABE, name)
            if name.endswith(".pdf") and os.path.isfile(datei):
                with open(datei, "rb") as f:
                    return self._send(200, f.read(), "application/pdf",
                                      {"Content-Disposition": f'inline; filename="{name}"'})
        return self._send(404, {"fehler": "nicht gefunden"})

    def do_POST(self):
        # Schutz gegen fremde Webseiten: nur lokaler Host und eigener Kopf-Eintrag (CSRF)
        if not self._host_ok() or self.headers.get("X-ZF1") != "1":
            return self._send(403, {"fehler": "nur lokal"})
        n = int(self.headers.get("Content-Length") or 0)
        if n > MAX:
            return self._send(413, {"fehler": "Datei zu groß (max. 25 MB)"})
        body = self.rfile.read(n)
        pfad = urlparse(self.path).path
        try:
            if pfad == "/api/einstellungen":
                return self._send(200, {"ok": True, "einstellungen": store.speichere(json.loads(body))})
            if pfad == "/api/erstellen":
                return self._send(200, erstelle(json.loads(body)))
            if pfad == "/api/pruefen":
                return self._send(200, pruefe_datei(body).to_dict())
        except Exception as e:  # verständliche Meldung statt Absturz
            return self._send(200, {"ok": False, "fehler": [f"Unerwarteter Fehler: {e}"]})
        return self._send(404, {"fehler": "nicht gefunden"})


def freier_port(wunsch=8765):
    for p in range(wunsch, wunsch + 50):
        with socket.socket() as s:
            try:
                s.bind(("127.0.0.1", p))
                return p
            except OSError:
                continue
    raise RuntimeError("Kein freier Port gefunden")


def main(argv=None):
    argv = argv if argv is not None else sys.argv[1:]
    port = freier_port()
    srv = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    url = f"http://127.0.0.1:{port}/"
    print(f"E-Rechnung 1-Klick läuft: {url}\nZum Beenden dieses Fenster schließen oder Strg+C drücken.", flush=True)
    if "--kein-browser" not in argv:
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
