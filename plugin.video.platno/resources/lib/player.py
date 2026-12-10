# -*- coding: utf-8 -*-
"""Nájdenie súboru na Webshare k titulu z TMDB a spustenie prehrávania."""
import json
import time
from concurrent.futures import ThreadPoolExecutor

import xbmcgui
import xbmcplugin

from . import sources as src
from .db import item_key
from .kodiutils import (NAME, HOME, NOW_PROP, get_db, get_tmdb, get_webshare,
                        s_int, s_bool, set_str, s_str, notify, log, fmt_time)
from .tmdb import image, TMDBError
from .ui import episode_meta, meta_from_result, POSTER, FANART_SIZE, STILL
from .webshare import WebshareError, AuthError


def _fail(handle):
    if handle >= 0:
        xbmcplugin.setResolvedUrl(handle, False, xbmcgui.ListItem())


def ensure_login(force=False):
    """Vráti klienta Webshare s platným tokenom, inak ponúkne prihlásenie."""
    ws = get_webshare()
    if ws.token and not force:
        return ws
    if not login_dialog():
        return None
    return get_webshare()


def login_dialog():
    dlg = xbmcgui.Dialog()
    user = s_str("ws_username")
    user = dlg.input("Webshare: používateľ alebo e-mail", user)
    if not user:
        return False
    pwd = dlg.input("Webshare: heslo", option=xbmcgui.ALPHANUM_HIDE_INPUT)
    if not pwd:
        return False
    ws = get_webshare()
    try:
        token = ws.login(user, pwd)
        info = ws.user_data()
    except WebshareError as exc:
        dlg.ok(NAME, "Prihlásenie zlyhalo: %s" % exc)
        return False
    set_str("ws_username", user)
    set_str("ws_token", token)
    if not info["vip"]:
        dlg.ok(NAME, "Účet je prihlásený, ale nemá VIP. Prehrávanie bude pomalé alebo nebude fungovať.")
    else:
        notify("Prihlásené. VIP ešte %d dní." % info["vip_days"])
    return True


WS_CACHE_TTL = 7 * 24 * 3600   # výsledky hľadania na Webshare sa pamätajú 7 dní
WS_EMPTY_TTL = 3600            # prázdne výsledky hodinu


def _search_all(ws, queries, use_cache=False, refresh=False, stats=None):
    """Spustí dotazy paralelne. S use_cache berie a ukladá výsledky do cache;
    refresh cache obíde a uloží čerstvé výsledky. Do stats["cached"] zapíše počet dotazov z cache."""
    db = get_db() if use_cache else None
    files = []
    todo = []
    for q in queries:
        hit = None if (db is None or refresh) else db.cache_get("ws:" + q)
        if hit is None:
            todo.append(q)
        else:
            files.extend(hit)
            if stats is not None:
                stats["cached"] = stats.get("cached", 0) + 1

    def one(q):
        try:
            return q, ws.search(q, limit=100), None
        except WebshareError as exc:
            log("Hľadanie '%s' zlyhalo: %s" % (q, exc))
            return q, [], exc

    if todo:
        with ThreadPoolExecutor(max_workers=min(4, len(todo))) as pool:
            results = list(pool.map(one, todo))
        errors = [err for _, _, err in results if err is not None]
        if errors and len(errors) == len(results) and not files:
            # všetky dotazy zlyhali (výpadok, chyba servera): nehlásiť „nenašiel sa súbor“
            raise errors[0]
        for q, res, err in results:
            files.extend(res)
            if db is not None and err is None:
                # prázdny výsledok len na hodinu: epizódu môže niekto nahrať neskôr
                db.cache_set("ws:" + q, res, WS_CACHE_TTL if res else WS_EMPTY_TTL)
    return files


