# -*- coding: utf-8 -*-
"""B25: pri prechode na ďalšiu epizódu sa Kodi zatvorí (pád)."""


def _near_end(env, position, total=3600.0):
    env.login()
    env.net.add_files("Rod draka S01E03 CZ 1080p.mkv")
    env.kodi.answer("select", 0)
    env.run(action="play", media="episode", tmdb=94997, season=1, episode=3)
    p = env.mods["service"].Player()
    p.onAVStarted()
    p.isPlayingVideo = lambda: True
    p.getTime = lambda: float(position)
    p.getTotalTime = lambda: float(total)
    return p


def test_B25_next_episode_replaces_playback_without_stop(env):
    """Ako Up Next: Player.Open prepne video, bez stop(), čakania a PlayMedia."""
    p = _near_end(env, 3590)
    env.kodi.answer("yesnocustom", 0)
    p.tick()
    assert ("player_stop", None) not in env.kodi.log
    assert not [b for b in env.kodi.builtins if b.startswith("PlayMedia(")]
    call = env.kodi.rpc[-1]
    assert call["method"] == "Player.Open"
    assert "action=play" in call["params"]["item"]["file"] and "episode=4" in call["params"]["item"]["file"]


def test_B25_countdown_ends_before_the_video_does(env):
    """Odpočet nesmie dobehnúť až po konci videa, keď Kodi zatvára prehrávač."""
    p = _near_end(env, 3590)                 # zostáva 10 s, odpočet v nastaveniach 20 s
    env.kodi.answer("yesnocustom", -1)
    p.tick()
    assert env.kodi.autoclose[-1] <= 8000
    assert "o 8 s" in [m for k, m in env.kodi.log if k == "yesnocustom"][-1]


def test_B25_full_countdown_when_enough_time_left(env):
    p = _near_end(env, 3577)                 # zostáva 23 s
    env.kodi.answer("yesnocustom", -1)
    p.tick()
    assert env.kodi.autoclose[-1] == 20000
