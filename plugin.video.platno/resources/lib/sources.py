# -*- coding: utf-8 -*-
"""Rozpoznanie kvality a jazyka z názvu súboru, párovanie s titulom a zoradenie.

Webshare nemá metadáta o jazyku ani rozlíšení, všetko sa odvodzuje z názvu súboru.

Rozpoznanie jazyka a epizódy, fuzzy párovanie názvu (Diceov koeficient so silnou
a slabou zhodou) a dotazy s rokom sú prepísané do Pythonu podľa projektu
Coffei/webshare-stremio-addon (https://github.com/Coffei/webshare-stremio-addon),
licencia GPL-3.0.
"""
import hashlib
import re
import unicodedata

QUALITY_LABELS = {2160: "4K", 1080: "1080p", 720: "720p", 480: "SD", 0: "?"}

# režimy poradia kvality (nastavenie quality_mode)
QUALITY_ORDER = {
    0: [1080, 720, 2160, 0, 480],   # 1080p prvé, 4K na konci
    1: [2160, 1080, 720, 0, 480],   # 4K prvé
    2: [1080, 720, 0, 480],         # 4K skryté
}

# pevné poradie jazykov; "dub" a "sub" sú dabing a titulky bez uvedeného jazyka
LANG_ORDER = ["cz_dub", "sk_dub", "dub", "cz_sub", "sk_sub", "sub", "orig"]
LANG_LABELS = {
    "sk_dub": "SK dabing", "cz_dub": "CZ dabing", "dub": "Dabing",
    "sk_sub": "SK titulky", "cz_sub": "CZ titulky", "sub": "Titulky",
    "orig": "Originál",
}

STRONG_MATCH = 0.5   # zhoda názvu titulu vyčlenená z mena súboru
GOOD_MATCH = 0.75    # pod touto zhodou ide skôr o iný film s podobným názvom (Matrix Reloaded)
WEAK_MATCH = 0.3     # zhoda s celým menom súboru

VIDEO_EXT = {"mkv", "mp4", "avi", "m4v", "ts", "m2ts", "wmv", "mov", "mpg", "mpeg", "webm"}
_JUNK = {"sample", "trailer", "teaser", "ukazka"}

# ------------------------------------------------------------------ text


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


def _stem(name):
    """Meno súboru bez prípony."""
    base, dot, ext = (name or "").rpartition(".")
    if dot and 1 <= len(ext) <= 5 and ext.isalnum():
        return base
    return name or ""


# ------------------------------------------------------------------ kvalita


def detect_quality(name):
    n = re.sub(r" dts hd( ma)? ", " dts ", normalize(name))   # DTS-HD je zvuk, nie rozlíšenie
    if re.search(r" (2160p|4k|uhd|2160) ", n):
        return 2160
    if re.search(r" (1080p|1080i|1080|fhd|fullhd) ", n):
        return 1080
    if re.search(r" (720p|720|hd) ", n):
        return 720
    if re.search(r" (480p|576p|360p|dvdrip|xvid|divx|dvd|vhsrip|tvrip|sd) ", n):
        return 480
    return 0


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


# ------------------------------------------------------------------ jazyk

_N = r"[\W_]"   # znak, ktorý nie je písmeno ani číslica

_LANG_MAP = {
    "CZECH": "CZ", "CZ": "CZ", "CZE": "CZ", "CS": "CZ", "CES": "CZ",
    "ČEŠTINA": "CZ", "ČESKY": "CZ", "CESTINA": "CZ", "CESKY": "CZ",
    "EN": "EN", "ENG": "EN",
    "SLOVAK": "SK", "SLOVENSKY": "SK", "SK": "SK", "SLO": "SK", "SLK": "SK",
    "SLOVENČINA": "SK", "SLOVENCINA": "SK",
}
_CODES = "|".join(sorted(_LANG_MAP, key=len, reverse=True))
_SUB_KW = "tit|titulky|subs|sub"
_AUDIO_KW = "audio|dabing|dab|dubbing|dub"

_SUB_RE = re.compile(
    r"(?:^|%s)(?:%s)%s*(%s)(?:%s|$)" % (_N, _SUB_KW, _N, _CODES, _N)
    + r"|(?:^|%s)(%s)%s*(?:%s)(?:%s|$)" % (_N, _CODES, _N, _SUB_KW, _N),
    re.IGNORECASE)
