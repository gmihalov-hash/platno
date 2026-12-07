# -*- coding: utf-8 -*-
"""Falošné TMDB a Webshare. Testy nikdy nevolajú skutočné servery."""
import json
import re
import unicodedata
from xml.sax.saxutils import escape

import requests

TODAY_FUTURE = "2999-01-01"


class Resp(object):
    def __init__(self, status, body):
        self.status_code = status
        self.content = body.encode("utf-8") if isinstance(body, str) else body

    def json(self):
        return json.loads(self.content)


def _norm(t):
    t = unicodedata.normalize("NFKD", t or "")
    t = "".join(c for c in t if not unicodedata.combining(c)).lower()
    return re.sub(r"[^a-z0-9]+", " ", t).split()


def _movie(mid, title, orig, date, overview="Popis.", pop=10.0):
    return {"id": mid, "title": title, "original_title": orig, "release_date": date,
            "overview": overview, "poster_path": "/p%d.jpg" % mid, "backdrop_path": "/b%d.jpg" % mid,
            "vote_average": 7.5, "vote_count": 1000, "genre_ids": [878], "popularity": pop}


def _show(sid, name, orig, date, pop=10.0):
    return {"id": sid, "name": name, "original_name": orig, "first_air_date": date,
            "overview": "Popis seriálu.", "poster_path": "/p%d.jpg" % sid,
            "backdrop_path": "/b%d.jpg" % sid, "vote_average": 8.0, "vote_count": 500,
            "genre_ids": [18], "popularity": pop}


MOVIES = {
    438631: dict(_movie(438631, "Duna", "Dune", "2021-09-15", pop=50), imdb_id="tt1160419"),
    157336: _movie(157336, "Interstellar", "Interstellar", "2014-11-05", pop=40),
    17431: _movie(17431, "Pelíšky", "Pelíšky", "1999-04-08", pop=5),
}
SHOWS = {94997: dict(_show(94997, "Rod draka", "House of the Dragon", "2022-08-21", pop=30),
                    external_ids={"imdb_id": "tt11198330"})}
CZTOR_BASE = "https://cztor.test/s/OSOBNYKLUC"


def _episodes(season, count, future_from=None):
    eps = []
    for n in range(1, count + 1):
        future = future_from is not None and n >= future_from
        eps.append({"id": season * 100 + n, "name": "Epizóda %d" % n, "overview": "Dej %d." % n,
                    "season_number": season, "episode_number": n, "still_path": "/s%d.jpg" % n,
                    "air_date": TODAY_FUTURE if future else "2024-06-%02d" % n, "runtime": 60,
                    "vote_average": 8.1, "vote_count": 10})
    return eps


SEASONS = {(94997, 1): _episodes(1, 10), (94997, 2): _episodes(2, 8, future_from=8)}


