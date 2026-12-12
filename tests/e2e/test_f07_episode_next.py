# -*- coding: utf-8 -*-
"""F07 Prehratie epizódy, ukladanie priebehu službou a ďalšia epizóda."""
import json


def _play_ep(env, season, episode, **kw):
    env.run(action="play", media="episode", tmdb=94997, season=season, episode=episode, **kw)
    return env.kodi.resolved


def _watch(env, position, total, finished=False):
    """Simuluje službu: štart videa, pozícia, koniec."""
    svc = env.mods["service"]
    p = svc.Player()
    p.onAVStarted()
    p.position, p.total = position, total
    if finished:
        p.onPlayBackEnded()
    else:
        p.onPlayBackStopped()
    return p


def test_F07_H1_episode_plays_with_matching_file(env):
    env.login()
    env.net.add_files("Rod draka S02E05 CZ 1080p.mkv", "Rod draka S02E06 CZ 1080p.mkv",
                      "House of the Dragon S02E05 1080p.mkv")
    env.kodi.answer("select", 0)
    ok, path, li = _play_ep(env, 2, 5)
    assert ok and path.endswith("id1.mkv")
    heading, labels = [d for d in env.kodi.events("select") if "vyber zdroj" in d[0]][-1]
    assert heading == "Rod draka 2x05: vyber zdroj (2)"
    assert li.tag.data["tvshowtitle"] == "Rod draka" and li.tag.data["episode"] == 5


def test_F07_H2_finished_episode_sets_nextup(env):
    env.login()
    env.net.add_files("Rod draka S01E03 CZ 1080p.mkv")
    env.kodi.answer("select", 0)
    _play_ep(env, 1, 3)
    _watch(env, 3500, 3600, finished=True)
    nxt = env.db().nextup()
    assert [(n["season"], n["episode"]) for n in nxt] == [(1, 4)]
    env.run(action="continue")
    assert env.labels() == ["Rod draka  ·  ďalšia 1x04"]


def test_F07_H3_stopped_midway_goes_to_continue(env):
    env.login()
    env.net.add_files("Rod draka S01E03 CZ 1080p.mkv")
    env.kodi.answer("select", 0)
    _play_ep(env, 1, 3)
    _watch(env, 1200, 3600)
    env.run(action="continue")
    assert env.labels() == ["Rod draka  ·  1x03"]


def test_F07_H4_last_episode_of_season_moves_to_next_season(env):
    env.login()
    env.net.add_files("Rod draka S01E10 CZ 1080p.mkv")
    env.kodi.answer("select", 0)
    _play_ep(env, 1, 10)
    _watch(env, 3600, 3600, finished=True)
    assert [(n["season"], n["episode"]) for n in env.db().nextup()] == [(2, 1)]


def test_F07_E1_next_episode_not_aired(env):
    env.login()
    env.net.add_files("Rod draka S02E07 CZ 1080p.mkv")
    env.kodi.answer("select", 0)
    _play_ep(env, 2, 7)
    _watch(env, 3600, 3600, finished=True)
    assert env.db().nextup() == []


def test_F07_E2_autoplay_keeps_language_and_quality(env):
    env.login()
    env.net.add_files("Rod draka S01E04 CZ 1080p.mkv", "Rod draka S01E04 SK dabing 720p.mkv",
                      "Rod draka S01E04 2160p CZ.mkv")
    like = json.dumps({"quality": 720, "lang": "sk_dub"})
    ok, path, _ = _play_ep(env, 1, 4, like=like)
    assert ok and path.endswith("id2.mkv")
    assert not [d for d in env.kodi.events("select") if "vyber zdroj" in d[0]]


def test_F07_E3_stale_property_ignored(env):
    env.kodi.properties["platno.now"] = json.dumps({"media": "movie", "tmdb": 1, "ts": 0})
    p = _watch(env, 100, 200)
    assert p.item is None and env.db().history() == []


def test_F07_E4_resume_seek_on_start(env):
    env.login()
    env.net.add_files("Rod draka S01E03 CZ 1080p.mkv")
    env.db().save_progress("episode", 94997, 1, 3, 600, 3600, {"title": "x"})
    env.kodi.answer("select", 0)
    env.kodi.answer("contextmenu", 0)
    _play_ep(env, 1, 3)
    svc = env.mods["service"]
    svc.Player().onAVStarted()
    assert ("seek", 600.0) in env.kodi.log


def test_F07_E5_prompt_next_autoplays(env):
    env.login()
    env.net.add_files("Rod draka S01E03 CZ 1080p.mkv")
    env.kodi.answer("select", 0)
    _play_ep(env, 1, 3)
    svc = env.mods["service"]
    p = svc.Player()
    p.onAVStarted()
    p.isPlayingVideo = lambda: True
    p.getTime = lambda: 3590.0
    p.getTotalTime = lambda: 3600.0
    env.kodi.answer("yesnocustom", 0)          # odpočet dobehol, neklikol Zrušiť
    p.tick()
    cmd = env.kodi.rpc[-1]["params"]["item"]["file"]
    assert env.kodi.rpc[-1]["method"] == "Player.Open" and "season=1" in cmd and "episode=4" in cmd
    assert "cz_dub" in cmd
    assert env.db().get_progress("episode:94997:1:3")["watched"] == 1


def test_F07_E6_prompt_cancel_keeps_playing(env):
    env.login()
    env.net.add_files("Rod draka S01E03 CZ 1080p.mkv")
    env.kodi.answer("select", 0)
    _play_ep(env, 1, 3)
    p = env.mods["service"].Player()
    p.onAVStarted()
    p.isPlayingVideo = lambda: True
    p.getTime = lambda: 3590.0
    p.getTotalTime = lambda: 3600.0
    env.kodi.answer("yesnocustom", 1)
    p.tick()
    p.tick()
    assert env.kodi.builtins == [] and len(env.kodi.events("yesnocustom")) == 1
