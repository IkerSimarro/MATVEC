"""Sidebar: example picker, envelope inputs, more inputs, sensitivity
settings and save / load."""

import datetime
from pathlib import Path

import streamlit as st

from core.session import json_to_session, session_to_json

from ui.formatting import make_slug
from ui.setup_form import render_envelope_inputs
from ui.state import (
    BUNDLED_PLACEHOLDER,
    DEFAULT_EXAMPLE,
    PRESETS_DIR,
    build_session_from_widgets,
    seed_session_state_defaults,
    session_to_pending_state,
    stage_bundled_preset_if_needed,
)


def _bundled_examples() -> dict[str, Path]:
    """Display label -> JSON path for every file in presets/."""
    examples: dict[str, Path] = {}
    for path in sorted(PRESETS_DIR.glob("*.json")) if PRESETS_DIR.is_dir() else []:
        try:
            label = json_to_session(path.read_text(encoding="utf-8")).system_label
        except Exception:  # noqa: BLE001 - a bad file should not break the page
            continue
        examples[label or path.stem] = path
    return examples


def _render_example_picker() -> None:
    examples = _bundled_examples()
    choice = st.selectbox(
        "Example",
        options=[*sorted(examples), BUNDLED_PLACEHOLDER],
        key="bundled_example_select",
        help="Loads a documented envelope into the inputs below. Edit any "
             "input afterwards; pick Custom to keep your own values.",
    )
    if choice in examples:
        notes = json_to_session(examples[choice].read_text(encoding="utf-8")).notes
        if notes:
            # Notes are shared with the LaTeX report, which writes --- for a dash.
            st.caption(notes.replace("---", "—"))


def _render_more_inputs() -> dict:
    with st.expander("More inputs"):
        epsilon = st.number_input(
            "Wall emissivity ε", min_value=0.05, max_value=1.0, step=0.01,
            format="%.2f", key="epsilon",
            help="Used in the radiative-equilibrium wall temperature above Mach 5.",
        )
        char_len = st.number_input(
            "Characteristic length L (m)", min_value=0.1, max_value=200.0,
            step=0.5, format="%.1f", key="char_len",
            help="Vehicle length. The load is spread over a disc of this "
                 "diameter, so mechanical stress is small (see README limitations).",
        )
        flight_duration_s = st.number_input(
            "Flight duration (s)", min_value=1.0, max_value=86400.0,
            step=10.0, format="%.0f", key="flight_duration_s",
            help="Below 300 s, materials are checked at the peak temperature "
                 "reached through the panel (1D transient solver) instead of "
                 "the steady wall temperature.",
        )
        design_lifetime_hours = st.number_input(
            "Design lifetime (h)", min_value=0.1, max_value=200_000.0,
            step=100.0, format="%.0f", key="design_lifetime_hours",
            help="Time at wall temperature for the Larson–Miller creep check.",
        )
        panel_thickness_mm = st.number_input(
            "Panel thickness (mm)", min_value=0.1, max_value=50.0, step=0.1,
            format="%.1f", key="panel_thickness_mm",
            help="Wall thickness for the transient solver (flights under 300 s).",
        )
        cost_ceiling_usd = st.number_input(
            "Material budget (USD)", min_value=10_000.0,
            max_value=1_000_000_000.0, step=50_000.0, format="%.0f",
            key="cost_ceiling_usd",
            help="Used by the trade-off view and the PDF report. "
                 "Order-of-magnitude prices only.",
        )
    return dict(
        epsilon=epsilon,
        char_len=char_len,
        flight_duration_s=flight_duration_s,
        design_lifetime_hours=design_lifetime_hours,
        panel_thickness_m=float(panel_thickness_mm) / 1000.0,
        cost_ceiling_usd=cost_ceiling_usd,
    )


def _render_sensitivity_inputs() -> dict:
    with st.expander("Sensitivity sweep"):
        st.caption("Re-runs the screen with each input moved ± a percentage "
                   "and counts how often each material stays viable.")
        run = st.checkbox("Run sensitivity sweep", key="run_sensitivity")
        mach = st.slider("Mach ±%", 1, 30, step=1, key="sens_mach_delta_pct")
        mass = st.slider("Mass ±%", 1, 40, step=1, key="sens_mass_delta_pct")
        r_n = st.slider("Nose radius ±%", 1, 40, step=1, key="sens_Rn_delta_pct")
        g = st.slider("Load factor ±%", 1, 50, step=1, key="sens_g_delta_pct")
        n = st.slider("Samples per input", 3, 21, step=2, key="sens_n_samples",
                      help="Total runs = 4 × this value.")
    return dict(
        run_sensitivity=run,
        sens_mach_delta_frac=mach / 100.0,
        sens_mass_delta_frac=mass / 100.0,
        sens_Rn_delta_frac=r_n / 100.0,
        sens_g_delta_frac=g / 100.0,
        sens_n_samples=int(n),
    )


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
        # before any widget is created (see render_sidebar).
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


def render_sidebar() -> dict:
    """Render the whole sidebar and return every input value."""
    # Streamlit only lets code set a widget's value before that widget is
    # created in the run, so presets and uploaded files are applied here,
    # first. On the very first visit the default example is loaded.
    if "_pending_example_select" in st.session_state:
        st.session_state["bundled_example_select"] = st.session_state.pop(
            "_pending_example_select")
    st.session_state.setdefault("bundled_example_select", DEFAULT_EXAMPLE)
    stage_bundled_preset_if_needed()
    if "_pending_category_override" in st.session_state:
        st.session_state["category_override"] = st.session_state.pop(
            "_pending_category_override")
    if "_pending_session_values" in st.session_state:
        for key, value in st.session_state.pop("_pending_session_values").items():
            st.session_state[key] = value
    seed_session_state_defaults()

    with st.sidebar:
        st.markdown("## MATVEC")
        st.caption("Materials screening for high-speed flight")
        _render_example_picker()
        st.markdown("**Flight envelope**")
        inputs = render_envelope_inputs()
        inputs |= _render_more_inputs()
        inputs |= _render_sensitivity_inputs()
        _render_session_io(inputs)
    return inputs
