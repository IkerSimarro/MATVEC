"""
MATVEC — Aerospace Materials Feasibility Tool
Step 4 Streamlit UI: professional scientific instrument aesthetic.

Run: streamlit run app.py
"""

import datetime
import streamlit as st

from core.latex_export import generate_report, generate_tex_source
from core.pareto import compute_pareto
# Canonical pipeline + JSON schema live in core.* so the CLI and tests
# can reuse them without importing Streamlit. app.py is a thin UI shell
# that builds a SessionSchema from widget state and renders whatever
# run_session() returns.
from core.api import run_session
# Sensitivity analysis is opt-in (sidebar checkbox), so we import the module
# unconditionally but only call into it when the user enables the feature.
# Pure module — no streamlit dependency, headless-safe, returns PNG bytes.
from core.sensitivity import (
    SensitivitySpec,
    SensitivityResult,
    _INPUT_DISPLAY_NAMES,
    run_sensitivity,
)
from ui.styles import CSS
from ui.formatting import make_slug, robustness_badge_html, tornado_row_html
from ui.state import build_session_from_widgets
from ui.sidebar import render_sidebar
from ui.setup_form import render_envelope_chip, render_setup_tab
from ui.physics_panel import (
    show_category_mode_badge,
    show_equations,
    show_physics,
)
from ui.materials_table import show_diagnosis, show_materials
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
# Sensitivity analysis card (Uncertainty & Sensitivity feature)
# ---------------------------------------------------------------------------

