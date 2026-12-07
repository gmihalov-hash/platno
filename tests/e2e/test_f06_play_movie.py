# -*- coding: utf-8 -*-
"""F06 Prehratie filmu: prihlásenie, hľadanie na Webshare, výber zdroja, pokračovanie, cache."""
import json

GB = 1024 ** 3
DUNA = ["Duna (2021) 1080p CZ dabing.mkv", "Duna 2021 1080p SK dabing.mkv",
        "Dune.2021.2160p.REMUX.CZ.mkv", "Duna 2021 720p CZ titulky.mkv", "Dune 2021 1080p EN.mkv",
        "Duna 1984 CZ dabing.mkv", "Duna 2021 sample.mkv"]


def _play(env, **kw):
    params = dict(action="play", media="movie", tmdb=438631)
    params.update(kw)
    env.run(**params)
    return env.kodi.resolved


def _source_dialog(env):
    sel = [d for d in env.kodi.events("select") if "vyber zdroj" in d[0]]
    return sel[-1] if sel else None


def test_F06_H1_first_play_logs_in_and_plays(env):
    env.net.add_files(*DUNA)
    env.net.ws_files[2]["size"] = 60 * GB
    env.kodi.answer("input", "gabriel", "heslo")
    env.kodi.answer("select", 0)
    ok, path, li = _play(env)
    assert ok and path == "https://free.example/id1.mkv"
    assert env.kodi.settings["ws_token"].startswith("TOK-gabriel")
    heading, labels = _source_dialog(env)
    assert heading == "Duna: vyber zdroj (5)"
    assert [l.split("  ·  ")[1] for l in labels] == ["CZ dabing", "SK dabing", "CZ titulky",
                                                     "Originál", "CZ dabing"]
    assert labels[-1].startswith("4K")          # REMUX nad 40 GB na konci
    assert li.tag.data["title"] == "Duna" and li.tag.data["year"] == 2021
    now = json.loads(env.kodi.properties["platno.now"])
    assert now["lang"] == "cz_dub" and now["quality"] == 1080 and now["seek"] == 0


def test_F06_H2_queries_include_year(env):
    env.login()
    env.net.add_files(*DUNA)
    env.kodi.answer("select", 0)
    _play(env)
    queries = [d["what"] for d in env.net.calls("search")]
    assert "duna 2021" in queries and "dune 2021" in queries


def test_F06_E1_cancel_source_selection(env):
    env.login()
    env.net.add_files(*DUNA)
    ok, path, li = _play(env)
    assert ok is False and env.net.calls("file_link") == []


def test_F06_E2_nothing_found(env):
    env.login()
    ok, _, _ = _play(env)
    assert ok is False
    assert "Na Webshare sa nenašiel vhodný súbor" in env.kodi.events("notify")


def test_F06_E3_second_play_uses_cache(env):
    env.login()
    env.net.add_files(*DUNA)
    env.kodi.answer("select", 0, 0)
    _play(env)
    n = len(env.net.calls("search"))
    _play(env)
    assert len(env.net.calls("search")) == n


def test_F06_E4_search_again_bypasses_cache(env):
    env.login()
    env.net.add_files(DUNA[0])
    env.kodi.answer("select", 0)
    _play(env)
    env.net.add_files("Duna 2021 2160p HDR CZ dabing.mkv")
    env.run(action="list", src="popular", media="movie")
    url, li, _ = env.item("Duna (2021)")
    env.kodi.answer("select", 0)
    env.open(env.menu_url(li, "Hľadať znova"))
    heading, labels = _source_dialog(env)
    assert heading == "Duna: vyber zdroj (2)"


def test_F06_E5_expired_token_relogin(env):
    env.login()
    env.net.add_files(*DUNA)
    env.net.ws_tokens.clear()                   # token na serveri vypršal
    env.kodi.answer("select", 0)
    env.kodi.answer("input", "gabriel", "heslo")
    ok, path, _ = _play(env)
    assert ok and path.endswith("id1.mkv")


def test_F06_E6_wrong_password(env):
    env.net.add_files(*DUNA)
    env.kodi.answer("input", "gabriel", "zle")
    ok, _, _ = _play(env)
    assert ok is False
    assert any("Prihlásenie zlyhalo" in m for m in env.kodi.events("ok"))
    assert env.kodi.settings["ws_token"] == ""


def test_F06_E7_webshare_offline(env):
    env.login()
    env.net.add_files(*DUNA)
    _play(env)                                  # TMDB detail v cache, výber zrušený
    env.net.offline = True
    ok, _, _ = _play(env, refresh=1)
    assert ok is False
    msgs = env.kodi.events("notify")
    assert any("Webshare" in m and "dostupn" in m for m in msgs), msgs


def test_F06_E8_resume_prompt(env):
    env.login()
    env.net.add_files(DUNA[0])
    env.db().save_progress("movie", 438631, None, None, 1500, 9000, {"title": "Duna"})
    env.kodi.answer("select", 0)
    env.kodi.answer("contextmenu", 0)
    ok, _, _ = _play(env)
    assert ok
    assert json.loads(env.kodi.properties["platno.now"])["seek"] == 1500
    assert env.kodi.events("contextmenu")[-1][0] == "Pokračovať od 25:00"


def test_F06_E9_resume_cancel_aborts(env):
    env.login()
    env.net.add_files(DUNA[0])
    env.db().save_progress("movie", 438631, None, None, 1500, 9000, {"title": "Duna"})
    env.kodi.answer("select", 0)
    ok, _, _ = _play(env)
    assert ok is False and env.net.calls("file_link") == []


def test_F06_E10_manual_search(env):
    env.login()
    env.net.add_files("Dunaj 2021 dokument.mkv", DUNA[0])
    env.kodi.answer("input", "duna 1080p")
    env.kodi.answer("select", 0)
    ok, path, _ = _play(env, manual=1)
    assert ok and env.net.calls("search")[-1]["what"] == "duna 1080p"


def test_F06_E11_manual_search_cancel(env):
    env.login()
    ok, _, _ = _play(env, manual=1)
    assert ok is False and env.net.calls("search") == []


def test_F06_E12_password_protected_excluded(env):
    env.login()
    env.net.add_files(DUNA[0], DUNA[1])
    env.net.ws_files[0]["password"] = True
    env.kodi.answer("select", 0)
    _play(env)
    heading, labels = _source_dialog(env)
    assert heading.endswith("(1)") and "SK dabing" in labels[0]


def test_F06_E13_failed_query_not_cached(env):
    env.login()
    env.net.add_files(DUNA[0])
    env.net.ws_fail_queries.add("duna")
    env.kodi.answer("select", 0, 0)
    _play(env)
    env.net.ws_fail_queries.clear()
    before = len(env.net.calls("search"))
    _play(env)
    again = [d["what"] for d in env.net.calls("search")[before:]]
    assert again == ["duna"]


def test_F06_E14_no_vip_warns(env):
    env.net.ws_vip = False
    env.net.add_files(DUNA[0])
    env.kodi.answer("input", "gabriel", "heslo")
    env.kodi.answer("select", 0)
    _play(env)
    assert any("nemá VIP" in m for m in env.kodi.events("ok"))


def test_F06_E15_hide_4k_mode(env):
    env.login()
    env.kodi.settings["quality_mode"] = 2
    env.net.add_files(*DUNA)
    _play(env)
    heading, labels = _source_dialog(env)
    assert not any(l.startswith("4K") for l in labels)
