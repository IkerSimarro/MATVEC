"""Results tab: candidate, heat-shield and rejected-material tables."""

import streamlit as st

from core.sensitivity import SensitivityResult
from core.surrogate import find_nearest_candidates

from ui.formatting import (
    category_label,
    format_cost_usd_html,
    robustness_badge_html,
)


def _candidates_table_html(
    candidates: list,
    row_class: str,
    *,
    vehicle_mass_kg: float = 0.0,
    cost_ceiling_usd: float = 0.0,
    robustness_by_name: dict | None = None,
) -> str:
    if not candidates:
        return ""
    show_cost = vehicle_mass_kg and vehicle_mass_kg > 0.0
    show_robustness = robustness_by_name is not None and len(robustness_by_name) > 0
    headers = [
        "Material", "Category", "Ceiling (K)", "T_wall Margin (K)",
        "Thermal", "Strength@T (MPa)", "σ_req (MPa)", "Struct. Margin",
        "Structural",
        # Creep / lifecycle column — added in Phase 4 of the lifecycle
        # rollout. Cell shows status icon + rupture stress (or "—" for
        # not_applicable / "?" for unknown). Header gets a tooltip via
        # the surrounding caption rather than a per-th title attribute
        # so existing CSS doesn't need to change.
        "Creep@Life",
        # Transient soak column — added in Phase 7. Shows the 1D-solver
        # peak back-face temperature (K) for short-duration flights;
        # empty cell otherwise. Same pass / fail visual language as
        # the creep column.
        "Soak@Life",
        "Min. Margin (fraction)",
    ]
    if show_cost:
        headers.append("Est. Cost")
    if show_robustness:
        headers.append("Robustness")
    n_cols = len(headers)
    _SM_NEGLIGIBLE_TOOLTIP = (
        "title='Required stress is a tiny fraction of this material&apos;s strength. "
        "The percentage margin is mathematically huge but operationally meaningless — "
        "structural design here is governed by minimum-gauge / handling concerns, "
        "not yield. CTE mismatch or thermal stress may still drive material choice.'"
    )
    rows_html = ""
    for c in candidates:
        m = c.material
        thermal_icon = {"pass": "✅", "marginal": "⚠️", "fail": "❌"}.get(c.thermal_status, "")
        struct_icon  = {"pass": "✅", "marginal": "⚠️", "fail": "❌"}.get(c.structural_status, "")
        # Creep cell: status icon + rupture stress or sentinel.
        creep_icon = {
            "pass": "✅", "marginal": "⚠️", "fail": "❌",
            "unknown": "❓", "not_applicable": "—",
        }.get(getattr(c, "creep_status", "not_applicable"), "—")
        creep_status_str = getattr(c, "creep_status", "not_applicable")
        creep_rupture = getattr(c, "creep_rupture_stress_MPa", None)
        if creep_status_str in ("pass", "marginal", "fail") and creep_rupture is not None:
            margin_frac = getattr(c, "creep_margin_fraction", None) or 0.0
            mcolor = (
                "#3fb950" if margin_frac >= 0.20
                else "#d29922" if margin_frac >= 0.0
                else "#f85149"
            )
            creep_cell_html = (
                f'{creep_icon} <span style="color:{mcolor}">'
                f'{creep_rupture:.0f} MPa</span>'
            )
        elif creep_status_str == "unknown":
            creep_cell_html = (
                f'{creep_icon} <span style="color:#8b949e" '
                f'title="No Larson-Miller data sourced for this '
                f'material; creep behaviour at the queried (T, t) '
                f'point cannot be verified.">unknown</span>'
            )
        else:
            # not_applicable
            creep_cell_html = (
                f'<span style="color:#8b949e" '
                f'title="Material category does not classically creep '
                f'at relevant service temperatures (TPS / ceramic / '
                f'polymer / cool-soak metal).">{creep_icon} n/a</span>'
            )

        # Transient soak cell: rendered only when the 1D solver
        # actually ran for this candidate. Otherwise show a neutral
        # "—" so the column doesn't look broken on long-duration
        # flights.
        transient_status_str = getattr(c, "transient_status", "not_applicable")
        transient_peak = getattr(c, "transient_peak_backface_K", None)
        if transient_status_str == "applied" and transient_peak is not None:
            # Colour: cool soak = green, warm = amber, hot = red.
            ceiling_for_color = c.thermal_ceiling_K or 0.0
            margin_to_ceiling = ceiling_for_color - transient_peak
            tcolor = (
                "#3fb950" if margin_to_ceiling > 100.0
                else "#d29922" if margin_to_ceiling > 0.0
                else "#f85149"
            )
            transient_cell_html = (
                f'<span style="color:{tcolor}" '
                f'title="1D transient solver peak back-face '
                f'temperature over the flight; method='
                f'{getattr(c, "transient_method", "")}.">'
                f'{transient_peak:.0f} K</span>'
            )
        elif transient_status_str == "unknown":
            transient_cell_html = (
                f'<span style="color:#8b949e" '
                f'title="Transient solver could not run for this '
                f'material (no c_p data).">❓ unknown</span>'
            )
        else:
            transient_cell_html = (
                f'<span style="color:#8b949e" '
                f'title="Transient solver not invoked: sustained-flight '
                f'envelope, or non-conducting category (TPS / polymer). '
                f'The static T_wall check is the operative screen.">—</span>'
            )
        sm_pct = c.structural_margin_fraction * 100
        # When the structural margin exceeds 500% the percentage stops
        # carrying useful information — it just means σ_req is a tiny
        # fraction of the material's strength. Replace the number with a
        # plain-English tag so the engineer reads "load doesn't drive
        # this material" instead of "+250,093.4%".
        if sm_pct > 500:
            sm_cell_html = (
                f'<span style="color:#8b949e;cursor:help" {_SM_NEGLIGIBLE_TOOLTIP}>'
                f'≫ load (negligible)</span>'
            )
        else:
            sm_color = "#3fb950" if c.structural_margin_fraction >= 0 else "#f85149"
            sm_cell_html = (
                f'<span style="color:{sm_color}">{sm_pct:+.1f}%</span>'
            )
        # Substrate-mode badge: this candidate represents a metal substructure
        # under an ablative coating, evaluated at backside soak temperature
        substrate_badge = ""
        name_suffix = ""
        if getattr(c, "evaluation_mode", "direct") == "substrate":
            substrate_badge = (
                ' <span style="background:#1f6feb;color:#fff;padding:1px 6px;'
                'border-radius:3px;font-size:11px;font-weight:normal">substrate</span>'
            )
            name_suffix = " (under ablative)"
        notes_html = (
            f'<tr class="{row_class}"><td colspan="{n_cols}" class="col-notes" '
            f'style="border-left:none;padding-left:3.5rem;color:#8b949e">'
            f'{"  ".join(c.notes)}</td></tr>'
        ) if c.notes else ""
        # Cost cell + over-ceiling row treatment. The "row turns red" UX from
        # the spec is implemented as a left-border + red text on the cost
        # cell rather than a full-row repaint, so the existing thermal/
        # structural colour cues stay readable for at-a-glance feasibility.
        cost_cell_html = ""
        row_style = ""
        if show_cost:
            cost_per_kg = float(getattr(m, "cost_usd_per_kg", 0.0))
            row_cost = cost_per_kg * vehicle_mass_kg
            over_ceiling = (
                cost_ceiling_usd
                and cost_ceiling_usd > 0.0
                and row_cost > cost_ceiling_usd
            )
            cost_color = "#f85149" if over_ceiling else "#c9d1d9"
            cost_weight = "700" if over_ceiling else "400"
            cost_cell_html = (
                f'<td class="col-mono" '
                f'style="color:{cost_color};font-weight:{cost_weight};text-align:right">'
                f'{format_cost_usd_html(row_cost)}</td>'
            )
            if over_ceiling:
                row_style = ' style="border-left:3px solid #f85149"'
        # Optional Robustness cell — populated when the user ran the
        # sensitivity analysis. Only viable / marginal candidates are
        # in the dict; rows without a match get a neutral '—' cell.
        robustness_cell_html = ""
        if show_robustness:
            robust = robustness_by_name.get(m.name) if robustness_by_name else None
            if robust is not None:
                robustness_cell_html = (
                    f'<td style="text-align:left">'
                    f'{robustness_badge_html(robust.robustness_label, robust.robustness_fraction)}'
                    f'</td>'
                )
            else:
                robustness_cell_html = (
                    '<td style="text-align:left;color:#8b949e">—</td>'
                )
        rows_html += f"""
<tr class="{row_class}"{row_style}>
  <td><strong>{m.name}</strong>{name_suffix}{substrate_badge}</td>
  <td style="color:#8b949e">{category_label(m.category)}</td>
  <td class="col-mono">{c.thermal_ceiling_K:.0f}</td>
  <td class="col-mono" style="color:{'#3fb950' if c.thermal_margin_K >= 0 else '#f85149'}">{c.thermal_margin_K:+.0f}</td>
  <td>{thermal_icon} {c.thermal_status}</td>
  <td class="col-mono">{c.strength_at_T_wall_MPa:.0f}</td>
  <td class="col-mono">{c.sigma_req_material_MPa:.0f}</td>
  <td class="col-mono">{sm_cell_html}</td>
  <td>{struct_icon} {c.structural_status}</td>
  <td class="col-mono">{creep_cell_html}</td>
  <td class="col-mono">{transient_cell_html}</td>
  <td class="col-mono">{c.score:.4f}</td>
  {cost_cell_html}
  {robustness_cell_html}
</tr>{notes_html}"""
    thead = "".join(f"<th>{h}</th>" for h in headers)
    return f"""
<div style="overflow-x:auto">
<table class="matvec-table">
<thead><tr>{thead}</tr></thead>
<tbody>{rows_html}</tbody>
</table>
</div>"""


