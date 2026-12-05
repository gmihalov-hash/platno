# -*- coding: utf-8 -*-
"""MD5-crypt ($1$) podľa pôvodnej implementácie FreeBSD (Poul-Henning Kamp).

Webshare API vyžaduje heslo ako SHA1(MD5_CRYPT(heslo, salt)).
"""
import hashlib

_ITOA64 = "./0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"
_MAGIC = b"$1$"


def _to64(value, length):
    out = []
    for _ in range(length):
        out.append(_ITOA64[value & 0x3F])
        value >>= 6
    return "".join(out)


def md5crypt(password, salt):
    """Vráti reťazec v tvare $1$<salt>$<hash>."""
    if isinstance(password, str):
        password = password.encode("utf-8")
    if isinstance(salt, str):
        salt = salt.encode("utf-8")
    if salt.startswith(_MAGIC):
        salt = salt[len(_MAGIC):]
    salt = salt.split(b"$", 1)[0][:8]

    ctx = hashlib.md5(password + _MAGIC + salt)
    alt = hashlib.md5(password + salt + password).digest()

    remaining = len(password)
    while remaining > 0:
        ctx.update(alt[:min(16, remaining)])
        remaining -= 16

    i = len(password)
    while i:
        if i & 1:
            ctx.update(b"\x00")
        else:
            ctx.update(password[:1])
        i >>= 1

    final = ctx.digest()

    for i in range(1000):
        ctx1 = hashlib.md5()
        ctx1.update(password if i & 1 else final)
        if i % 3:
            ctx1.update(salt)
        if i % 7:
            ctx1.update(password)
        ctx1.update(final if i & 1 else password)
        final = ctx1.digest()

    b = final
    hashed = (
        _to64((b[0] << 16) | (b[6] << 8) | b[12], 4)
        + _to64((b[1] << 16) | (b[7] << 8) | b[13], 4)
        + _to64((b[2] << 16) | (b[8] << 8) | b[14], 4)
        + _to64((b[3] << 16) | (b[9] << 8) | b[15], 4)
        + _to64((b[4] << 16) | (b[10] << 8) | b[5], 4)
        + _to64(b[11], 2)
    )
    return "$1$" + salt.decode("utf-8") + "$" + hashed
