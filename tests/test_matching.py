# -*- coding: utf-8 -*-
"""Párovanie súborov s titulom: iné diely série a jazyk z mena súboru (B07–B10)."""
from resources.lib import sources as src


def _f(ident, name, size=2 * 1024 ** 3):
    return {"ident": ident, "name": name, "type": name.rsplit(".", 1)[-1], "size": size,
            "positive": 0, "negative": 0, "password": False}


def _ids(out):
    return [g["ident"] for g in out]


# B07: iný diel série nesmie byť navrchu --------------------------------------

def test_B07_other_sequel_number_goes_last():
    files = [
        _f("3", "Toy Story 3 CZ dabing 1080p.mkv"),
        _f("2", "Toy.Story.2.CZ.dabing.avi"),
        _f("4sk", "Toy.Story.4.2019.SK.dabing.1080p.mkv"),
        _f("4ct", "Toy.Story.4.CZ.titulky.720p.mkv"),
    ]
    out = src.select_sources(files, ["Toy Story 4"], year=2019)
    assert _ids(out)[:2] == ["4sk", "4ct"]
    assert all(not g["strong"] for g in out[2:])


def test_B07_sequel_ranks_after_original_without_number():
    files = [
        _f("s2", "Shrek.2.CZ.dabing.1080p.mkv"),
        _f("s1", "Shrek.2001.CZ.dabing.720p.mkv"),
    ]
    out = src.select_sources(files, ["Shrek"], year=2001)
    assert _ids(out) == ["s1", "s2"]
    assert not out[1]["strong"]


def test_B07_original_without_number_ranks_after_sequel():
    files = [
        _f("s1", "Shrek.CZ.dabing.1080p.mkv"),
        _f("s2", "Shrek.2.2004.CZ.dabing.mkv"),
    ]
    out = src.select_sources(files, ["Shrek 2"], year=2004)
    assert _ids(out) == ["s2", "s1"]


def test_B07_roman_and_word_numbers_still_match():
    rocky = src.select_sources([_f("r", "Rocky.2.1979.CZ.dabing.mkv")], ["Rocky II"], year=1979)
    assert rocky and rocky[0]["strong"]
    titles = ["Dannyho parťáci 2", "Ocean's Twelve"]
    files = [_f("en", "Oceans.12.2004.CZ.dabing.mkv"), _f("sk", "Dannyho partaci 2 CZ dabing.mkv"),
             _f("x", "Dannyho partaci 3 CZ dabing.mkv")]
    out = src.select_sources(files, titles, year=2004)
    strong = {g["ident"] for g in out if g["strong"]}
    assert strong == {"en", "sk"}


def test_B07_titles_with_and_without_number_accept_both():
    titles = ["Avatar: The Way of Water", "Avatar 2"]
    assert src.numbers_match("Avatar.The.Way.of.Water.2022.CZ.mkv", titles)
    assert src.numbers_match("Avatar 2 2022 CZ.mkv", titles)
    assert not src.numbers_match("Avatar 3 2025 CZ.mkv", titles)


def test_B07_number_inside_title_with_subtitle_is_accepted():
    titles = ["Avatar: Cesta vody", "Avatar: The Way of Water"]
    assert src.numbers_match("Avatar 2 Cesta vody 2022 CZ.mkv", titles)
    assert not src.numbers_match("Avatar 2 2022 CZ.mkv", ["Avatar"])


def test_B07_other_film_with_same_start_goes_after_good_match():
    files = [
        _f("rel", "Matrix.Reloaded.CZ.dabing.1080p.mkv"),
        _f("m", "Matrix 1999 CZ dabing 720p.mkv"),
    ]
    out = src.select_sources(files, ["Matrix", "The Matrix"], year=1999)
    assert _ids(out) == ["m", "rel"]


# B08–B10: jazyk a kvalita z mena súboru -------------------------------------

def test_B08_cz_sk_subtitles_are_not_dub():
    assert src.detect_lang("Film.2020.EN.cz-sk.titulky.mkv") == "cz_sub"
    assert src.detect_lang("Film 2020 EN CZ+SK tit.mkv") == "cz_sub"


def test_B09_glued_czsk_is_detected():
    assert src.detect_lang("Film.2020.CZSK.dabing.mkv") == "cz_dub"
    assert src.detect_lang("Film.2020.SKCZ.mkv") == "cz_dub"
    assert src.detect_lang("Film.2020.SKCZ.titulky.mkv") == "cz_sub"


def test_B10_dts_hd_audio_is_not_720p():
    assert src.detect_quality("Film.2020.DTS-HD.MA.mkv") == 0
    assert src.detect_quality("Film.2020.HD.CZ.mkv") == 720
