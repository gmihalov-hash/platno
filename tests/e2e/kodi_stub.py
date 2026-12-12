# -*- coding: utf-8 -*-
"""Náhrada modulov Kodi (xbmc, xbmcgui, xbmcplugin, xbmcaddon, xbmcvfs) pre testy tokov.

Dialógy odpovedajú zo skriptu (Kodi.answers), všetko, čo doplnok zobrazí alebo
zavolá, sa zaznamená do Kodi.log, aby to testy mohli overiť.
"""
import types


class Kodi(object):
    """Stav jednej simulovanej relácie Kodi."""

    def __init__(self, profile):
        self.profile = profile
        self.settings = {}
        self.answers = {}          # metóda dialógu -> zoznam odpovedí
        self.log = []              # (druh, údaje)
        self.directory = None      # posledný vykreslený priečinok
        self.resolved = None       # (succeeded, path) z setResolvedUrl
        self.builtins = []
        self.rpc = []            # JSON-RPC požiadavky (xbmc.executeJSONRPC)
        self.autoclose = []      # autoclose dialógov yesnocustom v ms
        self.properties = {}
        self.played = []
        self.info = {"Network.IPAddress": "192.168.1.20"}
        self.windows = []

    # --- skript odpovedí
    def answer(self, method, *values):
        self.answers.setdefault(method, []).extend(values)

    def _next(self, method, default):
        q = self.answers.get(method)
        if q:
            return q.pop(0)
        return default

    def events(self, kind):
        return [d for k, d in self.log if k == kind]


