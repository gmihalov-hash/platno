# -*- coding: utf-8 -*-
"""SQLite: cache odpovedí TMDB, rozpozerané, história, obľúbené a uložené filtre."""
import json
import os
import sqlite3
import time

_SCHEMA = """
CREATE TABLE IF NOT EXISTS cache (key TEXT PRIMARY KEY, expires INTEGER, value TEXT);
CREATE TABLE IF NOT EXISTS progress (
    key TEXT PRIMARY KEY, media TEXT, tmdb INTEGER, season INTEGER, episode INTEGER,
    position REAL, total REAL, watched INTEGER DEFAULT 0, updated INTEGER, meta TEXT);
CREATE TABLE IF NOT EXISTS nextup (
    tmdb INTEGER PRIMARY KEY, season INTEGER, episode INTEGER, updated INTEGER, meta TEXT);
CREATE TABLE IF NOT EXISTS favourites (
    key TEXT PRIMARY KEY, media TEXT, tmdb INTEGER, added INTEGER, meta TEXT);
CREATE TABLE IF NOT EXISTS filters (
    id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, media TEXT, params TEXT, added INTEGER);
CREATE TABLE IF NOT EXISTS searches (
    query TEXT, media TEXT, added INTEGER, PRIMARY KEY (query, media));
"""


def item_key(media, tmdb, season=None, episode=None):
    if media == "episode":
        return "episode:%s:%s:%s" % (tmdb, season, episode)
    return "%s:%s" % (media, tmdb)


