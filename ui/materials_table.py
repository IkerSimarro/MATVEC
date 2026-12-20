"""Results: the screened-materials table, the heat-shield list and the
"why this verdict" panel.

The table helpers are pure functions that turn engine results into
rows, so they can be tested without Streamlit.
"""

from __future__ import annotations

import pandas as pd
import streamlit as st

from core.sensitivity import SensitivityResult

from ui.formatting import category_label

STATUS_LABEL = {
    "viable": "✓ viable",
    "marginal": "⚠ marginal",
    "not_viable": "✗ not viable",
}

# Text colour of the Status cell per verdict: green, amber, red. The ✓ ⚠ ✗
# symbol and the word stay, so the verdict never rests on colour alone.
STATUS_CSS = {
    "viable": "color: #17663a; font-weight: 600",
    "marginal": "color: #8a5a00; font-weight: 600",
    "not_viable": "color: #a3221a; font-weight: 600",
}
_CSS_BY_LABEL = {STATUS_LABEL[k]: css for k, css in STATUS_CSS.items()}

# core/creep.py status codes as shown in the table.
CREEP_LABEL = {
    "pass": "pass",
    "marginal": "marginal",
    "fail": "fail",
    "not_applicable": "not relevant",
    "unknown": "no data",
}

# Above this, a strength margin says only "the load is negligible for
# this material"; the table shows the cap rather than e.g. +250,000 %.
STRENGTH_MARGIN_CAP_PCT = 500.0

_CHECKS = ("thermal", "structural", "creep")


def failed_checks(candidate) -> list[str]:
    """Checks a candidate failed, in pipeline order."""
    return [
        name for name in _CHECKS
        if getattr(candidate, f"{name}_status") == "fail"
    ]


def failure_counts(result) -> dict[str, int]:
    """How many not-viable materials failed each check.

    A material that fails no check but is still not viable was removed
    by the category's density limit.
    """
    counts = {name: 0 for name in _CHECKS}
    counts["density limit"] = 0
    for c in result.not_viable:
        failed = failed_checks(c)
        for name in failed:
            counts[name] += 1
        if not failed:
            counts["density limit"] += 1
    return counts


def _material_name(c) -> str:
    if c.evaluation_mode == "substrate":
        return f"{c.material.name} (under heat shield)"
    return c.material.name


def candidates_frame(
    candidates: list,
    *,
    show_soak: bool = False,
    robustness_by_name: dict | None = None,
) -> pd.DataFrame:
    """One row per candidate, in the order given (the engine's ranking)."""
    rows = []
    for c in candidates:
        row = {
            "Status": STATUS_LABEL[c.overall_status],
            "Material": _material_name(c),
            "Family": category_label(c.material.category),
            "Density (kg/m³)": round(c.material.density_kgm3),
            "Relative mass": (round(c.relative_mass, 2)
                              if c.relative_mass is not None else pd.NA),
            "Limit (K)": round(c.thermal_ceiling_K),
            "Thermal margin (K)": round(c.thermal_margin_K),
            "Strength at T (MPa)": round(c.strength_at_T_wall_MPa),
            "Required stress (MPa)": round(c.sigma_req_material_MPa, 1),
            "Strength margin (%)": round(min(
                c.structural_margin_fraction * 100, STRENGTH_MARGIN_CAP_PCT)),
            "Creep": CREEP_LABEL.get(c.creep_status, c.creep_status),
        }
        if show_soak:
            peak = c.transient_peak_backface_K
            row["Soak (K)"] = round(peak) if peak is not None else pd.NA
        if robustness_by_name is not None:
            r = robustness_by_name.get(c.material.name)
            row["Robustness"] = (
                f"{r.robustness_label} ({r.robustness_fraction:.0%})" if r else "—"
            )
        cost = c.material.cost_usd_per_kg
        row["Cost ($/kg)"] = round(cost) if cost else pd.NA
        rows.append(row)
    df = pd.DataFrame(rows)
    # Nullable integers: a missing soak or cost would otherwise turn the
    # whole column into floats (373 shown as "373.0").
    for col in ("Soak (K)", "Cost ($/kg)"):
        if col in df.columns:
            df[col] = df[col].astype("Int64")
    if "Relative mass" in df.columns:
        df["Relative mass"] = df["Relative mass"].astype("Float64")
    return df


def status_css(label: str) -> str:
    """CSS for one Status cell; empty for anything that is not a verdict."""
    return _CSS_BY_LABEL.get(label, "")


