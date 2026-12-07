# -*- coding: utf-8 -*-
"""Menu, zoznamy a akcie doplnku Plátno."""
import datetime
import json
import sys

import xbmc
import xbmcgui
import xbmcplugin

from .db import item_key
from .kodiutils import (NAME, build_url, get_db, get_tmdb, get_webshare, notify, set_str,
                        s_str, log)
from .tmdb import TMDBError
from . import ui

HANDLE = int(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1].lstrip("-").isdigit() else -1

COUNTRIES = [("CZ", "Česko"), ("SK", "Slovensko"), ("US", "USA"), ("GB", "Veľká Británia"),
             ("FR", "Francúzsko"), ("DE", "Nemecko"), ("IT", "Taliansko"), ("ES", "Španielsko"),
             ("SE", "Švédsko"), ("DK", "Dánsko"), ("NO", "Nórsko"), ("PL", "Poľsko"),
             ("HU", "Maďarsko"), ("KR", "Južná Kórea"), ("JP", "Japonsko"), ("IN", "India"),
             ("AU", "Austrália"), ("CA", "Kanada"), ("TR", "Turecko")]
LANGUAGES = [("cs", "čeština"), ("sk", "slovenčina"), ("en", "angličtina"), ("fr", "francúzština"),
             ("de", "nemčina"), ("es", "španielčina"), ("it", "taliančina"), ("ko", "kórejčina"),
             ("ja", "japončina"), ("sv", "švédčina"), ("da", "dánčina"), ("no", "nórčina"),
             ("pl", "poľština"), ("hu", "maďarčina"), ("tr", "turečtina"), ("hi", "hindčina")]
# filmové štúdiá sa dohľadajú cez TMDB podľa presného názvu
STUDIOS = ["Marvel Studios", "Pixar", "Walt Disney Pictures", "Warner Bros. Pictures",
           "Universal Pictures", "Paramount Pictures", "Columbia Pictures", "20th Century Studios",
           "Lucasfilm Ltd.", "DreamWorks Animation", "Illumination", "Legendary Pictures",
           "Blumhouse Productions", "A24"]
# ID staníc overené na themoviedb.org/network/<id>
NETWORKS = [(213, "Netflix"), (49, "HBO"), (3186, "HBO Max"), (2739, "Disney+"),
            (2552, "Apple TV"), (1024, "Prime Video")]

SORTS = {
    "movie": [("popularity.desc", "Popularita"), ("vote_average.desc", "Hodnotenie"),
              ("primary_release_date.desc", "Dátum vydania"), ("title.asc", "Názov")],
    "tv": [("popularity.desc", "Popularita"), ("vote_average.desc", "Hodnotenie"),
           ("first_air_date.desc", "Dátum vydania"), ("name.asc", "Názov")],
}
KIDS = {"movie": {"with_genres": "16|10751", "without_genres": "27,53"},
        "tv": {"with_genres": "10762|16"}}

MEDIA_LABEL = {"movie": "Filmy", "tv": "Seriály"}


def _today():
    return datetime.date.today().isoformat()


def _date_keys(media):
    if media == "movie":
        return "primary_release_year", "primary_release_date.gte", "primary_release_date.lte"
    return "first_air_date_year", "first_air_date.gte", "first_air_date.lte"


def _end(content="videos", cache=True, sort=False):
    xbmcplugin.setContent(HANDLE, content)
    if sort:
        xbmcplugin.addSortMethod(HANDLE, xbmcplugin.SORT_METHOD_LABEL)
    xbmcplugin.endOfDirectory(HANDLE, cacheToDisc=cache)


def _add(items):
    xbmcplugin.addDirectoryItems(HANDLE, items, len(items))


def _tmdb():
    try:
        return get_tmdb()
    except TMDBError:
        xbmcgui.Dialog().ok(NAME, "Chýba TMDB API kľúč. Zadaj ho v nastaveniach doplnku "
                                  "(Metadáta > Vlastný TMDB API kľúč).")
        return None


def _genre_map(tm, media):
    try:
        return {g["id"]: g["name"] for g in tm.genres(media)}
    except TMDBError:
        return {}


def _render(results, media, page, total_pages, next_url_kwargs, extra_menu=None):
    """Spoločné vykreslenie zoznamu titulov s ďalšou stranou."""
    tm = _tmdb()
    gmap = _genre_map(tm, media) if tm else {}
    db = get_db()
    fav_keys = db.favourite_keys()
    keys = [item_key("movie", r["id"]) for r in results] if media == "movie" else []
    prog = db.progress_map(keys)
    items = []
    for r in results:
        m = r.get("media_type") or media
        if m not in ("movie", "tv"):
            continue
        items.append(ui.media_item(r, m, gmap, prog.get(item_key(m, r["id"])), fav_keys, extra_menu))
    if page < total_pages:
        kw = dict(next_url_kwargs)
        kw["page"] = page + 1
        items.append(ui.folder("Ďalšia strana (%d/%d)" % (page + 1, total_pages), build_url(**kw)))
    _add(items)
    _end("movies" if media == "movie" else "tvshows")


