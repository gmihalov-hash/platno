# -*- coding: utf-8 -*-
"""F10 Knižnica: obľúbené, videné, pokračovať, história."""


def test_F10_H1_favourite_add_remove(env):
    env.run(action="list", src="popular", media="movie")
    _, li, _ = env.item("Duna (2021)")
    env.open(env.menu_url(li, "Pridať do obľúbených"))
    env.run(action="favourites", media="movie")
    assert env.labels() == ["Duna (2021)"]
    _, li, _ = env.item("Duna (2021)")
    env.open(env.menu_url(li, "Odobrať z obľúbených"))
    env.run(action="favourites", media="movie")
    assert env.labels() == []


def test_F10_H2_favourite_show(env):
    env.run(action="list", src="popular", media="tv")
    _, li, _ = env.item("Rod draka")
    env.open(env.menu_url(li, "Pridať do obľúbených"))
    env.run(action="favourites", media="tv")
    url, li, folder = env.item("Rod draka (2022)")
    assert folder


def test_F10_H3_mark_watched_and_unwatched(env):
    env.run(action="list", src="popular", media="movie")
    _, li, _ = env.item("Duna (2021)")
    env.open(env.menu_url(li, "Označiť ako videné"))
    env.run(action="list", src="popular", media="movie")
    _, li, _ = env.item("Duna (2021)")
    assert li.tag.data.get("playcount") == 1
    env.open(env.menu_url(li, "Označiť ako nevidené"))
    env.run(action="list", src="popular", media="movie")
    _, li, _ = env.item("Duna (2021)")
    assert "playcount" not in li.tag.data


def test_F10_H4_episode_watched(env):
    env.run(action="episodes", tmdb=94997, season=1)
    _, li, _ = env.item("1x02")
    env.open(env.menu_url(li, "Označiť ako videné"))
    env.run(action="episodes", tmdb=94997, season=1)
    _, li, _ = env.item("1x02")
    assert li.tag.data.get("playcount") == 1


def test_F10_H5_continue_movie_and_remove(env):
    env.db().save_progress("movie", 438631, None, None, 1200, 9000,
                           {"title": "Duna", "year": 2021, "date": "2021-09-15", "poster": "/p.jpg"})
    env.run(action="continue")
    url, li, _ = env.item("Duna (2021)")
    assert li.tag.data["resumepoint"] == (1200, 9000)
    env.open(env.menu_url(li, "Odstrániť z Pokračovať"))
    env.run(action="continue")
    assert env.labels() == []


def test_F10_H6_history(env):
    env.db().save_progress("movie", 438631, None, None, 9000, 9000,
                           {"title": "Duna", "year": 2021, "date": "2021-09-15"})
    env.db().save_progress("episode", 94997, 1, 2, 1000, 3600, {"show": "Rod draka", "title": "E2"})
    env.run(action="history")
    assert sorted(env.labels()) == ["Duna (2021)", "Rod draka  ·  1x02"]


def test_F10_E1_clear_history_confirm(env):
    env.db().save_progress("movie", 438631, None, None, 1200, 9000, {"title": "Duna"})
    env.run(action="clear_history")
    assert env.db().history() != []          # bez potvrdenia nič
    env.kodi.answer("yesno", True)
    env.run(action="clear_history")
    assert env.db().history() == []


def test_F10_E2_empty_library(env):
    for action in ("continue", "history"):
        env.run(action=action)
        assert env.labels() == []
    env.run(action="favourites", media="movie")
    assert env.labels() == []


def test_F10_E3_watched_from_continue_removes_it(env):
    env.db().save_progress("movie", 438631, None, None, 1200, 9000, {"title": "Duna", "year": 2021})
    env.run(action="continue")
    _, li, _ = env.item("Duna")
    env.open(env.menu_url(li, "Označiť ako videné"))
    env.run(action="continue")
    assert env.labels() == []


def test_F10_E4_marking_nextup_episode_watched_advances_continue(env):
    """Keď ďalšiu epizódu z Pokračovať označím ako videnú, nemá tam ostať."""
    env.db().set_nextup(94997, 1, 4, {"show": "Rod draka", "title": "Epizóda 4"})
    env.run(action="continue")
    _, li, _ = env.item("ďalšia 1x04")
    env.open(env.menu_url(li, "Označiť ako videné"))
    env.run(action="continue")
    assert "Rod draka  ·  ďalšia 1x04" not in env.labels(), env.labels()
