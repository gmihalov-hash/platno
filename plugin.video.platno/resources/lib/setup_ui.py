# -*- coding: utf-8 -*-
"""Kodi časť nastavenia z mobilu: okno s QR kódom a uloženie údajov z formulára."""
import os
import time

import xbmc
import xbmcgui

from .kodiutils import NAME, PROFILE, get_webshare, notify, s_str, set_str, log
from .remote_setup import SetupServer

TIMEOUT = 10 * 60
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
        set_str("tmdb_api_key", fields["tmdb_api_key"])
        out.append((True, "TMDB: kľúč uložený"))

    if not out:
        out.append((False, "Nič sa nezmenilo, formulár bol prázdny"))
    return out


class QRWindow(xbmcgui.WindowDialog):
    def __init__(self, qr_path, url):
        xbmcgui.WindowDialog.__init__(self)
        self.closed = False
        bg = os.path.join(PROFILE, "setup_bg.png")
        if not os.path.exists(bg):
            with open(bg, "wb") as fh:
                fh.write(_WHITE_PNG)
        self.addControl(xbmcgui.ControlImage(0, 0, 1280, 720, bg, colorDiffuse="0xF0101114"))
        self.addControl(xbmcgui.ControlImage(80, 160, 400, 400, qr_path))
        self.addControl(xbmcgui.ControlLabel(540, 160, 680, 50, "Nastavenie Plátna z mobilu",
                                             font="font30", textColor="0xFFFFFFFF"))
        text = ("1. Mobil pripoj do rovnakej Wi-Fi ako TV.\n"
                "2. Naskenuj QR kód fotoaparátom.\n"
                "3. Vyplň Webshare, odkaz CZtor alebo TMDB kľúč a ulož.\n\n"
                "Adresa: %s\n\nOkno sa zavrie po uložení alebo tlačidlom Späť." % url)
        box = xbmcgui.ControlTextBox(540, 230, 680, 330, font="font13", textColor="0xFFDDDDDD")
        self.addControl(box)
        box.setText(text)

    def onAction(self, action):
        if action.getId() in ACTION_CLOSE:
            self.closed = True
            self.close()


def run():
    from .vendor import segno
    ip = xbmc.getInfoLabel("Network.IPAddress")
    if not ip or ip.startswith(("0.", "127.")):
        xbmcgui.Dialog().ok(NAME, "TV nemá IP adresu v domácej sieti. Skontroluj pripojenie k Wi-Fi.")
        return
    try:
        server = SetupServer(current_state).start()
    except OSError as exc:
        xbmcgui.Dialog().ok(NAME, "Nepodarilo sa spustiť nastavenie z mobilu: %s" % exc)
        return
    url = server.url(ip)
    qr_path = os.path.join(PROFILE, "setup_qr.png")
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
