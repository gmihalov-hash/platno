# -*- coding: utf-8 -*-
"""Tvorba položiek zoznamov (ListItem) pre filmy, seriály, sezóny a epizódy."""
import json

import xbmcgui

from .kodiutils import build_url, ICON, FANART
from .tmdb import image

POSTER = "w342"      # menšie obrázky šetria RAM na TV s 2 GB
FANART_SIZE = "w780"
STILL = "w300"


def _year(date):
    try:
        return int((date or "")[:4])
    except ValueError:
        return 0


def meta_from_result(r, media):
    """Kompaktné metadáta, ktoré sa ukladajú k histórii a obľúbeným."""
    date = r.get("release_date") if media == "movie" else r.get("first_air_date")
    return {
        "title": r.get("title") or r.get("name") or "",
        "original": r.get("original_title") or r.get("original_name") or "",
        "year": _year(date),
        "date": date or "",
        "plot": r.get("overview") or "",
        "poster": r.get("poster_path") or "",
        "backdrop": r.get("backdrop_path") or "",
        "rating": r.get("vote_average") or 0,
        "votes": r.get("vote_count") or 0,
        "genre_ids": r.get("genre_ids") or [g.get("id") for g in r.get("genres", [])],
    }


def _set_art(li, poster, backdrop, thumb=None):
    p = image(poster, POSTER) if poster else ""
    f = image(backdrop, FANART_SIZE) if backdrop else ""
    li.setArt({
        "poster": p or ICON,
        "thumb": thumb or p or ICON,
        "fanart": f or FANART,
        "landscape": f or "",
        "icon": p or ICON,
    })


def folder(label, url, icon=None, plot="", art=None):
    li = xbmcgui.ListItem(label, offscreen=True)
    li.setArt(art or {"icon": icon or ICON, "thumb": icon or ICON, "fanart": FANART})
    if plot:
        li.getVideoInfoTag().setPlot(plot)
    return url, li, True


def _menu(media, tmdb_id, meta, is_fav, extra=None):
    m = json.dumps(meta, separators=(",", ":"))
    items = []
    if is_fav:
        items.append(("Odobrať z obľúbených",
                      "RunPlugin(%s)" % build_url(action="fav_remove", media=media, tmdb=tmdb_id)))
    else:
        items.append(("Pridať do obľúbených",
                      "RunPlugin(%s)" % build_url(action="fav_add", media=media, tmdb=tmdb_id, meta=m)))
    items.append(("Podobné tituly",
                  "Container.Update(%s)" % build_url(action="recommend", media=media, tmdb=tmdb_id)))
    if media == "movie":
        items.append(("Hľadať znova",
                      "PlayMedia(%s)" % build_url(action="play", media="movie", tmdb=tmdb_id, refresh=1)))
        items.append(("Vybrať zdroj ručne",
                      "PlayMedia(%s)" % build_url(action="play", media="movie", tmdb=tmdb_id, manual=1)))
        items.append(("Označiť ako videné",
                      "RunPlugin(%s)" % build_url(action="watched", media="movie", tmdb=tmdb_id, value=1, meta=m)))
        items.append(("Označiť ako nevidené",
                      "RunPlugin(%s)" % build_url(action="watched", media="movie", tmdb=tmdb_id, value=0)))
    if extra:
        items.extend(extra)
    return items


def media_item(r, media, genre_map=None, progress=None, fav_keys=None, extra_menu=None):
    """Položka filmu (prehrateľná) alebo seriálu (priečinok so sezónami)."""
    meta = meta_from_result(r, media)
    tmdb_id = r["id"]
    label = meta["title"]
    if meta["year"]:
        label = "%s (%d)" % (label, meta["year"])
    li = xbmcgui.ListItem(label, offscreen=True)
    tag = li.getVideoInfoTag()
    tag.setTitle(meta["title"])
    tag.setOriginalTitle(meta["original"])
    tag.setPlot(meta["plot"])
    if meta["year"]:
        tag.setYear(meta["year"])
    if meta["date"]:
        tag.setPremiered(meta["date"])
    if meta["rating"]:
        tag.setRating(float(meta["rating"]), int(meta["votes"]), "tmdb", True)
    if genre_map:
        tag.setGenres([genre_map[g] for g in meta["genre_ids"] if g in genre_map])
    tag.setUniqueIDs({"tmdb": str(tmdb_id)}, "tmdb")
    _set_art(li, meta["poster"], meta["backdrop"])
    is_fav = bool(fav_keys) and ("%s:%s" % (media, tmdb_id)) in fav_keys

    if media == "movie":
        tag.setMediaType("movie")
        if progress:
            if progress.get("watched"):
                tag.setPlaycount(1)
            if progress.get("position") and progress.get("total"):
                tag.setResumePoint(progress["position"], progress["total"])
        li.setProperty("IsPlayable", "true")
        url = build_url(action="play", media="movie", tmdb=tmdb_id)
        li.addContextMenuItems(_menu("movie", tmdb_id, meta, is_fav, extra_menu))
        return url, li, False

    tag.setMediaType("tvshow")
    tag.setTvShowTitle(meta["title"])
    url = build_url(action="seasons", tmdb=tmdb_id)
    li.addContextMenuItems(_menu("tv", tmdb_id, meta, is_fav, extra_menu))
    return url, li, True


