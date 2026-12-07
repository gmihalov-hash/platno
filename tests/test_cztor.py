# -*- coding: utf-8 -*-
import json

import pytest

from resources.lib import cztor
from resources.lib import sources as src


class _R(object):
    def __init__(self, status, body):
        self.status_code, self._b = status, body

    def json(self):
        return json.loads(self._b)


class _S(object):
    def __init__(self, status=200, body="{}"):
        self.status, self.body, self.urls = status, body, []

    def get(self, url, headers=None, timeout=None):
        self.urls.append(url)
        return _R(self.status, self.body)


@pytest.mark.parametrize("raw", [
    "https://cztor.com/stremio/abc123/manifest.json",
    "https://cztor.com/stremio/abc123/manifest.json?x=1",
    "  https://cztor.com/stremio/abc123/  ",
    "stremio://cztor.com/stremio/abc123/manifest.json",
])
def test_normalize(raw):
    assert cztor.normalize_url(raw) == "https://cztor.com/stremio/abc123"


@pytest.mark.parametrize("raw", ["", "cztor.com/abc", "ftp://x/manifest.json", "javascript:alert(1)"])
def test_normalize_rejects(raw):
    with pytest.raises(cztor.CZtorError):
        cztor.normalize_url(raw)


def test_streams_paths_and_filter():
    body = json.dumps({"streams": [
        {"url": "https://cdn/a.mkv", "title": "A"},
        {"infoHash": "abc", "title": "torrent"},
        {"externalUrl": "https://web", "title": "web"},
        {"url": "magnet:?xt=urn", "title": "m"}]})
    s = _S(body=body)
    c = cztor.CZtor("https://cz.test/k/manifest.json", session=s)
    assert [x["title"] for x in c.streams("tt1160419")] == ["A"]
    c.streams("tt11198330", 2, 5)
    assert s.urls == ["https://cz.test/k/stream/movie/tt1160419.json",
                      "https://cz.test/k/stream/series/tt11198330:2:5.json"]
    assert c.streams(None) == [] and c.streams("12345") == []


@pytest.mark.parametrize("status,part", [(403, "neplatný"), (401, "neplatný"), (429, "počet"), (500, "HTTP 500")])
def test_errors(status, part):
    c = cztor.CZtor("https://cz.test/k", session=_S(status=status))
    with pytest.raises(cztor.CZtorError) as e:
        c.streams("tt1")
    assert part in str(e.value)


def test_404_is_empty():
    assert cztor.CZtor("https://cz.test/k", session=_S(status=404)).streams("tt1") == []


def test_play_url_headers():
    st = {"url": "https://cdn/a.mkv",
          "behaviorHints": {"proxyHeaders": {"request": {"Referer": "https://cztor.com/", "X-T": "a b"}}}}
    assert cztor.play_url(st) == "https://cdn/a.mkv|Referer=https%3A%2F%2Fcztor.com%2F&X-T=a%20b"
    assert cztor.play_url({"url": "https://cdn/b.mkv"}) == "https://cdn/b.mkv"


def test_from_stremio_and_merge():
    cz = src.from_stremio({"name": "CZtor", "title": "Duna (2021)\nSK dabing · 2160p · 5,5 GB",
                           "url": "https://cdn/x.mkv"})
    assert cz["provider"] == "cztor" and cz["quality"] == 2160 and cz["lang"] == "sk_dub"
    assert cz["size"] == int(5.5 * 1024 ** 3) and cz["strong"]
    ws = src.analyse({"ident": "w", "name": "Duna 2021 1080p CZ dabing.mkv", "size": 2 * 1024 ** 3,
                      "positive": 0, "negative": 0})
    merged = src.merge_sources([[ws], [cz]], quality_mode=0)
    assert [g["provider"] for g in merged] == ["ws", "cztor"]          # CZ pred SK
    assert src.label(merged[1], with_provider=True).startswith("CZtor  ·  4K  ·  SK dabing")
    assert src.merge_sources([[ws], [cz]], quality_mode=2) == [ws]
