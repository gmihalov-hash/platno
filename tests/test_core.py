# -*- coding: utf-8 -*-
import os
import tempfile

from resources.lib.md5crypt import md5crypt
from resources.lib import sources as src
from resources.lib import webshare as wsmod
from resources.lib.db import DB, item_key
from resources.lib.tmdb import TMDB, _apply_translations


# ---------------------------------------------------------------- md5crypt
def test_md5crypt_matches_openssl():
    assert md5crypt("heslo123", "abcdefgh") == "$1$abcdefgh$CImkqZjzVLusLRIwHpBKv/"
    assert md5crypt("Žluťoučký kůň", "Xy1") == "$1$Xy1$sXST38jb/ucMX8EfYGYtK1"


# ---------------------------------------------------------------- názvy súborov
def test_quality():
    assert src.detect_quality("Duna.2021.2160p.UHD.HDR.mkv") == 2160
    assert src.detect_quality("Duna (2021) 1080p CZ dabing.mkv") == 1080
    assert src.detect_quality("Duna.2021.720p.x264.mkv") == 720
    assert src.detect_quality("Duna 2021 DVDRip.avi") == 480
    assert src.detect_quality("Duna 2021.mkv") == 0


def test_lang():
    assert src.detect_lang("Duna (2021) CZ dabing 1080p.mkv") == "dub"
    assert src.detect_lang("Duna.2021.1080p.CZ.titulky.mkv") == "sub"
    assert src.detect_lang("Duna.2021.1080p.CZtit.mkv") == "sub"
    assert src.detect_lang("Duna.2021.SK.mkv") == "dub"
    assert src.detect_lang("Dune.2021.1080p.BluRay.x264.mkv") == "orig"


def test_episode():
    assert src.detect_episode("Dom.draku.S02E05.1080p.mkv") == (2, 5)
    assert src.detect_episode("Dom draku 2x05 CZ.mkv") == (2, 5)
    assert src.detect_episode("Film 1080x720.mkv") is None or src.detect_episode("Film 1080x720.mkv") != (10, 80)


def test_title_match():
    assert src.title_matches("Pán prsteňov - Spoločenstvo prsteňa 2001 CZ.mkv",
                             ["Pán prsteňov: Spoločenstvo prsteňa"])
    assert src.title_matches("Pan.prstenu.Spolecenstvo.prstenu.2001.mkv",
                             ["Pán prstenů: Společenstvo prstenu", "Pan prstenu Spolecenstvo prstenu"])
    assert not src.title_matches("Duna Part Two 2024.mkv", ["Matrix"])


def _f(ident, name, size=2 * 1024 ** 3, pos=0):
    return {"ident": ident, "name": name, "type": name.rsplit(".", 1)[-1], "size": size,
            "positive": pos, "negative": 0, "password": False}


def test_select_movie_order_and_filters():
    files = [
        _f("a", "Duna (2021) 2160p CZ dabing.mkv", 60 * 1024 ** 3),
        _f("b", "Duna (2021) 1080p CZ dabing.mkv"),
        _f("c", "Duna 2021 1080p EN.mkv"),
        _f("d", "Duna 2021 720p CZ titulky.mkv"),
        _f("e", "Duna 1984 1080p CZ dabing.mkv"),          # iný rok, vyradiť
        _f("f", "Duna 2021 sample.mkv", 60 * 1024 ** 2),    # sample, vyradiť
        _f("b", "Duna (2021) 1080p CZ dabing.mkv"),         # duplicita
        _f("g", "Duna 2021 CZ.srt", 10000),                 # nie video
    ]
    out = src.select_sources(files, ["Duna", "Dune"], year=2021)
    assert [g["ident"] for g in out] == ["b", "a", "d", "c"]
    hidden = src.select_sources(files, ["Duna"], year=2021, quality_mode=2)
    assert "a" not in [g["ident"] for g in hidden]
    first4k = src.select_sources(files, ["Duna"], year=2021, quality_mode=1)
    assert first4k[0]["ident"] == "a"


def test_select_episode():
    files = [
        _f("x", "Dom draku S02E05 CZ 1080p.mkv"),
        _f("y", "Dom draku S02E06 CZ 1080p.mkv"),
        _f("z", "Dom draku 2x05 720p.mkv"),
    ]
    out = src.select_sources(files, ["Dom draku"], season=2, episode=5)
    assert [g["ident"] for g in out] == ["x", "z"]
    like = src.best_like(out, quality=720, lang="orig")
    assert like["ident"] == "z"


def test_queries():
    q = src.search_queries(["Dom draku", "House of the Dragon"], 2, 5)
    assert q == ["dom draku S02E05", "dom draku 2x05", "house of the dragon S02E05",
                 "house of the dragon 2x05"]
    assert src.search_queries(["Duna", "Duna", "Dune"]) == ["duna", "dune"]


def test_label():
    g = src.analyse(_f("a", "Duna.2021.2160p.HDR.HEVC.CZ.dabing.mkv", 3 * 1024 ** 3))
    assert src.label(g) == "4K  ·  CZ/SK dabing  ·  HDR  ·  HEVC  ·  3.0 GB"