def season_item(show, s):
    label = s.get("name") or ("Séria %d" % s["season_number"])
    li = xbmcgui.ListItem(label, offscreen=True)
    tag = li.getVideoInfoTag()
    tag.setMediaType("season")
    tag.setTitle(label)
    tag.setTvShowTitle(show.get("name", ""))
    tag.setSeason(s["season_number"])
    tag.setPlot(s.get("overview") or show.get("overview") or "")
    if s.get("air_date"):
        tag.setPremiered(s["air_date"])
        tag.setYear(_year(s["air_date"]))
    _set_art(li, s.get("poster_path") or show.get("poster_path"), show.get("backdrop_path"))
    url = build_url(action="episodes", tmdb=show["id"], season=s["season_number"])
    return url, li, True


def episode_meta(show, e):
    return {
        "title": e.get("name") or "",
        "show": show.get("name") or "",
        "year": _year(show.get("first_air_date")),
        "plot": e.get("overview") or "",
        "poster": show.get("poster_path") or "",
        "backdrop": show.get("backdrop_path") or "",
        "still": e.get("still_path") or "",
        "date": e.get("air_date") or "",
        "season": e.get("season_number"),
        "episode": e.get("episode_number"),
        "runtime": e.get("runtime") or 0,
    }


def episode_item(show, e, progress=None, label_prefix=True, extra_menu=None):
    m = episode_meta(show, e)
    s_no, e_no = m["season"], m["episode"]
    label = "%dx%02d  %s" % (s_no, e_no, m["title"]) if label_prefix else m["title"]
    li = xbmcgui.ListItem(label, offscreen=True)
    tag = li.getVideoInfoTag()
    tag.setMediaType("episode")
    tag.setTitle(m["title"])
    tag.setTvShowTitle(m["show"])
    tag.setSeason(s_no)
    tag.setEpisode(e_no)
    tag.setPlot(m["plot"])
    if m["date"]:
        tag.setFirstAired(m["date"])
        tag.setPremiered(m["date"])
    if m["runtime"]:
        tag.setDuration(int(m["runtime"]) * 60)
    if e.get("vote_average"):
        tag.setRating(float(e["vote_average"]), int(e.get("vote_count") or 0), "tmdb", True)
    if progress:
        if progress.get("watched"):
            tag.setPlaycount(1)
        if progress.get("position") and progress.get("total"):
            tag.setResumePoint(progress["position"], progress["total"])
    still = image(m["still"], STILL) if m["still"] else None
    _set_art(li, m["poster"], m["backdrop"], thumb=still)
    li.setProperty("IsPlayable", "true")
    url = build_url(action="play", media="episode", tmdb=show["id"], season=s_no, episode=e_no)
    meta_json = json.dumps(m, separators=(",", ":"))
    menu = [
        ("Hľadať znova", "PlayMedia(%s)" % build_url(
            action="play", media="episode", tmdb=show["id"], season=s_no, episode=e_no, refresh=1)),
        ("Vybrať zdroj ručne", "PlayMedia(%s)" % build_url(
            action="play", media="episode", tmdb=show["id"], season=s_no, episode=e_no, manual=1)),
        ("Označiť ako videné", "RunPlugin(%s)" % build_url(
            action="watched", media="episode", tmdb=show["id"], season=s_no, episode=e_no,
            value=1, meta=meta_json)),
        ("Označiť ako nevidené", "RunPlugin(%s)" % build_url(
            action="watched", media="episode", tmdb=show["id"], season=s_no, episode=e_no, value=0)),
    ]
    if extra_menu:
        menu.extend(extra_menu)
    li.addContextMenuItems(menu)
    return url, li, False


def stored_item(row, media):
    """Položka z uloženého záznamu (obľúbené) bez volania TMDB."""
    meta = json.loads(row["meta"] or "{}")
    r = {
        "id": row["tmdb"], "title": meta.get("title"), "name": meta.get("title"),
        "original_title": meta.get("original"), "original_name": meta.get("original"),
        "overview": meta.get("plot"), "poster_path": meta.get("poster"),
        "backdrop_path": meta.get("backdrop"), "vote_average": meta.get("rating"),
        "vote_count": meta.get("votes"), "genre_ids": meta.get("genre_ids") or [],
        "release_date": meta.get("date"), "first_air_date": meta.get("date"),
    }
    return r