# ------------------------------------------------------------------ menu
def root(_):
    items = [
        ui.folder("Pokračovať v pozeraní", build_url(action="continue")),
        ui.folder("Filmy", build_url(action="menu", media="movie")),
        ui.folder("Seriály", build_url(action="menu", media="tv")),
        ui.folder("Objaviť (filtre)", build_url(action="discover_menu")),
        ui.folder("Česko-slovenské", build_url(action="list", src="czsk", media="movie")),
        ui.folder("Detské", build_url(action="kids_menu")),
        ui.folder("Knižnica", build_url(action="library")),
        ui.folder("Hľadať", build_url(action="search_menu")),
        ui.folder("Nastavenia", build_url(action="settings")),
    ]
    _add(items)
    _end("files", cache=False)


def menu(params):
    media = params["media"]
    tv = media == "tv"
    items = [
        ui.folder("Trendy tento týždeň", build_url(action="list", src="trending", media=media)),
        ui.folder("Populárne", build_url(action="list", src="popular", media=media)),
        ui.folder("Najlepšie hodnotené", build_url(action="list", src="top", media=media)),
        ui.folder("Nové", build_url(action="list", src="new", media=media)),
        ui.folder("Česko-slovenské", build_url(action="list", src="czsk", media=media)),
        ui.folder("Žánre", build_url(action="genres", media=media)),
        ui.folder("Roky", build_url(action="years", media=media)),
        ui.folder("Dekády", build_url(action="decades", media=media)),
        ui.folder("Krajiny", build_url(action="countries", media=media)),
        ui.folder("Jazyk originálu", build_url(action="languages", media=media)),
        ui.folder("Hodnotenie", build_url(action="ratings", media=media)),
        ui.folder("Dĺžka", build_url(action="runtimes", media=media)),
        ui.folder("Stanice" if tv else "Štúdiá", build_url(action="companies", media=media)),
        ui.folder("Herci a tvorcovia", build_url(action="person_search")),
        ui.folder("Hľadať " + ("seriály" if tv else "filmy"), build_url(action="search", media=media)),
    ]
    _add(items)
    _end("files")


def discover_menu(_):
    items = [
        ui.folder("Pokročilý filter", build_url(action="adv_filter")),
        ui.folder("Filmy podľa kritérií", build_url(action="menu", media="movie")),
        ui.folder("Seriály podľa kritérií", build_url(action="menu", media="tv")),
    ]
    db = get_db()
    for f in db.filters():
        url, li, folder = ui.folder("★ %s  [%s]" % (f["name"], MEDIA_LABEL.get(f["media"], "")),
                                    build_url(action="discover", media=f["media"],
                                              q=json.loads(f["params"]), title=f["name"]))
        li.addContextMenuItems([("Odstrániť filter", "RunPlugin(%s)" % build_url(
            action="filter_remove", id=f["id"]))])
        items.append((url, li, folder))
    _add(items)
    _end("files", cache=False)


def kids_menu(_):
    _add([
        ui.folder("Rozprávky a rodinné filmy", build_url(action="discover", media="movie",
                                                         q=KIDS["movie"], title="Detské filmy")),
        ui.folder("Detské seriály", build_url(action="discover", media="tv",
                                              q=KIDS["tv"], title="Detské seriály")),
    ])
    _end("files")


def library(_):
    _add([
        ui.folder("Pokračovať v pozeraní", build_url(action="continue")),
        ui.folder("Obľúbené filmy", build_url(action="favourites", media="movie")),
        ui.folder("Obľúbené seriály", build_url(action="favourites", media="tv")),
        ui.folder("História", build_url(action="history")),
    ])
    _end("files", cache=False)


def search_menu(_):
    _add([
        ui.folder("Hľadať filmy", build_url(action="search", media="movie")),
        ui.folder("Hľadať seriály", build_url(action="search", media="tv")),
        ui.folder("Herci a tvorcovia", build_url(action="person_search")),
        ui.folder("Hľadať priamo na Webshare", build_url(action="ws_search")),
    ])
    _end("files")


