"""Inputs above the results: example chips, the "Flight envelope" bar and
the "More inputs" window (rarely changed inputs, sensitivity sweep, save /
load).

The bar's inputs are always on the page; the window's are drawn only while
it is open, and a summary line under the bar shows their values.
"""

import datetime
from collections.abc import Mapping

import streamlit as st

from core.physics_engine import speed_of_sound_ms
from core.session import json_to_session, session_to_json

from ui.formatting import make_slug
from ui.setup_form import MACH_RANGE, SPEED_KMH_RANGE, render_envelope_inputs
from ui.state import (
    BUNDLED_PLACEHOLDER,
    DEFAULT_EXAMPLE,
    build_session_from_widgets,
    bundled_presets,
    seed_session_state_defaults,
    session_to_pending_state,
    stage_bundled_preset_if_needed,
)

# Session-state keys of the inputs in the More inputs window.
POPUP_KEYS = (
    "vel_mode",
    "epsilon",
    "char_len",
    "design_lifetime_hours",
    "panel_thickness_mm",
    "cost_ceiling_usd",
    "run_sensitivity",
    "sens_mach_delta_pct",
    "sens_mass_delta_pct",
    "sens_Rn_delta_pct",
    "sens_g_delta_pct",
    "sens_n_samples",
    "use_own_temp",
    "own_temp_K",
    "own_temp_band_pct",
    "use_own_stress",
    "design_stress_MPa",
    "factor_of_safety",
)


def keep_popup_values(state) -> None:
    """Keep the window's values while it is closed.

    Streamlit forgets a widget's value at the end of any run that does not
    draw that widget, and the window's widgets are drawn only while it is
    open. Writing each value back at the top of the run makes it a plain
    session value, which Streamlit keeps.
    """
    for key in POPUP_KEYS:
        if key in state:
            state[key] = state[key]


def sync_hidden_speed(state) -> None:
    """Set the speed box that is not shown from the one that is.

    The bar shows either a Mach box or a km/h box. Without this, the hidden
    one keeps an old value, so switching the unit in More inputs changed
    the speed, and Auto picked the category from the old Mach in km/h mode.
    The value is clipped to the other box's range, which Streamlit enforces.
    The shown box's value is written back too: Streamlit sends a value to
    the browser only when the code wrote it in this run, so after a unit
    switch the box would otherwise show its minimum.
    """
    a_ms = speed_of_sound_ms(float(state["alt_km"]))
    if state.get("vel_mode", "Mach") == "Mach":
        state["mach"] = state["mach"]
        kmh = float(state["mach"]) * a_ms * 3.6
        state["speed_kmh"] = min(max(kmh, SPEED_KMH_RANGE[0]), SPEED_KMH_RANGE[1])
    else:
        state["speed_kmh"] = state["speed_kmh"]
        mach = float(state["speed_kmh"]) / 3.6 / a_ms
        state["mach"] = min(max(mach, MACH_RANGE[0]), MACH_RANGE[1])


def popup_summary(state: Mapping) -> str:
    """One line with the window's values, shown under the bar."""
    a_ms = speed_of_sound_ms(float(state["alt_km"]))
    if state.get("vel_mode", "Mach") == "Mach":
        speed = f"= {float(state['mach']) * a_ms * 3.6:,.0f} km/h"
    else:
        speed = f"= Mach {float(state['speed_kmh']) / 3.6 / a_ms:.2f}"
    parts = [speed]
    if state.get("use_own_temp"):
        parts.append(f"your T {float(state['own_temp_K']):,.0f} K "
                     f"±{float(state['own_temp_band_pct']):g} %")
    if state.get("use_own_stress"):
        parts.append(f"your σ {float(state['design_stress_MPa']):,.0f} MPa "
                     f"× {float(state['factor_of_safety']):g}")
    return " · ".join(parts + [
        f"ε {float(state['epsilon']):.2f}",
        f"L {float(state['char_len']):.1f} m",
        f"life {float(state['design_lifetime_hours']):,.0f} h",
        f"panel {float(state['panel_thickness_mm']):.1f} mm",
        f"budget ${float(state['cost_ceiling_usd']):,.0f}",
        "sensitivity " + ("on" if state.get("run_sensitivity") else "off"),
    ])