_TIGHT = r"[-+/&]"   # spojenie jazykov v jednom údaji: cz-sk, CZ+SK
_SUB_CHAIN_RE = re.compile(
    r"(?:^|%s)((?:%s)(?:%s(?:%s))+)%s*(?:%s)(?:%s|$)" % (_N, _CODES, _TIGHT, _CODES, _N, _SUB_KW, _N),
    re.IGNORECASE)
_DUB_RE = re.compile(
    r"(?:^|%s)(%s)%s*(?:%s)(?:%s|$)" % (_N, _CODES, _N, _AUDIO_KW, _N), re.IGNORECASE)
_GLUED_RE = re.compile(r"(?<![a-z])(cz)(sk)(?![a-z])|(?<![a-z])(sk)(cz)(?![a-z])", re.IGNORECASE)
_GENERAL_RE = re.compile(
    r"(?:^|%s)(%s)(?=%s|$)" % (_N, _CODES, _N)
    + r"|(%s)(?:%s)" % (_CODES, _AUDIO_KW),
    re.IGNORECASE)

_DUB_WORDS = {"dab", "dabing", "dabbing", "dub", "dubbing", "dabingem"}
_SUB_WORDS = {"tit", "titulky", "titl", "sub", "subs", "subtitles", "titulkami"}


def detect_languages(name):
    """Vráti (jazyky zvuku, jazyky titulkov) ako množiny kódov CZ/SK/EN."""
    audio, subs = set(), set()
    name = _GLUED_RE.sub(lambda m: "-".join(g for g in m.groups() if g), name or "")
    for m in _SUB_CHAIN_RE.finditer(name):
        for code in re.split(_TIGHT, m.group(1)):
            if _LANG_MAP.get(code.upper()):
                subs.add(_LANG_MAP[code.upper()])
    for m in _SUB_RE.finditer(name):
        for grp in m.groups():
            code = _LANG_MAP.get((grp or "").upper())
            if code:
                subs.add(code)
    for m in _DUB_RE.finditer(name):
        # „CZ dabing + CZ titulky“: jazyk pri slove dabing je zvuk, aj keď má aj titulky
        audio.add(_LANG_MAP[m.group(1).upper()])
    for m in _GENERAL_RE.finditer(name):
        for grp in m.groups():
            code = _LANG_MAP.get((grp or "").upper())
            if code and code not in subs:
                audio.add(code)
    return audio, subs


def detect_lang(name):
    """Jeden z kódov LANG_ORDER."""
    audio, subs = detect_languages(name)
    toks = set(tokens(name))
    raw = strip_accents(name).lower()
    if "CZ" in audio:
        return "cz_dub"
    if "SK" in audio:
        return "sk_dub"
    if toks & _DUB_WORDS or "dabing" in raw:
        return "dub"
    if "CZ" in subs:
        return "cz_sub"
    if "SK" in subs:
        return "sk_sub"
    if not subs and (toks & _SUB_WORDS or "titulk" in raw):
        return "sub"
    return "orig"


# ------------------------------------------------------------------ epizóda

_EP_STANDARD = re.compile(
    r"(?:^|%s)(?:(?:s|season\s*)(\d{1,2})%s*(?:e|ep|episode\s*)(\d{1,3})"
    r"|(\d{1,2})(?!%sx26[456])%s*(?:x|×)%s*(\d{1,3}))(?:%s|$)" % (_N, _N, _N, _N, _N, _N),
    re.IGNORECASE)
_EP_ONLY = re.compile(
    r"(?:^|%s)(?:(?:e|ep|episode|#|part|pt)%s*(\d{1,3}))(?:%s|$)" % (_N, _N, _N),
    re.IGNORECASE)
_EP_CZSK = re.compile(
    r"(\d{1,2})\s?(?:serie|seria|season|sezona)\s?(\d{1,3})\s?(?:dil|diel|cast|epizoda|ep)")


def detect_episode(name):
    """(séria, epizóda) alebo None. Samotné E01 / Part 1 sa berie ako 1. séria."""
    stem = _stem(name)
    m = _EP_STANDARD.search(stem)
    if m:
        if m.group(1) and m.group(2):
            return int(m.group(1)), int(m.group(2))
        return int(m.group(3)), int(m.group(4))
    n = re.sub(r"[._\-]+", " ", strip_accents(stem).lower())
    m = _EP_CZSK.search(n)
    if m:
        return int(m.group(1)), int(m.group(2))
    m = _EP_ONLY.search(stem)
    if m:
        return 1, int(m.group(1))
    return None


