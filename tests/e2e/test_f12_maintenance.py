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


def test_F12_H4_service_entry_point_runs(env):
    """service.py, ako ho spúšťa Kodi (__main__), naštartuje službu a skončí pri ukončení Kodi."""
    import os
    import runpy
    path = os.path.join(os.path.dirname(env.mods["kodiutils"].__file__), "..", "..", "service.py")
    runpy.run_path(os.path.abspath(path), run_name="__main__")
    assert "Služba ukončená" in " ".join(env.kodi.events("log"))