class DB(object):
    def __init__(self, path):
        folder = os.path.dirname(path)
        if folder and not os.path.isdir(folder):
            os.makedirs(folder)
        self.conn = sqlite3.connect(path, timeout=10, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(_SCHEMA)
        self.conn.commit()

    def close(self):
        self.conn.close()

    # cache ---------------------------------------------------------------
    def cache_get(self, key):
        row = self.conn.execute("SELECT value, expires FROM cache WHERE key=?", (key,)).fetchone()
        if row and row["expires"] > time.time():
            return json.loads(row["value"])
        return None

    def cache_set(self, key, value, ttl):
        self.conn.execute("REPLACE INTO cache VALUES (?,?,?)",
                          (key, int(time.time() + ttl), json.dumps(value)))
        self.conn.commit()

    def cache_purge(self, everything=False):
        if everything:
            self.conn.execute("DELETE FROM cache")
        else:
            self.conn.execute("DELETE FROM cache WHERE expires < ?", (int(time.time()),))
        self.conn.commit()
        self.conn.execute("VACUUM")

    # priebeh pozerania ------------------------------------------------------
    def get_progress(self, key):
        row = self.conn.execute("SELECT * FROM progress WHERE key=?", (key,)).fetchone()
        return dict(row) if row else None

    def progress_map(self, keys):
        if not keys:
            return {}
        q = "SELECT * FROM progress WHERE key IN (%s)" % ",".join("?" * len(keys))
        return {r["key"]: dict(r) for r in self.conn.execute(q, list(keys))}

    def save_progress(self, media, tmdb, season, episode, position, total, meta):
        key = item_key(media, tmdb, season, episode)
        watched = 1 if total and position / total >= 0.9 else 0
        old = self.get_progress(key)
        if old and old["watched"] and not watched:
            watched = 1  # už videné ostáva videné, len sa aktualizuje pozícia
        if total and position / total >= 0.9:
            position = 0
        self.conn.execute(
            "REPLACE INTO progress VALUES (?,?,?,?,?,?,?,?,?,?)",
            (key, media, tmdb, season, episode, position, total, watched, int(time.time()),
             json.dumps(meta)))
        self.conn.commit()
        return watched

    def set_watched(self, media, tmdb, season, episode, watched, meta=None):
        key = item_key(media, tmdb, season, episode)
        old = self.get_progress(key)
        if not watched and old is None:
            return   # nevidené a nikdy nepozerané: nie je čo zapísať (prázdna položka v Histórii)
        meta = meta if meta is not None else (json.loads(old["meta"]) if old else {})
        self.conn.execute(
            "REPLACE INTO progress VALUES (?,?,?,?,?,?,?,?,?,?)",
            (key, media, tmdb, season, episode, 0, old["total"] if old else 0,
             1 if watched else 0, int(time.time()), json.dumps(meta)))
        self.conn.commit()

    def in_progress(self, limit=50):
        q = ("SELECT * FROM progress WHERE position > 60 AND watched = 0 "
             "ORDER BY updated DESC LIMIT ?")
        return [dict(r) for r in self.conn.execute(q, (limit,))]

    def history(self, limit=100):
        q = "SELECT * FROM progress ORDER BY updated DESC LIMIT ?"
        return [dict(r) for r in self.conn.execute(q, (limit,))]

    def remove_progress(self, key):
        self.conn.execute("DELETE FROM progress WHERE key=?", (key,))
        self.conn.commit()

    def clear_history(self):
        self.conn.execute("DELETE FROM progress")
        self.conn.execute("DELETE FROM nextup")
        self.conn.commit()

    # ďalšia epizóda ------------------------------------------------------------
    def set_nextup(self, tmdb, season, episode, meta):
        self.conn.execute("REPLACE INTO nextup VALUES (?,?,?,?,?)",
                          (tmdb, season, episode, int(time.time()), json.dumps(meta)))
        self.conn.commit()

    def remove_nextup(self, tmdb):
        self.conn.execute("DELETE FROM nextup WHERE tmdb=?", (tmdb,))
        self.conn.commit()

    def nextup(self, limit=30):
        q = "SELECT * FROM nextup ORDER BY updated DESC LIMIT ?"
        return [dict(r) for r in self.conn.execute(q, (limit,))]

    # obľúbené ------------------------------------------------------------------
    def is_favourite(self, media, tmdb):
        key = item_key(media, tmdb)
        return self.conn.execute("SELECT 1 FROM favourites WHERE key=?", (key,)).fetchone() is not None

    def favourite_keys(self):
        return {r["key"] for r in self.conn.execute("SELECT key FROM favourites")}

    def add_favourite(self, media, tmdb, meta):
        self.conn.execute("REPLACE INTO favourites VALUES (?,?,?,?,?)",
                          (item_key(media, tmdb), media, tmdb, int(time.time()), json.dumps(meta)))
        self.conn.commit()

    def remove_favourite(self, media, tmdb):
        self.conn.execute("DELETE FROM favourites WHERE key=?", (item_key(media, tmdb),))
        self.conn.commit()

    def favourites(self, media=None):
        if media:
            rows = self.conn.execute(
                "SELECT * FROM favourites WHERE media=? ORDER BY added DESC", (media,))
        else:
            rows = self.conn.execute("SELECT * FROM favourites ORDER BY added DESC")
        return [dict(r) for r in rows]

    # uložené filtre ----------------------------------------------------------------
    def add_filter(self, name, media, params):
        self.conn.execute("INSERT INTO filters (name, media, params, added) VALUES (?,?,?,?)",
                          (name, media, json.dumps(params), int(time.time())))
        self.conn.commit()

    def filters(self):
        rows = self.conn.execute("SELECT * FROM filters ORDER BY added DESC")
        return [dict(r) for r in rows]

    def get_filter(self, fid):
        row = self.conn.execute("SELECT * FROM filters WHERE id=?", (fid,)).fetchone()
        return dict(row) if row else None

    def remove_filter(self, fid):
        self.conn.execute("DELETE FROM filters WHERE id=?", (fid,))
        self.conn.commit()

    # história vyhľadávania ------------------------------------------------------
    def add_search(self, query, media):
        self.conn.execute("REPLACE INTO searches VALUES (?,?,?)", (query, media, int(time.time())))
        self.conn.execute("DELETE FROM searches WHERE media=? AND rowid NOT IN (SELECT rowid FROM "
                          "searches WHERE media=? ORDER BY added DESC, rowid DESC LIMIT 20)",
                          (media, media))
        self.conn.commit()

    def searches(self, media):
        rows = self.conn.execute(
            "SELECT query FROM searches WHERE media=? ORDER BY added DESC, rowid DESC", (media,))
        return [r["query"] for r in rows]

    def remove_search(self, query, media):
        self.conn.execute("DELETE FROM searches WHERE query=? AND media=?", (query, media))
        self.conn.commit()
