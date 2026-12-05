# -*- coding: utf-8 -*-
"""Spoločné pomôcky pre Kodi časť doplnku."""
import json
import os
import sys
from urllib.parse import urlencode, parse_qsl

import xbmc
import xbmcaddon
import xbmcgui
import xbmcvfs

ADDON = xbmcaddon.Addon()
ADDON_ID = ADDON.getAddonInfo("id")
NAME = ADDON.getAddonInfo("name")
ICON = ADDON.getAddonInfo("icon")
FANART = ADDON.getAddonInfo("fanart")
PROFILE = xbmcvfs.translatePath(ADDON.getAddonInfo("profile"))
HOME = xbmcgui.Window(10000)
NOW_PROP = "platno.now"


def build_url(**kwargs):
    clean = {}
    for k, v in kwargs.items():
        if v is None:
            continue
        if isinstance(v, (dict, list)):
            v = json.dumps(v, separators=(",", ":"))
        clean[k] = v
    return "plugin://%s/?%s" % (ADDON_ID, urlencode(clean))


def parse_args(argv=None):
    argv = argv or sys.argv
    query = argv[2][1:] if len(argv) > 2 and argv[2].startswith("?") else ""
    return dict(parse_qsl(query))


def addon():
    # nová inštancia číta aktuálne nastavenia (dôležité v službe)
    return xbmcaddon.Addon(ADDON_ID)


def s_str(key):
    return addon().getSettingString(key)


def s_int(key, default=0):
    try:
        return addon().getSettingInt(key)
    except Exception:
        return default


def s_bool(key, default=False):
    try:
        return addon().getSettingBool(key)
    except Exception:
        return default


def set_str(key, value):
    addon().setSettingString(key, value)


def log(msg, level=xbmc.LOGINFO):
    xbmc.log("[%s] %s" % (ADDON_ID, msg), level)


def notify(msg, heading=None, ms=4000, icon=None):
    xbmcgui.Dialog().notification(heading or NAME, msg, icon or ICON, ms)


def error(msg):
    log(msg, xbmc.LOGERROR)
    xbmcgui.Dialog().ok(NAME, msg)


_DB = None


def get_db():
    global _DB
    if _DB is None:
        from .db import DB
        _DB = DB(os.path.join(PROFILE, "platno.db"))
    return _DB


def tmdb_key():
    own = s_str("tmdb_api_key").strip()
    if own:
        return own
    try:
        from .tmdb_key import TMDB_API_KEY
        return TMDB_API_KEY
    except ImportError:
        return ""


def get_tmdb():
    from .tmdb import TMDB
    return TMDB(tmdb_key(), get_db(), ttl_hours=max(1, s_int("cache_hours", 6)))


def get_webshare():
    from .webshare import Webshare
    return Webshare(token=s_str("ws_token"))


def fmt_time(seconds):
    seconds = int(seconds or 0)
    h, rest = divmod(seconds, 3600)
    m, s = divmod(rest, 60)
    return "%d:%02d:%02d" % (h, m, s) if h else "%d:%02d" % (m, s)
