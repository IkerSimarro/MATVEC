"""Display labels for material families and filename slugs."""

import re


# ---------------------------------------------------------------------------
# Category display labels
# ---------------------------------------------------------------------------
_CATEGORY_LABELS = {
    "aluminum":            "Aluminum",
    "titanium":            "Titanium",
    "steel":               "Steel",
    "nickel":              "Nickel Superalloy",
    "cobalt":              "Cobalt Superalloy",
    "refractory":          "Refractory Metal",
    "composite_polymer":   "Polymer Composite",
    "composite_ceramic":   "Ceramic Composite",
    "uhtc":                "UHTC",
    "tps":                 "TPS Ablator",
    "carbon":              "Carbon",
    "general_engineering": "General Engineering",
}


def category_label(cat: str) -> str:
    return _CATEGORY_LABELS.get(cat, cat)


def make_slug(label: str) -> str:
    """Convert a system label to a filename-safe slug."""
    s = label.lower().replace(" ", "-")
    s = re.sub(r"[^a-z0-9\-]", "", s)
    s = re.sub(r"-+", "-", s).strip("-")
    return s or "analysis"
