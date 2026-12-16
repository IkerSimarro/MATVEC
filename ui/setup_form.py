"""Sidebar: the flight-envelope inputs and the vehicle category."""

import streamlit as st

from core.category_inference import infer_category
from core.physics_engine import speed_of_sound_ms

VEHICLE_CATEGORIES = {
    "general":             "General structure",
    "aircraft":            "Aircraft / airframe",
    "hypersonic_aircraft": "Hypersonic aircraft / spaceplane",
    "reentry":             "Re-entry vehicle",
    "hypersonic_missile":  "High-speed missile",
    "turbine":             "Turbine component",
}

# What each category changes in the screen (core/matching_engine.py:
# _CATEGORY_EXCLUSIONS, MAX_DENSITY_KGM3, the ranking rule, the
# heat-shield rule and the turbine strength factor).
CATEGORY_NOTES = {
    "general": (
        "General mode: no exclusions or density limit; smallest adequate "
        "margin listed first."
    ),
    "aircraft": (
        "Aircraft mode: refractory metals and UHTCs excluded, polymer "
        "composites too from Mach 2; density limit 5,000 kg/m³; lightest "
        "material listed first."
    ),
    "hypersonic_aircraft": (
        "Hypersonic aircraft mode: heat-shield materials always listed; "
        "density limit 8,500 kg/m³; lightest material listed first."
    ),
    "reentry": (
        "Re-entry mode: heat-shield materials always listed, and metals "
        "re-checked as structure under the shield; smallest adequate "
        "margin listed first."
    ),
    "hypersonic_missile": (
        "Missile mode: polymer composites excluded; density limit "
        "8,500 kg/m³; lightest material listed first."
    ),
    "turbine": (
        "Turbine mode: wall temperature is the hot-section input, not "
        "aerodynamic heating; strength × 0.6 as a creep allowance; "
        "aluminium, polymer composites and heat-shield materials excluded."
    ),
}


def render_envelope_inputs() -> dict:
    """Vehicle category and flight-envelope inputs, in the sidebar.

    Every widget is bound to a session_state key so presets and loaded
    JSON files can set it (see ui/state.py). Returns mach, alt_km,
    mass_kg, R_n, peak_g, vehicle_category and hot_section_temp_K.
    """
    s = st.session_state
    inferred = infer_category(
        float(s.get("mach", 1.8)), float(s.get("alt_km", 12.0)),
        float(s.get("mass_kg", 19700.0)),
    )

    def _label(option: str) -> str:
        if option == "__auto__":
            return f"Auto: {VEHICLE_CATEGORIES[inferred]}"
        return VEHICLE_CATEGORIES[option]

    override = st.selectbox(
        "Vehicle category",
        options=["__auto__", *VEHICLE_CATEGORIES],
        format_func=_label,
        key="category_override",
        help="Sets exclusions, the density limit and the ranking rule. "
             "Auto guesses from Mach, altitude and mass; picking one is safer.",
    )
    vehicle_category = inferred if override == "__auto__" else override

    vel_mode = st.radio(
        "Speed input", ["Mach", "km/h"], horizontal=True, key="vel_mode",
    )
    alt_km = st.number_input(
        "Altitude (km)", min_value=0.0, max_value=86.0, step=0.5,
        format="%.1f", key="alt_km",
    )
    a_ms = speed_of_sound_ms(alt_km)
    if vel_mode == "Mach":
        mach = st.number_input(
            "Mach number", min_value=0.05, max_value=25.0, step=0.05,
            format="%.2f", key="mach",
        )
        st.caption(f"= {mach * a_ms * 3.6:,.0f} km/h at {alt_km:.1f} km")
    else:
        speed_kmh = st.number_input(
            "Speed (km/h)", min_value=18.0, max_value=30000.0, step=10.0,
            format="%.0f", key="speed_kmh",
        )
        mach = (speed_kmh / 3.6) / a_ms
        st.caption(f"= Mach {mach:.3f} at {alt_km:.1f} km")

    mass_kg = st.number_input(
        "Vehicle mass (kg)", min_value=0.1, max_value=1_000_000.0,
        step=100.0, format="%.1f", key="mass_kg",
    )
    R_n = st.number_input(
        "Nose / leading-edge radius (m)", min_value=0.001, max_value=20.0,
        step=0.005, format="%.3f", key="R_n",
        help="Sets the stagnation-point heat flux above Mach 5 (smaller "
             "radius, hotter). Capsules 0.5–5 m, aircraft noses 0.1–0.5 m, "
             "sharp leading edges 0.01–0.1 m.",
    )
    peak_g = st.number_input(
        "Peak load factor (g)", min_value=0.1, max_value=30.0, step=0.5,
        format="%.1f", key="peak_g",
    )
    hot_section_temp_K = None
    if vehicle_category == "turbine":
        hot_section_temp_K = st.number_input(
            "Hot-section metal temperature (K)", min_value=500.0,
            max_value=2500.0, step=25.0, format="%.0f",
            key="hot_section_temp_K",
            help="Blade metal temperature after cooling. Modern cooled "
                 "HPT blades: 1350–1500 K. Replaces the aerodynamic wall "
                 "temperature.",
        )
    return {
        "mach": mach,
        "alt_km": alt_km,
        "mass_kg": mass_kg,
        "R_n": R_n,
        "peak_g": peak_g,
        "vehicle_category": vehicle_category,
        "hot_section_temp_K": hot_section_temp_K,
    }
