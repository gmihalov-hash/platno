# -*- coding: utf-8 -*-
"""F03 Filtre: žánre, roky, dekády, krajiny, jazyk, hodnotenie, dĺžka, štúdiá, zoradenie."""
import json
from urllib.parse import parse_qsl, urlsplit

import pytest


def _q(url):
    return json.loads(dict(parse_qsl(urlsplit(url).query))["q"])


@pytest.mark.parametrize("action", ["genres", "years", "decades", "countries", "languages",
                                    "ratings", "runtimes", "companies"])
@pytest.mark.parametrize("media", ["movie", "tv"])
def test_F03_H1_filter_lists_open_results(env, action, media):
    env.run(action=action, media=media)
    items = env.items()
    assert items, "Filter %s/%s je prázdny" % (action, media)
    env.open(items[0][0])
    assert any("(" in l for l in env.labels()), env.labels()


def test_F03_H2_years_use_correct_key(env):
    env.run(action="years", media="tv")
    url, _, _ = env.item("2020")
    assert _q(url) == {"first_air_date_year": 2020}


def test_F03_H3_decade_labels(env):
    env.run(action="decades", media="movie")
    assert "80. roky" in env.labels() and "2010 – 2019" in env.labels()
    url, _, _ = env.item("80. roky")
    assert _q(url) == {"primary_release_date.gte": "1980-01-01", "primary_release_date.lte": "1989-12-31"}


def test_F03_H4_change_sort(env):
    env.run(action="genres", media="movie")
    env.open(env.items()[0][0])
    url, li, _ = env.item("Duna")
    cmd = env.menu_url(li, "Zmeniť zoradenie")
    env.kodi.answer("select", 1)
    env.open(cmd)
    assert env.kodi.builtins and "Container.Update(" in env.kodi.builtins[-1]
    new_url = env.kodi.builtins[-1][len("Container.Update("):-len(",replace)")]
    assert _q(new_url)["sort_by"] == "vote_average.desc"
    env.open(new_url)
    path, params = env.net.tmdb_calls[-1] if env.net.tmdb_calls[-1][0].startswith("discover") else \
        [c for c in env.net.tmdb_calls if c[0].startswith("discover")][-1]
    assert params["vote_count.gte"] == 200


def test_F03_E1_change_sort_cancel(env):
    env.run(action="change_sort", media="movie", q={"with_genres": "18"})
    assert env.kodi.builtins == []


def test_F03_E2_studios_resolved_exactly(env):
    env.run(action="companies", media="movie")
    assert "Pixar" in env.labels() and "A24" in env.labels()
