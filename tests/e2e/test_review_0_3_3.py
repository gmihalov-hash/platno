# -*- coding: utf-8 -*-
"""Chyby z code review 0.3.2 (B11–B22). Každý test pred opravou zlyhal."""
import json

import requests


def _play_ep(env, season, episode, **kw):
    env.run(action="play", media="episode", tmdb=94997, season=season, episode=episode, **kw)
    return env.kodi.resolved


def _started(env):
    p = env.mods["service"].Player()
    p.onAVStarted()
    return p


def _playing(p, position, total):
    p.isPlayingVideo = lambda: True
    p.getTime = lambda: float(position)
    p.getTotalTime = lambda: float(total)


# B11: prázdny výsledok Webshare sa nesmie pamätať 7 dní -----------------------

def test_B11_episode_uploaded_later_is_found(env):
    env.login()
    _play_ep(env, 1, 3)
    assert env.kodi.resolved[0] is False                       # zatiaľ nikto nenahral
    env.net.add_files("Rod draka S01E03 CZ 1080p.mkv")
    env.kodi.answer("select", 0)
    ok, path, _ = _play_ep(env, 1, 3)
    assert ok and path.endswith("id1.mkv")


def test_B11_found_results_still_cached(env):
    env.login()
    env.net.add_files("Rod draka S01E03 CZ 1080p.mkv")
    env.kodi.answer("select", 0, 0)
    _play_ep(env, 1, 3)
    before = len(env.net.calls("search"))
    _play_ep(env, 1, 3)
    assert len(env.net.calls("search")) == before


# B12: priebeh sa ukladá aj počas prehrávania ----------------------------------

def test_B12_progress_saved_while_playing(env, monkeypatch):
    env.login()
    env.net.add_files("Rod draka S01E03 CZ 1080p.mkv")
    env.kodi.answer("select", 0)
    _play_ep(env, 1, 3)
    svc = env.mods["service"]
    clock = [1000.0]
    monkeypatch.setattr(svc.time, "time", lambda: clock[0])
    p = _started(env)
    _playing(p, 1800, 3600)
    clock[0] += 61
    p.tick()                                   # TV sa potom vypne, stop nepríde
    row = env.db().get_progress("episode:94997:1:3")
    assert row and row["position"] == 1800
    env.run(action="continue")
    assert env.labels() == ["Rod draka  ·  1x03"]


def test_B12_no_save_more_often_than_every_minute(env, monkeypatch):
    env.login()
    env.net.add_files("Rod draka S01E03 CZ 1080p.mkv")
    env.kodi.answer("select", 0)
    _play_ep(env, 1, 3)
    svc = env.mods["service"]
    monkeypatch.setattr(svc.time, "time", lambda: 1000.0)
    p = _started(env)
    _playing(p, 1800, 3600)
    p.tick()
    assert env.db().get_progress("episode:94997:1:3") is None


# B13: krátke spustenie ďalšej epizódy ju neodstráni z Pokračovať --------------

def test_B13_short_start_of_nextup_keeps_show_in_continue(env):
    env.login()
    env.net.add_files("Rod draka S01E03 CZ 1080p.mkv", "Rod draka S01E04 CZ 1080p.mkv")
    env.kodi.answer("select", 0)
    _play_ep(env, 1, 3)
    p = _started(env)
    p.position, p.total = 3600, 3600
    p.onPlayBackEnded()
    env.kodi.answer("select", 0)
    _play_ep(env, 1, 4)
    p = _started(env)
    p.position, p.total = 30, 3600                 # zlý zdroj, po 30 s stop
    p.onPlayBackStopped()
    env.run(action="continue")
    assert env.labels() == ["Rod draka  ·  ďalšia 1x04"]


# B14: tajomstvá nepatria do hlášok ani do logu ---------------------------------

class _Down(object):
    def __init__(self, url):
        self.url = url

    def get(self, url, params=None, **kw):
        raise requests.ConnectionError(
            "HTTPSConnectionPool(host='x', port=443): Max retries exceeded with url: %s "
            "(Caused by NameResolutionError)" % self.url)


def test_B14_tmdb_error_hides_api_key():
    from resources.lib.tmdb import TMDB, TMDBError
    tm = TMDB("SECRETKEY123", session=_Down("/3/movie/1?language=sk-SK&api_key=SECRETKEY123"))
    try:
        tm.get("movie/1")
    except TMDBError as exc:
        msg = str(exc)
    assert "SECRETKEY123" not in msg and len(msg) < 80 and "TMDB" in msg


