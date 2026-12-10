# -*- coding: utf-8 -*-
"""CZtor cez osobný odkaz na doplnok pre Stremio a Nuvio (vytvorí sa v účte na cztor.com).

Používa štandardný protokol doplnkov Stremio:
  <základ>/stream/movie/<imdb>.json
  <základ>/stream/series/<imdb>:<séria>:<epizóda>.json
kde <základ> je osobný odkaz bez /manifest.json.

Bez závislosti na Kodi, aby sa dal testovať mimo neho.
"""
import re
from urllib.parse import quote, urlsplit

import requests

from .neterr import reason

TIMEOUT = 20
HEADERS = {"User-Agent": "Platno/Kodi", "Accept": "application/json"}


class CZtorError(Exception):
    pass


def normalize_url(url):
    """Z osobného odkazu urobí základnú adresu doplnku. Prijme aj stremio:// odkaz."""
    url = (url or "").strip()
    if url.startswith("stremio://"):
        url = "https://" + url[len("stremio://"):]
    parts = urlsplit(url)
    if parts.scheme not in ("http", "https") or not parts.netloc:
        raise CZtorError("Odkaz CZtor musí začínať https:// a končiť /manifest.json")
    url = url.split("#", 1)[0].split("?", 1)[0].rstrip("/")
    if url.endswith("/manifest.json"):
        url = url[:-len("/manifest.json")]
    return url


def play_url(stream):
    """Adresa pre Kodi, s hlavičkami z behaviorHints.proxyHeaders v tvare url|Hlavička=hodnota."""
    url = stream.get("url") or ""
    headers = ((stream.get("behaviorHints") or {}).get("proxyHeaders") or {}).get("request") or {}
    if headers:
        url += "|" + "&".join("%s=%s" % (k, quote(str(v), safe="")) for k, v in headers.items())
    return url


class CZtor(object):
    def __init__(self, url, session=None):
        self.base = normalize_url(url)
        self.http = session or requests.Session()

    def _get(self, path):
        try:
            resp = self.http.get(self.base + path, headers=HEADERS, timeout=TIMEOUT)
        except requests.RequestException as exc:
            raise CZtorError("CZtor nie je dostupný (%s)" % reason(exc))
        if resp.status_code == 429:
            raise CZtorError("CZtor obmedzil počet požiadaviek, skús to o chvíľu")
        if resp.status_code in (401, 403):
            raise CZtorError("CZtor odkaz je neplatný alebo zrušený, vytvor nový v účte")
        if resp.status_code == 404:
            return {}
        if resp.status_code != 200:
            raise CZtorError("CZtor vrátil HTTP %s" % resp.status_code)
        try:
            return resp.json()
        except ValueError:
            raise CZtorError("Neplatná odpoveď CZtor")

    def manifest(self):
        data = self._get("/manifest.json")
        if not isinstance(data, dict) or not data.get("id"):
            raise CZtorError("Odkaz nevedie na doplnok pre Stremio")
        return data

    def streams(self, imdb_id, season=None, episode=None):
        """Zoznam streamov (slovníky podľa protokolu Stremio), len tie s priamou adresou."""
        if not imdb_id or not re.match(r"^tt\d+$", imdb_id):
            return []
        if season is None:
            path = "/stream/movie/%s.json" % imdb_id
        else:
            path = "/stream/series/%s:%d:%d.json" % (imdb_id, season, episode)
        data = self._get(path)
        out = []
        for s in (data or {}).get("streams") or []:
            if isinstance(s, dict) and str(s.get("url", "")).startswith(("http://", "https://")):
                out.append(s)
        return out
