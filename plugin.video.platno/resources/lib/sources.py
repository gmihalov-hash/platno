# -*- coding: utf-8 -*-
"""Rozpoznanie kvality a jazyka z názvu súboru, párovanie s titulom a zoradenie.

Webshare nemá metadáta o jazyku ani rozlíšení, všetko sa odvodzuje z názvu súboru.
"""
import re
import unicodedata

QUALITY_LABELS = {2160: "4K", 1080: "1080p", 720: "720p", 480: "SD", 0: "?"}

# režimy poradia kvality (nastavenie quality_mode)
QUALITY_ORDER = {
    0: [1080, 720, 2160, 0, 480],   # 1080p prvé, 4K na konci
    1: [2160, 1080, 720, 0, 480],   # 4K prvé
    2: [1080, 720, 0, 480],         # 4K skryté
}

# jazykové preferencie (nastavenie lang_mode)
LANG_ORDER = {
    0: ["dub", "sub", "orig"],      # dabing, potom titulky
    1: ["sub", "dub", "orig"],      # titulky, potom dabing
    2: ["orig", "sub", "dub"],      # originál
}

VIDEO_EXT = {"mkv", "mp4", "avi", "m4v", "ts", "m2ts", "wmv", "mov", "mpg", "mpeg", "webm"}
_JUNK = {"sample", "trailer", "teaser", "ukazka"}

_CZSK = {"cz", "sk", "cze", "slo", "svk", "czech", "cesky", "cesky", "slovak", "slovensky",
         "czsk", "skcz", "cs"}
_DUB = {"dab", "dabing", "dabbing", "dub", "dubbing", "czdab", "skdab", "czdabing", "skdabing",
        "audiocz", "audiosk"}
_SUB = {"tit", "titulky", "titl", "sub", "subs", "subtitles", "cztit", "sktit", "cztitulky",
        "sktitulky", "czsub", "sksub", "forced"}


def strip_accents(text):
    text = unicodedata.normalize("NFKD", text or "")
    return "".join(c for c in text if not unicodedata.combining(c))


def normalize(text):
    text = strip_accents(text).lower()
    text = text.replace("&", " and ")
    text = re.sub(r"[^a-z0-9]+", " ", text)
    return " " + " ".join(text.split()) + " "


def tokens(text):
    return normalize(text).split()


def detect_quality(name):
    n = normalize(name)
    if re.search(r" (2160p|4k|uhd|2160) ", n):
        return 2160
    if re.search(r" (1080p|1080i|1080|fhd|fullhd) ", n):
        return 1080
    if re.search(r" (720p|720|hd) ", n):
        return 720
    if re.search(r" (480p|576p|360p|dvdrip|xvid|divx|dvd|vhsrip|tvrip|sd) ", n):
        return 480
    return 0


def detect_lang(name):
    """Vráti 'dub', 'sub' alebo 'orig'."""
    toks = set(tokens(name))
    raw = strip_accents(name).lower()
    has_sub = bool(toks & _SUB) or "titulk" in raw
    has_dub = bool(toks & _DUB) or "dabing" in raw
    has_czsk = bool(toks & _CZSK)
    if has_dub:
        return "dub"
    if has_sub:
        return "sub"
    if has_czsk:
        return "dub"
    return "orig"


def detect_extras(name):
    n = normalize(name)
    extras = []
    if re.search(r" (hdr|hdr10|hdr10plus) ", n):
        extras.append("HDR")
    if re.search(r" (dv|dovi|dolby vision) ", n):
        extras.append("DV")
    if re.search(r" (x265|h265|hevc) ", n):
        extras.append("HEVC")
    if re.search(r" (atmos) ", n):
        extras.append("Atmos")
    if re.search(r" (remux) ", n):
        extras.append("REMUX")
    return extras


_EP_PATTERNS = [
    re.compile(r"s(\d{1,2})\s?e(\d{1,3})"),
    re.compile(r"(?<!\d)(\d{1,2})x(\d{1,3})(?!\d)"),
    re.compile(r"(\d{1,2})\s?(?:serie|seria|season|sezona)\s?(\d{1,3})\s?(?:dil|diel|cast|epizoda|ep)"),
]


def detect_episode(name):
    n = strip_accents(name).lower()
    n = re.sub(r"[._\-]+", " ", n)
    for pat in _EP_PATTERNS:
        m = pat.search(n)
        if m:
            return int(m.group(1)), int(m.group(2))
    return None


