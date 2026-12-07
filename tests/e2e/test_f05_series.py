# -*- coding: utf-8 -*-
"""F05 Seriál: sezóny a epizódy."""


def test_F05_H1_seasons_order_specials_last(env):
    env.run(action="seasons", tmdb=94997)
    assert env.labels() == ["Séria 1", "Séria 2", "Špeciály"]
    assert env.kodi.directory["content"] == "seasons"


def test_F05_H2_episodes_playable(env):
    env.run(action="episodes", tmdb=94997, season=1)
    assert len(env.items()) == 10
    url, li, folder = env.items()[4]
    assert li.label.startswith("1x05") and folder is False
    assert "action=play" in url and "season=1" in url and "episode=5" in url
    assert [m[0] for m in li.menu][:2] == ["Hľadať znova", "Vybrať zdroj ručne"]


def test_F05_E1_future_episode_grey(env):
    env.run(action="episodes", tmdb=94997, season=2)
    assert env.labels()[-1].startswith("[COLOR grey]2x08")
    assert not env.labels()[-2].startswith("[COLOR grey]")


def test_F05_E2_unknown_show(env):
    env.run(action="seasons", tmdb=1)
    assert any("nenašiel" in m for m in env.kodi.events("notify"))
    assert env.kodi.directory is not None
