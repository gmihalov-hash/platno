# -*- coding: utf-8 -*-
import http.client
import threading
from urllib.parse import urlencode

from resources.lib import remote_setup as rs


def _server():
    return rs.SetupServer(lambda: {"ws_username": 'gab"<x>', "cztor_set": True, "tmdb_set": False},
                          host="127.0.0.1").start()


def _req(server, method, path, body=None):
    c = http.client.HTTPConnection("127.0.0.1", server.port, timeout=10)
    headers = {"Content-Type": "application/x-www-form-urlencoded"} if body is not None else {}
    c.request(method, path, body=body, headers=headers)
    r = c.getresponse()
    return r.status, r.read().decode("utf-8")


def test_key_required():
    s = _server()
    try:
        assert _req(s, "GET", "/")[0] == 404
        assert _req(s, "GET", "/zlykluc")[0] == 404
        assert _req(s, "POST", "/zlykluc", "a=b")[0] == 404
        assert s.requests.empty()
    finally:
        s.stop()


def test_form_escapes_and_state():
    s = _server()
    try:
        status, body = _req(s, "GET", "/" + s.key)
        assert status == 200
        assert 'value="gab&quot;&lt;x&gt;"' in body
        assert "Odkaz je uložený" in body and "kľúč zabudovaný" in body
        assert 'name="ws_password"' in body and "heslo" not in body.split("<form")[0].lower()
    finally:
        s.stop()


def test_post_is_applied_in_main_thread():
    s = _server()
    seen = {}

    def apply(fields):
        seen.update(fields)
        seen["thread"] = threading.current_thread().name
        return [(True, "Webshare: prihlásené")]

    result = {}
    t = threading.Thread(target=lambda: result.update(
        r=_req(s, "POST", "/" + s.key, urlencode({"ws_username": "gabriel", "ws_password": "heslo",
                                                  "cztor_url": " https://x/manifest.json "}))))
    t.start()
    try:
        for _ in range(100):
            if s.process_pending(apply, timeout=0.1):
                break
        t.join(10)
    finally:
        s.stop()
    assert seen["ws_password"] == "heslo" and seen["cztor_url"] == "https://x/manifest.json"
    assert seen["thread"] == threading.current_thread().name
    assert result["r"][0] == 200 and "Webshare: prihlásené" in result["r"][1]
    assert s.saved.is_set()


def test_apply_error_is_reported():
    s = _server()

    def boom(fields):
        raise RuntimeError("x")

    result = {}
    t = threading.Thread(target=lambda: result.update(r=_req(s, "POST", "/" + s.key, "tmdb_api_key=1")))
    t.start()
    try:
        for _ in range(100):
            if s.process_pending(boom, timeout=0.1):
                break
        t.join(10)
    finally:
        s.stop()
    assert "Uloženie zlyhalo" in result["r"][1] and not s.saved.is_set()


def test_body_limit():
    s = _server()
    try:
        assert _req(s, "POST", "/" + s.key, "a=" + "x" * (rs.MAX_BODY + 10))[0] == 413
    finally:
        s.stop()


def test_ports_fallback():
    a = rs.SetupServer(dict, host="127.0.0.1", ports=range(7150, 7152))
    b = rs.SetupServer(dict, host="127.0.0.1", ports=range(7150, 7152))
    try:
        assert {a.port, b.port} == {7150, 7151}
    finally:
        a.stop()
        b.stop()


def test_qr_png():
    from resources.lib.vendor import segno
    import io
    buf = io.BytesIO()
    segno.make("http://192.168.1.20:7150/abcdefghijkl", error="m").save(buf, kind="png", scale=10)
    assert buf.getvalue().startswith(b"\x89PNG")


# B20, B21 z code review 0.3.2 -------------------------------------------------

def _post_and_process(s, apply):
    result = {}
    t = threading.Thread(target=lambda: result.update(r=_req(s, "POST", "/" + s.key, "tmdb_api_key=1")))
    t.start()
    for _ in range(100):
        if s.process_pending(apply, timeout=0.1):
            break
    t.join(10)
    return result


def test_B20_partial_success_keeps_server_open_for_retry():
    s = _server()
    try:
        _post_and_process(s, lambda f: [(True, "CZtor: odkaz uložený"),
                                        (False, "Webshare: prihlásenie zlyhalo")])
    finally:
        s.stop()
    assert not s.saved.is_set()


def _raw_post(server, length_header):
    import socket
    c = socket.create_connection(("127.0.0.1", server.port), timeout=3)
    c.sendall(("POST /%s HTTP/1.1\r\nHost: x\r\nContent-Length: %s\r\n\r\n"
               % (server.key, length_header)).encode("ascii"))
    try:
        return c.recv(64).decode("ascii", "replace")
    finally:
        c.close()


def test_B21_bad_content_length_is_400():
    s = _server()
    try:
        assert _raw_post(s, "-1").startswith("HTTP/1.0 400")
        assert _raw_post(s, "abc").startswith("HTTP/1.0 400")
        assert s.requests.empty()
    finally:
        s.stop()