def detect_years(name):
    return [int(y) for y in re.findall(r"(?<!\d)(19[0-9]{2}|20[0-9]{2})(?!\d)", name)]


def title_matches(name, titles):
    """Celý názov titulu musí byť v názve súboru ako súvislá postupnosť slov."""
    n = normalize(name)
    for t in titles:
        nt = normalize(t)
        if len(nt.strip()) < 2:
            continue
        if nt in n:
            return True
        # "Star Wars: Epizoda IV" vs "Star Wars Epizoda 4" -> skús bez dvojbodkovej časti
        short = normalize(re.split(r"[:\-–]", t)[0])
        if len(short.strip()) >= 4 and short != nt and short in n and len(short.split()) >= 2:
            return True
    return False


def analyse(f):
    """Doplní k súboru z Webshare odvodené vlastnosti."""
    name = f["name"]
    ext = (f.get("type") or name.rsplit(".", 1)[-1]).lower()
    g = dict(f)
    g["ext"] = ext
    g["quality"] = detect_quality(name)
    g["lang"] = detect_lang(name)
    g["extras"] = detect_extras(name)
    g["episode"] = detect_episode(name)
    g["years"] = detect_years(name)
    return g


def is_candidate(g, titles, year=None, season=None, episode=None):
    if g.get("password"):
        return False
    if g["ext"] not in VIDEO_EXT:
        return False
    if set(tokens(g["name"])) & _JUNK:
        return False
    if g["size"] and g["size"] < 50 * 1024 * 1024:
        return False
    if not title_matches(g["name"], titles):
        return False
    if season is not None:
        if g["episode"] != (season, episode):
            return False
    elif year:
        # film: rok v názve, ak je uvedený, musí sedieť (±1 kvôli rozdielom v dátumoch premiéry)
        if g["years"] and not any(abs(y - year) <= 1 for y in g["years"]):
            return False
        # epizóda seriálu so zhodným názvom nie je film
        if g["episode"]:
            return False
    return True


def sort_key(g, quality_mode=0, lang_mode=0, year=None):
    q_order = QUALITY_ORDER.get(quality_mode, QUALITY_ORDER[0])
    l_order = LANG_ORDER.get(lang_mode, LANG_ORDER[0])
    q_rank = q_order.index(g["quality"]) if g["quality"] in q_order else len(q_order)
    l_rank = l_order.index(g["lang"])
    year_bonus = 0 if (year and year in g["years"]) else 1
    votes = g.get("positive", 0) - g.get("negative", 0)
    return (l_rank, q_rank, year_bonus, -votes, -g.get("size", 0))


def select_sources(files, titles, year=None, season=None, episode=None,
                   quality_mode=0, lang_mode=0):
    seen = set()
    out = []
    for f in files:
        if not f.get("ident") or f["ident"] in seen:
            continue
        seen.add(f["ident"])
        g = analyse(f)
        if not is_candidate(g, titles, year, season, episode):
            continue
        if quality_mode == 2 and g["quality"] == 2160:
            continue
        out.append(g)
    out.sort(key=lambda g: sort_key(g, quality_mode, lang_mode, year))
    return out


def best_like(sources, quality=None, lang=None):
    """Pre automatické pokračovanie: zdroj s rovnakou kvalitou a jazykom ako predchádzajúci."""
    if not sources:
        return None
    for g in sources:
        if g["quality"] == quality and g["lang"] == lang:
            return g
    for g in sources:
        if g["lang"] == lang:
            return g
    return sources[0]


def human_size(size):
    size = float(size or 0)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if size < 1024 or unit == "TB":
            return ("%.1f %s" % (size, unit)) if unit in ("GB", "TB") else ("%d %s" % (size, unit))
        size /= 1024.0


LANG_LABELS = {"dub": "CZ/SK dabing", "sub": "CZ/SK titulky", "orig": "Originál"}


def label(g):
    parts = [QUALITY_LABELS.get(g["quality"], "?"), LANG_LABELS[g["lang"]]]
    parts += g["extras"]
    parts.append(human_size(g["size"]))
    return "  ·  ".join(parts)


def search_queries(titles, season=None, episode=None):
    """Dotazy pre Webshare: každý unikátny názov, pri epizóde s označením SxxEyy."""
    queries = []
    seen = set()
    for t in titles:
        base = " ".join(normalize(t).split())
        if not base or base in seen:
            continue
        seen.add(base)
        if season is not None:
            queries.append("%s S%02dE%02d" % (base, season, episode))
            queries.append("%s %dx%02d" % (base, season, episode))
        else:
            queries.append(base)
    return queries
