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
<meta name="color-scheme" content="dark">
<title>Plátno – nastavenie</title>
<style>
body{{margin:0;padding:28px 20px 36px;background:#0E0F13;color:#F2EFE8;
font-family:system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}}
main{{max-width:520px;margin:auto;display:flex;flex-direction:column;gap:18px}}
.brand{{display:flex;align-items:center;gap:10px;font-weight:700;font-size:24px}}
h1{{margin:0;font-size:30px;line-height:1.1;font-weight:700}}
form{{display:flex;flex-direction:column;gap:16px}}
fieldset{{margin:0;border:0;border-radius:16px;background:#16181E;padding:18px 16px;
display:flex;flex-direction:column;gap:8px}}
legend{{float:left;padding:0;margin-bottom:6px;font-weight:600;font-size:17px}}
label{{clear:both;font-size:14px;color:#A9A59C}}
label.check{{display:flex;align-items:center;gap:10px;min-height:44px;font-size:15px;color:#F2EFE8}}
input[type=text],input[type=password],textarea{{box-sizing:border-box;width:100%;border-radius:10px;
border:1px solid #2E3038;background:#0E0F13;color:#F2EFE8;font:inherit;font-size:16px;padding:12px 14px}}
input[type=checkbox]{{width:22px;height:22px;accent-color:#E8A33D}}
textarea{{height:92px;resize:vertical}}
::placeholder{{color:#77746D}}
small{{font-size:13px;line-height:1.4;color:#A9A59C}}
button{{height:56px;border:0;border-radius:14px;background:#E8A33D;color:#0E0F13;font:inherit;
font-size:18px;font-weight:600}}
.msg{{margin:0;padding:12px 14px;border-radius:12px;font-size:15px;line-height:1.4}}
.ok{{background:#1F3322;color:#B8E2B0}} .err{{background:#3A1E1E;color:#F2B8B8}}
.foot{{text-align:center}}
</style></head><body><main>
<div class="brand"><svg width="32" height="32" viewBox="0 0 44 44" aria-hidden="true">
<rect x="2" y="8" width="40" height="28" rx="4" fill="none" stroke="#E8A33D" stroke-width="3"/>
<path d="M8 40h28" stroke="#E8A33D" stroke-width="3" stroke-linecap="round"/>
<path d="M18 16l10 6-10 6z" fill="#E8A33D"/></svg>Plátno</div>
<h1>Nastavenie z mobilu</h1>
{messages}
<form method="post">
<fieldset><legend>Webshare</legend>
<label for="u">Používateľ alebo e-mail</label>
<input type="text" id="u" name="ws_username" value="{ws_username}" autocomplete="username">
<label for="p">Heslo</label>
<input type="password" id="p" name="ws_password" placeholder="Prázdne = bez zmeny" autocomplete="current-password">
<small>Heslo sa neukladá. Plátno sa prihlási a uloží len token.</small>
</fieldset>
<fieldset><legend>CZtor</legend>
<label for="c">Osobný odkaz pre Stremio/Nuvio z účtu na cztor.com</label>
<textarea id="c" name="cztor_url" placeholder="https://…/manifest.json" autocomplete="off"></textarea>
<small>{cztor_state}</small>
<label class="check"><input type="checkbox" name="cztor_clear" value="1">Odstrániť uložený odkaz</label>
</fieldset>
<fieldset><legend>TMDB</legend>
<label for="t">Vlastný API kľúč (voliteľné)</label>
<input type="text" id="t" name="tmdb_api_key" autocomplete="off">
<small>{tmdb_state}</small>
</fieldset>
<button type="submit">Uložiť do Plátna</button>
</form>
<small class="foot">Stránka funguje len kým je na TV otvorené okno s QR kódom.</small>
</main></body></html>
"""


def render(state, messages=()):
    """HTML formulára. state: ws_username, cztor_set, tmdb_set; messages: [(ok, text)]."""
    msgs = "".join('<p class="msg %s" role="status">%s</p>' % ("ok" if ok else "err", html.escape(t))
                   for ok, t in messages)
    return PAGE.format(
        messages=msgs,
        ws_username=html.escape(state.get("ws_username") or "", quote=True),
        cztor_state="Odkaz je uložený. Nový odkaz ho nahradí." if state.get("cztor_set")
        else "Odkaz zatiaľ nie je uložený.",
        tmdb_state="Vlastný kľúč je uložený." if state.get("tmdb_set")
        else "Bez kľúča sa použije kľúč zabudovaný v doplnku.",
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
        if messages and all(ok for ok, _ in messages):   # pri čiastočnej chybe ostane okno otvorené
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
                try:
                    length = int(self.headers.get("Content-Length") or 0)
                except ValueError:
                    length = -1
                if length < 0:
                    return self._send(400, b"")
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
