# -*- coding: utf-8 -*-
"""F09 Priame hľadanie na Webshare bez TMDB."""


def test_F09_H1_search_and_play(env):
    env.login()
    env.net.add_files("Duna 2021 1080p CZ dabing.mkv", "Duna 2021 titulky.srt", "Duna.rar")
    env.run(action="ws_search", query="duna")
    assert len(env.items()) == 1
    url, li, folder = env.items()[0]
    assert "1080p  ·  CZ dabing" in li.label and folder is False
    env.open(url)
    ok, path, _ = env.kodi.resolved
    assert ok and path.endswith("id1.mkv")


def test_F09_E1_play_requires_login(env):
    env.net.add_files("Duna 2021 1080p CZ dabing.mkv")
    env.run(action="ws_search", query="duna")
    env.kodi.answer("input", "gabriel", "heslo")
    env.open(env.items()[0][0])
    assert env.kodi.resolved[0] is True


def test_F09_E2_cancel_input(env):
    env.run(action="ws_search")
    assert env.kodi.builtins == [] and env.kodi.directory["succeeded"] is False


def test_F09_E3_offline(env):
    env.net.offline = True
    env.run(action="ws_search", query="duna")
    assert any(m.startswith("Webshare:") for m in env.kodi.events("notify"))
    assert env.kodi.directory is not None


def test_F09_E4_deleted_file(env):
    env.login()
    env.net.add_files("Duna 2021 1080p CZ dabing.mkv")
    env.run(action="ws_search", query="duna")
    env.net.ws_files.clear()
    env.open(env.items()[0][0])
    assert env.kodi.resolved[0] is False
    assert any("File not found" in m for m in env.kodi.events("notify"))


def test_F09_E5_expired_token_relogin(env):
    """Po vypršaní tokenu má priame prehratie ponúknuť prihlásenie ako pri filmoch."""
    env.login()
    env.net.add_files("Duna 2021 1080p CZ dabing.mkv")
    env.run(action="ws_search", query="duna")
    env.net.ws_tokens.clear()
    env.kodi.answer("input", "gabriel", "heslo")
    env.open(env.items()[0][0])
    assert env.kodi.resolved[0] is True, env.kodi.events("notify")