def test_B14_cztor_error_hides_personal_link():
    from resources.lib.cztor import CZtor, CZtorError
    cz = CZtor("https://cztor.example/PERSONALTOKEN/manifest.json",
               session=_Down("/PERSONALTOKEN/stream/movie/tt1.json"))
    try:
        cz.streams("tt1")
    except CZtorError as exc:
        msg = str(exc)
    assert "PERSONALTOKEN" not in msg and len(msg) < 80 and "CZtor" in msg


# B15: Späť v dialógu ďalšej epizódy ju nespustí -------------------------------

def _near_end(env):
    env.login()
    env.net.add_files("Rod draka S01E03 CZ 1080p.mkv")
    env.kodi.answer("select", 0)
    _play_ep(env, 1, 3)
    p = _started(env)
    _playing(p, 3590, 3600)
    return p


def test_B15_back_in_next_episode_dialog_does_not_play(env):
    p = _near_end(env)
    env.kodi.answer("yesnocustom", -1)          # tlačidlo Späť
    p.tick()
    assert not [b for b in env.kodi.builtins if b.startswith("PlayMedia(")] and env.kodi.rpc == []


def test_B15_countdown_end_plays_next(env):
    p = _near_end(env)
    env.kodi.answer("yesnocustom", 0)           # odpočet dobehol (Kodi vráti „nie“)
    p.tick()
    assert env.kodi.rpc[-1]["method"] == "Player.Open" and "episode=4" in env.kodi.rpc[-1]["params"]["item"]["file"]


# B16: CZ dabing + CZ titulky je CZ dabing -------------------------------------

def test_B16_cz_dub_with_cz_subs_is_cz_dub():
    from resources.lib import sources as src
    assert src.detect_lang("Duna 2021 CZ dabing + CZ titulky 1080p.mkv") == "cz_dub"
    assert src.detect_lang("Duna.2021.SK.dab.SK.tit.mkv") == "sk_dub"


# B17: „Označiť ako nevidené“ pri nepozretom titule nič nezapíše ---------------

def test_B17_mark_unwatched_on_unplayed_leaves_history_empty(env):
    env.run(action="list", src="popular", media="movie")
    _, li, _ = env.item("Duna (2021)")
    env.open(env.menu_url(li, "Označiť ako nevidené"))
    env.run(action="history")
    assert env.labels() == []


# B18: pri opakovanom pozeraní videného titulu ponúkne pokračovanie -------------

def test_B18_rewatch_offers_resume(env):
    env.login()
    env.net.add_files("Rod draka S01E03 CZ 1080p.mkv")
    db = env.db()
    db.save_progress("episode", 94997, 1, 3, 3600, 3600, {"title": "x"})   # videné
    db.save_progress("episode", 94997, 1, 3, 900, 3600, {"title": "x"})    # znova po 15 min stop
    env.kodi.answer("select", 0)
    env.kodi.answer("contextmenu", 0)
    _play_ep(env, 1, 3)
    assert env.kodi.events("contextmenu")
    assert json.loads(env.kodi.properties["platno.now"])["seek"] == 900


# B19: TMDB kľúč z mobilu sa pred uložením overí --------------------------------

def test_B19_invalid_tmdb_key_from_phone_not_saved(env):
    from resources.lib import setup_ui
    env.net.tmdb_status = 401
    out = setup_ui.apply({"tmdb_api_key": "preklep"})
    assert out == [(False, "TMDB: kľúč je neplatný, neuložil sa")]
    assert env.kodi.settings["tmdb_api_key"] == "testkey"


def test_B19_valid_tmdb_key_from_phone_saved(env):
    from resources.lib import setup_ui
    out = setup_ui.apply({"tmdb_api_key": "novykluc"})
    assert out == [(True, "TMDB: kľúč uložený")]
    assert env.kodi.settings["tmdb_api_key"] == "novykluc"


def test_B11_fresh_empty_search_is_not_repeated(env):
    env.login()
    _play_ep(env, 1, 3)
    assert len(env.net.calls("search")) == 4          # 2 názvy × S01E03 a 1x03, len raz