# ------------------------------------------------------------------ zoznamy
def list_(params):
    media = params.get("media", "movie")
    src = params["src"]
    page = int(params.get("page", 1))
    tm = _tmdb()
    if not tm:
        return _end()
    try:
        if src == "trending":
            res, total = tm.trending(media, "week", page)
        elif src == "popular":
            res, total = tm.popular(media, page)
        elif src == "top":
            res, total = tm.top_rated(media, page)
        elif src == "new":
            _, _, lte = _date_keys(media)
            q = {lte: _today(), "sort_by": SORTS[media][2][0], "vote_count.gte": 50}
            res, total = tm.discover(media, q, page)
        elif src == "czsk":
            res, total = _czsk(tm, media, page)
        else:
            res, total = [], 1
    except TMDBError as exc:
        notify(str(exc))
        return _end()
    _render(res, media, page, total, {"action": "list", "src": src, "media": media})


def _czsk(tm, media, page):
    a, ta = tm.discover(media, {"with_origin_country": "CZ"}, page)
    b, tb = tm.discover(media, {"with_origin_country": "SK"}, page)
    seen = set()
    merged = []
    for r in sorted(a + b, key=lambda r: r.get("popularity") or 0, reverse=True):
        if r["id"] not in seen:
            seen.add(r["id"])
            merged.append(r)
    return merged, max(ta, tb)


def discover(params):
    media = params.get("media", "movie")
    page = int(params.get("page", 1))
    q = json.loads(params.get("q", "{}"))
    if "sort_by" not in q:
        q["sort_by"] = "popularity.desc"
    if q["sort_by"].startswith("vote_average") and "vote_count.gte" not in q:
        q["vote_count.gte"] = 200
    tm = _tmdb()
    if not tm:
        return _end()
    try:
        res, total = tm.discover(media, q, page)
    except TMDBError as exc:
        notify(str(exc))
        return _end()
    sort_menu = [("Zmeniť zoradenie", "RunPlugin(%s)" % build_url(
        action="change_sort", media=media, q=q, title=params.get("title", "")))]
    _render(res, media, page, total,
            {"action": "discover", "media": media, "q": q, "title": params.get("title")},
            extra_menu=sort_menu)


def change_sort(params):
    media = params["media"]
    q = json.loads(params["q"])
    opts = SORTS[media]
    idx = xbmcgui.Dialog().select("Zoradiť podľa", [o[1] for o in opts])
    if idx < 0:
        return
    q["sort_by"] = opts[idx][0]
    q.pop("vote_count.gte", None)
    url = build_url(action="discover", media=media, q=q, title=params.get("title"))
    xbmc.executebuiltin("Container.Update(%s,replace)" % url)


def _dlist(media, entries):
    """entries: [(label, discover_params)]"""
    items = [ui.folder(lbl, build_url(action="discover", media=media, q=q, title=lbl))
             for lbl, q in entries]
    _add(items)
    _end("files")


def genres(params):
    media = params["media"]
    tm = _tmdb()
    if not tm:
        return _end()
    try:
        gl = tm.genres(media)
    except TMDBError as exc:
        notify(str(exc))
        return _end()
    _dlist(media, [(g["name"].capitalize(), {"with_genres": str(g["id"])}) for g in gl])


def years(params):
    media = params["media"]
    ykey, _, _ = _date_keys(media)
    this = datetime.date.today().year
    _dlist(media, [(str(y), {ykey: y}) for y in range(this, 1929, -1)])