def _pick(sources, auto_like=None, title=""):
    if auto_like:
        return src.best_like(sources, auto_like.get("quality"), auto_like.get("lang"))
    items = []
    mixed = any(g.get("provider", "ws") != "ws" for g in sources)
    for g in sources:
        li = xbmcgui.ListItem(src.label(g, with_provider=mixed), g["name"])
        items.append(li)
    idx = xbmcgui.Dialog().select("%s: vyber zdroj (%d)" % (title or NAME, len(sources)),
                                  items, useDetails=True)
    return sources[idx] if idx >= 0 else None


def file_link(ws, ident):
    """Odkaz na súbor. Pri neplatnom tokene ponúkne nové prihlásenie a skúsi to znova.

    Vráti odkaz alebo None (chyba už bola oznámená)."""
    try:
        return ws.file_link(ident)
    except WebshareError as exc:
        # neplatný token sa prejaví až tu; over účet a prípadne sa prihlás znova
        try:
            ws.user_data()
            notify("Webshare: %s" % exc)
            return None
        except AuthError:
            set_str("ws_token", "")
            ws = ensure_login(force=True)
            if ws is None:
                return None
            try:
                return ws.file_link(ident)
            except WebshareError as exc2:
                notify("Webshare: %s" % exc2)
                return None
        except WebshareError:
            notify("Webshare: %s" % exc)
            return None


def _cztor_sources(url, imdb_id, season, episode):
    """(zdroje, chyba) z CZtor. Beží vo vlákne, preto bez volaní Kodi."""
    from .cztor import CZtor, CZtorError
    if not imdb_id:
        return [], None
    try:
        streams = CZtor(url).streams(imdb_id, season, episode)
    except CZtorError as exc:
        return [], exc
    return [src.from_stremio(s) for s in streams], None


def _resume_offset(key):
    if not s_bool("resume_ask", True):
        return 0
    p = get_db().get_progress(key)
    if not p or not p["position"] or p["position"] < 60:   # aj pri opakovanom pozeraní videného
        return 0
    choice = xbmcgui.Dialog().contextmenu(
        ["Pokračovať od %s" % fmt_time(p["position"]), "Prehrať od začiatku"])
    if choice < 0:
        return None
    return p["position"] if choice == 0 else 0