def _show_sensitivity(sensitivity: SensitivityResult | None) -> None:
    """Render the Sensitivity Analysis section between the materials
    table and the Pareto front.

    Skipped (returns immediately) when the user did not tick the
    sensitivity checkbox (sensitivity is None) OR when the nominal
    viable list was empty (sensitivity.materials is empty — there
    is nothing to robustness-rank).

    The intro paragraph is deliberately written for the pre-test-
    campaign engineering audience: a one-line plain explanation, a
    table + tornado, and a knife-edge narrative paragraph that flags
    materials the engineer should NOT bet a $4M test on.
    """
    if sensitivity is None:
        return
    if not sensitivity.materials:
        # Nominal had no viable material — nothing to robustness-rank.
        # The materials section already showed the impossibility diagnosis.
        return

    st.markdown(
        '<div class="section-header">Sensitivity Analysis</div>',
        unsafe_allow_html=True,
    )

    spec = sensitivity.spec
    with st.expander("How to read the sensitivity chart", expanded=False):
        st.markdown(
            "We perturb each envelope input one at a time across its "
            "uncertainty range and re-run the full pipeline. **Long bars** "
            "= inputs whose uncertainty meaningfully erodes the safety "
            "margin — pin these down before testing. **Short or "
            "'negligible' bars** = the top material is insensitive to that "
            "input. **Robustness labels** in the table count how often each "
            "material stays viable across all swept scenarios."
        )
    st.caption(
        f"Each input was swept ±{spec.mach_delta_frac:.0%} (Mach), "
        f"±{spec.mass_delta_frac:.0%} (mass), "
        f"±{spec.R_n_delta_frac:.0%} (nose radius), "
        f"±{spec.g_load_delta_frac:.0%} (g-load) over "
        f"{spec.n_samples} samples each = "
        f"{4 * spec.n_samples} perturbed scenarios. "
        "Robust ≥90%, borderline 50–90%, knife-edge <50%."
    )

    # ── Instrument card: top-material headline + nominal margin +
    # native HTML tornado. Mirrors the visual language of the Pareto
    # _bar_cell pattern (app.py:1916) so this section reads as a
    # sibling of the Pareto Trade-off section directly below it,
    # rather than an embedded image plate. The matplotlib tornado
    # (sensitivity.chart_png) is intentionally NOT used here — it
    # remains the canonical PDF rendering and is consumed by
    # latex_export.py:_sec_sensitivity untouched.
    tornado_items = sorted(
        sensitivity.tornado_data.items(),
        key=lambda kv: kv[1],
        reverse=True,
    )
    v_max = max((v for _, v in tornado_items), default=0.0)
    margin_color = (
        "#3fb950" if sensitivity.baseline_min_margin >= 0 else "#f85149"
    )

    if not tornado_items:
        # Defensive: tornado_data is populated alongside materials, but
        # if a future code path ever ships an empty dict alongside a
        # non-empty materials list, we want a self-explanatory message
        # instead of a broken-looking empty table.
        inner = (
            "<em style='color:#8b949e'>"
            "No per-input sensitivity data available for this run."
            "</em>"
        )
    elif v_max < 1e-4:
        # All four inputs erode the margin by < 0.01 pp. Don't render
        # four indistinguishable zero-width bars — say so plainly.
        inner = (
            "<div style='color:#3fb950;font-size:13px;padding:8px 0'>"
            "All swept inputs are negligible at their nominal "
            "uncertainty ranges — this material is robust across the "
            "full envelope sweep."
            "</div>"
        )
    else:
        body = "".join(
            tornado_row_html(
                _INPUT_DISPLAY_NAMES.get(k, k), v, v_max
            )
            for k, v in tornado_items
        )
        inner = (
            "<table style='width:100%;border-collapse:collapse'>"
            f"<tbody>{body}</tbody>"
            "</table>"
        )

    st.markdown(
        "<div style='background:#161b22;border:1px solid #30363d;"
        "border-radius:6px;padding:16px 20px;margin:12px 0'>"
          "<div style='font-size:11px;color:#8b949e;"
                  "text-transform:uppercase;letter-spacing:0.08em'>"
            f"Top-ranked material — {sensitivity.top_material_name}"
          "</div>"
          "<div style='font-size:24px;color:#c9d1d9;margin:6px 0 4px 0'>"
            "Nominal safety margin: "
            f"<strong style='color:{margin_color}'>"
            f"{sensitivity.baseline_min_margin:+.3f}</strong>"
          "</div>"
          "<div style='font-size:12px;color:#8b949e;margin-bottom:14px'>"
            "Each bar shows how much that input's uncertainty range "
            "erodes the safety margin (in percentage points). "
            "Longer bars = inputs to nail down before testing."
          "</div>"
          f"{inner}"
        "</div>",
        unsafe_allow_html=True,
    )

    # ── Materials robustness table — full width, below the card.
    # Sorted by fraction descending so the most bullet-proof picks lead
    # and the knife-edge picks land at the bottom where they're easiest
    # to spot.
    rows = sorted(
        sensitivity.materials,
        key=lambda m: m.robustness_fraction,
        reverse=True,
    )
    header = (
        "<table class='matvec-table'><thead><tr>"
        "<th>Material</th><th>Robustness</th>"
        "<th>Scenarios viable</th><th>Critical input</th>"
        "</tr></thead><tbody>"
    )
    body_rows = []
    for r in rows:
        body_rows.append(
            "<tr>"
            f"<td><strong>{r.material_name}</strong></td>"
            f"<td>{robustness_badge_html(r.robustness_label, r.robustness_fraction)}</td>"
            f"<td class='col-mono'>{r.n_scenarios_viable} / {r.n_scenarios_total}</td>"
            f"<td style='color:#8b949e'>{_INPUT_DISPLAY_NAMES.get(r.critical_input, r.critical_input)}</td>"
            "</tr>"
        )
    st.markdown(
        header + "".join(body_rows) + "</tbody></table>",
        unsafe_allow_html=True,
    )

    # Knife-edge narrative — one sentence per knife-edge or borderline
    # material so the engineer can read "what would knock this out" at
    # a glance without parsing the table. Robust picks are silent.
    knife_edges = [m for m in sensitivity.materials if m.robustness_label == "knife-edge"]
    borderlines = [m for m in sensitivity.materials if m.robustness_label == "borderline"]
    if knife_edges or borderlines:
        st.markdown("**Risk notes**")
        for m in knife_edges:
            crit_pct = {
                "mach":   spec.mach_delta_frac,
                "mass":   spec.mass_delta_frac,
                "R_n":    spec.R_n_delta_frac,
                "g_load": spec.g_load_delta_frac,
            }.get(m.critical_input, 0.10) * 100
            st.markdown(
                f'<div style="border-left:3px solid #f85149;padding:6px 12px;'
                f'margin:4px 0;background:#161b22;font-size:13px;color:#c9d1d9;'
                f'border-radius:0 4px 4px 0">'
                f'<strong style="color:#f85149">Knife-edge: {m.material_name}</strong> '
                f'— drops out of viable in {m.n_scenarios_total - m.n_scenarios_viable} '
                f'of {m.n_scenarios_total} scenarios. Most fragile to '
                f'<strong>{_INPUT_DISPLAY_NAMES.get(m.critical_input, m.critical_input)}</strong> '
                f'(swept ±{crit_pct:.0f}%).</div>',
                unsafe_allow_html=True,
            )
        for m in borderlines:
            st.markdown(
                f'<div style="border-left:3px solid #d29922;padding:6px 12px;'
                f'margin:4px 0;background:#161b22;font-size:13px;color:#c9d1d9;'
                f'border-radius:0 4px 4px 0">'
                f'<strong style="color:#d29922">Borderline: {m.material_name}</strong> '
                f'— survives only {m.robustness_fraction:.0%} of the sweep; '
                f'most sensitive to <strong>{_INPUT_DISPLAY_NAMES.get(m.critical_input, m.critical_input)}</strong>.</div>',
                unsafe_allow_html=True,
            )