def _popup_values(state: Mapping) -> dict:
    """The window's inputs in the form the pipeline takes."""
    return dict(
        epsilon=float(state["epsilon"]),
        char_len=float(state["char_len"]),
        design_lifetime_hours=float(state["design_lifetime_hours"]),
        panel_thickness_m=float(state["panel_thickness_mm"]) / 1000.0,
        cost_ceiling_usd=float(state["cost_ceiling_usd"]),
        run_sensitivity=bool(state.get("run_sensitivity", False)),
        sens_mach_delta_frac=state["sens_mach_delta_pct"] / 100.0,
        sens_mass_delta_frac=state["sens_mass_delta_pct"] / 100.0,
        sens_Rn_delta_frac=state["sens_Rn_delta_pct"] / 100.0,
        sens_g_delta_frac=state["sens_g_delta_pct"] / 100.0,
        sens_n_samples=int(state["sens_n_samples"]),
        operating_temp_K=(float(state["own_temp_K"])
                          if state.get("use_own_temp") else None),
        operating_temp_band_pct=float(state.get("own_temp_band_pct", 5.0)),
        design_stress_MPa=(float(state["design_stress_MPa"])
                           if state.get("use_own_stress") else None),
        factor_of_safety=float(state.get("factor_of_safety", 1.5)),
    )


def selected_example_notes() -> str:
    """Description of the selected example; empty for Custom envelope."""
    preset = bundled_presets().get(st.session_state.get("bundled_example_select"))
    if preset is None:
        return ""
    # Notes are shared with the LaTeX report, which writes --- for a dash.
    return preset.notes.replace("---", "—")


def _section(title: str) -> None:
    st.markdown(f'<div class="bar-title">{title}</div>', unsafe_allow_html=True)


def _render_session_io(inputs: dict) -> None:
    """Download the current envelope as JSON, or load one."""
    with st.expander("Save / load envelope"):
        session = build_session_from_widgets(
            mach=inputs["mach"], alt_km=inputs["alt_km"],
            mass_kg=inputs["mass_kg"], R_n=inputs["R_n"],
            peak_g=inputs["peak_g"], epsilon=inputs["epsilon"],
            char_len=inputs["char_len"],
            flight_duration_s=inputs["flight_duration_s"],
            design_lifetime_hours=inputs["design_lifetime_hours"],
            panel_thickness_m=inputs["panel_thickness_m"],
            vehicle_category=inputs["vehicle_category"],
            hot_section_temp_K=inputs["hot_section_temp_K"],
            cost_ceiling_usd=inputs["cost_ceiling_usd"],
            component_location=inputs["component_location"],
            load_case=inputs["load_case"],
            operating_temp_K=inputs["operating_temp_K"],
            operating_temp_band_pct=inputs["operating_temp_band_pct"],
            design_stress_MPa=inputs["design_stress_MPa"],
            factor_of_safety=inputs["factor_of_safety"],
        )
        stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        st.download_button(
            "Download envelope (JSON)",
            data=session_to_json(session).encode("utf-8"),
            file_name=f"matvec_session_{make_slug(session.system_label)}_{stamp}.json",
            mime="application/json",
            key="dl_session_json",
            width="stretch",
        )
        st.caption("The same file runs headless: `python -m matvec run file.json`.")
        uploaded = st.file_uploader("Load envelope (JSON)", type=["json"],
                                    key="session_json_upload")
        if uploaded is None:
            return
        # Load each file once; the staged values apply on the next run,
        # before any widget is created (see render_envelope_bar).
        fingerprint = (uploaded.name, uploaded.size)
        if st.session_state.get("_last_uploaded_session") == fingerprint:
            return
        try:
            loaded = json_to_session(uploaded.getvalue().decode("utf-8"))
        except Exception as exc:  # noqa: BLE001 - show any parse error to the user
            st.error(f"Could not read that file: {exc}")
            return
        pending = session_to_pending_state(loaded)
        category = pending.pop("_pending_category_override", None)
        st.session_state["_pending_session_values"] = pending
        if category is not None:
            st.session_state["_pending_category_override"] = category
        if pending.get("system_label"):
            st.session_state["system_label"] = pending["system_label"]
        st.session_state["_pending_example_select"] = BUNDLED_PLACEHOLDER
        st.session_state["_last_uploaded_session"] = fingerprint
        st.rerun()