def _tps_coatings_table_html(coatings: list) -> str:
    """Dedicated table for non-load-bearing TPS / ablator coatings.
    Sorted by thermal margin descending; structural columns are intentionally
    omitted because TPS materials are not ranked on structural margin."""
    if not coatings:
        return ""
    headers = [
        "Coating Material", "Category", "Density (kg/m³)",
        "Ceiling (K)", "T_wall Margin (K)", "Thermal",
    ]
    rows_html = ""
    for c in coatings:
        m = c.material
        thermal_icon = {"pass": "✅", "marginal": "⚠️", "fail": "❌"}.get(c.thermal_status, "")
        notes_html = (
            f'<tr class="row-coating"><td colspan="6" class="col-notes" '
            f'style="border-left:none;padding-left:3.5rem;color:#8b949e">'
            f'{"  ".join(c.notes)}</td></tr>'
        ) if c.notes else ""
        rows_html += f"""
<tr class="row-coating">
  <td><strong>{m.name}</strong></td>
  <td style="color:#8b949e">{category_label(m.category)}</td>
  <td class="col-mono">{m.density_kgm3:.0f}</td>
  <td class="col-mono">{c.thermal_ceiling_K:.0f}</td>
  <td class="col-mono" style="color:{'#3fb950' if c.thermal_margin_K >= 0 else '#f85149'}">{c.thermal_margin_K:+.0f}</td>
  <td>{thermal_icon} {c.thermal_status}</td>
</tr>{notes_html}"""
    thead = "".join(f"<th>{h}</th>" for h in headers)
    return f"""
<div style="overflow-x:auto">
<table class="matvec-table">
<thead><tr>{thead}</tr></thead>
<tbody>{rows_html}</tbody>
</table>
</div>"""


