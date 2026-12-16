"""Display labels, filename slugs and the HTML pieces of the trade-offs tab."""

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


# ---------------------------------------------------------------------------
# HTML pieces still used by the trade-offs tab
# ---------------------------------------------------------------------------

_ROBUSTNESS_BADGE_STYLE = {
    # Green / yellow / red badges keyed by sensitivity label. Centralised
    # so the colour story matches between the materials table and the
    # standalone Sensitivity card below it.
    "robust":     ("#238636", "#fff",   "ROBUST"),
    "borderline": ("#d29922", "#0d1117", "BORDERLINE"),
    "knife-edge": ("#f85149", "#fff",   "KNIFE-EDGE"),
}


def robustness_badge_html(label: str, fraction: float) -> str:
    """Pill badge for the Robustness column. Falls back to a neutral
    grey badge if an unknown label sneaks in (defensive — shouldn't
    happen with the current `run_sensitivity` output)."""
    bg, fg, txt = _ROBUSTNESS_BADGE_STYLE.get(
        label, ("#30363d", "#c9d1d9", str(label).upper()),
    )
    return (
        f'<span style="display:inline-block;padding:2px 8px;border-radius:10px;'
        f'background:{bg};color:{fg};font-size:11px;font-weight:700;'
        f'letter-spacing:0.05em">{txt}</span>'
        f'<span style="margin-left:6px;color:#8b949e;font-size:11px">'
        f'{fraction:.0%}</span>'
    )


def tornado_row_html(label: str, value: float, value_max: float) -> str:
    """One row of the inline HTML tornado — mirrors the Pareto _bar_cell
    pattern at app.py:1916. ``value`` and ``value_max`` are fractional
    margin-erosions; bar width scales relative to ``value_max`` so the
    chart stays readable even when one input dominates.

    Significance tiers:
      * rel < 0.05  → grey bar + italic "negligible" tag (visually
        "present but trivial", not "broken/empty")
      * rel < 0.34  → cool brand-blue (#388bfd)
      * rel < 0.67  → mid brand-blue (#58a6ff)
      * rel ≥ 0.67  → hot brand-blue (#79c0ff) — the dominant input(s)
    """
    if value_max <= 0:
        rel = 0.0
        pct = 0.0
    else:
        rel = value / value_max
        pct = max(0.0, min(100.0, rel * 100.0))

    if rel < 0.05:
        bar_color = "#30363d"
        value_text = (
            f"<span style='color:#8b949e'>{value*100:.2f} pp</span>"
            "<span style='color:#8b949e;font-size:11px;margin-left:8px;"
            "font-style:italic'>negligible</span>"
        )
    else:
        if rel < 0.34:
            bar_color = "#388bfd"
        elif rel < 0.67:
            bar_color = "#58a6ff"
        else:
            bar_color = "#79c0ff"
        value_text = f"<span style='color:#c9d1d9'>{value*100:.2f} pp</span>"

    return (
        "<tr>"
        f"<td style='color:#c9d1d9;width:140px;padding:6px 10px'>{label}</td>"
        "<td style='position:relative;padding:6px 10px;height:22px'>"
        f"<div style='position:absolute;left:10px;top:50%;transform:translateY(-50%);"
        f"height:14px;width:calc({pct:.1f}% - 20px);background:{bar_color};"
        "opacity:0.55;border-radius:3px'></div>"
        f"<div style='position:absolute;left:10px;top:50%;transform:translateY(-50%);"
        f"height:14px;border-left:2px solid {bar_color};border-radius:1px'></div>"
        "</td>"
        f"<td class='col-mono' style='text-align:right;width:160px;padding:6px 10px'>"
        f"{value_text}</td>"
        "</tr>"
    )