def detect_years(name):
    return [int(y) for y in re.findall(r"(?<!\d)(19[0-9]{2}|20[0-9]{2})(?!\d)", name)]


# ------------------------------------------------------------------ zhoda názvu

_STOP = {
    "2160p", "1080p", "1080i", "720p", "576p", "480p", "360p", "4k", "uhd", "fhd", "fullhd",
    "bluray", "bdrip", "brrip", "bd", "webrip", "webdl", "web", "dl", "hdtv", "tvrip",
    "dvdrip", "dvd", "vhsrip", "hdrip", "x264", "x265", "h264", "h265", "hevc", "avc",
    "xvid", "divx", "hdr", "hdr10", "dv", "remux", "proper", "repack", "unrated",
    "cz", "sk", "cze", "czech", "cs", "slo", "slk", "slovak", "en", "eng", "czsk", "skcz",
    "dabing", "dab", "dub", "dubbing", "titulky", "tit", "sub", "subs", "dual", "multi",
    "mkv", "avi", "mp4",
}
_EP_TOKEN = re.compile(r"^(s\d{1,2}e\d{1,3}|s\d{1,2}|\d{1,2}x\d{1,3}|e\d{1,3}|ep\d{1,3})$")


def _title_part(name, keep_years=()):
    """Názov titulu z mena súboru: slová pred rokom, kvalitou, jazykom či epizódou.

    Vráti (názov, rok alebo None). Rok, ktorý je súčasťou názvu titulu, sa preskočí.
    """
    toks = tokens(_stem(name))
    for i, t in enumerate(toks):
        if i == 0:
            continue
        if re.match(r"^(19|20)\d{2}$", t) and int(t) not in keep_years:
            return " ".join(toks[:i]), int(t)
        if t in _STOP or _EP_TOKEN.match(t):
            return " ".join(toks[:i]), None
    return " ".join(toks), None


_NUM_WORDS = {
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8,
    "nine": 9, "ten": 10, "eleven": 11, "twelve": 12,
    "ii": 2, "iii": 3, "iv": 4, "vi": 6, "vii": 7, "viii": 8, "ix": 9,
}
_CHANNELS = re.compile(r"(?<!\S)[2567] [01](?!\S)")   # 5.1, 7.1, 2.0 je zvuk


def _numbers(text):
    """Čísla dielu v názve (2, II, Two), bez rokov a kanálov zvuku."""
    out = set()
    for t in _CHANNELS.sub(" ", " ".join(tokens(text))).split():
        if re.match(r"^\d{1,3}$", t):
            out.add(int(t))
        elif t in _NUM_WORDS:
            out.add(_NUM_WORDS[t])
    return frozenset(out)


def numbers_match(name, titles):
    """Číslo dielu v mene súboru sedí s titulom (Toy Story 4 nie je Toy Story 3)."""
    part, _ = _title_part(name, _title_years(titles))
    found = _numbers(part)
    allowed = {_numbers(_clean(t)) for t in titles}
    if found in allowed:
        return True
    if found and frozenset() in allowed:
        # „Avatar 2 Cesta vody“ k titulu „Avatar: Cesta vody“: číslo vnútri, celý názov okolo neho.
        # „Shrek 2“ k titulu „Shrek“ číslo končí, ide o iný diel.
        toks = part.split()
        rest = " ".join(t for t in toks if not _numbers(t))
        inside = bool(toks) and not _numbers(toks[-1])
        return inside and any(similarity(rest, _clean(t)) >= GOOD_MATCH for t in titles)
    return False


def _clean(text):
    text = re.sub(r"(?i)subtitles|titulky", "", text or "")
    return " ".join(tokens(text))


def _bigrams(s):
    out = {}
    for i in range(len(s) - 1):
        bg = s[i:i + 2]
        out[bg] = out.get(bg, 0) + 1
    return out


def similarity(a, b):
    """Diceov koeficient nad dvojicami znakov, medzery sa ignorujú."""
    a = re.sub(r"\s+", "", a or "")
    b = re.sub(r"\s+", "", b or "")
    if a == b:
        return 1.0 if a else 0.0
    if len(a) < 2 or len(b) < 2:
        return 0.0
    ba = _bigrams(a)
    inter = 0
    for bg, cnt in _bigrams(b).items():
        if bg in ba:
            hit = min(cnt, ba[bg])
            inter += hit
    return 2.0 * inter / (len(a) - 1 + len(b) - 1)