# ---------------------------------------------------------------------------
# Pareto trade-off analysis
# ---------------------------------------------------------------------------

def _show_pareto(
    physics, result, vehicle_category: str,
    *, cost_ceiling_usd: float = 1_000_000.0,
) -> None:
    candidates = list(result.viable) + list(result.marginal)
    if len(candidates) < 3:
        return

    # Cost ceiling flows into the Pareto cost objective (5th dimension).
    # Same value the materials table uses for red-row highlighting, so
    # a row flagged in the table is the row penalised on the front.
    pareto = compute_pareto(
        candidates, physics, vehicle_category,
        cost_ceiling_usd=float(cost_ceiling_usd) or 1_000_000.0,
    )
    if not pareto.pareto_front:
        return

    st.markdown(
        '<div class="section-header">Pareto Trade-off Analysis</div>',
        unsafe_allow_html=True,
    )

    mask = pareto.pareto_mask
    obj = pareto.objective_values

    def _bar_color(v: float) -> str:
        if v <= 0.25:
            return "#238636"
        if v <= 0.55:
            return "#d29922"
        return "#f85149"

    def _bar_cell(v: float) -> str:
        c = _bar_color(v)
        pct = min(v * 100, 100)
        return (
            '<td class="col-mono" style="text-align:right;position:relative">'
            f'<div style="position:absolute;left:0;top:0;bottom:0;'
            f'width:{pct:.0f}%;background:{c};opacity:0.18;'
            f'border-radius:2px"></div>'
            f'<span style="position:relative;z-index:1">{v:.3f}</span>'
            '</td>'
        )

    # Pareto now carries 5 objectives (Weight, Thermal, Structural,
    # Availability, Cost). Render every column the result actually has —
    # `range(obj.shape[1])` is robust to a future 6th axis.
    n_obj = obj.shape[1] if obj.size else 5
    rows = []
    for i, is_front in enumerate(mask):
        if is_front:
            cand = candidates[i]
            name = cand.material.name
            cat = cand.material.category
            cells = "".join(_bar_cell(obj[i, j]) for j in range(n_obj))
            rows.append(
                f'<tr style="border-left:3px solid #58a6ff">'
                f'<td style="padding-left:0.5rem">{name}</td>'
                f'<td style="color:#8b949e;font-size:11px">{cat}</td>'
                f'{cells}</tr>'
            )

    obj_headers = ["Wt", "Th", "St", "Av", "$$"]
    hdr_obj = "".join(
        f'<th style="text-align:right">{obj_headers[j]}</th>'
        for j in range(n_obj)
    )
    hdr = (
        '<th>Material</th><th>Category</th>'
        + hdr_obj
    )

    st.markdown(
        '<div class="instrument-card" style="padding:0.6rem 0.8rem">'
        '<div class="card-title">Pareto Front Members</div>'
        '<div style="overflow-x:auto">'
        f'<table class="matvec-table" style="margin-top:0.3rem">'
        f'<thead><tr>{hdr}</tr></thead>'
        f'<tbody>{"".join(rows)}</tbody></table>'
        '</div></div>',
        unsafe_allow_html=True,
    )

    if pareto.trade_off_descriptions:
        items = "".join(
            f'<li style="margin-bottom:0.25rem">{d}</li>'
            for d in pareto.trade_off_descriptions
        )
        st.markdown(
            '<div class="instrument-card" style="margin-top:0.5rem;padding:0.6rem 0.8rem">'
            '<div class="card-title">Trade-off Summary</div>'
            f'<ol style="margin:0;padding-left:1.2rem;font-size:12px;color:#8b949e">'
            f'{items}</ol></div>',
            unsafe_allow_html=True,
        )


