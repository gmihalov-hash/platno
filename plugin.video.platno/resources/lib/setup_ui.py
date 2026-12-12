# -*- coding: utf-8 -*-
"""Kodi časť nastavenia z mobilu: okno s QR kódom a uloženie údajov z formulára."""
import os
import time

import xbmc
import xbmcgui

from .kodiutils import NAME, PROFILE, get_webshare, notify, s_str, set_str, log
from .remote_setup import SetupServer

TIMEOUT = 10 * 60
# farby z návrhu Plátno (AARRGGBB)
INK, PANEL, AMBER = "0xFF0E0F13", "0xFF16181E", "0xFFE8A33D"
TEXT, MUTED = "0xFFF2EFE8", "0xFFA9A59C"
ACTION_CLOSE = (9, 10, 92, 110, 216, 247, 257, 275, 61467, 61448)
_WHITE_PNG = (b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x02\x00\x00"
              b"\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc\xf8\xff\xff?\x00\x05\xfe\x02\xfe\xa75\x81"
              b"\x84\x00\x00\x00\x00IEND\xaeB`\x82")


def current_state():
    return {"ws_username": s_str("ws_username"), "cztor_set": bool(s_str("cztor_url").strip()),
            "tmdb_set": bool(s_str("tmdb_api_key").strip())}


def apply(fields):
    """Uloží údaje z formulára. Vráti [(úspech, správa)]."""
    from .cztor import CZtor, CZtorError, normalize_url
    from .webshare import WebshareError
    out = []
    user, pwd = fields.get("ws_username", ""), fields.get("ws_password", "")
    if user and pwd:
        ws = get_webshare()
        try:
            token = ws.login(user, pwd)
            info = ws.user_data()
        except WebshareError as exc:
            out.append((False, "Webshare: prihlásenie zlyhalo (%s)" % exc))
        else:
            set_str("ws_username", user)
            set_str("ws_token", token)
            out.append((True, "Webshare: prihlásené" + (", VIP ešte %d dní" % info["vip_days"]
                                                        if info["vip"] else ", účet nemá VIP")))
    elif pwd and not user:
        out.append((False, "Webshare: chýba používateľ"))

    if fields.get("cztor_clear"):
        set_str("cztor_url", "")
        out.append((True, "CZtor: odkaz odstránený"))
    elif fields.get("cztor_url"):
        try:
            base = normalize_url(fields["cztor_url"])
            name = CZtor(base).manifest().get("name") or "doplnok"
        except CZtorError as exc:
            out.append((False, "CZtor: %s" % exc))
        else:
            set_str("cztor_url", base + "/manifest.json")
            out.append((True, "CZtor: odkaz uložený (%s)" % name))

    if fields.get("tmdb_api_key"):
        from .tmdb import TMDB, TMDBError
        try:
            TMDB(fields["tmdb_api_key"]).get("genre/movie/list")
        except TMDBError as exc:
            msg = "kľúč je neplatný" if "kľúč" in str(exc) else str(exc)
            out.append((False, "TMDB: %s, neuložil sa" % msg))
        else:
            set_str("tmdb_api_key", fields["tmdb_api_key"])
            out.append((True, "TMDB: kľúč uložený"))

    if not out:
        out.append((False, "Nič sa nezmenilo, formulár bol prázdny"))
    return out


