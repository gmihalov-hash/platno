# -*- coding: utf-8 -*-
"""Služba: ukladá priebeh pozerania, posúva na uloženú pozíciu a ponúka ďalšiu epizódu."""
import datetime
import json
import time

import xbmc
import xbmcgui

from resources.lib.kodiutils import (HOME, NOW_PROP, build_url, get_db, get_tmdb,
                                     s_bool, s_int, log)
from resources.lib.tmdb import TMDBError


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


def episode_meta(show, e):
    from resources.lib.ui import episode_meta as em
    return em(show, e)


class Player(xbmc.Player):
    def __init__(self):
        xbmc.Player.__init__(self)
        self.item = None
        self.position = 0.0
        self.total = 0.0
        self.prompted = False

    def onAVStarted(self):
        raw = HOME.getProperty(NOW_PROP)
        HOME.clearProperty(NOW_PROP)
        if not raw:
            self.item = None
            return
        try:
            self.item = json.loads(raw)
        except ValueError:
            self.item = None
            return
        if time.time() - float(self.item.get("ts") or 0) > 300:
            self.item = None  # zvyšok po neúspešnom spustení, nepatrí k tomuto videu
            return
        self.prompted = False
        self.position, self.total = 0.0, 0.0
        seek = float(self.item.get("seek") or 0)
        if seek > 0:
            xbmc.sleep(500)
            self.seekTime(seek)

    def onPlayBackStopped(self):
        self.save()

    def onPlayBackEnded(self):
        self.save(finished=True)

    def onPlayBackError(self):
        self.item = None

    def tick(self):
        if not self.item or not self.isPlayingVideo():
            return
        try:
            self.position = self.getTime()
            self.total = self.getTotalTime()
        except RuntimeError:
            return
        if self.item["media"] == "episode" and not self.prompted:
            self.maybe_prompt_next()

    def save(self, finished=False):
        item = self.item
        self.item = None
        if not item or not self.total:
            return
        position = self.total if finished else self.position
        db = get_db()
        watched = db.save_progress(item["media"], item["tmdb"], item.get("season"),
                                   item.get("episode"), position, self.total, item.get("meta") or {})
        if item["media"] != "episode":
            return
        if watched:
            nxt = next_episode(item["tmdb"], item["season"], item["episode"])
            if nxt:
                s_no, e_no, e, show = nxt
                db.set_nextup(item["tmdb"], s_no, e_no, episode_meta(show, e))
            else:
                db.remove_nextup(item["tmdb"])
        else:
            db.remove_nextup(item["tmdb"])

    def maybe_prompt_next(self):
        if not s_bool("next_episode", True):
            return
        countdown = max(5, s_int("next_countdown", 20))
        remaining = self.total - self.position
        if self.total <= 0 or remaining > countdown + 3:
            return
        self.prompted = True
        item = self.item
        nxt = next_episode(item["tmdb"], item["season"], item["episode"])
        if not nxt:
            return
        s_no, e_no, e, _ = nxt
        cancel = xbmcgui.Dialog().yesno(
            "Ďalšia epizóda",
            "%dx%02d  %s\nSpustí sa automaticky o %d s." % (s_no, e_no, e.get("name", ""), countdown),
            nolabel="Prehrať teraz", yeslabel="Zrušiť", autoclose=countdown * 1000)
        if cancel:
            return
        like = json.dumps({"quality": item.get("quality"), "lang": item.get("lang")})
        # aktuálnu epizódu ulož ako dopozeranú a prepni na ďalšiu
        self.position = self.total
        self.save(finished=True)
        self.stop()
        xbmc.sleep(800)
        url = build_url(action="play", media="episode", tmdb=item["tmdb"], season=s_no,
                        episode=e_no, like=like)
        xbmc.executebuiltin("PlayMedia(%s)" % url)


def main():
    monitor = xbmc.Monitor()
    player = Player()
    log("Služba spustená")
    try:
        get_db().cache_purge()
    except Exception as exc:  # poškodená cache nesmie zastaviť službu
        log("Čistenie cache zlyhalo: %s" % exc, xbmc.LOGWARNING)
    while not monitor.abortRequested():
        player.tick()
        if monitor.waitForAbort(2):
            break
    log("Služba ukončená")


if __name__ == "__main__":
    main()