def styled_candidates(df: pd.DataFrame):
    """The candidates table with only its Status column coloured.

    Float columns get one decimal: a Styler otherwise shows its own
    six-decimal text ("159.600000") instead of the column's format. A
    missing value shows as a dash.
    """
    styler = (df.style
              .map(status_css, subset=["Status"])
              .format(precision=1, na_rep="—"))
    if "Relative mass" in df.columns:
        styler = styler.format("{:.2f}", subset=["Relative mass"], na_rep="—")
    return styler


def heat_shield_frame(coatings: list) -> pd.DataFrame:
    """Heat-shield (TPS) materials: thermal columns only, since they are
    not load-bearing and are not ranked on strength."""
    return pd.DataFrame([
        {
            "Material": c.material.name,
            "Limit (K)": round(c.thermal_ceiling_K),
            "Thermal margin (K)": round(c.thermal_margin_K),
            "Density (kg/m³)": round(c.material.density_kgm3),
        }
        for c in coatings
    ])


def filtered_frame(rejected: list) -> pd.DataFrame:
    """Materials removed before screening (not rated for this regime or
    excluded by the vehicle category)."""
    return pd.DataFrame([
        {
            "Material": m.name,
            "Family": category_label(m.category),
            "Rated for": ", ".join(m.applicable_regimes),
        }
        for m in rejected
    ])


def explain(c, *, design_lifetime_hours: float) -> list[str]:
    """Plain-language lines explaining one candidate's verdict."""
    checked_at = c.thermal_ceiling_K - c.thermal_margin_K
    where = " (as structure under a heat shield)" if c.evaluation_mode == "substrate" else ""
    lines = [
        f"**Thermal{where}:** limit {c.thermal_ceiling_K:.0f} K, checked at "
        f"{checked_at:.0f} K ({c.thermal_margin_K:+.0f} K) → {c.thermal_status}.",
        f"**Structural:** strength {c.strength_at_T_wall_MPa:.0f} MPa at temperature "
        f"vs {c.sigma_req_material_MPa:.1f} MPa required "
        f"({c.structural_margin_fraction:+.0%}) → {c.structural_status}.",
    ]
    creep = f"**Creep over {design_lifetime_hours:,.0f} h:** {c.creep_status}"
    if c.creep_rupture_stress_MPa is not None and c.creep_margin_fraction is not None:
        creep += (f", rupture stress {c.creep_rupture_stress_MPa:.0f} MPa "
                  f"({c.creep_margin_fraction:+.0%})")
    lines.append(creep + ".")
    lines += [f"- {note}" for note in c.notes]
    return lines


# The part whose mass the ranking compares, by load case (core/mass_index.py).
_RANKED_PART = {
    "panel_bending":   "strength-limited panel",
    "tension":         "tension member",
    "panel_stiffness": "stiffness-limited panel",
}


def ranking_rule(load_case: str, *, deprioritised: bool = False) -> str:
    """How match_materials orders rows within viable / marginal: lightest
    part first for the load case.

    ``deprioritised`` adds the exception for rows the engine moved to the
    end of their list (ceramic-matrix composites below Mach 5).
    """
    rule = f"lightest {_RANKED_PART[load_case]} first"
    if deprioritised:
        rule += ", except that ceramic-matrix composites go last below Mach 5"
    return rule


def marginal_rule(*, deprioritised: bool = False) -> str:
    """What *marginal* means, for the caption above the table.

    ``deprioritised`` adds the engine's other source of marginal rows:
    below Mach 5 it turns a viable ceramic-matrix composite into marginal
    (MaterialCandidate.deprioritised), whatever its margins.
    """
    rule = ("*marginal* means the limit is inside the uncertainty band or "
            "a margin is under 20 %")
    if deprioritised:
        rule += ("; below Mach 5, ceramic-matrix composites are marginal "
                 "at best")
    return rule