# ---------------------------------------------------------------- Webshare
class _Resp(object):
    def __init__(self, body, status=200):
        self.content = body.encode("utf-8")
        self.status_code = status

    def json(self):
        import json
        return json.loads(self.content)


class _FakeWS(object):
    def __init__(self):
        self.calls = []

    def post(self, url, data=None, headers=None, timeout=None):
        self.calls.append((url, data))
        if url.endswith("/salt/"):
            return _Resp("<response><status>OK</status><salt>abcdefgh</salt></response>")
        if url.endswith("/login/"):
            return _Resp("<response><status>OK</status><token>TOKEN1</token></response>")
        if url.endswith("/search/"):
            return _Resp("<response><status>OK</status><total>1</total><file><ident>id1</ident>"
                         "<name>Duna 2021 1080p.mkv</name><type>mkv</type><size>123</size>"
                         "<positive_votes>3</positive_votes><negative_votes>1</negative_votes>"
                         "<password>0</password></file></response>")
        if url.endswith("/file_link/"):
            return _Resp("<response><status>FATAL</status><code>FILE_LINK_FATAL_1</code>"
                         "<message>File not found.</message></response>")
        if url.endswith("/user_data/"):
            return _Resp("<response><status>OK</status><username>u</username><vip>1</vip>"
                         "<vip_days>12</vip_days><vip_until>2027-01-01</vip_until></response>")
        return _Resp("", 500)


def test_webshare_login_and_search():
    fake = _FakeWS()
    ws = wsmod.Webshare(session=fake)
    assert ws.login("user", "heslo123") == "TOKEN1"
    login_data = fake.calls[1][1]
    assert login_data["password"] == wsmod.hash_password("heslo123", "abcdefgh")
    assert "wst" not in login_data
    files = ws.search("duna")
    assert files[0]["ident"] == "id1" and files[0]["positive"] == 3
    assert fake.calls[-1][1]["wst"] == "TOKEN1"
    assert ws.user_data()["vip"] is True
    try:
        ws.file_link("id1")
        assert False
    except wsmod.WebshareError as exc:
        assert exc.code == "FILE_LINK_FATAL_1"


# ---------------------------------------------------------------- DB
def test_db_progress_and_favourites():
    with tempfile.TemporaryDirectory() as d:
        db = DB(os.path.join(d, "x", "t.db"))
        db.cache_set("k", {"a": 1}, 100)
        assert db.cache_get("k") == {"a": 1}
        assert db.save_progress("movie", 1, None, None, 300, 6000, {"title": "A"}) == 0
        assert len(db.in_progress()) == 1
        assert db.save_progress("movie", 1, None, None, 5900, 6000, {"title": "A"}) == 1
        assert db.in_progress() == []
        assert db.get_progress(item_key("movie", 1))["watched"] == 1
        db.add_favourite("tv", 5, {"title": "S"})
        assert db.is_favourite("tv", 5) and db.favourite_keys() == {"tv:5"}
        db.add_filter("Moje", "movie", {"with_genres": "18"})
        assert db.filters()[0]["name"] == "Moje"
        for i in range(25):
            db.add_search("q%d" % i, "movie")
        assert len(db.searches("movie")) <= 20
        db.close()


# ---------------------------------------------------------------- TMDB
class _FakeTMDB(object):
    def __init__(self):
        self.calls = 0

    def get(self, url, params=None, timeout=None):
        self.calls += 1
        lang = params.get("language")
        if url.endswith("discover/movie"):
            if lang == "sk-SK":
                return _Resp('{"page":1,"total_pages":3,"results":[{"id":1,"title":"Dune","overview":""},'
                             '{"id":2,"title":"Matrix","overview":"SK popis"}]}')
            return _Resp('{"page":1,"total_pages":3,"results":[{"id":1,"title":"Duna","overview":"CZ popis"},'
                         '{"id":2,"title":"Matrix","overview":"CZ"}]}')
        return _Resp("{}", 404)


def test_tmdb_page_fallback_and_cache():
    with tempfile.TemporaryDirectory() as d:
        db = DB(os.path.join(d, "t.db"))
        fake = _FakeTMDB()
        tm = TMDB("key", db, session=fake)
        res, total = tm.discover("movie", {"with_genres": "18"})
        assert total == 3
        assert res[0]["overview"] == "CZ popis" and res[0]["title"] == "Duna"
        assert res[1]["overview"] == "SK popis" and res[1]["title"] == "Matrix"
        n = fake.calls
        tm.discover("movie", {"with_genres": "18"})
        assert fake.calls == n  # z cache
        db.close()


def test_translations():
    data = {"title": "Dune", "overview": "", "translations": {"translations": [
        {"iso_639_1": "cs", "data": {"title": "Duna", "overview": "CZ"}},
        {"iso_639_1": "en", "data": {"title": "Dune", "overview": "EN"}}]}}
    _apply_translations(data, "movie")
    assert data["title"] == "Duna" and data["overview"] == "CZ" and data["_title_en"] == "Dune"
