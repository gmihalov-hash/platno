# -*- coding: utf-8 -*-
"""F13 CZtor ako druhý zdroj cez osobný odkaz pre Stremio."""
from .fakenet import CZTOR_BASE

DUNA_CZ = ("Duna.2021.1080p.CZ.dabing.mkv", 4.2)
DUNA_SK = ("Duna 2021 2160p SK dabing.mkv", 18)


def _setup(env):
    env.kodi.settings["cztor_url"] = CZTOR_BASE + "/manifest.json"


def _dialog(env):
    return [d for d in env.kodi.events("select") if "vyber zdroj" in d[0]][-1]


def test_F13_H1_merged_list_and_cztor_play_without_ws_login(env):
    _setup(env)
    env.net.add_files("Duna (2021) 720p CZ titulky.mkv")
    env.net.add_cztor("movie/tt1160419", DUNA_CZ, DUNA_SK)
    env.kodi.answer("select", 0)
    env.run(action="play", media="movie", tmdb=438631)
    heading, labels = _dialog(env)
    assert heading == "Duna: vyber zdroj (3)"
    assert labels == ["CZtor  ·  1080p  ·  CZ dabing  ·  4.2 GB",
                      "CZtor  ·  4K  ·  SK dabing  ·  18.0 GB",
                      "WS  ·  720p  ·  CZ titulky  ·  2.0 GB"]
    ok, path, _ = env.kodi.resolved
    assert ok and path == ("https://cdn.cztor.test/movie_tt1160419/1.mkv"
                           "|Referer=https%3A%2F%2Fcztor.com%2F")
    assert env.net.calls("salt") == []            # bez prihlásenia na Webshare
    assert "/stream/movie/tt1160419.json" in env.net.cz_calls


def test_F13_H2_episode_path(env):
    _setup(env)
    env.net.add_cztor("series/tt11198330:2:5", ("Rod draka S02E05 CZ 1080p.mkv", 2))
    env.kodi.answer("select", 0)
    env.run(action="play", media="episode", tmdb=94997, season=2, episode=5)
    assert env.kodi.resolved[0] is True
    assert "/stream/series/tt11198330:2:5.json" in env.net.cz_calls


def test_F13_H3_ws_source_asks_login_when_needed(env):
    _setup(env)
    env.net.add_files("Duna (2021) 1080p CZ dabing.mkv")
    env.net.add_cztor("movie/tt1160419", DUNA_SK)
    env.kodi.answer("select", 0)                   # WS CZ dabing je prvý
    env.kodi.answer("input", "gabriel", "heslo")
    env.run(action="play", media="movie", tmdb=438631)
    ok, path, _ = env.kodi.resolved
    assert ok and path == "https://free.example/id1.mkv"


def test_F13_E1_cztor_error_still_shows_webshare(env):
    _setup(env)
    env.login()
    env.net.cz_status = 403
    env.net.add_files("Duna (2021) 1080p CZ dabing.mkv")
    env.kodi.answer("select", 0)
    env.run(action="play", media="movie", tmdb=438631)
    assert env.kodi.resolved[0] is True
    assert any(m.startswith("CZtor:") and "neplatný" in m for m in env.kodi.events("notify"))


def test_F13_E2_both_empty(env):
    _setup(env)
    env.login()
    env.run(action="play", media="movie", tmdb=438631)
    assert env.kodi.resolved[0] is False
    assert "Na Webshare ani CZtor sa nenašiel vhodný súbor" in env.kodi.events("notify")


def test_F13_E3_webshare_down_cztor_works(env):
    _setup(env)
    env.login()
    env.net.add_cztor("movie/tt1160419", DUNA_CZ)
    env.net.ws_fail_queries.update({"duna", "dune", "duna 2021", "dune 2021"})
    env.kodi.answer("select", 0)
    env.run(action="play", media="movie", tmdb=438631)
    assert env.kodi.resolved[0] is True


def test_F13_E4_no_imdb_id_only_webshare(env):
    _setup(env)
    env.login()
    env.net.add_files("Interstellar 2014 1080p CZ dabing.mkv")
    env.kodi.answer("select", 0)
    env.run(action="play", media="movie", tmdb=157336)
    assert env.kodi.resolved[0] is True and env.net.cz_calls == []
    assert _dialog(env)[1][0].startswith("1080p")        # bez značky zdroja, len Webshare


def test_F13_E5_manual_search_skips_cztor(env):
    _setup(env)
    env.login()
    env.net.add_files("Duna 2021 1080p CZ dabing.mkv")
    env.kodi.answer("input", "duna")
    env.kodi.answer("select", 0)
    env.run(action="play", media="movie", tmdb=438631, manual=1)
    assert env.net.cz_calls == []


def test_F13_E6_cztor_check(env):
    env.run(action="cztor_check")
    assert "nie je zadaný" in env.kodi.events("ok")[-1]
    _setup(env)
    env.run(action="cztor_check")
    assert env.kodi.events("ok")[-1] == "CZtor odkaz funguje: CZtor 2.1.0"
    env.kodi.settings["cztor_url"] = "https://cztor.test/s/ZLY/manifest.json"
    env.run(action="cztor_check")
    assert "neplatný" in env.kodi.events("ok")[-1]


def test_F13_E7_autoplay_next_keeps_cztor_language(env):
    _setup(env)
    env.net.add_cztor("series/tt11198330:1:4", ("Rod draka S01E04 SK dabing 1080p.mkv", 2),
                      ("Rod draka S01E04 CZ dabing 1080p.mkv", 2))
    import json
    env.run(action="play", media="episode", tmdb=94997, season=1, episode=4,
            like=json.dumps({"quality": 1080, "lang": "sk_dub"}))
    ok, path, _ = env.kodi.resolved
    assert ok and path.startswith("https://cdn.cztor.test/series_tt11198330:1:4/1.mkv")
