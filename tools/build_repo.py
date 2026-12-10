#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Zostaví Kodi repozitár pre GitHub Pages.

Výstup (predvolene _site/):
  addons.xml, addons.xml.md5
  <addon_id>/<addon_id>-<verzia>.zip  (+ icon/fanart pre prehliadanie v Kodi)
  repository.platno-<verzia>.zip v koreni (na prvú inštaláciu cez Správcu súborov)
  index.html (zoznam odkazov, Kodi ho vie čítať ako HTTP zdroj)

Premenné prostredia:
  PAGES_URL       adresa GitHub Pages so záverečným lomítkom, napr. https://user.github.io/platno/
  TMDB_API_KEY    voliteľný kľúč, vloží sa len do zip balíka doplnku
"""
import argparse
import hashlib
import html
import os
import re
import shutil
import sys
import xml.etree.ElementTree as ET
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ADDONS = ["repository.platno", "plugin.video.platno"]
SKIP_DIRS = {"__pycache__", ".git", "tests"}
SKIP_FILES = {".DS_Store"}
SKIP_EXT = {".pyc", ".pyo"}


def read_addon(addon_dir, pages_url):
    path = os.path.join(addon_dir, "addon.xml")
    with open(path, encoding="utf-8") as fh:
        text = fh.read()
    text = text.replace("{PAGES_URL}", pages_url)
    root = ET.fromstring(text.encode("utf-8"))
    return root.get("id"), root.get("version"), text


def valid_tmdb_key(key):
    """TMDB v3 API kľúč má 32 hexadecimálnych znakov (secret s vlastným názvom ním nie je)."""
    return bool(re.match(r"^[0-9a-f]{32}$", key or ""))


def zip_addon(addon_dir, addon_id, version, addon_xml, out_dir, tmdb_key):
    os.makedirs(out_dir, exist_ok=True)
    zpath = os.path.join(out_dir, "%s-%s.zip" % (addon_id, version))
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as zf:
        for base, dirs, files in os.walk(addon_dir):
            dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
            for name in sorted(files):
                if name in SKIP_FILES or os.path.splitext(name)[1] in SKIP_EXT:
                    continue
                full = os.path.join(base, name)
                rel = os.path.relpath(full, addon_dir).replace(os.sep, "/")
                arc = addon_id + "/" + rel
                if rel == "addon.xml":
                    zf.writestr(arc, addon_xml)
                elif rel == "resources/lib/tmdb_key.py" and valid_tmdb_key(tmdb_key):
                    with open(full, encoding="utf-8") as fh:
                        src = fh.read()
                    src = re.sub(r'TMDB_API_KEY = ".*"', 'TMDB_API_KEY = "%s"' % tmdb_key, src)
                    zf.writestr(arc, src)
                else:
                    zf.write(full, arc)
    return zpath


def strip_decl(xml_text):
    return re.sub(r"^\s*<\?xml[^>]*\?>\s*", "", xml_text).strip()


def index_html(title, links):
    rows = "\n".join('<a href="%s">%s</a><br>' % (html.escape(h), html.escape(t)) for h, t in links)
    return ("<!DOCTYPE html>\n<html><head><meta charset=\"utf-8\"><title>%s</title></head>"
            "<body>\n<h1>%s</h1>\n%s\n</body></html>\n" % (html.escape(title), html.escape(title), rows))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(ROOT, "_site"))
    ap.add_argument("--pages-url", default=os.environ.get("PAGES_URL", ""))
    args = ap.parse_args()

    pages_url = args.pages_url
    if not pages_url:
        sys.exit("Chýba PAGES_URL (napr. https://user.github.io/platno/)")
    if not pages_url.endswith("/"):
        pages_url += "/"
    tmdb_key = os.environ.get("TMDB_API_KEY", "").strip()
    if tmdb_key and not valid_tmdb_key(tmdb_key):
        print("Upozornenie: TMDB_API_KEY nevyzerá ako TMDB kľúč (32 hex znakov), ostáva kľúč zo zdrojového kódu.")

    out = args.out
    if os.path.isdir(out):
        shutil.rmtree(out)
    os.makedirs(out)

    addon_blocks = []
    root_links = []
    for addon_id_dir in ADDONS:
        addon_dir = os.path.join(ROOT, addon_id_dir)
        addon_id, version, addon_xml = read_addon(addon_dir, pages_url)
        target = os.path.join(out, addon_id)
        zpath = zip_addon(addon_dir, addon_id, version, addon_xml, target,
                          tmdb_key if addon_id.startswith("plugin.") else "")
        for asset in ("resources/media/icon.png", "resources/media/fanart.jpg", "icon.png", "fanart.jpg"):
            src = os.path.join(addon_dir, asset)
            if os.path.isfile(src):
                shutil.copy(src, os.path.join(target, os.path.basename(asset)))
        zname = os.path.basename(zpath)
        with open(os.path.join(target, "index.html"), "w", encoding="utf-8") as fh:
            fh.write(index_html(addon_id, [(zname, zname)]))
        addon_blocks.append(strip_decl(addon_xml))
        root_links.append((addon_id + "/", addon_id + "/"))
        if addon_id.startswith("repository."):
            shutil.copy(zpath, os.path.join(out, zname))
            root_links.insert(0, (zname, zname))
        print("%s %s -> %s" % (addon_id, version, os.path.relpath(zpath, out)))

    addons_xml = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<addons>\n'
                  + "\n".join(addon_blocks) + "\n</addons>\n")
    ET.fromstring(addons_xml.encode("utf-8"))  # kontrola, že výsledok je platné XML
    with open(os.path.join(out, "addons.xml"), "w", encoding="utf-8") as fh:
        fh.write(addons_xml)
    with open(os.path.join(out, "addons.xml.md5"), "w", encoding="utf-8") as fh:
        fh.write(hashlib.md5(addons_xml.encode("utf-8")).hexdigest())
    with open(os.path.join(out, "index.html"), "w", encoding="utf-8") as fh:
        fh.write(index_html("Plátno", root_links))


if __name__ == "__main__":
    main()