class FakeNet(object):
    """Jedna inštancia nahrádza requests.Session pre TMDB aj Webshare."""

    def __init__(self):
        self.offline = False
        self.tmdb_calls = []
        self.ws_calls = []
        self.tmdb_status = None          # vynútený HTTP stav TMDB (napr. 401)
        self.ws_files = []               # katalóg súborov na Webshare
        self.ws_users = {"gabriel": "heslo"}
        self.ws_tokens = {}
        self.ws_vip = True
        self.ws_salt = "abcdefgh"
        self.ws_fail_queries = set()
        self.cz_calls = []
        self.cz_status = 200
        self.cz_streams = {}             # cesta (napr. "movie/tt1160419") -> zoznam streamov

    # ------------------------------------------------------------------ TMDB
    def get(self, url, params=None, timeout=None, headers=None):
        if self.offline:
            raise requests.ConnectionError("offline")
        if url.startswith(CZTOR_BASE):
            return self._cztor(url[len(CZTOR_BASE):])
        if url.startswith("https://cztor.test/"):
            return Resp(403, "{}")
        path = url.split("/3/", 1)[1]
        self.tmdb_calls.append((path, dict(params or {})))
        if self.tmdb_status:
            return Resp(self.tmdb_status, "{}")
        params = params or {}
        page = int(params.get("page", 1))

        def lst(results, total=3):
            return Resp(200, json.dumps({"page": page, "total_pages": total, "results": results}))

        m = re.match(r"^(movie|tv)/(\d+)$", path)
        if m:
            media, mid = m.group(1), int(m.group(2))
            src = MOVIES if media == "movie" else SHOWS
            if mid not in src:
                return Resp(404, "{}")
            d = dict(src[mid])
            key = "title" if media == "movie" else "name"
            d["translations"] = {"translations": [
                {"iso_639_1": "sk", "data": {key: d[key], "overview": d["overview"]}},
                {"iso_639_1": "cs", "data": {key: d[key], "overview": "CZ popis"}},
                {"iso_639_1": "en", "data": {key: d.get("original_" + key), "overview": "EN"}}]}
            if media == "tv":
                d["seasons"] = [
                    {"season_number": 0, "episode_count": 2, "name": "Špeciály"},
                    {"season_number": 1, "episode_count": 10, "name": "Séria 1", "air_date": "2022-08-21"},
                    {"season_number": 2, "episode_count": 8, "name": "Séria 2", "air_date": "2024-06-16"}]
            return Resp(200, json.dumps(d))
        m = re.match(r"^tv/(\d+)/season/(\d+)$", path)
        if m:
            eps = SEASONS.get((int(m.group(1)), int(m.group(2))))
            if eps is None:
                return Resp(404, "{}")
            return Resp(200, json.dumps({"episodes": eps}))
        if re.match(r"^genre/(movie|tv)/list$", path):
            return Resp(200, json.dumps({"genres": [{"id": 878, "name": "sci-fi"},
                                                    {"id": 18, "name": "dráma"}]}))
        if path == "search/company":
            return Resp(200, json.dumps({"results": [{"id": 420, "name": params.get("query")}]}))
        if path == "search/person":
            return lst([{"id": 1190668, "name": "Timothée Chalamet", "profile_path": "/t.jpg",
                         "known_for": [{"title": "Duna"}]}], 1)
        if path.startswith("person/"):
            cast = [dict(MOVIES[438631], media_type="movie"), dict(SHOWS[94997], media_type="tv"),
                    dict(MOVIES[438631], media_type="movie")]
            return Resp(200, json.dumps({"cast": cast, "crew": []}))
        if path.startswith("search/"):
            media = path.split("/")[1]
            q = _norm(params.get("query"))
            pool = MOVIES if media == "movie" else SHOWS
            key = "title" if media == "movie" else "name"
            res = [v for v in pool.values() if all(w in _norm(v[key]) for w in q)]
            return lst(res, 1)
        if path.startswith("trending/") or path.endswith(("/popular", "/top_rated", "/recommendations")) \
                or path.startswith("discover/"):
            media = "tv" if "/tv" in "/" + path or path.startswith("tv/") else "movie"
            pool = list((SHOWS if media == "tv" else MOVIES).values())
            if path.startswith("trending/"):
                pool = [dict(r, media_type=media) for r in pool]
            return lst(pool, 3)
        return Resp(404, "{}")

    # ------------------------------------------------------------------ Webshare
    def post(self, url, data=None, headers=None, timeout=None):
        if self.offline:
            raise requests.ConnectionError("offline")
        method = url.rstrip("/").rsplit("/", 1)[1]
        data = dict(data or {})
        self.ws_calls.append((method, data))

        def ok(body=""):
            return Resp(200, "<response><status>OK</status>%s</response>" % body)

        def fail(code, msg):
            return Resp(200, "<response><status>FATAL</status><code>%s</code><message>%s</message>"
                             "</response>" % (code, msg))

        if method == "salt":
            if data.get("username_or_email") not in self.ws_users:
                return fail("SALT_FATAL_1", "User not found.")
            return ok("<salt>%s</salt>" % self.ws_salt)
        if method == "login":
            from resources.lib.webshare import hash_password
            user = data.get("username_or_email")
            pwd = self.ws_users.get(user)
            if pwd is None or data.get("password") != hash_password(pwd, self.ws_salt):
                return fail("LOGIN_FATAL_1", "Bad username or password.")
            token = "TOK-%s-%d" % (user, len(self.ws_tokens) + 1)
            self.ws_tokens[token] = user
            return ok("<token>%s</token>" % token)
        if method == "logout":
            self.ws_tokens.pop(data.get("wst"), None)
            return ok()
        if method == "user_data":
            user = self.ws_tokens.get(data.get("wst"))
            if not user:
                return fail("GET_USER_DATA_FATAL_1", "Access denied.")
            return ok("<username>%s</username><vip>%d</vip><vip_days>12</vip_days>"
                      "<vip_until>2027-01-01</vip_until>" % (user, 1 if self.ws_vip else 0))
        if method == "search":
            q = data.get("what", "")
            if q in self.ws_fail_queries:
                return fail("SEARCH_FATAL_1", "Search failed.")
            words = _norm(q)
            hits = [f for f in self.ws_files if all(w in _norm(f["name"]) for w in words)]
            body = "<total>%d</total>" % len(hits)
            for f in hits:
                body += ("<file><ident>%s</ident><name>%s</name><type>%s</type><img></img>"
                         "<size>%d</size><positive_votes>%d</positive_votes>"
                         "<negative_votes>0</negative_votes><password>%d</password></file>"
                         % (f["ident"], escape(f["name"]), f["name"].rsplit(".", 1)[-1],
                            f.get("size", 2 * 1024 ** 3), f.get("pos", 0), 1 if f.get("password") else 0))
            return ok(body)
        if method == "file_link":
            if data.get("wst") not in self.ws_tokens:
                return fail("FILE_LINK_FATAL_1", "File temporarily unavailable.")
            if not any(f["ident"] == data.get("ident") for f in self.ws_files):
                return fail("FILE_LINK_FATAL_1", "File not found.")
            return ok("<link>https://free.example/%s.mkv</link>" % data["ident"])
        return Resp(404, "")

    def _cztor(self, path):
        self.cz_calls.append(path)
        if self.cz_status != 200:
            return Resp(self.cz_status, "{}")
        if path == "/manifest.json":
            return Resp(200, json.dumps({"id": "com.cztor.stremio", "name": "CZtor", "version": "2.1.0",
                                         "resources": ["stream"], "types": ["movie", "series"]}))
        m = re.match(r"^/stream/(movie|series)/([^/]+)\.json$", path)
        if not m:
            return Resp(404, "{}")
        key = "%s/%s" % (m.group(1), m.group(2))
        return Resp(200, json.dumps({"streams": self.cz_streams.get(key, [])}))

    def add_cztor(self, key, *entries):
        """entries: (meno súboru, veľkosť v GB)."""
        lst = self.cz_streams.setdefault(key, [])
        for name, gb in entries:
            n = len(lst) + 1
            lst.append({"name": "CZtor\n1080p", "title": name,
                        "url": "https://cdn.cztor.test/%s/%d.mkv" % (key.replace("/", "_"), n),
                        "behaviorHints": {"filename": name, "videoSize": int(gb * 1024 ** 3),
                                          "proxyHeaders": {"request": {"Referer": "https://cztor.com/"}}}})
        return lst

    def add_files(self, *names, **kw):
        for n in names:
            self.ws_files.append({"ident": "id%d" % (len(self.ws_files) + 1), "name": n,
                                  "size": kw.get("size", 2 * 1024 ** 3)})

    def calls(self, method):
        return [d for m, d in self.ws_calls if m == method]