class QRWindow(xbmcgui.WindowDialog):
    """Okno podľa návrhu „TV · Nastavenie z mobilu“ (súradnice Kodi 1280×720)."""

    def __init__(self, qr_path, url):
        xbmcgui.WindowDialog.__init__(self)
        self.closed = False
        px = os.path.join(PROFILE, "setup_bg.png")
        if not os.path.exists(px):
            with open(px, "wb") as fh:
                fh.write(_WHITE_PNG)

        def box(x, y, w, h, color):
            self.addControl(xbmcgui.ControlImage(x, y, w, h, px, colorDiffuse=color))

        def label(x, y, w, h, text, font, color):
            self.addControl(xbmcgui.ControlLabel(x, y, w, h, text, font=font, textColor=color))

        box(0, 0, 1280, 720, INK)
        box(86, 136, 354, 354, AMBER)                       # jantárový rámik
        box(90, 140, 346, 346, "0xFFFFFFFF")
        self.addControl(xbmcgui.ControlImage(103, 153, 320, 320, qr_path))
        label(90, 506, 346, 30, "Kód platí %d minút" % (TIMEOUT // 60), "font12", MUTED)

        label(530, 130, 660, 26, "NASTAVENIA · ÚČET", "font12", AMBER)
        label(530, 160, 660, 60, "Nastav Plátno z mobilu", "font30", TEXT)
        steps = xbmcgui.ControlTextBox(530, 236, 660, 150, font="font13", textColor=TEXT)
        self.addControl(steps)
        steps.setText("1   Pripoj mobil do rovnakej Wi-Fi ako TV.\n"
                      "2   Naskenuj QR kód fotoaparátom.\n"
                      "3   Vyplň Webshare, odkaz CZtor alebo TMDB kľúč a ulož.")
        box(530, 400, 660, 74, PANEL)
        label(548, 408, 630, 24, "Alebo otvor v prehliadači", "font12", MUTED)
        label(548, 434, 630, 34, url, "font13", TEXT)
        label(530, 496, 660, 30, "Okno sa zavrie po uložení. Tlačidlo Späť ho zavrie hneď.", "font12", MUTED)

    def onAction(self, action):
        if action.getId() in ACTION_CLOSE:
            self.closed = True
            self.close()


def _usable_ip(text):
    """IPv4 adresa v sieti, nie text „Busy“/„Zaneprázdněno“, ktorý Kodi vráti, kým adresu nezistí."""
    import ipaddress
    try:
        ip = ipaddress.IPv4Address((text or "").strip())
    except ValueError:
        return ""
    return "" if ip.is_loopback or ip.is_unspecified or ip.is_link_local else str(ip)


def local_ip(tries=20):
    for _ in range(tries):
        ip = _usable_ip(xbmc.getInfoLabel("Network.IPAddress"))
        if ip:
            return ip
        xbmc.sleep(250)
    return _socket_ip()


def _socket_ip():
    """Záloha: adresa rozhrania, cez ktoré ide spojenie von (UDP connect nič neposiela)."""
    import socket
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("192.0.2.1", 9))
        return _usable_ip(s.getsockname()[0])
    except OSError:
        return ""
    finally:
        s.close()


def run():
    from .vendor import segno
    ip = local_ip()
    if not ip:
        xbmcgui.Dialog().ok(NAME, "TV nemá IP adresu v domácej sieti. Skontroluj pripojenie k Wi-Fi.")
        return
    try:
        server = SetupServer(current_state).start()
    except OSError as exc:
        xbmcgui.Dialog().ok(NAME, "Nepodarilo sa spustiť nastavenie z mobilu: %s" % exc)
        return
    url = server.url(ip)
    # vlastné meno pre každé okno: Kodi drží obrázok v pamäti podľa cesty a pri rovnakom mene
    # by ukázal starý QR s neplatným kľúčom (mobil potom dostane prázdnu stránku)
    qr_path = os.path.join(PROFILE, "setup_qr_%s.png" % server.key)
    if not os.path.isdir(PROFILE):
        os.makedirs(PROFILE)
    segno.make(url, error="m").save(qr_path, kind="png", scale=10, border=2)
    log("Nastavenie z mobilu na %s:%d" % (ip, server.port))
    win = QRWindow(qr_path, url)
    win.show()
    monitor = xbmc.Monitor()
    deadline = time.time() + TIMEOUT
    try:
        while not win.closed and time.time() < deadline and not monitor.abortRequested():
            if server.process_pending(apply, timeout=0.3) and server.saved.is_set():
                monitor.waitForAbort(1)   # mobil ešte dostane stránku s výsledkom
                break
            if monitor.waitForAbort(0.2):
                break
    finally:
        win.close()
        del win
        server.stop()
        try:
            os.remove(qr_path)
        except OSError:
            pass
    if server.saved.is_set():
        notify("Nastavenie z mobilu uložené")