def _match_titles(titles, suffix=""):
    """Názvy titulu a ich dvojice (napr. „SK názov / originál“) pre porovnanie."""
    base = []
    for t in titles:
        c = _clean(t)
        if c and c not in base:
            base.append(c)
    out = [c + suffix for c in base]
    for a in base:
        for b in base:
            if a != b:
                out.append(a + " " + b + suffix)
    return out


def _title_years(titles):
    years = set()
    for t in titles:
        years.update(detect_years(t))
    return years


def match_scores(name, titles, year=None):
    """(zhoda názvu titulu, zhoda celého mena súboru, rok v mene súboru)."""
    keep = _title_years(titles)
    part, part_year = _title_part(name, keep)
    use_year = bool(year and part_year and not keep)
    suffix = (" %d" % year) if use_year else ""
    candidates = _match_titles(titles, suffix)
    if not candidates:
        return 0.0, 0.0, part_year
    item = part + ((" %d" % part_year) if use_year else "")
    title_match = max(similarity(item, c) for c in candidates)
    full = _clean(_stem(name))
    plain = _match_titles(titles)
    name_match = max(similarity(full, c) for c in plain)
    return title_match, name_match, part_year


def title_matches(name, titles):
    """Silná alebo slabá zhoda názvu (bez ohľadu na rok)."""
    tm, nm, _ = match_scores(name, titles)
    return tm > STRONG_MATCH or nm > WEAK_MATCH


# ------------------------------------------------------------------ výber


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
    g.setdefault("strong", True)
    g.setdefault("match", 1.0)
    g.setdefault("provider", "ws")
    return g


_SIZE_RE = re.compile(r"(\d+(?:[.,]\d+)?)\s*(TB|GB|MB)\b", re.IGNORECASE)


def from_stremio(stream, provider="cztor"):
    """Stream z doplnku pre Stremio (CZtor) prevedie na zdroj Plátna.

    Kvalita a jazyk sa odvodia z mena súboru a textov streamu, titul aj epizódu
    už určil doplnok podľa IMDb id, preto je zhoda vždy silná."""
    from .cztor import play_url
    hints = stream.get("behaviorHints") or {}
    texts = [hints.get("filename") or "", stream.get("name") or "",
             stream.get("title") or "", stream.get("description") or ""]
    joined = " ".join(t.replace("\n", " ") for t in texts if t)
    first = next((t.split("\n")[0].strip() for t in (hints.get("filename"), stream.get("title"),
                                                      stream.get("description"), stream.get("name")) if t), "")
    size = hints.get("videoSize") or 0
    if not size:
        m = _SIZE_RE.search(joined)
        if m:
            mult = {"MB": 1024 ** 2, "GB": 1024 ** 3, "TB": 1024 ** 4}[m.group(2).upper()]
            size = int(float(m.group(1).replace(",", ".")) * mult)
    url = play_url(stream)
    g = {
        "ident": "%s:%s" % (provider, hashlib.md5((stream.get("url") or "").encode("utf-8")).hexdigest()[:12]),
        "name": first or joined[:120],
        "type": (hints.get("filename") or "").rsplit(".", 1)[-1].lower() if hints.get("filename") else "",
        "size": int(size), "positive": 0, "negative": 0, "password": False, "img": "",
        "provider": provider, "url": url,
    }
    g["ext"] = g["type"]
    g["quality"] = detect_quality(joined)
    g["lang"] = detect_lang(joined)
    g["extras"] = detect_extras(joined)
    g["episode"] = None
    g["years"] = []
    g["strong"] = True
    g["match"] = 1.0
    return g


def merge_sources(groups, quality_mode=0, year=None, big_gb=0):
    """Spojí zdroje z Webshare a CZtor do jedného zoznamu s rovnakým zoradením."""
    out = []
    for grp in groups:
        for g in grp:
            if quality_mode == 2 and g["quality"] == 2160:
                continue
            out.append(g)
    out.sort(key=lambda g: sort_key(g, quality_mode, year, big_gb))
    return out


