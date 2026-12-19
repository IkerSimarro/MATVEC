"""Charts: pure functions from engine results to Altair charts.

Each function takes results, returns a chart (or its data), and draws
nothing itself, so tests can check the data and the Vega-Lite spec.

Colours: status colours (viable / marginal / not viable) are a fixed
good / warning / critical set and always come with a shape and a
label, so colour never carries meaning alone. Data series use one blue.
"""

from __future__ import annotations

import altair as alt
import numpy as np
import pandas as pd

from core.physics_engine import envelope_summary
from core.sensitivity import INPUT_DISPLAY_NAMES

from ui.formatting import category_label
from ui.materials_table import STATUS_LABEL, STRENGTH_MARGIN_CAP_PCT, failed_checks

STATUS_COLORS = {
    "viable": "#0aac23",
    "marginal": "#fbb315",
    "not_viable": "#dc3c3d",
}
_STATUS_SHAPES = {
    "viable": "circle",
    "marginal": "triangle-up",
    "not_viable": "cross",
}
_SERIES = "#257de0"     # data line / bars
_INK = "#191919"        # current point, labels
_INK_2 = "#666666"      # threshold lines and their labels
_AXIS = "#c2c2c2"       # zero lines

_STATUS_ORDER = list(STATUS_COLORS)
_STATUS_DOMAIN = [STATUS_LABEL[s] for s in _STATUS_ORDER]


def _material_label(c) -> str:
    if c.evaluation_mode == "substrate":
        return f"{c.material.name} (under heat shield)"
    return c.material.name


# ---------------------------------------------------------------------------
# Margin map
# ---------------------------------------------------------------------------

def _rejected_by(c) -> str:
    """The checks a not-viable material failed; a not-viable material
    that failed none was removed by the category's density limit."""
    if c.overall_status != "not_viable":
        return "—"
    return ", ".join(failed_checks(c)) or "density limit"


def margin_map_frame(candidates: list) -> pd.DataFrame:
    """One row per screened material: both margins, its status and, if
    rejected, why."""
    return pd.DataFrame([
        {
            "Material": _material_label(c),
            "Status": STATUS_LABEL[c.overall_status],
            "Family": category_label(c.material.category),
            "Thermal margin (K)": c.thermal_margin_K,
            "Strength margin (%)": min(c.structural_margin_fraction * 100,
                                       STRENGTH_MARGIN_CAP_PCT),
            "Checked at (K)": c.thermal_ceiling_K - c.thermal_margin_K,
            "Rejected by": _rejected_by(c),
        }
        for c in candidates
    ])


def margin_map(candidates: list, *, band_K: float) -> alt.Chart:
    """Thermal margin against strength margin, one mark per material.

    Lines: zero margins (solid), and the pass thresholds (dashed): the
    upper end of the temperature band for materials checked at the wall
    temperature, and the 20 % strength margin.
    """
    df = margin_map_frame(candidates)
    points = alt.Chart(df).mark_point(filled=True, size=80, opacity=0.85).encode(
        x=alt.X("Thermal margin (K):Q", title="Thermal margin (K): limit − checked temperature"),
        y=alt.Y("Strength margin (%):Q",
                title=f"Strength margin (%), capped at {STRENGTH_MARGIN_CAP_PCT:.0f}"),
        color=alt.Color("Status:N", scale=alt.Scale(
            domain=_STATUS_DOMAIN, range=list(STATUS_COLORS.values())),
            legend=alt.Legend(orient="top", title=None)),
        shape=alt.Shape("Status:N", scale=alt.Scale(
            domain=_STATUS_DOMAIN, range=list(_STATUS_SHAPES.values()))),
        tooltip=[
            alt.Tooltip("Material:N"),
            alt.Tooltip("Status:N"),
            alt.Tooltip("Rejected by:N"),
            alt.Tooltip("Family:N"),
            alt.Tooltip("Thermal margin (K):Q", format="+.0f"),
            alt.Tooltip("Strength margin (%):Q", format="+.0f"),
            alt.Tooltip("Checked at (K):Q", format=".0f"),
        ],
    )
    zero = pd.DataFrame({"v": [0.0]})
    zero_x = alt.Chart(zero).mark_rule(color=_AXIS).encode(x="v:Q")
    zero_y = alt.Chart(zero).mark_rule(color=_AXIS).encode(y="v:Q")

    band = pd.DataFrame({"v": [band_K], "label": [f"clears upper band (+{band_K:.0f} K)"]})
    band_rule = alt.Chart(band).mark_rule(color=_INK_2, strokeDash=[4, 4]).encode(x="v:Q")
    band_text = alt.Chart(band).mark_text(
        align="left", dx=4, color=_INK_2, fontSize=11,
    ).encode(x="v:Q", y=alt.value(8), text="label:N")

    strength = pd.DataFrame({"v": [20.0], "label": ["20 % strength margin"]})
    strength_rule = alt.Chart(strength).mark_rule(color=_INK_2, strokeDash=[4, 4]).encode(y="v:Q")
    strength_text = alt.Chart(strength).mark_text(
        align="left", dx=4, dy=-6, color=_INK_2, fontSize=11,
    ).encode(y="v:Q", x=alt.value(0), text="label:N")

    return alt.layer(
        zero_x, zero_y, band_rule, strength_rule, points, band_text, strength_text,
    ).properties(height=380)


