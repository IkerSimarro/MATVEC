"""The answer: page header, verdict strip and margin map.

The text helpers are pure functions of the engine results, so they are
tested without Streamlit (tests/test_ui_summary.py).
"""

from __future__ import annotations

import streamlit as st

from ui.charts import margin_map
from ui.materials_table import failure_counts, ranking_rule
from ui.setup_form import CATEGORY_NOTES, VEHICLE_CATEGORIES


def envelope_caption(physics, vehicle_category: str) -> str:
    """One line restating the envelope the results belong to."""
    category = VEHICLE_CATEGORIES.get(vehicle_category, vehicle_category)
    return " · ".join([
        f"Mach {physics.peak_mach:.2f}",
        f"{physics.cruise_altitude_km:.1f} km",
        f"{physics.vehicle_mass_kg:,.0f} kg",
        f"{physics.peak_g_load:.1f} g",
        f"{physics.flight_duration_s:,.0f} s flight",
        category,
        physics.flight_regime,
    ])


def wall_temperature_summary(physics) -> tuple[str, str, str]:
    """(label, value, note) for the wall-temperature metric."""
    th = physics.thermal
    band = f"{th.T_wall_min_K:.0f}–{th.T_wall_max_K:.0f} K"
    if th.thermal_source == "turbine_inlet_override":
        return ("Hot-section metal temperature", f"{th.T_wall_K:.0f} K",
                f"Your input, {band} band (±5 %); aerodynamic heating not used.")
    if th.uses_recovery_model:
        model = "recovery temperature (Mach < 5), ±15 %"
    else:
        model = "Sutton–Graves heat flux ±20 %, radiative equilibrium (Mach ≥ 5)"
    return ("Nose / leading-edge temperature", f"{th.T_wall_K:.0f} K",
            f"Band {band}: {model}.")


def main_failure(result) -> tuple[str, int] | None:
    """The check most not-viable materials fail, and how many fail it."""
    counts = failure_counts(result)
    name = max(counts, key=counts.get)
    return (name, counts[name]) if counts[name] else None


def top_candidate_sentence(result, vehicle_category: str) -> str | None:
    """Markdown sentence naming the first material in the ranking."""
    ranked = result.viable or result.marginal
    if not ranked:
        return None
    c = ranked[0]
    return (
        f"First in the ranking ({ranking_rule(vehicle_category)}): "
        f"**{c.material.name}**, {c.overall_status}. Limit "
        f"{c.thermal_ceiling_K:.0f} K ({c.thermal_margin_K:+.0f} K), "
        f"density {c.material.density_kgm3:,.0f} kg/m³."
    )


def render_header(system_label: str, physics, vehicle_category: str) -> None:
    st.title(system_label)
    st.caption(envelope_caption(physics, vehicle_category))


def render_verdict(physics, result, vehicle_category: str) -> None:
    """Three numbers and two sentences: temperature, how many materials
    pass, why the rest fail, the top pick and the category's rules."""
    label, value, note = wall_temperature_summary(physics)
    col_t, col_n, col_f = st.columns(3, border=True)
    with col_t:
        st.metric(label, value)
        st.caption(note)
    with col_n:
        st.metric("Viable materials", len(result.viable))
        st.caption(
            f"{len(result.marginal)} marginal · {len(result.not_viable)} not "
            f"viable · {len(result.regime_rejected)} filtered out before screening"
        )
    with col_f:
        failure = main_failure(result)
        if failure is None:
            st.metric("Main reason for rejection", "None")
            st.caption("No screened material failed a check.")
        else:
            name, count = failure
            st.metric("Main reason for rejection", name.capitalize())
            what = ("are over the density limit" if name == "density limit"
                    else f"fail the {name} check")
            st.caption(f"{count} of {len(result.not_viable)} not-viable materials {what}.")

    sentence = top_candidate_sentence(result, vehicle_category)
    if sentence:
        st.markdown(sentence)
    if result.tps_coatings:
        st.markdown(
            "Heat shield needed: heat-shield materials are listed under the "
            "table, and metals marked *under heat shield* are checked as "
            "structure behind it."
        )
    st.caption(CATEGORY_NOTES.get(vehicle_category, ""))


def show_margin_map(physics, result) -> None:
    """Every screened material on thermal margin against strength margin."""
    screened = result.viable + result.marginal + result.not_viable
    if not screened:
        return
    th = physics.thermal
    st.subheader("Margin map")
    st.caption(
        "One mark per screened material; hover for names. Up and to the "
        "right of both dashed lines passes the thermal and strength checks. "
        "Red marks in that region were rejected by the creep check or the "
        "category's density limit (the tooltip says which). Structure under "
        "a heat shield and short-flight panels are checked at their own "
        "temperature with no band, so for them the thermal line is at 0 K."
    )
    st.altair_chart(margin_map(screened, band_K=th.T_wall_max_K - th.T_wall_K),
                    width="stretch")