def _score(g, titles, year):
    tm, nm, part_year = match_scores(g["name"], titles, year)
    g["match"] = tm
    g["name_match"] = nm
    g["strong"] = tm > STRONG_MATCH
    g["weak"] = nm > WEAK_MATCH
    g["part_year"] = part_year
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
    if not (g["strong"] or g["weak"]):
        return False
    if season is not None:
        return g["episode"] == (season, episode)
    if year and g.get("part_year") and not _title_years(titles):
        # rok sa môže líšiť o 1 podľa databázy a regionálnej premiéry
        if abs(g["part_year"] - year) > 1:
            return False
    if g["episode"]:
        # film: epizódu vyraď, okrem titulov s „Part“/„Episode“ v názve
        low = g["name"].lower()
        if not any(kw in low and any(kw in t.lower() for t in titles)
                   for kw in ("episode", "part")):
            return False
    return True


def is_oversize(g, big_gb):
    return bool(big_gb) and g["quality"] == 2160 and g.get("size", 0) > big_gb * 1024 ** 3


def sort_key(g, quality_mode=0, year=None, big_gb=0):
    q_order = QUALITY_ORDER.get(quality_mode, QUALITY_ORDER[0])
    q_rank = q_order.index(g["quality"]) if g["quality"] in q_order else len(q_order)
    l_rank = LANG_ORDER.index(g["lang"]) if g["lang"] in LANG_ORDER else len(LANG_ORDER)
    year_bonus = 0 if (year and year in g["years"]) else 1
    votes = g.get("positive", 0) - g.get("negative", 0)
    return (0 if g.get("strong", True) else 1,
            1 if is_oversize(g, big_gb) else 0,
            0 if g.get("match", 1.0) >= GOOD_MATCH else 1,
            l_rank, q_rank,
            -round(g.get("match", 1.0), 1),
            year_bonus, -votes, -g.get("size", 0))


def select_sources(files, titles, year=None, season=None, episode=None,
                   quality_mode=0, big_gb=0):
    seen = set()
    out = []
    for f in files:
        if not f.get("ident") or f["ident"] in seen:
            continue
        seen.add(f["ident"])
        g = _score(analyse(f), titles, year)
        if not is_candidate(g, titles, year, season, episode):
            continue
        if season is None and not numbers_match(g["name"], titles):
            g["strong"] = False   # iný diel série: zostane v zozname, ale sivý a na konci
        if quality_mode == 2 and g["quality"] == 2160:
            continue
        out.append(g)
    out.sort(key=lambda g: sort_key(g, quality_mode, year, big_gb))
    return out


def best_like(sources, quality=None, lang=None):
    """Pre automatické pokračovanie: zdroj s rovnakou kvalitou a jazykom ako predchádzajúci."""
    if not sources:
        return None
    strong = [g for g in sources if g.get("strong", True)] or sources
    for g in strong:
        if g["quality"] == quality and g["lang"] == lang:
            return g
    for g in strong:
        if g["lang"] == lang:
            return g
    return strong[0]


def human_size(size):
    size = float(size or 0)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if size < 1024 or unit == "TB":
            return ("%.1f %s" % (size, unit)) if unit in ("GB", "TB") else ("%d %s" % (size, unit))
        size /= 1024.0


PROVIDER_LABELS = {"ws": "WS", "cztor": "CZtor"}


def label(g, with_provider=False):
    parts = [QUALITY_LABELS.get(g["quality"], "?"), LANG_LABELS.get(g["lang"], g["lang"])]
    if with_provider:
        parts.insert(0, PROVIDER_LABELS.get(g.get("provider", "ws"), g.get("provider", "")))
    parts += g["extras"]
    parts.append(human_size(g["size"]))
    text = "  ·  ".join(parts)
    if not g.get("strong", True):
        # slabá zhoda: názov súboru sa s titulom zhoduje len čiastočne
        text = "[COLOR grey]%s[/COLOR]" % text
    return text


def search_queries(titles, season=None, episode=None, year=None):
    """Dotazy pre Webshare: každý unikátny názov, pri epizóde s SxxEyy a NxEE,
    pri filme aj s rokom (pomáha pri všeobecných názvoch ako Soul alebo Mother)."""
    bases = []
    for t in titles:
        base = " ".join(normalize(t).split())
        if base and base not in bases:
            bases.append(base)
    queries = []
    if season is not None:
        for base in bases:
            queries.append("%s S%02dE%02d" % (base, season, episode))
            queries.append("%s %dx%02d" % (base, season, episode))
        return queries
    queries.extend(bases)
    if year:
        queries.extend("%s %d" % (b, year) for b in bases)
    return queries