def play(handle, params):
    media = params.get("media", "movie")
    tmdb_id = int(params["tmdb"])
    season = int(params["season"]) if params.get("season") else None
    episode = int(params["episode"]) if params.get("episode") else None
    manual = params.get("manual") == "1"
    refresh = params.get("refresh") == "1"
    auto_like = json.loads(params["like"]) if params.get("like") else None

    try:
        tm = get_tmdb()
        if media == "movie":
            titles, d = tm.titles_for_search("movie", tmdb_id)
            imdb_id = d.get("imdb_id") or (d.get("external_ids") or {}).get("imdb_id")
            meta = meta_from_result(d, "movie")
            year = meta["year"]
            heading = meta["title"]
        else:
            titles, show = tm.titles_for_search("tv", tmdb_id)
            imdb_id = (show.get("external_ids") or {}).get("imdb_id")
            ep = next((e for e in tm.season(tmdb_id, season).get("episodes", [])
                       if e["episode_number"] == episode), {"season_number": season,
                                                           "episode_number": episode})
            meta = episode_meta(show, ep)
            year = None
            heading = "%s %dx%02d" % (meta["show"], season, episode)
    except TMDBError as exc:
        notify(str(exc))
        return _fail(handle)

    cz_url = "" if manual else s_str("cztor_url").strip()
    ws = get_webshare()
    if not ws.token and not cz_url:
        # bez CZtor je Webshare jediný zdroj, prihlásenie treba hneď
        ws = ensure_login()
        if ws is None:
            return _fail(handle)

    if manual:
        q = xbmcgui.Dialog().input("Hľadať na Webshare", titles[0] if titles else "")
        if not q:
            return _fail(handle)
        queries = [q]
        match_titles = [q]
    else:
        queries = src.search_queries(titles, season, episode, year)
        match_titles = titles

    progress = xbmcgui.DialogProgressBG()
    progress.create(NAME, "Hľadám zdroje…" if cz_url else "Hľadám na Webshare…")
    cz_pool = ThreadPoolExecutor(max_workers=1) if cz_url else None
    cz_future = cz_pool.submit(_cztor_sources, cz_url, imdb_id, season, episode) if cz_pool else None
    ws_error = None
    stats = {}
    try:
        files = _search_all(ws, queries, use_cache=not manual, refresh=refresh, stats=stats)
    except WebshareError as exc:
        ws_error, files = exc, []
    cz_found, cz_error = cz_future.result() if cz_future else ([], None)
    if cz_pool:
        cz_pool.shutdown(wait=False)
    progress.close()

    qmode, big = s_int("quality_mode", 0), s_int("big_size_gb", 40)
    ws_found = src.select_sources(files, match_titles, year, season, episode,
                                  quality_mode=qmode, big_gb=big)
    found = src.merge_sources([ws_found, cz_found], qmode, year, big)
    if not found and not ws_error and stats.get("cached"):
        # z pamäte nič vhodné: skús raz čerstvo (nový diel mohol pribudnúť po uložení výsledkov)
        try:
            files = _search_all(ws, queries, use_cache=True, refresh=True)
        except WebshareError as exc:
            ws_error, files = exc, []
        ws_found = src.select_sources(files, match_titles, year, season, episode,
                                      quality_mode=qmode, big_gb=big)
        found = src.merge_sources([ws_found, cz_found], qmode, year, big)
    if not found:
        if ws_error:
            notify("Webshare: %s" % ws_error)
        elif cz_error:
            notify("CZtor: %s" % cz_error)
        else:
            notify("Na Webshare ani CZtor sa nenašiel vhodný súbor" if cz_url
                   else "Na Webshare sa nenašiel vhodný súbor")
        return _fail(handle)
    if cz_error:
        notify("CZtor: %s" % cz_error)

    g = _pick(found, auto_like, heading)
    if g is None:
        return _fail(handle)

    key = item_key(media, tmdb_id, season, episode)
    offset = 0 if auto_like else _resume_offset(key)
    if offset is None:
        return _fail(handle)

    if g.get("provider") == "cztor":
        link = g["url"]
    else:
        if not ws.token:
            ws = ensure_login()
            if ws is None:
                return _fail(handle)
        link = file_link(ws, g["ident"])
        if not link:
            return _fail(handle)

    li = xbmcgui.ListItem(path=link, offscreen=True)
    tag = li.getVideoInfoTag()
    tag.setTitle(meta["title"])
    tag.setPlot(meta.get("plot", ""))
    if media == "movie":
        tag.setMediaType("movie")
        if meta.get("year"):
            tag.setYear(meta["year"])
        li.setArt({"poster": image(meta["poster"], POSTER), "fanart": image(meta["backdrop"], FANART_SIZE),
                   "thumb": image(meta["poster"], POSTER)})
    else:
        tag.setMediaType("episode")
        tag.setTvShowTitle(meta["show"])
        tag.setSeason(season)
        tag.setEpisode(episode)
        li.setArt({"poster": image(meta["poster"], POSTER), "fanart": image(meta["backdrop"], FANART_SIZE),
                   "thumb": image(meta["still"], STILL) or image(meta["poster"], POSTER)})

    # údaje pre službu: história, pokračovanie, ďalšia epizóda
    HOME.setProperty(NOW_PROP, json.dumps({
        "media": media, "tmdb": tmdb_id, "season": season, "episode": episode,
        "meta": meta, "quality": g["quality"], "lang": g["lang"], "seek": offset or 0,
        "ts": time.time(),
    }))

    if handle >= 0:
        xbmcplugin.setResolvedUrl(handle, True, li)
    else:
        import xbmc
        xbmc.Player().play(link, li)
