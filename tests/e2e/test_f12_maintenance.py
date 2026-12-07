# -*- coding: utf-8 -*-
"""F12 Údržba: cache, nastavenia, služba."""


def test_F12_H1_clear_cache(env):
    env.run(action="list", src="popular", media="movie")
    n = len(env.net.tmdb_calls)
    env.run(action="clear_cache")
    assert "Cache vymazaná" in env.kodi.events("notify")
    env.run(action="list", src="popular", media="movie")
    assert len(env.net.tmdb_calls) > n


def test_F12_H2_settings_opens_addon_settings(env):
    env.run(action="settings")
    assert env.kodi.builtins[-1] == "Addon.OpenSettings(plugin.video.platno)"


def test_F12_H3_service_starts_and_purges(env):
    env.db().cache_set("old", 1, -10)
    env.mods["service"].main()
    assert env.db().cache_get("old") is None
    assert "Služba spustená" in " ".join(env.kodi.events("log"))


def test_F12_E1_settings_int_missing_uses_default(env):
    del env.kodi.settings["big_size_gb"]
    assert env.mods["kodiutils"].s_int("big_size_gb", 40) == 40