# ---------------------------------------------------------------------------
# Export stub
# ---------------------------------------------------------------------------

def _show_export(
    physics, match_result, system_label: str,
    *, cost_ceiling_usd: float = 1_000_000.0,
    sensitivity: SensitivityResult | None = None,
    design_lifetime_hours: float = 1.0,
    panel_thickness_m: float = 0.002,
) -> None:
    st.markdown("""
<div class="export-section">
  <div class="export-title">Report Export</div>
  <p style="font-size:12px;color:#8b949e;margin:0 0 0.75rem">
    Generate a full technical report with equations, tables, and material assessments.
  </p>
</div>""", unsafe_allow_html=True)

    slug = make_slug(system_label)
    ts   = datetime.datetime.now().strftime("%Y%m%d_%H%M")
    # The PDF export must use the same cost ceiling as the on-screen Pareto
    # and materials table, otherwise a user who tightens the slider and
    # then exports gets a PDF with bolded rows that don't match what they
    # see in the browser.
    ceiling = float(cost_ceiling_usd) or 1_000_000.0

    col_pdf, col_tex, _ = st.columns([2, 2, 6])
    with col_pdf:
        if st.button("📄  Export Report (PDF)", use_container_width=True, key="btn_pdf"):
            _pdf_error: str | None = None
            with st.spinner("Compiling report with pdflatex…"):
                try:
                    pdf_bytes = generate_report(
                        physics, match_result, system_label,
                        cost_ceiling_usd=ceiling,
                        sensitivity=sensitivity,
                        design_lifetime_hours=design_lifetime_hours,
                        panel_thickness_m=panel_thickness_m,
                    )
                except RuntimeError as _exc:
                    pdf_bytes = None
                    _pdf_error = str(_exc)
            if pdf_bytes:
                st.download_button(
                    label="⬇  Download PDF Report",
                    data=pdf_bytes,
                    file_name=f"matvec_{slug}_{ts}.pdf",
                    mime="application/pdf",
                    key="dl_pdf",
                )
            else:
                if _pdf_error:
                    st.error("pdflatex compilation failed — log:")
                    st.code(_pdf_error, language="text")
                else:
                    st.error(
                        "pdflatex not found. "
                        "Download the LaTeX source and compile manually."
                    )
                tex_src, _ = generate_tex_source(
                    physics, match_result, system_label,
                    cost_ceiling_usd=ceiling,
                    sensitivity=sensitivity,
                    design_lifetime_hours=design_lifetime_hours,
                    panel_thickness_m=panel_thickness_m,
                )
                st.download_button(
                    label="⬇  Download LaTeX Source (.tex)",
                    data=tex_src.encode("utf-8"),
                    file_name=f"matvec_{slug}_{ts}.tex",
                    mime="text/plain",
                    key="dl_tex_fallback",
                )
    with col_tex:
        if st.button("📋  Export LaTeX Source (.tex)", use_container_width=True, key="btn_tex"):
            tex_src, _ = generate_tex_source(
                physics, match_result, system_label,
                cost_ceiling_usd=ceiling,
                sensitivity=sensitivity,
                design_lifetime_hours=design_lifetime_hours,
                panel_thickness_m=panel_thickness_m,
            )
            st.download_button(
                label="⬇  Download .tex Source",
                data=tex_src.encode("utf-8"),
                file_name=f"matvec_{slug}_{ts}.tex",
                mime="text/plain",
                key="dl_tex",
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
        _show_export(
            physics, result, session.system_label,
            cost_ceiling_usd=cost_ceiling_usd,
            sensitivity=sensitivity_result,
            design_lifetime_hours=float(session.design_lifetime_hours),
            panel_thickness_m=float(session.panel_thickness_m),
        )

    # ── Tab 3: Trade-offs (Pareto + Sensitivity tornado) ──
    with tab_tradeoffs:
        _show_pareto(
            physics, result, vehicle_category,
            cost_ceiling_usd=cost_ceiling_usd,
        )
        _show_sensitivity(sensitivity_result)


if __name__ == "__main__":
    main()