def decades(params):
    media = params["media"]
    _, gte, lte = _date_keys(media)
    this = datetime.date.today().year
    entries = []
    for d in range((this // 10) * 10, 1919, -10):
        entries.append(("%d. roky" % (d % 100) if d < 2000 else "%d – %d" % (d, d + 9),
                        {gte: "%d-01-01" % d, lte: "%d-12-31" % (d + 9)}))
    _dlist(media, entries)


def countries(params):
    _dlist(params["media"], [(n, {"with_origin_country": c}) for c, n in COUNTRIES])


def languages(params):
    _dlist(params["media"], [(n.capitalize(), {"with_original_language": c}) for c, n in LANGUAGES])


def ratings(params):
    media = params["media"]
    _dlist(media, [("%d+" % v, {"vote_average.gte": v, "vote_count.gte": 200,
                                "sort_by": "vote_average.desc"}) for v in (9, 8, 7, 6, 5)])


def runtimes(params):
    media = params["media"]
    if media == "movie":
        ranges = [("Do 90 minút", None, 90), ("90 – 120 minút", 90, 120),
                  ("120 – 150 minút", 120, 150), ("Nad 150 minút", 150, None)]
    else:
        ranges = [("Epizódy do 30 minút", None, 30), ("Epizódy 30 – 60 minút", 30, 60),
                  ("Epizódy nad 60 minút", 60, None)]
    entries = []
    for lbl, lo, hi in ranges:
        q = {}
        if lo:
            q["with_runtime.gte"] = lo
        if hi:
            q["with_runtime.lte"] = hi
        entries.append((lbl, q))
    _dlist(media, entries)


def _studio_ids(tm):
    out = []
    for name in STUDIOS:
        try:
            res = tm.search_company(name)
        except TMDBError:
            continue
        exact = [c for c in res if (c.get("name") or "").lower() == name.lower()]
        if exact:
            out.append((exact[0]["id"], exact[0]["name"]))
    return out


def companies(params):
    media = params["media"]
    if media == "tv":
        return _dlist("tv", [(n, {"with_networks": str(i)}) for i, n in NETWORKS])
    tm = _tmdb()
    if not tm:
        return _end()
    _dlist("movie", [(n, {"with_companies": str(i)}) for i, n in _studio_ids(tm)])


def recommend(params):
    media = params["media"]
    page = int(params.get("page", 1))
    tm = _tmdb()
    if not tm:
        return _end()
    try:
        res, total = tm.recommendations(media, params["tmdb"], page)
    except TMDBError as exc:
        notify(str(exc))
        return _end()
    _render(res, media, page, total, {"action": "recommend", "media": media, "tmdb": params["tmdb"]})


# ------------------------------------------------------------------ seriály
def seasons(params):
    tm = _tmdb()
    if not tm:
        return _end()
    try:
        show = tm.details("tv", params["tmdb"])
    except TMDBError as exc:
        notify(str(exc))
        return _end()
    items = [ui.season_item(show, s) for s in show.get("seasons", [])
             if s.get("season_number", 0) > 0 and s.get("episode_count", 0) > 0]
    specials = [s for s in show.get("seasons", []) if s.get("season_number") == 0]
    if specials:
        items.append(ui.season_item(show, specials[0]))
    _add(items)
    _end("seasons")


def episodes(params):
    tm = _tmdb()
    if not tm:
        return _end()
    tv_id = int(params["tmdb"])
    season = int(params["season"])
    try:
        show = tm.details("tv", tv_id)
        data = tm.season(tv_id, season)
    except TMDBError as exc:
        notify(str(exc))
        return _end()
    eps = data.get("episodes", [])
    db = get_db()
    prog = db.progress_map([item_key("episode", tv_id, season, e["episode_number"]) for e in eps])
    today = _today()
    items = []
    for e in eps:
        url, li, folder = ui.episode_item(
            show, e, prog.get(item_key("episode", tv_id, season, e["episode_number"])))
        if e.get("air_date") and e["air_date"] > today:
            li.setLabel("[COLOR grey]%s  (%s)[/COLOR]" % (li.getLabel(), e["air_date"]))
        items.append((url, li, folder))
    _add(items)
    _end("episodes", cache=False)


# ------------------------------------------------------------------ knižnica
def continue_(_):
    db = get_db()
    rows = []
    for p in db.in_progress(40):
        rows.append((p["updated"], "progress", p))
    for n in db.nextup(30):
        rows.append((n["updated"], "nextup", n))
    rows.sort(key=lambda r: r[0], reverse=True)
    items = []
    for _, kind, row in rows:
        meta = json.loads(row["meta"] or "{}")
        if kind == "progress" and row["media"] == "movie":
            r = ui.stored_item(row, "movie")
            r["id"] = row["tmdb"]
            remove = [("Odstrániť z Pokračovať", "RunPlugin(%s)" % build_url(
                action="progress_remove", key=row["key"]))]
            items.append(ui.media_item(r, "movie", progress=row, extra_menu=remove))
        elif row.get("season") is not None:
            show = {"id": row["tmdb"], "name": meta.get("show", ""),
                    "poster_path": meta.get("poster"), "backdrop_path": meta.get("backdrop"),
                    "first_air_date": "%s-01-01" % meta["year"] if meta.get("year") else ""}
            ep = {"name": meta.get("title", ""), "overview": meta.get("plot", ""),
                  "still_path": meta.get("still"), "air_date": meta.get("date"),
                  "season_number": row["season"], "episode_number": row["episode"],
                  "runtime": meta.get("runtime")}
            if kind == "nextup":
                remove = [("Odstrániť z Pokračovať", "RunPlugin(%s)" % build_url(
                    action="nextup_remove", tmdb=row["tmdb"]))]
                url, li, folder = ui.episode_item(show, ep, extra_menu=remove)
                li.setLabel("%s  ·  ďalšia %dx%02d" % (meta.get("show", ""), row["season"], row["episode"]))
            else:
                remove = [("Odstrániť z Pokračovať", "RunPlugin(%s)" % build_url(
                    action="progress_remove", key=row["key"]))]
                url, li, folder = ui.episode_item(show, ep, progress=row, extra_menu=remove)
                li.setLabel("%s  ·  %dx%02d" % (meta.get("show", ""), row["season"], row["episode"]))
            items.append((url, li, folder))
    _add(items)
    _end("episodes" if any(r[2].get("season") for r in rows) else "movies", cache=False)


def history(_):
    db = get_db()
    items = []
    for row in db.history(100):
        meta = json.loads(row["meta"] or "{}")
        if row["media"] == "movie":
            r = ui.stored_item(row, "movie")
            items.append(ui.media_item(r, "movie", progress=row))
        else:
            show = {"id": row["tmdb"], "name": meta.get("show", ""),
                    "poster_path": meta.get("poster"), "backdrop_path": meta.get("backdrop")}
            ep = {"name": meta.get("title", ""), "overview": meta.get("plot", ""),
                  "still_path": meta.get("still"), "air_date": meta.get("date"),
                  "season_number": row["season"], "episode_number": row["episode"]}
            url, li, folder = ui.episode_item(show, ep, progress=row)
            li.setLabel("%s  ·  %dx%02d" % (meta.get("show", ""), row["season"], row["episode"]))
            items.append((url, li, folder))
    _add(items)
    _end("videos", cache=False)


def favourites(params):
    media = params["media"]
    db = get_db()
    fav_keys = db.favourite_keys()
    prog = db.progress_map([item_key(media, f["tmdb"]) for f in db.favourites(media)]) \
        if media == "movie" else {}
    items = []
    for f in db.favourites(media):
        r = ui.stored_item(f, media)
        items.append(ui.media_item(r, media, progress=prog.get(f["key"]), fav_keys=fav_keys))
    _add(items)
    _end("movies" if media == "movie" else "tvshows", cache=False)


# ------------------------------------------------------------------ hľadanie
def search(params):
    media = params["media"]
    query = params.get("query")
    page = int(params.get("page", 1))
    db = get_db()
    if not query:
        items = [ui.folder("[B]Nové hľadanie…[/B]", build_url(action="search_input", media=media))]
        for q in db.searches(media):
            url, li, folder = ui.folder(q, build_url(action="search", media=media, query=q))
            li.addContextMenuItems([("Odstrániť z histórie", "RunPlugin(%s)" % build_url(
                action="search_remove", media=media, query=q))])
            items.append((url, li, folder))
        _add(items)
        return _end("files", cache=False)
    tm = _tmdb()
    if not tm:
        return _end()
    try:
        res, total = tm.search(media, query, page)
    except TMDBError as exc:
        notify(str(exc))
        return _end()
    _render(res, media, page, total, {"action": "search", "media": media, "query": query})


def search_input(params):
    media = params["media"]
    q = xbmcgui.Dialog().input("Hľadať " + ("seriály" if media == "tv" else "filmy"))
    xbmcplugin.endOfDirectory(HANDLE, succeeded=False)
    if q:
        get_db().add_search(q, media)
        xbmc.executebuiltin("Container.Update(%s)" % build_url(action="search", media=media, query=q))


def search_remove(params):
    get_db().remove_search(params["query"], params["media"])
    xbmc.executebuiltin("Container.Refresh")


def person_search(params):
    query = params.get("query")
    if not query:
        query = xbmcgui.Dialog().input("Meno herca alebo tvorcu")
        xbmcplugin.endOfDirectory(HANDLE, succeeded=False)
        if query:
            xbmc.executebuiltin("Container.Update(%s)" % build_url(action="person_search", query=query))
        return
    tm = _tmdb()
    if not tm:
        return _end()
    try:
        res, _ = tm.search("person", query)
    except TMDBError as exc:
        notify(str(exc))
        return _end()
    from .tmdb import image
    items = []
    for p in res:
        known = ", ".join((k.get("title") or k.get("name") or "") for k in p.get("known_for", [])[:3])
        icon = image(p.get("profile_path"), "w185") if p.get("profile_path") else None
        items.append(ui.folder(p.get("name", ""), build_url(action="person", id=p["id"]),
                               icon=icon, plot=known))
    _add(items)
    _end("actors")


def person(params):
    tm = _tmdb()
    if not tm:
        return _end()
    try:
        credits = tm.person_credits(params["id"])
    except TMDBError as exc:
        notify(str(exc))
        return _end()
    gm = _genre_map(tm, "movie")
    gm.update(_genre_map(tm, "tv"))
    fav_keys = get_db().favourite_keys()
    items = [ui.media_item(r, r["media_type"], gm, None, fav_keys) for r in credits[:100]]
    _add(items)
    _end("movies")


def ws_search(params):
    """Priame hľadanie na Webshare bez TMDB, ako v KodiSimpleStream."""
    from . import sources as src
    query = params.get("query")
    if not query:
        query = xbmcgui.Dialog().input("Hľadať na Webshare")
        xbmcplugin.endOfDirectory(HANDLE, succeeded=False)
        if query:
            xbmc.executebuiltin("Container.Update(%s)" % build_url(action="ws_search", query=query))
        return
    ws = get_webshare()
    try:
        files = ws.search(query, limit=150)
    except Exception as exc:
        notify("Webshare: %s" % exc)
        return _end()
    items = []
    for f in files:
        g = src.analyse(f)
        if g["ext"] not in src.VIDEO_EXT or g.get("password"):
            continue
        li = xbmcgui.ListItem("%s  [%s]" % (g["name"], src.label(g)), offscreen=True)
        li.setProperty("IsPlayable", "true")
        li.getVideoInfoTag().setTitle(g["name"])
        if g.get("img"):
            li.setArt({"thumb": g["img"]})
        items.append((build_url(action="ws_play", ident=g["ident"]), li, False))
    _add(items)
    _end("videos")


def ws_play(params):
    from .player import ensure_login, file_link
    ws = ensure_login()
    link = file_link(ws, params["ident"]) if ws is not None else None
    if not link:
        return xbmcplugin.setResolvedUrl(HANDLE, False, xbmcgui.ListItem())
    xbmcplugin.setResolvedUrl(HANDLE, True, xbmcgui.ListItem(path=link))


# ------------------------------------------------------------------ pokročilý filter
def _fmt_list(values, mapping):
    return ", ".join(mapping.get(v, str(v)) for v in values) if values else "všetky"


def adv_filter(params):
    xbmcplugin.endOfDirectory(HANDLE, succeeded=False)
    tm = _tmdb()
    if not tm:
        return
    dlg = xbmcgui.Dialog()
    st = {"media": "movie", "genres": [], "year_from": None, "year_to": None, "countries": [],
          "language": None, "rating": None, "runtime": None, "sort": 0, "companies": [],
          "person": None}
    while True:
        media = st["media"]
        gmap = _genre_map(tm, media)
        cmap = dict(COUNTRIES)
        lmap = dict(LANGUAGES)
        sorts = SORTS[media]
        rt = st["runtime"]
        rows = [
            "Typ: %s" % MEDIA_LABEL[media],
            "Žánre: %s" % _fmt_list(st["genres"], gmap),
            "Roky: %s – %s" % (st["year_from"] or "…", st["year_to"] or "…"),
            "Krajina: %s" % _fmt_list(st["countries"], cmap),
            "Jazyk originálu: %s" % (lmap.get(st["language"]) or "všetky"),
            "Hodnotenie aspoň: %s" % (st["rating"] or "bez obmedzenia"),
            "Dĺžka: %s" % ("%s – %s min" % (rt[0] or 0, rt[1] or "…") if rt else "bez obmedzenia"),
            "%s: %s" % ("Stanica" if media == "tv" else "Štúdio",
                        ", ".join(n for _, n in st["companies"]) or "všetky"),
            "Herec/tvorca: %s" % ("len pre filmy" if media == "tv" else
                                  (st["person"][1] if st["person"] else "ktokoľvek")),
            "Zoradiť: %s" % sorts[st["sort"]][1],
            "[B]Zobraziť výsledky[/B]",
            "[B]Uložiť ako vlastný zoznam[/B]",
        ]
        idx = dlg.select("Pokročilý filter", rows)
        if idx < 0:
            return
        if idx == 0:
            st["media"] = "tv" if media == "movie" else "movie"
            st["genres"], st["companies"], st["sort"], st["person"] = [], [], 0, None
        elif idx == 1:
            gl = sorted(gmap.items(), key=lambda kv: kv[1])
            pre = [i for i, (gid, _) in enumerate(gl) if gid in st["genres"]]
            sel = dlg.multiselect("Žánre (všetky vybrané naraz)", [n for _, n in gl], preselect=pre)
            if sel is not None:
                st["genres"] = [gl[i][0] for i in sel]
        elif idx == 2:
            yf = dlg.numeric(0, "Rok od (prázdne = bez obmedzenia)", str(st["year_from"] or ""))
            yt = dlg.numeric(0, "Rok do (prázdne = bez obmedzenia)", str(st["year_to"] or ""))
            st["year_from"] = int(yf) if yf and yf.isdigit() else None
            st["year_to"] = int(yt) if yt and yt.isdigit() else None
        elif idx == 3:
            opts = ["všetky"] + [n for _, n in COUNTRIES]
            i = dlg.select("Krajina pôvodu", opts)
            if i >= 0:
                st["countries"] = [COUNTRIES[i - 1][0]] if i else []
        elif idx == 4:
            opts = ["všetky"] + [n for _, n in LANGUAGES]
            i = dlg.select("Jazyk originálu", opts)
            if i >= 0:
                st["language"] = LANGUAGES[i - 1][0] if i else None
        elif idx == 5:
            opts = ["bez obmedzenia", "5+", "6+", "7+", "8+"]
            i = dlg.select("Minimálne hodnotenie TMDB", opts)
            if i >= 0:
                st["rating"] = (i + 4) if i else None
        elif idx == 6:
            if media == "movie":
                opts = [("bez obmedzenia", None), ("do 90 min", (None, 90)), ("90 – 120 min", (90, 120)),
                        ("120 – 150 min", (120, 150)), ("nad 150 min", (150, None))]
            else:
                opts = [("bez obmedzenia", None), ("do 30 min", (None, 30)), ("30 – 60 min", (30, 60)),
                        ("nad 60 min", (60, None))]
            i = dlg.select("Dĺžka", [o[0] for o in opts])
            if i >= 0:
                st["runtime"] = opts[i][1]
        elif idx == 7:
            if media == "tv":
                # pri staniciach vyberáme jednu, OR cez "|" nie je pre with_networks zdokumentované
                opts = ["všetky"] + [n for _, n in NETWORKS]
                i = dlg.select("Stanica", opts)
                if i >= 0:
                    st["companies"] = [NETWORKS[i - 1]] if i else []
            else:
                pool = _studio_ids(tm)
                pre = [i for i, c in enumerate(pool) if c in st["companies"]]
                sel = dlg.multiselect("Štúdio (ktorékoľvek z vybraných)", [n for _, n in pool],
                                      preselect=pre)
                if sel is not None:
                    st["companies"] = [pool[i] for i in sel]
        elif idx == 8 and media == "tv":
            dlg.ok(NAME, "TMDB pri seriáloch nepodporuje filter podľa osoby. "
                         "Použi Hľadať > Herci a tvorcovia.")
        elif idx == 8:
            name = dlg.input("Meno herca alebo tvorcu")
            if not name:
                st["person"] = None
            else:
                try:
                    res, _ = tm.search("person", name)
                except TMDBError as exc:
                    notify(str(exc))
                    res = []
                if res:
                    i = dlg.select("Vyber osobu", [p.get("name", "") for p in res[:15]])
                    if i >= 0:
                        st["person"] = (res[i]["id"], res[i]["name"])
        elif idx == 9:
            i = dlg.select("Zoradiť podľa", [s[1] for s in sorts])
            if i >= 0:
                st["sort"] = i
        elif idx in (10, 11):
            q = _filter_to_query(st)
            if idx == 11:
                name = dlg.input("Názov zoznamu")
                if not name:
                    continue
                get_db().add_filter(name, st["media"], q)
                notify("Zoznam uložený do Objaviť")
            url = build_url(action="discover", media=st["media"], q=q, title="Filter")
            xbmc.executebuiltin("Container.Update(%s)" % url)
            return


def _filter_to_query(st):
    media = st["media"]
    _, gte, lte = _date_keys(media)
    q = {"sort_by": SORTS[media][st["sort"]][0]}
    if st["genres"]:
        q["with_genres"] = ",".join(str(g) for g in st["genres"])
    if st["year_from"]:
        q[gte] = "%d-01-01" % st["year_from"]
    if st["year_to"]:
        q[lte] = "%d-12-31" % st["year_to"]
    if st["countries"]:
        q["with_origin_country"] = st["countries"][0]
    if st["language"]:
        q["with_original_language"] = st["language"]
    if st["rating"]:
        q["vote_average.gte"] = st["rating"]
        q["vote_count.gte"] = 100
    if st["runtime"]:
        lo, hi = st["runtime"]
        if lo:
            q["with_runtime.gte"] = lo
        if hi:
            q["with_runtime.lte"] = hi
    if st["companies"]:
        key = "with_networks" if media == "tv" else "with_companies"
        q[key] = "|".join(str(i) for i, _ in st["companies"])
    if st["person"] and media == "movie":
        q["with_people"] = str(st["person"][0])
    return q


# ------------------------------------------------------------------ akcie
def fav_add(params):
    meta = json.loads(params.get("meta", "{}"))
    get_db().add_favourite(params["media"], int(params["tmdb"]), meta)
    notify("Pridané do obľúbených")
    xbmc.executebuiltin("Container.Refresh")


def fav_remove(params):
    get_db().remove_favourite(params["media"], int(params["tmdb"]))
    notify("Odobrané z obľúbených")
    xbmc.executebuiltin("Container.Refresh")


def watched(params):
    media = params["media"]
    season = int(params["season"]) if params.get("season") else None
    episode = int(params["episode"]) if params.get("episode") else None
    meta = json.loads(params["meta"]) if params.get("meta") else None
    tmdb_id = int(params["tmdb"])
    value = params.get("value") == "1"
    db = get_db()
    db.set_watched(media, tmdb_id, season, episode, value, meta)
    if media == "episode" and value:
        # ak je to epizóda ponúkaná v Pokračovať, posuň ju na nasledujúcu
        cur = next((n for n in db.nextup(1000) if n["tmdb"] == tmdb_id), None)
        if cur and (cur["season"], cur["episode"]) == (season, episode):
            from .nextup import advance
            advance(tmdb_id, season, episode)
    xbmc.executebuiltin("Container.Refresh")


def progress_remove(params):
    get_db().remove_progress(params["key"])
    xbmc.executebuiltin("Container.Refresh")


def nextup_remove(params):
    get_db().remove_nextup(int(params["tmdb"]))
    xbmc.executebuiltin("Container.Refresh")


def filter_remove(params):
    get_db().remove_filter(int(params["id"]))
    xbmc.executebuiltin("Container.Refresh")


def settings(_):
    xbmcplugin.endOfDirectory(HANDLE, succeeded=False)
    xbmc.executebuiltin("Addon.OpenSettings(%s)" % "plugin.video.platno")


def login(_):
    from .player import login_dialog
    login_dialog()


def logout(_):
    ws = get_webshare()
    ws.logout()
    set_str("ws_token", "")
    notify("Odhlásené z Webshare")


def account(_):
    from .webshare import WebshareError
    ws = get_webshare()
    if not ws.token:
        xbmcgui.Dialog().ok(NAME, "Nie si prihlásený na Webshare.")
        return
    try:
        info = ws.user_data()
    except WebshareError as exc:
        xbmcgui.Dialog().ok(NAME, "Účet sa nepodarilo overiť: %s" % exc)
        return
    vip = ("áno, do %s (%d dní)" % (info["vip_until"], info["vip_days"])) if info["vip"] else "nie"
    xbmcgui.Dialog().ok(NAME, "Používateľ: %s\nVIP: %s" % (info["username"] or s_str("ws_username"), vip))


def remote_setup(_):
    from . import setup_ui
    setup_ui.run()


def cztor_check(_):
    from .cztor import CZtor, CZtorError
    url = s_str("cztor_url").strip()
    if not url:
        xbmcgui.Dialog().ok(NAME, "Odkaz CZtor nie je zadaný. Použi Nastaviť z mobilu.")
        return
    try:
        man = CZtor(url).manifest()
    except CZtorError as exc:
        xbmcgui.Dialog().ok(NAME, "CZtor: %s" % exc)
        return
    xbmcgui.Dialog().ok(NAME, "CZtor odkaz funguje: %s %s" % (man.get("name", ""), man.get("version", "")))


def clear_cache(_):
    get_db().cache_purge(everything=True)
    notify("Cache vymazaná")


def clear_history(_):
    if xbmcgui.Dialog().yesno(NAME, "Vymazať históriu pozerania a rozpozerané tituly?"):
        get_db().clear_history()
        notify("História vymazaná")


ROUTES = {
    None: root, "menu": menu, "discover_menu": discover_menu, "kids_menu": kids_menu,
    "library": library, "search_menu": search_menu, "list": list_, "discover": discover,
    "change_sort": change_sort, "genres": genres, "years": years, "decades": decades,
    "countries": countries, "languages": languages, "ratings": ratings, "runtimes": runtimes,
    "companies": companies, "recommend": recommend, "seasons": seasons, "episodes": episodes,
    "continue": continue_, "history": history, "favourites": favourites, "search": search,
    "search_input": search_input, "search_remove": search_remove, "person_search": person_search,
    "person": person, "ws_search": ws_search, "ws_play": ws_play, "adv_filter": adv_filter,
    "fav_add": fav_add, "fav_remove": fav_remove, "watched": watched,
    "progress_remove": progress_remove, "nextup_remove": nextup_remove,
    "filter_remove": filter_remove, "settings": settings, "login": login, "logout": logout,
    "account": account, "clear_cache": clear_cache, "clear_history": clear_history,
    "remote_setup": remote_setup, "cztor_check": cztor_check,
}


def run(params):
    action = params.get("action")
    if action == "play":
        from .player import play
        return play(HANDLE, params)
    fn = ROUTES.get(action)
    if fn is None:
        log("Neznáma akcia: %s" % action)
        return
    fn(params)
