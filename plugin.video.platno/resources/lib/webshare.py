# -*- coding: utf-8 -*-
"""Klient Webshare.cz API (https://webshare.cz/apidoc/).

Bez závislosti na Kodi, aby sa dal testovať mimo neho.
"""
import hashlib
import xml.etree.ElementTree as ET

import requests

from .md5crypt import md5crypt
from .neterr import reason

API = "https://webshare.cz/api/"
HEADERS = {
    "Accept": "text/xml; charset=UTF-8",
    "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
    "User-Agent": "Platno/Kodi",
}
TIMEOUT = 20


class WebshareError(Exception):
    def __init__(self, message, code=None):
        Exception.__init__(self, message)
        self.code = code


class AuthError(WebshareError):
    pass


def hash_password(password, salt):
    return hashlib.sha1(md5crypt(password, salt).encode("utf-8")).hexdigest()


def password_digest(username, password):
    raw = (username + ":Webshare:" + password).encode("utf-8")
    return hashlib.md5(raw).hexdigest()


def _text(node, tag, default=""):
    el = node.find(tag)
    return el.text if el is not None and el.text is not None else default


def _int(node, tag):
    try:
        return int(_text(node, tag, "0"))
    except ValueError:
        return 0


def parse_files(root):
    files = []
    for f in root.findall("file"):
        files.append({
            "ident": _text(f, "ident"),
            "name": _text(f, "name"),
            "type": _text(f, "type"),
            "img": _text(f, "img"),
            "size": _int(f, "size"),
            "positive": _int(f, "positive_votes"),
            "negative": _int(f, "negative_votes"),
            "password": _text(f, "password") == "1",
        })
    return files


class Webshare(object):
    def __init__(self, token="", session=None):
        self.token = token or ""
        self.http = session or requests.Session()

    def _call(self, method, data=None, auth=True):
        data = dict(data or {})
        if auth and self.token:
            data["wst"] = self.token
        try:
            resp = self.http.post(API + method + "/", data=data, headers=HEADERS, timeout=TIMEOUT)
        except requests.RequestException as exc:
            raise WebshareError("Webshare nie je dostupný (%s)" % reason(exc))
        if resp.status_code != 200:
            raise WebshareError("Webshare vrátil HTTP %s" % resp.status_code)
        try:
            root = ET.fromstring(resp.content)
        except ET.ParseError:
            raise WebshareError("Neplatná odpoveď Webshare")
        if _text(root, "status") != "OK":
            code = _text(root, "code")
            msg = _text(root, "message") or code or "Neznáma chyba"
            if code.startswith(("LOGIN_", "SALT_", "GET_USER_DATA")):
                raise AuthError(msg, code)
            raise WebshareError(msg, code)
        return root

    # prihlásenie -----------------------------------------------------
    def login(self, username, password):
        """Vráti token (wst). Heslo sa nikam neukladá."""
        salt = _text(self._call("salt", {"username_or_email": username}, auth=False), "salt")
        if not salt:
            raise AuthError("Používateľ neexistuje")
        root = self._call("login", {
            "username_or_email": username,
            "password": hash_password(password, salt),
            "digest": password_digest(username, password),
            "keep_logged_in": 1,
        }, auth=False)
        token = _text(root, "token")
        if not token:
            raise AuthError("Prihlásenie zlyhalo")
        self.token = token
        return token

    def logout(self):
        if self.token:
            try:
                self._call("logout")
            except WebshareError:
                pass
        self.token = ""

    def user_data(self):
        if not self.token:
            raise AuthError("Nie si prihlásený")
        root = self._call("user_data")
        return {
            "username": _text(root, "username"),
            "vip": _text(root, "vip") == "1",
            "vip_days": _int(root, "vip_days"),
            "vip_until": _text(root, "vip_until"),
        }

    # súbory ----------------------------------------------------------
    def search(self, what, limit=100, offset=0, sort=None):
        data = {"what": what, "category": "video", "limit": limit, "offset": offset}
        if sort:
            data["sort"] = sort
        return parse_files(self._call("search", data))

    def file_link(self, ident):
        if not self.token:
            raise AuthError("Nie si prihlásený")
        root = self._call("file_link", {
            "ident": ident,
            "download_type": "video_stream",
            "device_vendor": "Kodi",
            "force_https": 1,
        })
        link = _text(root, "link")
        if not link:
            raise WebshareError("Webshare nevrátil odkaz na súbor")
        return link