@st.dialog("More inputs", width="large")
def _more_inputs_window(bar_inputs: dict) -> None:
    """The window: speed unit, rarely changed inputs, sensitivity sweep,
    save / load. Changes apply to the results on Apply."""
    st.radio("Speed input", ["Mach", "km/h"], horizontal=True, key="vel_mode",
             help="The unit of the speed box in the Flight envelope bar.")
    left, right = st.columns(2, gap="large")
    with left:
        _section("Surface and size")
        st.number_input(
            "Wall emissivity ε", min_value=0.05, max_value=1.0, step=0.01,
            format="%.2f", key="epsilon",
            help="Used in the radiative-equilibrium wall temperature above Mach 5.",
        )
        st.number_input(
            "Characteristic length L (m)", min_value=0.1, max_value=200.0,
            step=0.5, format="%.1f", key="char_len",
            help="Vehicle length. The load is spread over a disc of this "
                 "diameter, so mechanical stress is small (see README limitations).",
        )
        _section("Life and panel")
        st.number_input(
            "Design lifetime (h)", min_value=0.1, max_value=200_000.0,
            step=100.0, format="%.0f", key="design_lifetime_hours",
            help="Time at wall temperature for the Larson–Miller creep check.",
        )
        st.number_input(
            "Panel thickness (mm)", min_value=0.1, max_value=50.0, step=0.1,
            format="%.1f", key="panel_thickness_mm",
            help="Wall thickness for the transient solver (flights under 300 s).",
        )
        _section("Budget")
        st.number_input(
            "Material budget (USD)", min_value=10_000.0,
            max_value=1_000_000_000.0, step=50_000.0, format="%.0f",
            key="cost_ceiling_usd",
            help="Used by the trade-off view and the PDF report. "
                 "Order-of-magnitude prices only.",
        )
    with right:
        _section("Your own numbers")
        st.caption("From your own thermal or load analysis. Each one replaces "
                   "MATVEC's flight-condition model.")
        st.checkbox("Use my operating temperature", key="use_own_temp")
        a, b = st.columns(2)
        a.number_input(
            "Operating temperature (K)", min_value=1.0, max_value=4000.0,
            step=10.0, format="%.0f", key="own_temp_K",
            disabled=not st.session_state.get("use_own_temp"),
            help="Replaces the computed wall temperature. The transient "
                 "panel solver is not used.")
        b.number_input(
            "Band ± %", min_value=0.0, max_value=50.0, step=1.0,
            format="%.0f", key="own_temp_band_pct",
            disabled=not st.session_state.get("use_own_temp"),
            help="Materials must clear the top of this band to be viable.")
        st.checkbox("Use my design stress", key="use_own_stress")
        a, b = st.columns(2)
        a.number_input(
            "Design (limit) stress (MPa)", min_value=0.1, max_value=5000.0,
            step=10.0, format="%.1f", key="design_stress_MPa",
            disabled=not st.session_state.get("use_own_stress"),
            help="Replaces MATVEC's load model, thermal stress included: "
                 "put thermal stress in this number if the part is restrained.")
        b.number_input(
            "Factor of safety", min_value=1.0, max_value=5.0, step=0.05,
            format="%.2f", key="factor_of_safety",
            disabled=not st.session_state.get("use_own_stress"),
            help="Each material must carry this × the design stress at "
                 "temperature. 1.5 is the ultimate factor in 14 CFR 25.303.")
        _section("Sensitivity sweep")
        st.caption("Re-runs the screen with each input moved ± a percentage "
                   "and counts how often each material stays viable.")
        st.checkbox("Run sensitivity sweep", key="run_sensitivity")
        a, b = st.columns(2)
        a.number_input("Mach ±%", min_value=1, max_value=30, step=1,
                       key="sens_mach_delta_pct")
        b.number_input("Mass ±%", min_value=1, max_value=40, step=1,
                       key="sens_mass_delta_pct")
        a.number_input("Nose radius ±%", min_value=1, max_value=40, step=1,
                       key="sens_Rn_delta_pct")
        b.number_input("Load factor ±%", min_value=1, max_value=50, step=1,
                       key="sens_g_delta_pct")
        a.selectbox("Samples per input", list(range(3, 22, 2)), key="sens_n_samples",
                    help="Odd, so the nominal value is one of the samples. "
                         "Total runs = 4 × this value.")
    _render_session_io(bar_inputs | _popup_values(st.session_state))
    if st.button("Apply", type="primary", key="apply_more_inputs"):
        st.rerun()


