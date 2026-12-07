# -*- coding: utf-8 -*-
"""F04 Pokročilý filter a uložené zoznamy."""
import json
from urllib.parse import parse_qsl, urlsplit


def _last_update(env):
    cmd = env.kodi.builtins[-1]
    assert cmd.startswith("Container.Update(")
    return cmd[len("Container.Update("):-1]


def test_F04_H1_genre_year_results(env):
    # Žánre -> sci-fi, Roky -> 2000..2021, Zobraziť výsledky
    env.kodi.answer("select", 1, 2, 10)
    env.kodi.answer("multiselect", [1])
    env.kodi.answer("numeric", "2000", "2021")
    env.run(action="adv_filter")
    q = json.loads(dict(parse_qsl(urlsplit(_last_update(env)).query))["q"])
    assert q == {"sort_by": "popularity.desc", "with_genres": "878",
                 "primary_release_date.gte": "2000-01-01", "primary_release_date.lte": "2021-12-31"}


def test_F04_H2_save_and_remove_list(env):
    env.kodi.answer("select", 11)
    env.kodi.answer("input", "Moje sci-fi")
    env.run(action="adv_filter")
    assert "Zoznam uložený do Objaviť" in env.kodi.events("notify")
    env.run(action="discover_menu")
    url, li, _ = env.item("Moje sci-fi")
    env.open(url)
    assert "Duna (2021)" in env.labels()
    env.open(env.menu_url(li, "Odstrániť filter"))
    env.run(action="discover_menu")
    assert not any("Moje sci-fi" in l for l in env.labels())


def test_F04_E1_cancel_does_nothing(env):
    env.run(action="adv_filter")
    assert env.kodi.builtins == []


def test_F04_E2_non_numeric_year_ignored(env):
    env.kodi.answer("select", 2, 10)
    env.kodi.answer("numeric", "19x9", "")
    env.run(action="adv_filter")
    q = json.loads(dict(parse_qsl(urlsplit(_last_update(env)).query))["q"])
    assert q == {"sort_by": "popularity.desc"}


def test_F04_E3_switch_to_tv_resets_movie_only_fields(env):
    # osoba pre film, potom prepnúť na seriály, potom výsledky
    env.kodi.answer("select", 8, 0, 0, 10)
    env.kodi.answer("input", "Chalamet")
    env.run(action="adv_filter")
    url = _last_update(env)
    q = json.loads(dict(parse_qsl(urlsplit(url).query))["q"])
    assert "media=tv" in url and "with_people" not in q


def test_F04_E4_save_without_name_returns_to_menu(env):
    env.kodi.answer("select", 11, -1)
    env.kodi.answer("input", "")
    env.run(action="adv_filter")
    assert env.db().filters() == [] and env.kodi.builtins == []


def test_F04_E5_long_name_with_accents(env):
    name = "Ľúbostné drámy " + "ž" * 200
    env.kodi.answer("select", 11)
    env.kodi.answer("input", name)
    env.run(action="adv_filter")
    env.run(action="discover_menu")
    assert any(name in l for l in env.labels())