def install(kodi):
    """Vráti slovník falošných modulov pre sys.modules."""
    # ------------------------------------------------------------------ xbmc
    xbmc = types.ModuleType("xbmc")
    xbmc.LOGDEBUG, xbmc.LOGINFO, xbmc.LOGWARNING, xbmc.LOGERROR = 0, 1, 2, 3

    def _log(msg, level=1):
        kodi.log.append(("log", msg))
    xbmc.log = _log
    xbmc.executebuiltin = lambda cmd, *a: kodi.builtins.append(cmd)

    def _rpc(query):
        import json as _json
        kodi.rpc.append(_json.loads(query))
        return '{"id": 1, "jsonrpc": "2.0", "result": "OK"}'
    xbmc.executeJSONRPC = _rpc
    xbmc.sleep = lambda ms: None
    def _info(label):
        v = kodi.info.get(label, "")
        if isinstance(v, list):   # postupné hodnoty: Kodi vráti najprv „Busy“, potom skutočnú hodnotu
            return v.pop(0) if len(v) > 1 else v[0]
        return v
    xbmc.getInfoLabel = _info

    class Player(object):
        def __init__(self):
            pass

        def play(self, item=None, listitem=None, *a):
            kodi.played.append((item, listitem))

        def isPlayingVideo(self):
            return False

        def stop(self):
            kodi.log.append(("player_stop", None))

        def seekTime(self, t):
            kodi.log.append(("seek", t))

    class Monitor(object):
        def abortRequested(self):
            return True

        def waitForAbort(self, t=0):
            return True
    xbmc.Player, xbmc.Monitor = Player, Monitor

    # ------------------------------------------------------------------ xbmcaddon
    xbmcaddon = types.ModuleType("xbmcaddon")

    class Addon(object):
        def __init__(self, addon_id=None):
            pass

        def getAddonInfo(self, key):
            return {"id": "plugin.video.platno", "name": "Plátno", "icon": "icon.png",
                    "fanart": "fanart.jpg", "profile": kodi.profile}.get(key, "")

        def getSettingString(self, key):
            return str(kodi.settings.get(key, ""))

        def getSettingInt(self, key):
            if key not in kodi.settings:
                raise RuntimeError("nastavenie %s neexistuje" % key)
            return int(kodi.settings[key])

        def getSettingBool(self, key):
            if key not in kodi.settings:
                raise RuntimeError("nastavenie %s neexistuje" % key)
            return bool(kodi.settings[key])

        def setSettingString(self, key, value):
            kodi.settings[key] = value
    xbmcaddon.Addon = Addon

    # ------------------------------------------------------------------ xbmcvfs
    xbmcvfs = types.ModuleType("xbmcvfs")
    xbmcvfs.translatePath = lambda p: p

    # ------------------------------------------------------------------ xbmcgui
    xbmcgui = types.ModuleType("xbmcgui")
    xbmcgui.ALPHANUM_HIDE_INPUT = 2

    class InfoTag(object):
        def __init__(self):
            self.data = {}

        def __getattr__(self, name):
            if name.startswith("set"):
                def setter(*args):
                    self.data[name[3:].lower()] = args[0] if len(args) == 1 else args
                return setter
            raise AttributeError(name)

    class ListItem(object):
        def __init__(self, label="", label2="", path="", offscreen=False):
            self.label, self.label2, self.path = label, label2, path
            self.art, self.props, self.menu = {}, {}, []
            self.tag = InfoTag()

        def setArt(self, art):
            self.art.update(art)

        def setProperty(self, k, v):
            self.props[k] = v

        def getVideoInfoTag(self):
            return self.tag

        def addContextMenuItems(self, items):
            self.menu.extend(items)

        def setLabel(self, label):
            self.label = label

        def getLabel(self):
            return self.label

        def getPath(self):
            return self.path

    class Dialog(object):
        def notification(self, heading, msg, icon=None, ms=None, *a):
            kodi.log.append(("notify", msg))

        def ok(self, heading, msg):
            kodi.log.append(("ok", msg))
            return True

        def yesno(self, heading, msg, nolabel="", yeslabel="", autoclose=0, **kw):
            kodi.log.append(("yesno", msg))
            return kodi._next("yesno", False)

        def yesnocustom(self, heading, msg, customlabel="", nolabel="", yeslabel="", autoclose=0, **kw):
            """Kodi: -1 Späť, 0 nie (aj po odpočte), 1 áno, 2 vlastné tlačidlo."""
            kodi.log.append(("yesnocustom", msg))
            kodi.autoclose.append(autoclose)
            return kodi._next("yesnocustom", 0)

        def select(self, heading, items, *a, **kw):
            labels = [i.label if isinstance(i, ListItem) else i for i in items]
            kodi.log.append(("select", (heading, labels)))
            return kodi._next("select", -1)

        def multiselect(self, heading, items, preselect=None, **kw):
            kodi.log.append(("multiselect", (heading, list(items))))
            return kodi._next("multiselect", None)

        def contextmenu(self, items):
            kodi.log.append(("contextmenu", list(items)))
            return kodi._next("contextmenu", -1)

        def input(self, heading, default="", type=0, option=0, autoclose=0):
            kodi.log.append(("input", heading))
            return kodi._next("input", "")

        def numeric(self, kind, heading, default=""):
            kodi.log.append(("numeric", heading))
            return kodi._next("numeric", "")

    class DialogProgressBG(object):
        def create(self, heading, msg=""):
            kodi.log.append(("progress", msg))

        def update(self, *a, **kw):
            pass

        def close(self):
            pass

    class Window(object):
        def __init__(self, wid=10000):
            pass

        def setProperty(self, k, v):
            kodi.properties[k] = v

        def getProperty(self, k):
            return kodi.properties.get(k, "")

        def clearProperty(self, k):
            kodi.properties.pop(k, None)

    class _Control(object):
        _next_id = [3000]

        def __init__(self, *args, **kw):
            self.args, self.kw, self.text = args, kw, None
            _Control._next_id[0] += 1
            self.cid = _Control._next_id[0]

        def setText(self, text):
            self.text = text

        def getId(self):
            return self.cid

    class WindowDialog(object):
        def __init__(self):
            self.controls, self.shown = [], False
            kodi.windows.append(self)

        def addControl(self, c):
            self.controls.append(c)

        def show(self):
            self.shown = True

        def close(self):
            self.shown = False

        def doModal(self):
            pass

    xbmcgui.WindowDialog = WindowDialog
    xbmcgui.ControlImage = type("ControlImage", (_Control,), {})
    xbmcgui.ControlLabel = type("ControlLabel", (_Control,), {})
    xbmcgui.ControlTextBox = type("ControlTextBox", (_Control,), {})
    xbmcgui.ListItem, xbmcgui.Dialog = ListItem, Dialog
    xbmcgui.DialogProgressBG, xbmcgui.Window = DialogProgressBG, Window

    # ------------------------------------------------------------------ xbmcplugin
    xbmcplugin = types.ModuleType("xbmcplugin")
    xbmcplugin.SORT_METHOD_LABEL = 1
    state = {"items": []}

    def addDirectoryItems(handle, items, total=0):
        state["items"].extend(items)
        return True

    def addDirectoryItem(handle, url, li, isFolder=False, totalItems=0):
        state["items"].append((url, li, isFolder))
        return True

    def endOfDirectory(handle, succeeded=True, updateListing=False, cacheToDisc=True):
        kodi.directory = {"items": list(state["items"]), "succeeded": succeeded,
                          "content": state.get("content")}
        state["items"] = []

    def setContent(handle, content):
        state["content"] = content

    def setResolvedUrl(handle, succeeded, li):
        kodi.resolved = (succeeded, li.getPath() if succeeded else None, li)

    xbmcplugin.addDirectoryItems = addDirectoryItems
    xbmcplugin.addDirectoryItem = addDirectoryItem
    xbmcplugin.endOfDirectory = endOfDirectory
    xbmcplugin.setContent = setContent
    xbmcplugin.addSortMethod = lambda handle, method, *a: None
    xbmcplugin.setResolvedUrl = setResolvedUrl

    return {"xbmc": xbmc, "xbmcaddon": xbmcaddon, "xbmcvfs": xbmcvfs,
            "xbmcgui": xbmcgui, "xbmcplugin": xbmcplugin}
