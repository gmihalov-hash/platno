# -*- coding: utf-8 -*-
import importlib
import socket
import sys
from urllib.parse import urlsplit

import pytest

from . import kodi_stub
from .fakenet import FakeNet

KODI_MODULES = ("resources.lib.kodiutils", "resources.lib.ui", "resources.lib.routes",
                "resources.lib.player", "resources.lib.nextup", "resources.lib.setup_ui", "resources.lib.service", "service")

DEFAULT_SETTINGS = {
    "tmdb_api_key": "testkey", "quality_mode": 0, "big_size_gb": 40, "cache_hours": 6,
    "resume_ask": True, "next_episode": True, "next_countdown": 20,
    "ws_username": "", "ws_token": "",
}


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    """Žiadne spojenie mimo test, aj keby niečo obišlo FakeNet."""
    def refuse(*a, **kw):
        raise AssertionError("Test sa pokúsil o skutočné sieťové spojenie")
    monkeypatch.setattr(socket.socket, "connect", refuse)


def _purge():
    """Odstráni moduly viazané na Kodi, aj ako atribút balíka (from . import x by vrátil starý)."""
    for name in KODI_MODULES:
        sys.modules.pop(name, None)
        parent, _, child = name.rpartition(".")
        pkg = sys.modules.get(parent) if parent else None
        if pkg is not None and hasattr(pkg, child):
            delattr(pkg, child)


class Env(object):
    def __init__(self, kodi, net, routes, mods):
        self.kodi, self.net, self.routes, self.mods = kodi, net, routes, mods

    def run(self, **params):
        """Spustí akciu doplnku tak, ako ju Kodi zavolá cez plugin:// URL."""
        url = self.mods["kodiutils"].build_url(**params)
        return self.open(url)

    def open(self, url):
        query = urlsplit(url).query
        self.kodi.directory = None
        self.kodi.resolved = None
        args = self.mods["kodiutils"].parse_args(["plugin://plugin.video.platno/", "1", "?" + query])
        self.routes.run(args)
        return self.kodi.directory

    def items(self):
        return self.kodi.directory["items"] if self.kodi.directory else []

    def labels(self):
        return [li.label for _, li, _ in self.items()]

    def item(self, label_part):
        for url, li, folder in self.items():
            if label_part in li.label:
                return url, li, folder
        raise AssertionError("Položka '%s' chýba v %s" % (label_part, self.labels()))

    def menu_url(self, li, label):
        for lbl, cmd in li.menu:
            if lbl == label:
                return cmd[cmd.index("(") + 1:cmd.rindex(")")]
        raise AssertionError("Kontextové menu '%s' chýba: %s" % (label, [m[0] for m in li.menu]))

    def login(self):
        self.kodi.answer("input", "gabriel", "heslo")
        self.run(action="login")

    def db(self):
        return self.mods["kodiutils"].get_db()


@pytest.fixture
def env(monkeypatch, tmp_path):
    kodi = kodi_stub.Kodi(str(tmp_path / "profile") + "/")
    kodi.settings.update(DEFAULT_SETTINGS)
    for name, mod in kodi_stub.install(kodi).items():
        monkeypatch.setitem(sys.modules, name, mod)
    monkeypatch.setattr(sys, "argv", ["plugin://plugin.video.platno/", "1", ""])
    _purge()
    net = FakeNet()
    tmdb = importlib.import_module("resources.lib.tmdb")
    ws = importlib.import_module("resources.lib.webshare")
    monkeypatch.setattr(tmdb.requests, "Session", lambda: net)
    monkeypatch.setattr(ws.requests, "Session", lambda: net)
    mods = {"kodiutils": importlib.import_module("resources.lib.kodiutils")}
    routes = importlib.import_module("resources.lib.routes")
    mods["player"] = importlib.import_module("resources.lib.player")
    mods["service"] = importlib.import_module("resources.lib.service")
    e = Env(kodi, net, routes, mods)
    yield e
    db = mods["kodiutils"]._DB
    if db is not None:
        db.close()
    _purge()
