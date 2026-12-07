# -*- coding: utf-8 -*-
"""Súlad nastavení, jazykových textov a akcií doplnku."""
import glob
import os
import re
import xml.etree.ElementTree as ET

import pytest

ADDON = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "plugin.video.platno")
LANGS = ("sk_sk", "en_gb")


def _po(lang):
    with open(os.path.join(ADDON, "resources/language/resource.language.%s/strings.po" % lang),
              encoding="utf-8") as fh:
        return fh.read()


def _settings():
    return ET.parse(os.path.join(ADDON, "resources/settings.xml")).getroot()


def _code():
    files = glob.glob(os.path.join(ADDON, "resources/lib/*.py")) + [os.path.join(ADDON, "service.py")]
    return "".join(open(f, encoding="utf-8").read() for f in files)


def _routes():
    src = open(os.path.join(ADDON, "resources/lib/routes.py"), encoding="utf-8").read()
    return set(re.findall(r'"(\w+)":\s*\w+', src[src.index("ROUTES = {"):]))


@pytest.mark.parametrize("lang", LANGS)
def test_string_ids_unique(lang):
    ids = re.findall(r'msgctxt "#(\d+)"', _po(lang))
    dup = sorted({i for i in ids if ids.count(i) > 1})
    assert dup == [], "Duplicitné texty v %s: %s" % (lang, dup)


@pytest.mark.parametrize("lang", LANGS)
def test_every_settings_label_has_text(lang):
    have = set(re.findall(r'msgctxt "#(\d+)"', _po(lang)))
    need = set()
    for el in _settings().iter():
        for v in (el.get("label"), el.text if el.tag == "heading" else None):
            if v and v.strip().isdigit():
                need.add(v.strip())
    assert sorted(need - have) == []


def test_settings_actions_have_routes():
    routes = _routes()
    for d in _settings().iter("data"):
        m = re.search(r"action=(\w+)", d.text or "")
        if m:
            assert m.group(1) in routes, m.group(1)


def test_settings_used_in_code_exist():
    ids = {s.get("id") for s in _settings().iter("setting")}
    code = _code()
    used = set(re.findall(r's_(?:int|bool|str)\("(\w+)"', code)) | set(re.findall(r'set_str\("(\w+)"', code))
    assert sorted(used - ids) == []


def test_internal_links_have_routes():
    routes = _routes() | {"play"}
    actions = set(re.findall(r'action="(\w+)"', _code()))
    assert sorted(actions - routes) == []


def test_assets_exist():
    root = ET.parse(os.path.join(ADDON, "addon.xml")).getroot()
    for tag in ("icon", "fanart"):
        el = root.find(".//assets/" + tag)
        assert el is not None and os.path.isfile(os.path.join(ADDON, el.text)), tag


def test_service_extension_matches_kodi21_schema():
    """kodi-addon-checker (omega) nepovolí atribút start; predvolené spustenie je pri prihlásení."""
    root = ET.parse(os.path.join(ADDON, "addon.xml")).getroot()
    ext = [e for e in root.iter("extension") if e.get("point") == "xbmc.service"]
    assert ext and "start" not in ext[0].attrib


@pytest.mark.parametrize("entry", ["main.py", "service.py"])
def test_entry_points_are_short(entry):
    """Pravidlo Kodi repozitára: vstupný súbor najviac 15 riadkov, logika v resources/lib."""
    with open(os.path.join(ADDON, entry), encoding="utf-8") as fh:
        lines = [l for l in fh if l.strip()]
    assert len(lines) <= 15, "%s má %d riadkov" % (entry, len(lines))