# Short on-screen headers so the table fits the page width; the
# full meaning is in each header's tooltip.
_COLUMN_CONFIG = {
    "Density (kg/m³)": st.column_config.NumberColumn("ρ (kg/m³)", help="Density."),
    "Relative mass": st.column_config.NumberColumn(
        "Rel. mass",
        help="Mass of this part against the first row's, same shape and load "
             "(Ashby mass index for the load case, at the strength at "
             "temperature). Ranks parts; it does not size them."),
    "Limit (K)": st.column_config.NumberColumn(
        help="Service temperature in air or oxidation limit, whichever is "
             "lower (coated limit where higher)."),
    "Thermal margin (K)": st.column_config.NumberColumn(
        "Margin (K)", format="%+d",
        help="Limit minus the nominal wall temperature (or the soak "
             "temperature for short flights and for structure under a "
             "heat shield)."),
    "Strength at T (MPa)": st.column_config.NumberColumn(
        "σ at T (MPa)", help="Tensile strength at the checked temperature."),
    "Required stress (MPa)": st.column_config.NumberColumn(
        "σ req (MPa)", help="Mechanical stress plus this material's thermal stress."),
    "Strength margin (%)": st.column_config.NumberColumn(
        "σ margin (%)", format="%+d",
        help=f"Margin of safety, MS = σ at T / σ req − 1, in per cent; "
             f"pass needs MS ≥ 0.20 (20 %). Shown capped at "
             f"{STRENGTH_MARGIN_CAP_PCT:.0f} %."),
    "Status": st.column_config.TextColumn(width=100),
    "Family": st.column_config.TextColumn(width=130),
    "Creep": st.column_config.TextColumn(
        help="Larson–Miller rupture check over the design lifetime. "
             "Not relevant: ceramics, polymers, heat-shield materials, or "
             "too cool / too short to creep."),
    "Cost ($/kg)": st.column_config.NumberColumn(
        "$/kg", format="$%d", help="Order-of-magnitude raw material price."),
}


def show_materials(
    result,
    *,
    vehicle_category: str,
    sensitivity: SensitivityResult | None = None,
    design_lifetime_hours: float = 1.0,
    panel_thickness_m: float = 0.002,
) -> None:
    """Banners, the screened-materials table, the heat-shield list and
    the per-material explanation."""
    evaluated = result.viable + result.marginal + result.not_viable

    if design_lifetime_hours >= 1000.0:
        st.info(
            f"**Lifecycle screening active.** Design lifetime "
            f"{design_lifetime_hours:,.0f} h: the Creep column is the "
            f"Larson–Miller rupture check for that long, at the "
            f"temperature each material is checked at."
        )
    show_soak = any(c.transient_status == "applied" for c in evaluated)
    if show_soak:
        st.info(
            f"**Transient screening active.** The flight is shorter than "
            f"300 s, so materials are checked at the peak back-face "
            f"temperature of a {panel_thickness_m * 1000:.1f} mm panel "
            f"(Soak column), not the steady wall temperature."
        )

    robustness_by_name = None
    if sensitivity is not None and sensitivity.materials:
        robustness_by_name = {m.material_name: m for m in sensitivity.materials}

    shortlist = result.viable + result.marginal
    views = {
        "shortlist": f"Viable and marginal ({len(shortlist)})",
        "all": f"All screened ({len(evaluated)})",
        "filtered": f"Filtered out ({len(result.regime_rejected)})",
    }
    view = st.segmented_control(
        "Show", options=list(views), format_func=views.get,
        default="shortlist" if shortlist else "all", key="results_view",
    ) or "shortlist"

    if view == "filtered":
        st.caption("Removed before screening: not rated for this flight "
                   "regime, or excluded by the vehicle category.")
        if result.regime_rejected:
            st.dataframe(filtered_frame(result.regime_rejected),
                         hide_index=True, width="stretch")
        return

    rows = shortlist if view == "shortlist" else evaluated
    if not rows:
        st.write("No materials in this view.")
        return
    deprioritised = any(c.deprioritised for c in rows)
    order = ranking_rule(result.load_case, deprioritised=deprioritised)
    st.caption(
        f"In MATVEC's ranking order: viable, then marginal, then not viable; "
        f"within each, {order}. Margin (K) is the limit minus the nominal "
        f"temperature; {marginal_rule(deprioritised=deprioritised)}."
    )
    st.dataframe(
        styled_candidates(candidates_frame(rows, show_soak=show_soak,
                                           robustness_by_name=robustness_by_name)),
        hide_index=True,
        width="stretch",
        height=min(38 + 35 * len(rows), 420),
        column_config=_COLUMN_CONFIG,
    )

    if result.tps_coatings:
        st.markdown("**Heat-shield materials**")
        st.caption("Not load-bearing: each pairs with a structure from the "
                   "table above. Largest thermal margin first.")
        st.dataframe(heat_shield_frame(result.tps_coatings),
                     hide_index=True, width="stretch",
                     column_config=_COLUMN_CONFIG)

    by_label = {_material_name(c): c for c in rows}
    pick = st.selectbox("Why this verdict?", list(by_label), key="explain_material")
    if pick:
        st.markdown("\n\n".join(
            explain(by_label[pick], design_lifetime_hours=design_lifetime_hours)))


def show_diagnosis(result) -> None:
    if result.no_material_viable:
        msg = result.diagnosis or "No viable materials for this flight condition."
        if result.impossible:
            st.error(f"**No material survives this envelope.** {msg}")
        else:
            st.warning(f"**No fully viable material.** {msg}")
