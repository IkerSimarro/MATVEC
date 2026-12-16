"""MATVEC Streamlit app: page setup and the main layout.

Physics and screening live in core/ (no Streamlit); the panels live in
ui/. This file reads the inputs, runs the pipeline once and lays out the
tabs. Run with ``streamlit run app.py``.
"""

import streamlit as st

from core.api import run_session
from core.sensitivity import SensitivityResult, SensitivitySpec, run_sensitivity

from ui.export import show_export
from ui.materials_table import show_diagnosis, show_materials
from ui.physics_panel import (
    show_category_mode_badge,
    show_equations,
    show_physics,
)
from ui.setup_form import render_envelope_chip, render_setup_tab
from ui.sidebar import render_sidebar
from ui.state import build_session_from_widgets
from ui.styles import CSS
from ui.tradeoffs import show_pareto, show_sensitivity
from ui.zones import show_component_zones

# ---------------------------------------------------------------------------
# Page config
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="MATVEC | Materials Feasibility",
    page_icon="🛸",
    layout="wide",
    initial_sidebar_state="expanded",
)


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main() -> None:
    st.markdown(CSS, unsafe_allow_html=True)

    # ── Sidebar (preset + advanced + sensitivity sliders + IO) ──
    sidebar_inputs = render_sidebar()

    # ── Reserve the slot for the persistent envelope chip above the
    # tabs. Filled below once we have physics results.
    chip_slot = st.empty()

    # ── Three-tab top-level layout ──
    tab_setup, tab_results, tab_tradeoffs = st.tabs([
        "Setup", "Results", "Trade-offs",
    ])

    # ── Tab 1: Flight Envelope form ──
    with tab_setup:
        form_inputs = render_setup_tab()

    # The Streamlit UI uses the SAME pipeline entry point as the CLI:
    # build a SessionSchema, hand it to run_session(). Every piece of
    # glue (turbine override, category filtering, match / Pareto /
    # surrogate wiring) lives in core/api.py. Keeping the UI as a thin
    # shell over that boundary is what unblocks the academic
    # Metric-Standard extraction described in HANDOFF.md §1 — the UI
    # never reaches past the SessionResult.
    # system_label propagates through the pipeline (PDF title page,
    # filename slug). It's set by the bundled-example loader (or by a
    # JSON upload), persists across reruns via session_state, and
    # falls back to "Custom Analysis" for envelopes the user typed
    # from scratch.
    system_label = st.session_state.get("system_label") or "Custom Analysis"

    vehicle_category = form_inputs["vehicle_category"]
    cost_ceiling_usd = float(sidebar_inputs.get("cost_ceiling_usd") or 0.0)

    session = build_session_from_widgets(
        mach=form_inputs["mach"],
        alt_km=form_inputs["alt_km"],
        mass_kg=form_inputs["mass_kg"],
        R_n=form_inputs["R_n"],
        peak_g=form_inputs["peak_g"],
        epsilon=sidebar_inputs["epsilon"],
        char_len=sidebar_inputs["char_len"],
        flight_duration_s=sidebar_inputs["flight_duration_s"],
        design_lifetime_hours=sidebar_inputs["design_lifetime_hours"],
        panel_thickness_m=sidebar_inputs["panel_thickness_m"],
        vehicle_category=vehicle_category,
        hot_section_temp_K=form_inputs.get("hot_section_temp_K"),
        cost_ceiling_usd=cost_ceiling_usd,
    )
    # Use the (already-resolved) system_label for this render. The
    # widget-driven helper above falls back to "Custom Analysis" if
    # nothing is set; override to the resolved value so the PDF
    # title page matches what a user who didn't touch the label would
    # expect (e.g. "SR-71 Blackbird" after loading that preset).
    session.system_label = system_label

    # Compile PDF lazily: the Report Export button calls generate_report
    # on click rather than every rerun. `run_session(compile_pdf=False)`
    # keeps the main loop fast — ~50ms match vs ~2s pdflatex.
    session_result = run_session(session, compile_pdf=False)
    physics = session_result.physics
    result  = session_result.match

    # Now fill the envelope-chip slot above the tabs (visible from
    # every tab so the engineer always knows what scenario the
    # results belong to).
    with chip_slot.container():
        render_envelope_chip(physics, vehicle_category)

    # Sensitivity is opt-in: run only when the sidebar checkbox is ticked.
    # Computed BEFORE the Results tab renders so the materials table
    # can include the Robustness column inline (single source of truth —
    # no second sweep).
    sensitivity_result: SensitivityResult | None = None
    if sidebar_inputs.get("run_sensitivity"):
        spec = SensitivitySpec(
            mach_delta_frac   = float(sidebar_inputs["sens_mach_delta_frac"]),
            mass_delta_frac   = float(sidebar_inputs["sens_mass_delta_frac"]),
            R_n_delta_frac    = float(sidebar_inputs["sens_Rn_delta_frac"]),
            g_load_delta_frac = float(sidebar_inputs["sens_g_delta_frac"]),
            n_samples         = int(sidebar_inputs["sens_n_samples"]),
        )
        with st.spinner(
            f"Running sensitivity sweep "
            f"({4 * spec.n_samples} perturbed scenarios)…"
        ):
            sensitivity_result = run_sensitivity(
                session, vehicle_category, spec=spec,
            )

    # ── Tab 2: Results (physics + materials + diagnosis + export) ──
    with tab_results:
        for w in result.warnings:
            st.warning(w)
        show_category_mode_badge(vehicle_category)
        st.markdown(
            '<div class="section-header">Physics Analysis</div>',
            unsafe_allow_html=True,
        )
        show_physics(physics, vehicle_category=vehicle_category)
        st.divider()
        show_equations()
        st.divider()
        show_materials(
            result, physics=physics,
            vehicle_category=vehicle_category,
            cost_ceiling_usd=cost_ceiling_usd,
            sensitivity=sensitivity_result,
            design_lifetime_hours=float(session.design_lifetime_hours),
            panel_thickness_m=float(session.panel_thickness_m),
        )
        st.divider()
        show_component_zones(physics, vehicle_category)
        show_diagnosis(result)
        show_export(
            physics, result, session.system_label,
            cost_ceiling_usd=cost_ceiling_usd,
            sensitivity=sensitivity_result,
            design_lifetime_hours=float(session.design_lifetime_hours),
            panel_thickness_m=float(session.panel_thickness_m),
        )

    # ── Tab 3: Trade-offs (Pareto + Sensitivity tornado) ──
    with tab_tradeoffs:
        show_pareto(
            physics, result, vehicle_category,
            cost_ceiling_usd=cost_ceiling_usd,
        )
        show_sensitivity(sensitivity_result)


if __name__ == "__main__":
    main()
