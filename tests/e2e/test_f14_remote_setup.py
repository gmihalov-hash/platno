# -*- coding: utf-8 -*-
"""F14 Nastavenie z mobilu: uloženie údajov z formulára a okno s QR kódom."""
import os

from .fakenet import CZTOR_BASE


def _apply(env, **fields):
    from resources.lib import setup_ui
    base = {k: "" for k in ("ws_username", "ws_password", "cztor_url", "cztor_clear", "tmdb_api_key")}
    base.update(fields)
    return setup_ui.apply(base)


def test_F14_H1_all_fields(env):
    msgs = _apply(env, ws_username="gabriel", ws_password="heslo",
                  cztor_url=" " + CZTOR_BASE + "/manifest.json ", tmdb_api_key="abc")
    assert msgs == [(True, "Webshare: prihlásené, VIP ešte 12 dní"),
                    (True, "CZtor: odkaz uložený (CZtor)"), (True, "TMDB: kľúč uložený")]
    s = env.kodi.settings
    assert s["ws_token"].startswith("TOK-gabriel") and s["cztor_url"] == CZTOR_BASE + "/manifest.json"
    assert s["tmdb_api_key"] == "abc" and "heslo" not in s.values()


def test_F14_E1_wrong_password_keeps_old_token(env):
    env.login()
    old = env.kodi.settings["ws_token"]
    msgs = _apply(env, ws_username="gabriel", ws_password="zle")
    assert msgs[0][0] is False and env.kodi.settings["ws_token"] == old


def test_F14_E2_invalid_cztor_link_not_saved(env):
    msgs = _apply(env, cztor_url="https://cztor.test/s/ZLY/manifest.json")
    assert msgs[0][0] is False and env.kodi.settings.get("cztor_url", "") == ""
    msgs = _apply(env, cztor_url="nieco bez adresy")
    assert msgs[0][0] is False


def test_F14_E3_clear_cztor(env):
    env.kodi.settings["cztor_url"] = CZTOR_BASE + "/manifest.json"
    assert _apply(env, cztor_clear="1", cztor_url=CZTOR_BASE) == [(True, "CZtor: odkaz odstránený")]
    assert env.kodi.settings["cztor_url"] == ""


def test_F14_E4_empty_form(env):
    assert _apply(env) == [(False, "Nič sa nezmenilo, formulár bol prázdny")]


def test_F14_E5_password_without_user(env):
    assert _apply(env, ws_password="heslo")[0] == (False, "Webshare: chýba používateľ")


def _qr(win):
    return [c for c in win.controls if c.args and os.path.basename(str(c.args[-1])).startswith("setup_qr")
            and str(c.args[-1]).endswith(".png")]


def _url(win):
    return [a for c in win.controls for a in c.args if isinstance(a, str) and a.startswith("http://")][0]


def test_B24_each_window_has_its_own_qr_image(env):
    """Kodi drží obrázok v pamäti podľa cesty: rovnaké meno = starý QR s neplatným kľúčom."""
    env.run(action="remote_setup")
    env.run(action="remote_setup")
    first, second = env.kodi.windows[-2], env.kodi.windows[-1]
    p1, p2 = _qr(first)[0].args[-1], _qr(second)[0].args[-1]
    assert p1 != p2
    assert _url(second).rsplit("/", 1)[1] in os.path.basename(p2)


def test_F14_H2_window_with_qr_opens_and_cleans_up(env):
    env.run(action="remote_setup")
    win = env.kodi.windows[-1]
    qr = _qr(win)
    assert qr, "QR obrázok chýba v okne"
    labels = [str(a) for c in win.controls for a in c.args if isinstance(a, str)]
    assert any(a.startswith("http://192.168.1.20:715") for a in labels)
    assert any("Kód platí 10 minút" == a for a in labels)
    assert win.shown is False and not os.path.exists(qr[0].args[-1])


def test_F14_E6_no_network(env, monkeypatch):
    env.kodi.info["Network.IPAddress"] = ""
    from resources.lib import setup_ui
    monkeypatch.setattr(setup_ui, "_socket_ip", lambda: "")
    env.run(action="remote_setup")
    assert "nemá IP adresu" in env.kodi.events("ok")[-1] and env.kodi.windows == []


def test_B26_busy_ip_label_waits_for_real_address(env):
    """Kodi vráti najprv „Busy“ (v češtine „Zaneprázdněno“), adresa v QR bola http://zaneprázdněno:7150/…"""
    env.kodi.info["Network.IPAddress"] = ["Zaneprázdněno", "Zaneprázdněno", "192.168.1.20"]
    env.run(action="remote_setup")
    assert _url(env.kodi.windows[-1]).startswith("http://192.168.1.20:715")


def test_B26_never_a_real_address_shows_error(env, monkeypatch):
    env.kodi.info["Network.IPAddress"] = "Zaneprázdněno"
    from resources.lib import setup_ui
    monkeypatch.setattr(setup_ui, "_socket_ip", lambda: "")
    env.run(action="remote_setup")
    assert "nemá IP adresu" in env.kodi.events("ok")[-1] and env.kodi.windows == []


def test_B26_label_stays_busy_uses_interface_address(env, monkeypatch):
    env.kodi.info["Network.IPAddress"] = "Busy"
    from resources.lib import setup_ui
    monkeypatch.setattr(setup_ui, "_socket_ip", lambda: "192.168.1.30")
    env.run(action="remote_setup")
    assert _url(env.kodi.windows[-1]).startswith("http://192.168.1.30:715")
