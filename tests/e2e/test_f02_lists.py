# -*- coding: utf-8 -*-
"""F02 Zoznamy z TMDB: trendy, populárne, najlepšie, nové, česko-slovenské, stránkovanie."""
import pytest


@pytest.mark.parametrize("src", ["trending", "popular", "top", "new", "czsk"])
def test_F02_H1_lists_show_titles(env, src):
    env.run(action="list", src=src, media="movie")
    labels = env.labels()
    assert "Duna (2021)" in labels
    assert labels[-1] == "Ďalšia strana (2/3)"
    url, li, folder = env.item("Duna (2021)")
    assert folder is False and li.props.get("IsPlayable") == "true"
    assert li.art["poster"].endswith("/p438631.jpg")


def test_F02_H2_tv_list_items_are_folders(env):
    env.run(action="list", src="popular", media="tv")
    url, li, folder = env.item("Rod draka")
    assert folder is True and "action=seasons" in url


def test_F02_H3_last_page_has_no_next(env):
    env.run(action="list", src="popular", media="movie", page=3)
    assert not any(l.startswith("Ďalšia strana") for l in env.labels())


def test_F02_E1_missing_tmdb_key(env, monkeypatch):
    env.kodi.settings["tmdb_api_key"] = ""
    from resources.lib import tmdb_key
    monkeypatch.setattr(tmdb_key, "TMDB_API_KEY", "")   # zip bez zabudovaného kľúča
    env.run(action="list", src="popular", media="movie")
    assert any("TMDB API kľúč" in m for m in env.kodi.events("ok"))
    assert env.kodi.directory is not None and env.labels() == []


def test_F02_E2_tmdb_offline(env):
    env.net.offline = True
    env.run(action="list", src="popular", media="movie")
    assert any("TMDB nie je dostupné" in m for m in env.kodi.events("notify"))
    assert env.kodi.directory is not None


def test_F02_E3_invalid_key(env):
    env.net.tmdb_status = 401
    env.run(action="list", src="popular", media="movie")
    assert any("Neplatný TMDB API kľúč" in m for m in env.kodi.events("notify"))


def test_F02_E4_second_open_served_from_cache(env):
    env.run(action="list", src="popular", media="movie")
    n = len(env.net.tmdb_calls)
    env.run(action="list", src="popular", media="movie")
    assert len(env.net.tmdb_calls) == n


def test_F02_E5_czsk_merges_without_duplicates(env):
    env.run(action="list", src="czsk", media="movie")
    titles = [l for l in env.labels() if not l.startswith("Ďalšia")]
    assert len(titles) == len(set(titles))