def _rejected_table_html(rejected: list) -> str:
    if not rejected:
        return ""
    rows_html = ""
    for m in rejected:
        rows_html += f"""
<tr>
  <td>{m.name}</td>
  <td style="color:#8b949e">{category_label(m.category)}</td>
  <td style="color:#8b949e">{", ".join(m.applicable_regimes)}</td>
</tr>"""
    return f"""
<div style="overflow-x:auto">
<table class="matvec-table">
<thead><tr><th>Material</th><th>Category</th><th>Rated For</th></tr></thead>
<tbody>{rows_html}</tbody>
</table>
</div>"""


# ---------------------------------------------------------------------------
# Materials table
# ---------------------------------------------------------------------------

def show_materials(
    result, physics=None, vehicle_category: str = "general",
    *, cost_ceiling_usd: float = 0.0,
    sensitivity: SensitivityResult | None = None,
    design_lifetime_hours: float = 1.0,
    panel_thickness_m: float = 0.002,
) -> None:
    st.markdown('<div class="section-header">Materials Feasibility Analysis</div>', unsafe_allow_html=True)

    # Lifecycle banner: when the design lifetime is long enough that
    # creep matters (≥1000 h is the conventional threshold), surface
    # a one-line disclosure so the user knows the materials list has
    # been screened against rupture-stress at (T_wall, lifetime), not
    # just static thermal+structural.
    if design_lifetime_hours >= 1000.0:
        st.markdown(
            f'<div style="border-left:3px solid #d29922;padding:6px 10px;'
            f'margin:0 0 8px;background:#161b22;font-size:12px;color:#c9d1d9;'
            f'border-radius:0 4px 4px 0">'
            f'<strong>Lifecycle screening active</strong> — design '
            f'lifetime <strong>{design_lifetime_hours:,.0f} h</strong> '
            f'triggers Larson-Miller creep evaluation. Materials below '
            f'have been screened against rupture stress at '
            f'(T_wall, lifetime). The <em>Creep@Life</em> column shows '
            f'the rupture stress and pass/marginal/fail verdict.'
            f'</div>',
            unsafe_allow_html=True,
        )

    # Transient-heat banner: triggered when the matching engine ran
    # the 1D solver on at least one candidate. Surfaces the operative
    # peak-back-face temperature and the panel thickness assumption so
    # the user knows the table reflects internal soak, not steady-state.
    transient_active = any(
        getattr(c, "transient_status", "") == "applied"
        for c in (result.viable + result.marginal + result.not_viable)
    )
    if transient_active:
        thickness_mm = panel_thickness_m * 1000.0
        st.markdown(
            f'<div style="border-left:3px solid #1f6feb;padding:6px 10px;'
            f'margin:0 0 8px;background:#161b22;font-size:12px;color:#c9d1d9;'
            f'border-radius:0 4px 4px 0">'
            f'<strong>Transient screening active</strong> — short-duration '
            f'flight triggered the 1D heat solver. Materials are screened '
            f'against the peak back-face temperature reached during the '
            f'flight (through a <strong>{thickness_mm:.1f} mm</strong> panel), '
            f'not the steady-state surface envelope. The <em>Soak@Life</em> '
            f'column shows the peak internal temperature reached.'
            f'</div>',
            unsafe_allow_html=True,
        )

    # Vehicle mass drives the per-row "Est. Cost" column in every materials
    # tab; lifted here once so each tab call doesn't have to re-getattr.
    vehicle_mass_kg = float(getattr(physics, "vehicle_mass_kg", 0.0)) if physics else 0.0

    # When a SensitivityResult is supplied, project it into a name→robustness
    # lookup so the per-row Robustness column can render badges in O(1).
    # None when the user hasn't ticked the sensitivity checkbox — table
    # falls back to its pre-sensitivity 10/11-column shape.
    robustness_by_name: dict | None = None
    if sensitivity is not None and sensitivity.materials:
        robustness_by_name = {
            m.material_name: m for m in sensitivity.materials
        }

    viable       = result.viable
    marginal     = result.marginal
    not_viable   = result.not_viable[:15]
    rejected     = result.regime_rejected
    tps_coatings = result.tps_coatings

    # The "Required Coating" tab only appears when TPS materials were unlocked
    # by physics (T_wall ≥ TPS_UNLOCK_TEMP_K). Aircraft and missiles below that
    # threshold see the standard four-tab layout.
    tab_labels = [
        f"VIABLE ({len(viable)})",
        f"MARGINAL ({len(marginal)})",
        f"NOT VIABLE — TOP 15 of {len(result.not_viable)}",
        f"REGIME REJECTED ({len(rejected)})",
        "SURROGATE RANKING",
    ]
    if tps_coatings:
        tab_labels.insert(0, f"🔥 REQUIRED COATING ({len(tps_coatings)})")

    tabs = st.tabs(tab_labels)

    if tps_coatings:
        tab_c, tab_v, tab_m, tab_nv, tab_r, tab_surr = tabs
        with tab_c:
            st.markdown(
                '<div style="border-left:3px solid #f0883e;padding:8px 12px;margin:4px 0 12px;'
                'background:#161b22;font-size:13px;color:#c9d1d9;border-radius:0 4px 4px 0">'
                '<strong style="color:#f0883e">Required Coating Layer</strong><br>'
                'These TPS / ablator materials are <strong>not load-bearing</strong> and '
                'must be paired with a metallic substructure from the VIABLE list above. '
                'Sorted by thermal protection (highest ceiling first); structural columns '
                'are intentionally omitted because TPS materials are not ranked on '
                'structural margin against primary metals.</div>',
                unsafe_allow_html=True,
            )
            st.markdown(_tps_coatings_table_html(tps_coatings), unsafe_allow_html=True)
    else:
        tab_v, tab_m, tab_nv, tab_r, tab_surr = tabs

    with tab_v:
        if viable:
            st.markdown(
                _candidates_table_html(
                    viable, "row-viable",
                    vehicle_mass_kg=vehicle_mass_kg,
                    cost_ceiling_usd=cost_ceiling_usd,
                    robustness_by_name=robustness_by_name,
                ),
                unsafe_allow_html=True,
            )
        else:
            st.info("No fully viable materials for this flight condition.")

    with tab_m:
        if marginal:
            st.markdown(
                _candidates_table_html(
                    marginal, "row-marginal",
                    vehicle_mass_kg=vehicle_mass_kg,
                    cost_ceiling_usd=cost_ceiling_usd,
                    robustness_by_name=robustness_by_name,
                ),
                unsafe_allow_html=True,
            )
        else:
            st.info("No marginal materials for this flight condition.")

    with tab_nv:
        if not_viable:
            st.markdown(
                _candidates_table_html(
                    not_viable, "row-fail",
                    vehicle_mass_kg=vehicle_mass_kg,
                    cost_ceiling_usd=cost_ceiling_usd,
                    robustness_by_name=robustness_by_name,
                ),
                unsafe_allow_html=True,
            )
        else:
            st.info("No evaluated materials in the not-viable category.")

    with tab_r:
        if rejected:
            st.markdown(_rejected_table_html(rejected), unsafe_allow_html=True)
        else:
            st.info("No materials were regime-rejected.")

    with tab_surr:
        if physics is None:
            st.info("Physics context required for surrogate ranking.")
        else:
            surr = find_nearest_candidates(physics, vehicle_category, match_result=result, k=10)
            # Agreement badge
            agr = surr.agreement_with_margin_ranking
            if agr >= 0.6:
                badge_color, badge_label = "#238636", "HIGH"
            elif agr >= 0.4:
                badge_color, badge_label = "#d29922", "MODERATE"
            else:
                badge_color, badge_label = "#f85149", "LOW"
            st.markdown(
                f'<div style="display:inline-block;padding:4px 10px;border-radius:4px;'
                f'background:{badge_color};color:#fff;font-size:12px;font-weight:700;'
                f'margin-bottom:8px">{badge_label} AGREEMENT ({agr:.0%})</div>',
                unsafe_allow_html=True,
            )
            # Surrogate ranking table
            viable_names = {c.material.name for c in result.viable + result.marginal}
            header = "| # | Material | Category | Distance | Also Viable/Marginal |"
            sep = "|---|---|---|---:|:---:|"
            rows = []
            for idx, (mat, dist) in enumerate(zip(surr.candidates, surr.distances), 1):
                in_match = "Yes" if mat.name in viable_names else "—"
                rows.append(f"| {idx} | {mat.name} | {mat.category} | {dist:.3f} | {in_match} |")
            st.markdown("\n".join([header, sep] + rows))
            st.caption(
                f"k-NN surrogate in 7D normalized property space. "
                f"Model version: {surr.model_version[:12]}…"
            )


def show_diagnosis(result) -> None:
    if result.no_material_viable:
        msg = result.diagnosis or "No viable materials for this flight condition."
        if result.impossible:
            st.error(f"**INFEASIBLE DESIGN SPACE** — {msg}")
        else:
            st.warning(f"**NO VIABLE MATERIALS** — {msg}")
