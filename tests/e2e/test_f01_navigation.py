# -*- coding: utf-8 -*-
"""F01 Navigácia: domov, menu filmov a seriálov, objaviť, detské, knižnica, hľadanie."""
from urllib.parse import parse_qsl, urlsplit

NO_INPUT_ACTIONS = {"settings", "search_input", "person_search", "ws_search", "adv_filter"}


def test_F01_H1_root_menu(env):
    env.run()
    assert env.labels() == ["Pokračovať v pozeraní", "Filmy", "Seriály", "Objaviť (filtre)",
                            "Česko-slovenské", "Detské", "Knižnica", "Hľadať", "Nastavenia"]


def test_F01_H2_movie_and_tv_menu(env):
    env.run(action="menu", media="movie")
    assert "Štúdiá" in env.labels() and "Hľadať filmy" in env.labels()
    env.run(action="menu", media="tv")
    assert "Stanice" in env.labels() and "Hľadať seriály" in env.labels()


def _crawl(env, url, depth, seen):
    if depth < 0 or url in seen:
        return
    seen.add(url)
    action = dict(parse_qsl(urlsplit(url).query)).get("action")
    if action in NO_INPUT_ACTIONS:
        return
    d = env.open(url)
    assert d is not None, "Priečinok %s sa neuzavrel (endOfDirectory)" % url
    for child, li, folder in list(d["items"]):
        if folder:
            _crawl(env, child, depth - 1, seen)


def test_F01_E1_every_menu_folder_opens(env):
    """Každý priečinok do hĺbky 3 sa otvorí bez výnimky a ukončí endOfDirectory."""
    seen = set()
    _crawl(env, env.mods["kodiutils"].build_url(), 3, seen)
    assert len(seen) > 40


def test_F01_E2_unknown_action_is_ignored(env):
    env.run(action="neexistuje")
    assert env.kodi.directory is None
    assert any("Neznáma akcia" in m for m in env.kodi.events("log"))
