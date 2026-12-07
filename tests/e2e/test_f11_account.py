# -*- coding: utf-8 -*-
"""F11 Webshare účet: prihlásenie, overenie, odhlásenie."""


def test_F11_H1_login_and_account(env):
    env.login()
    assert any("VIP ešte 12 dní" in m for m in env.kodi.events("notify"))
    assert env.kodi.settings["ws_username"] == "gabriel"
    env.run(action="account")
    assert env.kodi.events("ok")[-1] == "Používateľ: gabriel\nVIP: áno, do 2027-01-01 (12 dní)"


def test_F11_H2_logout(env):
    env.login()
    token = env.kodi.settings["ws_token"]
    env.run(action="logout")
    assert env.kodi.settings["ws_token"] == "" and token not in env.net.ws_tokens


def test_F11_E1_account_not_logged_in(env):
    env.run(action="account")
    assert env.kodi.events("ok")[-1] == "Nie si prihlásený na Webshare."


def test_F11_E2_account_expired_token(env):
    env.login()
    env.net.ws_tokens.clear()
    env.run(action="account")
    assert env.kodi.events("ok")[-1].startswith("Účet sa nepodarilo overiť")


def test_F11_E3_unknown_user(env):
    env.kodi.answer("input", "nikto", "x")
    env.run(action="login")
    assert any("Prihlásenie zlyhalo" in m for m in env.kodi.events("ok"))


def test_F11_E4_password_not_stored(env):
    env.login()
    assert "heslo" not in [str(v) for v in env.kodi.settings.values()]


def test_F11_E5_cancel_password(env):
    env.kodi.answer("input", "gabriel", "")
    env.run(action="login")
    assert env.net.calls("salt") == [] and env.kodi.settings["ws_token"] == ""
