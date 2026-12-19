"""MATVEC Streamlit app: page setup and the main layout.

Physics and screening live in core/ (no Streamlit); the panels live in
ui/. This file reads the inputs, runs the pipeline once and lays out the
page: header, verdict, materials table, then the detail tabs.
Run with ``streamlit run app.py``.
"""

import streamlit as st

from core.api import run_session
from core.sensitivity import SensitivityResult, SensitivitySpec, run_sensitivity

from ui.export import show_export
from ui.materials_table import show_diagnosis, show_materials
from ui.physics_panel import show_equations, show_physics
from ui.envelope_bar import render_envelope_bar, selected_example_notes
from ui.state import build_session_from_widgets
from ui.styles import CSS
from ui.summary import render_header, render_verdict, show_margin_map
from ui.tradeoffs import show_pareto, show_sensitivity, show_surrogate
from ui.zones import show_component_zones

st.set_page_config(
    page_title="MATVEC | Materials screening",
    layout="wide",
)


def _sensitivity(inputs: dict, session, vehicle_category: str) -> SensitivityResult | None:
    """Run the optional sweep when it is ticked in More inputs."""
    if not inputs.get("run_sensitivity"):
        return None
    spec = SensitivitySpec(
        mach_delta_frac=float(inputs["sens_mach_delta_frac"]),
        mass_delta_frac=float(inputs["sens_mass_delta_frac"]),
        R_n_delta_frac=float(inputs["sens_Rn_delta_frac"]),
        g_load_delta_frac=float(inputs["sens_g_delta_frac"]),
        n_samples=int(inputs["sens_n_samples"]),
    )
    with st.spinner(f"Running sensitivity sweep ({4 * spec.n_samples} runs)…"):
        return run_sensitivity(session, vehicle_category, spec=spec)


def main() -> None:
    st.markdown(CSS, unsafe_allow_html=True)
    # The header sits above the inputs but is filled in after them, once
    # an example or a loaded file has set the system label.
    header_slot = st.container()
    inputs = render_envelope_bar()
    vehicle_category = inputs["vehicle_category"]
    cost_ceiling_usd = float(inputs.get("cost_ceiling_usd") or 0.0)

    # The UI calls the same entry point as the command line: build a
    # SessionSchema, hand it to run_session(). The PDF is built only when
    # the user asks for it in the Export tab.
    session = build_session_from_widgets(
        mach=inputs["mach"],
        alt_km=inputs["alt_km"],
        mass_kg=inputs["mass_kg"],
        R_n=inputs["R_n"],
        peak_g=inputs["peak_g"],
        epsilon=inputs["epsilon"],
        char_len=inputs["char_len"],
        flight_duration_s=inputs["flight_duration_s"],
        design_lifetime_hours=inputs["design_lifetime_hours"],
        panel_thickness_m=inputs["panel_thickness_m"],
        vehicle_category=vehicle_category,
        hot_section_temp_K=inputs.get("hot_section_temp_K"),
        cost_ceiling_usd=cost_ceiling_usd,
        component_location=inputs["component_location"],
        load_case=inputs["load_case"],
        operating_temp_K=inputs["operating_temp_K"],
        operating_temp_band_pct=inputs["operating_temp_band_pct"],
        design_stress_MPa=inputs["design_stress_MPa"],
        factor_of_safety=inputs["factor_of_safety"],
    )
    session_result = run_session(session, compile_pdf=False)
    physics = session_result.physics
    result = session_result.match
    sensitivity = _sensitivity(inputs, session, vehicle_category)

    with header_slot:
        render_header(session.system_label, selected_example_notes())
    for warning in result.warnings:
        st.warning(warning)
    render_verdict(physics, result, vehicle_category)
    show_diagnosis(result)
    show_materials(
        result,
        vehicle_category=vehicle_category,
        sensitivity=sensitivity,
        design_lifetime_hours=float(session.design_lifetime_hours),
        panel_thickness_m=float(session.panel_thickness_m),
    )
    show_margin_map(physics, result)

    tab_physics, tab_zones, tab_tradeoffs, tab_export = st.tabs(
        ["Physics & equations", "Per-zone", "Trade-offs", "Export"])
    with tab_physics:
        show_physics(physics)
        show_equations()
    with tab_zones:
        show_component_zones(physics, vehicle_category, result.load_case)
    with tab_tradeoffs:
        show_pareto(session_result.pareto)
        show_sensitivity(sensitivity)
        show_surrogate(session_result.surrogate, result)
    with tab_export:
        show_export(
            physics, result, session.system_label,
            cost_ceiling_usd=cost_ceiling_usd,
            sensitivity=sensitivity,
            design_lifetime_hours=float(session.design_lifetime_hours),
            panel_thickness_m=float(session.panel_thickness_m),
        )


if __name__ == "__main__":
    main()
