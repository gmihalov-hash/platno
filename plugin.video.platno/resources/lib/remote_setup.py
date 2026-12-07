# -*- coding: utf-8 -*-
"""Nastavenie Plátna z mobilu: malý webový formulár v domácej sieti.

TV ukáže QR kód s adresou http://<IP TV>:<port>/<jednorazový kľúč>. Formulár odošle
údaje sem, uloženie (prihlásenie na Webshare, odkaz CZtor, TMDB kľúč) prebehne v hlavnom
vlákne doplnku cez frontu, server iba čaká na výsledok. Bez kľúča v adrese server vráti 404.

Bez závislosti na Kodi, aby sa dal testovať mimo neho.
"""
import hmac
import html
import queue
import secrets
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs

PORTS = range(7150, 7160)
MAX_BODY = 16 * 1024
FIELDS = ("ws_username", "ws_password", "cztor_url", "cztor_clear", "tmdb_api_key")

PAGE = """<!DOCTYPE html>
<html lang="sk"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Plátno – nastavenie</title>
<style>
body{{font-family:system-ui,sans-serif;margin:0;padding:16px;background:#f4f4f2;color:#1a1a1a}}
main{{max-width:520px;margin:auto}}
h1{{font-size:22px;font-weight:500}}
fieldset{{border:1px solid #ccc;border-radius:10px;margin:0 0 16px;padding:12px 14px;background:#fff}}
legend{{font-weight:500;padding:0 6px}}
label{{display:block;font-size:14px;margin:10px 0 4px;color:#444}}
input[type=text],input[type=password],textarea{{width:100%;box-sizing:border-box;font-size:16px;
padding:10px;border:1px solid #bbb;border-radius:8px}}
textarea{{height:84px}}
small{{color:#666;display:block;margin-top:6px}}
button{{width:100%;font-size:17px;padding:12px;border:0;border-radius:10px;background:#1a1a1a;color:#fff}}
.msg{{padding:10px 12px;border-radius:8px;margin:0 0 10px}}
.ok{{background:#e3f1df}} .err{{background:#f8e1e1}}
</style></head><body><main>
<h1>Plátno – nastavenie z mobilu</h1>
{messages}
<form method="post">
<fieldset><legend>Webshare</legend>
<label for="u">Používateľ alebo e-mail</label>
<input type="text" id="u" name="ws_username" value="{ws_username}" autocomplete="username">
<label for="p">Heslo</label>
<input type="password" id="p" name="ws_password" autocomplete="current-password">
<small>Heslo sa neukladá. Plátno sa prihlási a uloží len token. Prázdne heslo = prihlásenie bez zmeny.</small>
</fieldset>
<fieldset><legend>CZtor</legend>
<label for="c">Osobný odkaz pre Stremio/Nuvio z účtu na cztor.com</label>
<textarea id="c" name="cztor_url" placeholder="https://…/manifest.json" autocomplete="off"></textarea>
<small>{cztor_state}</small>
<label><input type="checkbox" name="cztor_clear" value="1"> Odstrániť uložený odkaz</label>
</fieldset>
<fieldset><legend>TMDB</legend>
<label for="t">Vlastný API kľúč (voliteľné)</label>
<input type="text" id="t" name="tmdb_api_key" autocomplete="off">
<small>{tmdb_state}</small>
</fieldset>
<button type="submit">Uložiť do Plátna</button>
</form></main></body></html>
"""


def render(state, messages=()):
    """HTML formulára. state: ws_username, cztor_set, tmdb_set; messages: [(ok, text)]."""
    msgs = "".join('<p class="msg %s">%s</p>' % ("ok" if ok else "err", html.escape(t))
                   for ok, t in messages)
    return PAGE.format(
        messages=msgs,
        ws_username=html.escape(state.get("ws_username") or "", quote=True),
        cztor_state="Odkaz je uložený. Nový odkaz ho nahradí." if state.get("cztor_set")
        else "Odkaz zatiaľ nie je uložený.",
        tmdb_state="Vlastný kľúč je uložený." if state.get("tmdb_set")
        else "Použije sa kľúč zabudovaný v doplnku.",
    )


def parse_form(body):
    data = parse_qs(body.decode("utf-8", "replace"), keep_blank_values=True)
    return {k: (data.get(k, [""])[0] or "").strip() for k in FIELDS}


class SetupServer(object):
    """Server formulára. Uloženie robí hlavné vlákno cez process_pending()."""

    def __init__(self, state_fn, host="0.0.0.0", ports=PORTS):
        self.key = secrets.token_urlsafe(9)
        self.state_fn = state_fn
        self.requests = queue.Queue()
        self.saved = threading.Event()
        self.httpd = None
        handler = self._handler()
        last = None
        for port in ports:
            try:
                self.httpd = ThreadingHTTPServer((host, port), handler)
                break
            except OSError as exc:
                last = exc
        if self.httpd is None:
            raise OSError("Žiadny voľný port %s–%s: %s" % (ports[0], ports[-1], last))
        self.httpd.daemon_threads = True
        self.port = self.httpd.server_address[1]
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)

    def url(self, ip):
        return "http://%s:%d/%s" % (ip, self.port, self.key)

    def start(self):
        self.thread.start()
        return self

    def stop(self):
        if self.httpd is not None:
            if self.thread.is_alive():   # shutdown() na nespustenom serveri by čakal donekonečna
                self.httpd.shutdown()
            self.httpd.server_close()

    def process_pending(self, apply_fn, timeout=0.0):
        """Spracuje odoslané formuláre v hlavnom vlákne. Vráti True, ak niečo spracoval."""
        try:
            fields, reply = self.requests.get(timeout=timeout)
        except queue.Empty:
            return False
        try:
            messages = apply_fn(fields)
        except Exception as exc:  # chyba nesmie nechať mobil čakať
            messages = [(False, "Uloženie zlyhalo: %s" % exc)]
        reply.put(messages)
        if any(ok for ok, _ in messages):
            self.saved.set()
        return True

    def _handler(self):
        server = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, fmt, *args):
                pass

            def _authorized(self):
                path = self.path.split("?", 1)[0].strip("/")
                return hmac.compare_digest(path.encode("utf-8"), server.key.encode("utf-8"))

            def _send(self, code, body=b"", ctype="text/html; charset=utf-8"):
                self.send_response(code)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "no-store")
                self.send_header("Referrer-Policy", "no-referrer")
                self.end_headers()
                self.wfile.write(body)

            def do_GET(self):
                if not self._authorized():
                    return self._send(404, b"")
                self._send(200, render(server.state_fn()).encode("utf-8"))

            def do_POST(self):
                if not self._authorized():
                    return self._send(404, b"")
                length = int(self.headers.get("Content-Length") or 0)
                if length > MAX_BODY:
                    return self._send(413, b"")
                fields = parse_form(self.rfile.read(length))
                reply = queue.Queue()
                server.requests.put((fields, reply))
                try:
                    messages = reply.get(timeout=60)
                except queue.Empty:
                    messages = [(False, "Plátno na TV neodpovedá, skús to znova.")]
                self._send(200, render(server.state_fn(), messages).encode("utf-8"))

        return Handler
