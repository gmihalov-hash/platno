# -*- coding: utf-8 -*-
"""Klient TMDB API v3 s cache v SQLite.

Jazyk: sk-SK, chýbajúce popisy sa doplnia z cs-CZ a potom z en-US.
"""
import json

import requests

from .neterr import reason

API = "https://api.themoviedb.org/3/"
IMG = "https://image.tmdb.org/t/p/"
TIMEOUT = 15

LANGS = ("sk-SK", "cs-CZ", "en-US")

TTL_LIST = 6 * 3600
TTL_DETAIL = 7 * 24 * 3600
TTL_STATIC = 30 * 24 * 3600


class TMDBError(Exception):
    pass


def image(path, size):
    return (IMG + size + path) if path else ""


class TMDB(object):
    def __init__(self, api_key, db=None, ttl_hours=None, session=None):
        if not api_key:
            raise TMDBError("Chýba TMDB API kľúč")
        self.key = api_key
        self.db = db
        self.http = session or requests.Session()
        self.ttl_scale = (ttl_hours / 6.0) if ttl_hours else 1.0

    # nízka úroveň -------------------------------------------------------------
    def get(self, path, params=None, ttl=TTL_LIST, lang=LANGS[0]):
        params = dict(params or {})
        if lang:
            params["language"] = lang
        ckey = "tmdb:" + path + "?" + json.dumps(params, sort_keys=True)
        if self.db is not None:
            hit = self.db.cache_get(ckey)
            if hit is not None:
                return hit
        query = dict(params)
        query["api_key"] = self.key
        try:
            resp = self.http.get(API + path, params=query, timeout=TIMEOUT)
        except requests.RequestException as exc:
            raise TMDBError("TMDB nie je dostupné (%s)" % reason(exc))
        if resp.status_code == 401:
            raise TMDBError("Neplatný TMDB API kľúč")
        if resp.status_code == 404:
            raise TMDBError("Titul sa na TMDB nenašiel")
        if resp.status_code != 200:
            raise TMDBError("TMDB vrátilo HTTP %s" % resp.status_code)
        try:
            data = resp.json()
        except ValueError:
            raise TMDBError("Neplatná odpoveď TMDB")
        if self.db is not None:
            self.db.cache_set(ckey, data, int(ttl * self.ttl_scale))
        return data

    # zoznamy -------------------------------------------------------------------
    def page(self, path, params=None, page=1, ttl=TTL_LIST):
        """Stránka zoznamu v slovenčine, prázdne popisy doplnené z češtiny."""
        params = dict(params or {})
        params["page"] = page
        data = self.get(path, params, ttl)
        results = data.get("results", [])
        if any(not r.get("overview") for r in results if r.get("media_type") != "person"):
            try:
                cs = self.get(path, params, ttl, lang=LANGS[1])
                cs_map = {(r.get("media_type"), r.get("id")): r for r in cs.get("results", [])}
                for r in results:
                    if not r.get("overview"):
                        alt = cs_map.get((r.get("media_type"), r.get("id")))
                        if alt and alt.get("overview"):
                            # bez slovenského prekladu je aj názov len anglický, vezmi český
                            r["overview"] = alt["overview"]
                            for k in ("title", "name"):
                                if alt.get(k):
                                    r[k] = alt[k]
            except TMDBError:
                pass
        return results, min(data.get("total_pages", 1), 500)

    def discover(self, media, params, page=1):
        return self.page("discover/%s" % media, params, page)

    def trending(self, media, window="week", page=1):
        return self.page("trending/%s/%s" % (media, window), None, page)

    def popular(self, media, page=1):
        return self.page("%s/popular" % media, None, page)

    def top_rated(self, media, page=1):
        return self.page("%s/top_rated" % media, None, page)

    def recommendations(self, media, tmdb_id, page=1):
        return self.page("%s/%s/recommendations" % (media, tmdb_id), None, page, TTL_DETAIL)

    def search(self, media, query, page=1):
        return self.page("search/%s" % media, {"query": query, "include_adult": "false"}, page)

    def genres(self, media):
        data = self.get("genre/%s/list" % media, None, TTL_STATIC)
        return data.get("genres", [])

    def search_company(self, name):
        data = self.get("search/company", {"query": name}, TTL_STATIC, lang=None)
        return data.get("results", [])

    def person_credits(self, person_id):
        data = self.get("person/%s/combined_credits" % person_id, None, TTL_DETAIL)
        seen = set()
        items = []
        for r in data.get("cast", []) + data.get("crew", []):
            k = (r.get("media_type"), r.get("id"))
            if k in seen or r.get("media_type") not in ("movie", "tv"):
                continue
            seen.add(k)
            items.append(r)
        items.sort(key=lambda r: r.get("popularity") or 0, reverse=True)
        return items

    # detail -----------------------------------------------------------------------
    def details(self, media, tmdb_id):
        extra = "translations,credits,external_ids"
        data = self.get("%s/%s" % (media, tmdb_id), {"append_to_response": extra}, TTL_DETAIL)
        _apply_translations(data, media)
        return data

    def season(self, tv_id, season_no):
        data = self.get("tv/%s/season/%s" % (tv_id, season_no), None, TTL_DETAIL)
        missing = [e for e in data.get("episodes", []) if not e.get("overview")]
        if missing:
            for lang in LANGS[1:]:
                try:
                    alt = self.get("tv/%s/season/%s" % (tv_id, season_no), None, TTL_DETAIL, lang=lang)
                except TMDBError:
                    continue
                amap = {e["id"]: e for e in alt.get("episodes", [])}
                for e in data.get("episodes", []):
                    a = amap.get(e["id"])
                    if a and not e.get("overview") and a.get("overview"):
                        e["overview"] = a["overview"]
                if all(e.get("overview") for e in data.get("episodes", [])):
                    break
        return data

    def titles_for_search(self, media, tmdb_id):
        """Všetky použiteľné názvy (sk, cs, en, originál) na hľadanie na Webshare."""
        d = self.details(media, tmdb_id)
        names = [d.get("title") or d.get("name"),
                 d.get("_title_cs"), d.get("_title_en"),
                 d.get("original_title") or d.get("original_name")]
        out = []
        for n in names:
            if n and n not in out:
                out.append(n)
        return out, d


def _apply_translations(data, media):
    """Doplní popis zo sk → cs → en a uloží české a anglické názvy."""
    trans = {}
    for t in (data.get("translations") or {}).get("translations", []):
        trans[t.get("iso_639_1")] = t.get("data") or {}
    title_key = "title" if media == "movie" else "name"
    for code, field in (("cs", "_title_cs"), ("en", "_title_en")):
        val = (trans.get(code) or {}).get(title_key)
        if val:
            data[field] = val
    if not data.get("overview"):
        for code in ("sk", "cs", "en"):
            ov = (trans.get(code) or {}).get("overview")
            if ov:
                data["overview"] = ov
                break
    sk_title = (trans.get("sk") or {}).get(title_key)
    if sk_title:
        data[title_key] = sk_title
    elif data.get("_title_cs"):
        data[title_key] = data["_title_cs"]