# ---------------------------------------------------------------------------
# Wall temperature against Mach
# ---------------------------------------------------------------------------

_MODEL_LABEL = {"recovery": "recovery temperature", "sutton_graves": "Sutton–Graves"}

# What the wall temperature is called, by where the part sits.
LOCATION_TEMPERATURE_LABEL = {
    "stagnation": "Stagnation-point temperature",
    "panel": "Skin-panel temperature",
}


def wall_temperature_curve(
    alt_km: float, R_n_m: float, epsilon: float, *, mach_max: float,
    component_location: str = "stagnation",
) -> pd.DataFrame:
    """Nominal wall temperature from Mach 0.3 to mach_max at one altitude
    and component location, using the pipeline's own models
    (core.physics_engine.envelope_summary)."""
    machs = np.round(np.arange(0.3, mach_max + 1e-9, 0.05), 2)
    rows = []
    for m in machs:
        env = envelope_summary(float(m), alt_km, R_n_m=R_n_m, epsilon=epsilon,
                               component_location=component_location)
        rows.append({
            "Mach": float(m),
            "Wall temperature (K)": env["T_wall_K"],
            "Model": _MODEL_LABEL[env["T_wall_model"]],
        })
    return pd.DataFrame(rows)


def wall_temperature_chart(physics) -> alt.Chart | None:
    """Nominal temperature against Mach at this altitude and nose radius,
    with the Mach 5 model switch and this envelope's point and band.
    None in turbine mode or with your own temperature, where the
    temperature is an input."""
    th = physics.thermal
    if th.thermal_source != "aerodynamic":
        return None
    mach_max = min(25.0, max(8.0, 1.5 * physics.peak_mach))
    curve = wall_temperature_curve(
        physics.cruise_altitude_km, physics.nose_radius_m,
        physics.wall_emissivity, mach_max=mach_max,
        component_location=th.component_location,
    )
    x = alt.X("Mach:Q", title="Mach number", scale=alt.Scale(domain=[0, mach_max]))
    y = alt.Y("Wall temperature (K):Q",
              title=f"{LOCATION_TEMPERATURE_LABEL[th.component_location]} (K)")
    # detail=Model breaks the line at Mach 5, where the model changes.
    line = alt.Chart(curve).mark_line(color=_SERIES, strokeWidth=2).encode(
        x=x, y=y, detail="Model:N")
    hover = alt.Chart(curve).mark_point(size=60, opacity=0).encode(
        x=x, y=y, tooltip=[alt.Tooltip("Mach:Q", format=".2f"),
                           alt.Tooltip("Wall temperature (K):Q", format=".0f"),
                           alt.Tooltip("Model:N")])

    switch = pd.DataFrame({"Mach": [5.0], "label": ["Mach 5: recovery → Sutton–Graves"]})
    switch_rule = alt.Chart(switch).mark_rule(color=_INK_2, strokeDash=[4, 4]).encode(x="Mach:Q")
    switch_text = alt.Chart(switch).mark_text(
        align="left", dx=4, color=_INK_2, fontSize=11,
    ).encode(x="Mach:Q", y=alt.value(8), text="label:N")

    here = pd.DataFrame({
        "Mach": [physics.peak_mach],
        "Wall temperature (K)": [th.T_wall_K],
        "low": [th.T_wall_min_K], "high": [th.T_wall_max_K],
        "label": [f"this envelope: {th.T_wall_K:.0f} K"],
    })
    here_band = alt.Chart(here).mark_rule(color=_INK, strokeWidth=2).encode(
        x="Mach:Q", y="low:Q", y2="high:Q")
    here_point = alt.Chart(here).mark_point(
        filled=True, size=90, color=_INK, stroke="#ffffff", strokeWidth=2,
    ).encode(x="Mach:Q", y="Wall temperature (K):Q")
    here_text = alt.Chart(here).mark_text(
        align="left", dx=8, dy=-8, color=_INK, fontSize=12,
    ).encode(x="Mach:Q", y="Wall temperature (K):Q", text="label:N")

    return alt.layer(
        switch_rule, line, hover, here_band, here_point, switch_text, here_text,
    ).properties(height=320)


# ---------------------------------------------------------------------------
# Sensitivity tornado
# ---------------------------------------------------------------------------

def tornado_chart(tornado_data: dict) -> alt.Chart:
    """Largest change in the top material's margin when each input is
    swept over its range, in percentage points, largest first."""
    df = pd.DataFrame([
        {"Input": INPUT_DISPLAY_NAMES.get(k, k), "Margin change (pp)": v * 100}
        for k, v in tornado_data.items()
    ]).sort_values("Margin change (pp)", ascending=False, ignore_index=True)
    y = alt.Y("Input:N", sort=None, title=None)
    x = alt.X("Margin change (pp):Q", title="Largest change in margin (percentage points)")
    bars = alt.Chart(df).mark_bar(color=_SERIES, cornerRadiusEnd=4, height=18).encode(
        x=x, y=y, tooltip=["Input:N", alt.Tooltip("Margin change (pp):Q", format=".2f")])
    labels = alt.Chart(df).mark_text(align="left", dx=4, color=_INK, fontSize=11).encode(
        x=x, y=y, text=alt.Text("Margin change (pp):Q", format=".2f"))
    return alt.layer(bars, labels, data=df).properties(height=36 * len(df) + 20)
