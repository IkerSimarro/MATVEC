"""The "Flight envelope" bar's inputs: vehicle category and the main
flight-envelope values, in one row."""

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


def _inferred_category(state) -> str:
    """What Auto picks from the current Mach, altitude and mass."""
    return infer_category(
        float(state.get("mach", 1.8)), float(state.get("alt_km", 12.0)),
        float(state.get("mass_kg", 19700.0)),
    )


def current_category(state) -> str:
    """The vehicle category in force: the picked one, or the inferred one
    when the category is Auto."""
    override = state.get("category_override", "general")
    return _inferred_category(state) if override == "__auto__" else override


# Allowed range of each speed box. ui/envelope_bar.py keeps the hidden
# box's value inside its range too.
MACH_RANGE = (0.05, 25.0)
SPEED_KMH_RANGE = (18.0, 30_000.0)

# Column widths of the bar: category, speed, altitude, mass, nose radius,
# load, flight time; a hot-section column is added for turbines.
_BAR_WIDTHS = [1.9, 0.95, 1.0, 1.1, 1.1, 0.85, 1.0]


def render_envelope_inputs() -> dict:
    """Vehicle category and the main flight-envelope inputs, in one row.

    Every widget is bound to a session_state key so presets and loaded
    JSON files can set it (see ui/state.py). The speed box is Mach or
    km/h, as chosen in the More inputs window. Returns mach, alt_km,
    mass_kg, R_n, peak_g, flight_duration_s, vehicle_category and
    hot_section_temp_K.
    """
    s = st.session_state
    inferred = _inferred_category(s)
    # Known before the row is drawn (the widget's new value is already in
    # session_state), so the row can make room for the turbine input.
    turbine = current_category(s) == "turbine"
    cols = st.columns(_BAR_WIDTHS + ([1.1] if turbine else []), gap="small")

    def _label(option: str) -> str:
        if option == "__auto__":
            return f"Auto: {VEHICLE_CATEGORIES[inferred]}"
        return VEHICLE_CATEGORIES[option]

    override = cols[0].selectbox(
        "Vehicle category",
        options=["__auto__", *VEHICLE_CATEGORIES],
        format_func=_label,
        key="category_override",
        help="Sets exclusions, the density limit and the ranking rule. "
             "Auto guesses from Mach, altitude and mass; picking one is safer.",
    )
    vehicle_category = inferred if override == "__auto__" else override

    if s.get("vel_mode", "Mach") == "Mach":
        mach = cols[1].number_input(
            "Mach", min_value=MACH_RANGE[0], max_value=MACH_RANGE[1], step=0.05,
            format="%.2f", key="mach",
        )
        speed_kmh = None
    else:
        speed_kmh = cols[1].number_input(
            "Speed (km/h)", min_value=SPEED_KMH_RANGE[0],
            max_value=SPEED_KMH_RANGE[1], step=10.0,
            format="%.0f", key="speed_kmh",
        )
    alt_km = cols[2].number_input(
        "Altitude (km)", min_value=0.0, max_value=86.0, step=0.5,
        format="%.1f", key="alt_km",
    )
    if speed_kmh is not None:
        mach = (speed_kmh / 3.6) / speed_of_sound_ms(alt_km)
    mass_kg = cols[3].number_input(
        "Mass (kg)", min_value=0.1, max_value=1_000_000.0,
        step=100.0, format="%.1f", key="mass_kg", help="Vehicle mass.",
    )
    R_n = cols[4].number_input(
        "Nose radius (m)", min_value=0.001, max_value=20.0,
        step=0.005, format="%.3f", key="R_n",
        help="Nose or leading-edge radius. Sets the stagnation-point heat "
             "flux above Mach 5 (smaller radius, hotter). Capsules 0.5–5 m, "
             "aircraft noses 0.1–0.5 m, sharp leading edges 0.01–0.1 m.",
    )
    peak_g = cols[5].number_input(
        "Load (g)", min_value=0.1, max_value=30.0, step=0.5,
        format="%.1f", key="peak_g", help="Peak load factor.",
    )
    flight_duration_s = cols[6].number_input(
        "Flight (s)", min_value=1.0, max_value=86400.0,
        step=10.0, format="%.0f", key="flight_duration_s",
        help="Flight duration. Below 300 s, metals are checked at the peak "
             "back-face temperature of the panel (1D transient solver) "
             "instead of the steady wall temperature.",
    )
    hot_section_temp_K = None
    if turbine:
        hot_section_temp_K = cols[7].number_input(
            "Hot-section temp (K)", min_value=500.0,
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
        "flight_duration_s": flight_duration_s,
        "vehicle_category": vehicle_category,
        "hot_section_temp_K": hot_section_temp_K,
    }
