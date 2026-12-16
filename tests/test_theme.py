"""The theme's self-hosted fonts must exist, be served and carry their licence.

Streamlit Community Cloud serves files under static/ only when static serving
is on, and a font face whose file is missing silently falls back to the
default font, so these checks catch a broken deploy before it ships.
"""

import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONFIG = ROOT / ".streamlit" / "config.toml"
FONTS = ROOT / "static" / "fonts"


def _config() -> dict:
    return tomllib.loads(CONFIG.read_text(encoding="utf-8"))


def _font_faces() -> list[dict]:
    return _config()["theme"].get("fontFaces", [])


def _families() -> set[str]:
    return {face["family"] for face in _font_faces()}


def test_every_font_face_file_exists():
    faces = _font_faces()
    assert faces, "no [[theme.fontFaces]] declared"
    for face in faces:
        assert face["url"].startswith("app/static/fonts/"), face["url"]
        name = face["url"].removeprefix("app/static/fonts/")
        assert (FONTS / name).is_file(), name


def test_static_serving_enabled():
    assert _config()["server"]["enableStaticServing"] is True


def test_theme_fonts_are_declared():
    theme = _config()["theme"]
    for key in ("headingFont", "codeFont"):
        first_family = theme[key].split(",")[0].strip()
        assert first_family in _families(), (key, first_family)


def test_font_licences_ship_with_fonts():
    families = _families()
    assert families, "no font families declared"
    licences = sorted(p.name for p in FONTS.glob("OFL-*.txt"))
    assert len(licences) == len(families), licences
