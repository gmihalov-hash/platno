# -*- coding: utf-8 -*-
"""Ďalšia epizóda seriálu pre „Pokračovať v pozeraní“."""
import datetime

from .kodiutils import get_db, get_tmdb, log
from .tmdb import TMDBError
from .ui import episode_meta


def next_episode(tv_id, season, episode):
    """Vráti (sezóna, epizóda, dáta epizódy, show) nasledujúcej odvysielanej epizódy alebo None."""
    try:
        tm = get_tmdb()
        show = tm.details("tv", tv_id)
        eps = tm.season(tv_id, season).get("episodes", [])
        cand = [e for e in eps if e["episode_number"] == episode + 1]
        if not cand:
            numbers = sorted(s["season_number"] for s in show.get("seasons", [])
                             if s.get("season_number", 0) > season and s.get("episode_count"))
            if not numbers:
                return None
            nxt = tm.season(tv_id, numbers[0]).get("episodes", [])
            cand = nxt[:1]
        if not cand:
            return None
        e = cand[0]
        today = datetime.date.today().isoformat()
        if e.get("air_date") and e["air_date"] > today:
            return None
        return e["season_number"], e["episode_number"], e, show
    except TMDBError as exc:
        log("Ďalšia epizóda: %s" % exc)
        return None


def advance(tv_id, season, episode):
    """Epizóda je dopozeraná: do Pokračovať daj nasledujúcu, alebo seriál odtiaľ odober."""
    db = get_db()
    nxt = next_episode(tv_id, season, episode)
    if nxt:
        s_no, e_no, e, show = nxt
        db.set_nextup(tv_id, s_no, e_no, episode_meta(show, e))
    else:
        db.remove_nextup(tv_id)
