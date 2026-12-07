# -*- coding: utf-8 -*-
"""F08 Hľadanie v TMDB, história hľadania, herci a tvorcovia."""


def _update(env):
    cmd = env.kodi.builtins[-1]
    return cmd[len("Container.Update("):-1]


def test_F08_H1_search_saves_history_and_lists(env):
    env.kodi.answer("input", "duna")
    env.run(action="search_input", media="movie")
    env.open(_update(env))
    assert env.labels() == ["Duna (2021)"]
    env.run(action="search", media="movie")
    assert env.labels() == ["[B]Nové hľadanie…[/B]", "duna"]


def test_F08_H2_remove_from_history(env):
    env.db().add_search("duna", "movie")
    env.run(action="search", media="movie")
    _, li, _ = env.item("duna")
    env.open(env.menu_url(li, "Odstrániť z histórie"))
    env.run(action="search", media="movie")
    assert env.labels() == ["[B]Nové hľadanie…[/B]"]


def test_F08_H3_tv_search(env):
    env.run(action="search", media="tv", query="rod draka")
    url, li, folder = env.item("Rod draka")
    assert folder


def test_F08_H4_person_flow(env):
    env.kodi.answer("input", "Chalamet")
    env.run(action="person_search")
    env.open(_update(env))
    url, li, _ = env.item("Timothée Chalamet")
    assert li.tag.data.get("plot") == "Duna"
    env.open(url)
    assert env.labels() == ["Duna (2021)", "Rod draka (2022)"]


def test_F08_E1_empty_input(env):
    env.run(action="search_input", media="movie")
    assert env.kodi.builtins == [] and env.db().searches("movie") == []


def test_F08_E2_accents_and_case(env):
    env.run(action="search", media="movie", query="PELÍŠKY")
    assert env.labels() == ["Pelíšky (1999)"]


def test_F08_E3_no_results(env):
    env.run(action="search", media="movie", query="xyzxyz")
    assert env.labels() == []
    assert env.kodi.directory["succeeded"] is True


def test_F08_E4_very_long_query(env):
    q = "a" * 500
    env.kodi.answer("input", q)
    env.run(action="search_input", media="movie")
    env.open(_update(env))
    assert env.kodi.directory is not None


def test_F08_E5_history_limited_to_20(env):
    for i in range(25):
        env.db().add_search("q%d" % i, "movie")
    env.run(action="search", media="movie")
    assert len(env.labels()) == 21 and env.labels()[1] == "q24"


def test_F08_E6_query_with_special_chars(env):
    env.kodi.answer("input", "Tom & Jerry: 100% ?=#")
    env.run(action="search_input", media="movie")
    env.open(_update(env))
    path, params = [c for c in env.net.tmdb_calls if c[0] == "search/movie"][-1]
    assert params["query"] == "Tom & Jerry: 100% ?=#"
