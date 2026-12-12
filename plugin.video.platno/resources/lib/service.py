# -*- coding: utf-8 -*-
"""Služba: ukladá priebeh pozerania, posúva na uloženú pozíciu a ponúka ďalšiu epizódu."""
import json
import time

import xbmc
import xbmcgui

from .kodiutils import HOME, NOW_PROP, build_url, get_db, s_bool, s_int, log
from .nextup import advance, next_episode


SAVE_EVERY = 60   # s; priebeh sa ukladá aj počas prehrávania (vypnutá TV, Android zabije Kodi)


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
        self.last_save = time.time()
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
        now = time.time()
        if self.total and now - getattr(self, "last_save", now) >= SAVE_EVERY:
            self.last_save = now
            item = self.item
            get_db().save_progress(item["media"], item["tmdb"], item.get("season"), item.get("episode"),
                                   self.position, self.total, item.get("meta") or {})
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
            advance(item["tmdb"], item["season"], item["episode"])
        elif position > 60:
            # epizóda je rozpozeraná a ukáže sa v Pokračovať sama; kratšie spustenie
            # (zlý zdroj, omyl) nechá v Pokračovať ponúknutú epizódu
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
        # odpočet skončí aspoň 2 s pred koncom videa, nie až keď Kodi zatvára prehrávač
        secs = max(1, int(min(countdown, remaining - 2)))
        # yesnocustom: Späť vráti -1 (zrušiť), odpočet aj „Prehrať teraz“ vrátia 0, „Zrušiť“ 1
        choice = xbmcgui.Dialog().yesnocustom(
            "Ďalšia epizóda",
            "%dx%02d  %s\nSpustí sa automaticky o %d s." % (s_no, e_no, e.get("name", ""), secs),
            "", nolabel="Prehrať teraz", yeslabel="Zrušiť", autoclose=secs * 1000)
        if choice != 0:
            return
        like = json.dumps({"quality": item.get("quality"), "lang": item.get("lang")})
        # aktuálnu epizódu ulož ako dopozeranú a prepni na ďalšiu
        self.position = self.total
        self.save(finished=True)
        url = build_url(action="play", media="episode", tmdb=item["tmdb"], season=s_no,
                        episode=e_no, like=like)
        # Player.Open prepne bežiace video na ďalšie (ako Up Next); stop() a PlayMedia o chvíľu
        # neskôr trafili Kodi pri zatváraní prehrávača a na Android TV ho zhodili
        xbmc.executeJSONRPC(json.dumps({"jsonrpc": "2.0", "id": 1, "method": "Player.Open",
                                        "params": {"item": {"file": url}}}))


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