COMPONENT_LOCATIONS = {
    "stagnation": "Stagnation point (nose cap, leading edge)",
    "panel": "Skin panel",
}


LOAD_CASE_LABELS = {
    "panel_bending": "Panel, strength-limited",
    "tension": "Tension member",
    "panel_stiffness": "Panel, stiffness-limited",
}


def _render_component_row() -> dict:
    """Where the screened part sits on the vehicle, and how it is loaded."""
    where, how = st.columns([1, 1])
    location = where.segmented_control(
        "Component location", list(COMPONENT_LOCATIONS),
        format_func=COMPONENT_LOCATIONS.get, required=True,
        key="component_location",
        help="Sets the wall temperature below Mach 5. A stagnation point "
             "(nose cap, wing or inlet leading edge) stops the flow and "
             "reaches the total temperature; a skin panel under a turbulent "
             "boundary layer reaches about 89 % of the temperature rise. "
             "At Mach 5 and above a panel gets the stagnation value "
             "(conservative).",
    )
    load_case = how.segmented_control(
        "Load case (ranks by part mass)", list(LOAD_CASE_LABELS),
        format_func=LOAD_CASE_LABELS.get, required=True, key="load_case",
        help="Orders the passing materials by the mass of the part, for the "
             "same shape and load (Ashby mass index at the strength at "
             "temperature): a strength-limited panel ρ/σ^½, a tension member "
             "ρ/σ, a stiffness-limited panel ρ/E^⅓ (room-temperature E). "
             "Changes the order, not which materials pass.",
    )
    return {"component_location": location, "load_case": load_case}


def render_envelope_bar() -> dict:
    """Example chips, the Flight envelope bar and its More inputs window.
    Returns every input value."""
    state = st.session_state
    # Streamlit only lets code set a widget's value before that widget is
    # created in the run, so presets and uploaded files are applied here,
    # first. On the very first visit the default example is loaded.
    if "_pending_example_select" in state:
        state["bundled_example_select"] = state.pop("_pending_example_select")
    state.setdefault("bundled_example_select", DEFAULT_EXAMPLE)
    if state["bundled_example_select"] is None:
        # Clicking the selected chip again clears it: that is a custom
        # envelope, and the inputs keep their values.
        state["bundled_example_select"] = BUNDLED_PLACEHOLDER
    stage_bundled_preset_if_needed()
    if "_pending_category_override" in state:
        state["category_override"] = state.pop("_pending_category_override")
    if "_pending_session_values" in state:
        for key, value in state.pop("_pending_session_values").items():
            state[key] = value
    seed_session_state_defaults()
    keep_popup_values(state)
    sync_hidden_speed(state)

    st.pills(
        "Example", [*sorted(bundled_presets()), BUNDLED_PLACEHOLDER],
        key="bundled_example_select",
        help="Loads one component at a published flight condition into the "
             "inputs below; the note under the title says how the real "
             "vehicle compares. Edit any input afterwards; pick Custom "
             "envelope to keep your own values.",
    )
    with st.container(border=True, key="envelope_bar"):
        _section("Component")
        bar_inputs = _render_component_row()
        _section("Flight envelope")
        bar_inputs |= render_envelope_inputs()
        summary, more = st.columns([5, 1.3], vertical_alignment="center")
        summary.markdown(f'<div class="summary">{popup_summary(state)}</div>',
                         unsafe_allow_html=True)
        if more.button("More inputs", icon=":material/tune:",
                       key="open_more_inputs", width="stretch"):
            _more_inputs_window(bar_inputs)
    return bar_inputs | _popup_values(state)
