# -*- coding: utf-8 -*-
"""Zostavenie zip balíka: TMDB kľúč (B23)."""
import importlib.util
import os
import re
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_spec = importlib.util.spec_from_file_location("build_repo", os.path.join(ROOT, "tools", "build_repo.py"))
build_repo = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(build_repo)

KEY_RE = re.compile(r'TMDB_API_KEY = "([^"]*)"')
SOURCE_KEY = "0123456789abcdef0123456789abcdef"


def _addon(tmp_path):
    d = tmp_path / "plugin.video.x"
    (d / "resources" / "lib").mkdir(parents=True)
    (d / "addon.xml").write_text("<addon/>", encoding="utf-8")
    (d / "resources" / "lib" / "tmdb_key.py").write_text('TMDB_API_KEY = "%s"\n' % SOURCE_KEY, encoding="utf-8")
    return str(d)


def _built_key(tmp_path, secret):
    z = build_repo.zip_addon(_addon(tmp_path), "plugin.video.x", "1.0", "<addon/>", str(tmp_path / "out"), secret)
    with zipfile.ZipFile(z) as zf:
        return KEY_RE.search(zf.read("plugin.video.x/resources/lib/tmdb_key.py").decode("utf-8")).group(1)


def test_B23_secret_with_its_own_name_does_not_replace_key(tmp_path):
    assert _built_key(tmp_path, "TMDB_API_KEY") == SOURCE_KEY


def test_B23_valid_secret_replaces_key(tmp_path):
    assert _built_key(tmp_path, "fedcba9876543210fedcba9876543210") == "fedcba9876543210fedcba9876543210"


def test_B23_no_secret_keeps_key(tmp_path):
    assert _built_key(tmp_path, "") == SOURCE_KEY


def test_B23_builtin_key_is_a_tmdb_v3_key():
    with open(os.path.join(ROOT, "plugin.video.platno", "resources", "lib", "tmdb_key.py"), encoding="utf-8") as fh:
        key = KEY_RE.search(fh.read()).group(1)
    assert re.match(r"^[0-9a-f]{32}$", key)
