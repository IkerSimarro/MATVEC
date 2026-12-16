"""
MATVEC — Aerospace Materials Feasibility Tool
Step 4 Streamlit UI: professional scientific instrument aesthetic.

Run: streamlit run app.py
"""

import datetime
import streamlit as st

from core.matching_engine import TPS_UNLOCK_TEMP_K
from core.physics_engine import STRUCTURAL_SAFETY_FACTOR
from core.latex_export import generate_report, generate_tex_source
from core.pareto import compute_pareto
from core.surrogate import find_nearest_candidates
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
from ui.formatting import (
    card_row,
    category_label,
    format_cost_usd_html,
    instrument_card,
    make_slug,
    robustness_badge_html,
    tornado_row_html,
)
from ui.state import build_session_from_widgets
from ui.sidebar import render_sidebar
from ui.setup_form import render_envelope_chip, render_setup_tab

# ---------------------------------------------------------------------------
# Page config
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="MATVEC | Materials Feasibility",
    page_icon="🛸",
    layout="wide",
    initial_sidebar_state="expanded",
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
# Physics cards
# ---------------------------------------------------------------------------

# Per-category disclosure messages: what the active category implies
# for the matching engine's exclusions and ranking. Surfaced as a small
# badge on the Results tab so users can see the consequence of their
# selection without reading the matching-engine source.
_CATEGORY_MODE_MESSAGES: dict[str, str] = {
    "general": (
        "<strong>General mode</strong> — no category-specific exclusions "
        "or ranking penalties. All compatible materials evaluated equally."
    ),
    "aircraft": (
        "<strong>Aircraft mode</strong> — polymer composites excluded "
        "above Mach 2; viable list sorted by specific strength "
        "(mass-driven, favours titanium over Inconel)."
    ),
    "hypersonic_aircraft": (
        "<strong>Hypersonic aircraft mode</strong> — slender-body plasma "
        "threshold (Mach > 6); polymer composites excluded; specific-"
        "strength ranking applied."
    ),
    "hypersonic_missile": (
        "<strong>Hypersonic missile mode</strong> — slender-body plasma "
        "threshold (Mach > 6); polymer composites excluded; specific-"
        "strength ranking applied."
    ),
    "reentry": (
        "<strong>Reentry mode</strong> — UHTCs and refractory metals "
        "unlocked; high-density alloys allowed; substrate-mode evaluation "
        "when T_wall &ge; 1200 K."
    ),
    "turbine": (
        "<strong>Turbine mode</strong> — aluminum and polymers excluded; "
        "T_wall driven by hot-section temperature input, not freestream."
    ),
}


def _show_category_mode_badge(vehicle_category: str) -> None:
    """One-line disclosure of what the active category does to the
    analysis. Renders just above the Physics Analysis section on the
    Results tab. Returns silently for unknown categories."""
    msg = _CATEGORY_MODE_MESSAGES.get(vehicle_category)
    if not msg:
        return
    st.markdown(
        f'<div style="border-left:3px solid #58a6ff;padding:6px 10px;'
        f'margin:0 0 8px;background:#161b22;font-size:12px;color:#c9d1d9;'
        f'border-radius:0 4px 4px 0">{msg}</div>',
        unsafe_allow_html=True,
    )


def _show_physics(physics, vehicle_category: str = "general") -> None:
    th     = physics.thermal
    struct = physics.structural
    prop   = physics.propulsion
    em     = physics.em
    atm    = physics.atmosphere

    col_left, col_right = st.columns(2)

    with col_left:
        # Thermal card — two branches based on which model was used
        uses_recovery = th.uses_recovery_model
        body = ""
        if uses_recovery:
            # Recovery temperature model (M < 5): heat flux rows are meaningless (zero)
            uncertainty_pct = "±15%"
            body += card_row("T_wall range",          f"{th.T_wall_min_K:.0f} – {th.T_wall_max_K:.0f}", f"K  ({uncertainty_pct})")
            body += card_row("Total stagnation temp",  f"{th.T_stag_K:.0f}",                              "K")
            body += card_row("Sea-level worst case",   f"{th.T_wall_sealevel_K:.0f}",                     "K")
            thermal_badge = '<span class="card-badge badge-ok">Recovery temp model</span>'
        else:
            # Sutton-Graves model (M >= 5)
            uncertainty_pct = "±20%"
            body += card_row("Convective heat flux",   f"{th.q_conv_Wm2 / 1e6:.4f}",                     "MW/m²")
            body += card_row("T_wall range",           f"{th.T_wall_min_K:.0f} – {th.T_wall_max_K:.0f}", f"K  ({uncertainty_pct})")
            body += card_row("Total stagnation temp",  f"{th.T_stag_K:.0f}",                              "K")
            body += card_row("Sea-level worst case",   f"{th.T_wall_sealevel_K:.0f}",                     "K")
            thermal_badge = '<span class="card-badge badge-ok">SG radiation-equilibrium</span>'
        st.markdown(
            instrument_card("Wall Temperature", f"{th.T_wall_K:.0f}", "K", body, thermal_badge),
            unsafe_allow_html=True,
        )

        # Thermal limitation note for winged vehicles
        if vehicle_category in ("aircraft", "hypersonic_aircraft", "hypersonic_missile"):
            st.markdown(
                '<div style="border-left:3px solid #58a6ff;padding:8px 12px;margin:4px 0 12px;'
                'background:#161b22;font-size:13px;color:#8b949e;border-radius:0 4px 4px 0">'
                '<strong style="color:#58a6ff">ℹ Stagnation-point note</strong><br>'
                'T<sub>wall</sub> is the worst-case nose tip / leading edge temperature. '
                'Fuselage bulk skin temperatures are typically 60–80% of T<sub>wall</sub> '
                'for supersonic cruise vehicles. Material recommendations are conservative '
                'for primary airframe structure away from the nose.</div>',
                unsafe_allow_html=True,
            )

        # Ablative-coating advisory: physics-driven, surfaces whenever T_wall
        # exceeds the thermal ceiling of standard structural metals (~1200 K).
        if th.T_wall_K >= TPS_UNLOCK_TEMP_K:
            T_soak_display = max(physics.thermal.T_ambient_K, 400.0)
            st.markdown(
                '<div style="border-left:3px solid #f0883e;padding:8px 12px;margin:4px 0 12px;'
                'background:#161b22;font-size:13px;color:#c9d1d9;border-radius:0 4px 4px 0">'
                '<strong style="color:#f0883e">🔥 Ablative coating recommended</strong><br>'
                f'External T<sub>wall</sub> = {th.T_wall_K:.0f} K exceeds the thermal ceiling '
                'of standard structural metals (~1200 K). Materials below include both '
                '<strong>ablative hot-face options</strong> (PICA, AVCOAT, etc.) and '
                '<strong>metallic substructure candidates</strong> evaluated at the '
                f'backside soak temperature T<sub>soak</sub> ≈ {T_soak_display:.0f} K. '
                'Substrate candidates are tagged with a <em>substrate</em> badge.</div>',
                unsafe_allow_html=True,
            )

        # Propulsion card — fuel rows filtered by vehicle category and Mach regime
        body = ""
        body += card_row("Peak power",   f"{prop.P_peak_W / 1e9:.3f}",  "GW")
        body += card_row("Total energy", f"{prop.E_total_J / 1e12:.4f}", "TJ")

        # Fuel reference — branch by category and (for aircraft) by Mach regime.
        # Hypersonic airframes (M >= 5) cannot use air-breathing turbines; show
        # rocket propellant reference instead of JP-7.
        is_hypersonic_airframe = (
            vehicle_category == "aircraft" and physics.peak_mach >= 5.0
        )

        if vehicle_category == "reentry":
            # Reentry capsules decelerate aerodynamically — no propulsion fuel.
            body += card_row("Propulsion fuel", "none", "(aerodynamic deceleration)")
        elif is_hypersonic_airframe:
            # X-15-class: Reaction Motors XLR99 used anhydrous NH3 + LOX.
            # ~8 MJ/kg of combined propellant (NH3 LHV 18.6 MJ/kg, O2/NH3 ~1.41).
            # Use KE_J (kinetic energy to deliver) rather than E_total_J (which
            # assumes sustained thrust over full duration) — rockets accelerate
            # and coast, they don't burn for the full cruise segment.
            nh3_lox_mass = prop.KE_J / 8.0e6
            body += card_row("Ammonia + LOX (rocket, KE basis)", f"{nh3_lox_mass:.0f}", "kg")
        else:
            body += card_row("Kerosene/JP-7 (ref.)", f"{prop.fuel_mass_kerosene_kg:.0f}", "kg")

        if vehicle_category == "hypersonic_missile":
            htpb_mass = prop.E_total_J / 5.0e6
            body += card_row("Solid rocket (HTPB ~5 MJ/kg)", f"{htpb_mass:.0f}", "kg")
        elif vehicle_category not in ("aircraft", "hypersonic_missile", "reentry"):
            # general/turbine/hypersonic_aircraft (legacy) — LH₂ as energetic analogue
            body += card_row("LH₂ equivalent", f"{prop.fuel_mass_LH2_kg:.0f}", "kg")
        st.markdown(
            instrument_card("Kinetic Energy", f"{prop.KE_J / 1e9:.3f}", "GJ", body),
            unsafe_allow_html=True,
        )

    with col_right:
        # Structural card — three components before combined
        q_dyn_contrib = struct.q_dyn_Pa / 1e6   # dynamic pressure in MPa (raw, before safety factor)
        body = ""
        body += card_row("1. Inertial stress",  f"{struct.sigma_inertial_MPa:.1f}", "MPa  (raw)")
        body += card_row("2. Dynamic pressure", f"{q_dyn_contrib:.2f}",            "MPa  (raw, q_dyn / A_ref)")
        body += card_row(f"  × safety factor",  f"× {STRUCTURAL_SAFETY_FACTOR}  →  {struct.sigma_combined_MPa:.1f}", "MPa")
        body += card_row("3. Thermal ref (σ_th)", f"{struct.sigma_thermal_ref_MPa:.1f}", "MPa  (E=200 GPa, α=12e-6)")
        body += card_row("Dynamic pressure",    f"{struct.q_dyn_Pa / 1000:.2f}",   "kPa")
        st.markdown(
            instrument_card("Tensile Requirement", f"{struct.sigma_tensile_required_MPa:.0f}", "MPa", body),
            unsafe_allow_html=True,
        )

        # EM card
        plasma_badge = (
            '<span class="card-badge badge-warn">Plasma sheath — RF blackout</span>'
            if em.plasma_sheath else ""
        )
        body = ""
        body += card_row("Peak wavelength", f"{em.lambda_peak_um:.3f}", "µm")
        body += card_row("Emission band",   em.emission_band, "")
        body += card_row("Plasma sheath",   "YES" if em.plasma_sheath else "no", "")
        st.markdown(
            instrument_card("Radiated Power", f"{em.P_rad_W / 1e3:.2f}", "kW", body, plasma_badge),
            unsafe_allow_html=True,
        )

    # Atmospheric conditions panel
    st.markdown(f"""
<div class="atm-panel">
  <div class="atm-title">ISA Atmospheric Conditions — {atm.altitude_km:.1f} km</div>
  <div style="display:flex;gap:2.5rem;flex-wrap:wrap">
    <div class="atm-row">Temperature&nbsp;<span class="atm-val">{atm.temperature_K:.2f} K</span>&nbsp;({atm.temperature_K - 273.15:.1f} °C)</div>
    <div class="atm-row">Pressure&nbsp;<span class="atm-val">{atm.pressure_Pa:.0f} Pa</span>&nbsp;({atm.pressure_Pa / 101325:.4f} atm)</div>
    <div class="atm-row">Density&nbsp;<span class="atm-val">{atm.density_kgm3:.5f} kg/m³</span></div>
    <div class="atm-row">V&nbsp;<span class="atm-val">{th.velocity_ms:.1f} m/s</span>&nbsp;({th.velocity_ms * 3.6:.0f} km/h)</div>
  </div>
</div>""", unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# Equations — always visible
# ---------------------------------------------------------------------------

def _show_equations() -> None:
    st.markdown('<div class="section-header">Governing Equations</div>', unsafe_allow_html=True)
    eq1, eq2 = st.columns(2)
    with eq1:
        st.markdown('<div class="eq-panel"><div class="eq-label">Wall temperature (model chosen by Mach number)</div>', unsafe_allow_html=True)
        st.latex(
            r"T_{wall} = \begin{cases}"
            r"T_{amb}\left(1 + r\,\frac{\gamma-1}{2}M^2\right), \; r = 0.85 & M < 5 \\[4pt]"
            r"\left(\dfrac{q_{conv}}{\varepsilon\,\sigma_{SB}}\right)^{1/4} & M \geq 5"
            r"\end{cases}"
        )
        st.markdown('</div>', unsafe_allow_html=True)

        st.markdown('<div class="eq-panel" style="margin-top:0.5rem"><div class="eq-label">Sutton-Graves stagnation-point heating, M ≥ 5 (ρ kg/m³, R_n m, V m/s → q W/m²)</div>', unsafe_allow_html=True)
        st.latex(r"q_{conv} = C \sqrt{\frac{\rho}{R_n}}\,V^3, \quad C = 1.7415 \times 10^{-4}")
        st.markdown('</div>', unsafe_allow_html=True)

    with eq2:
        st.markdown('<div class="eq-panel"><div class="eq-label">Required stress (material-specific thermal term)</div>', unsafe_allow_html=True)
        st.latex(
            r"\sigma_{req} = \underbrace{1.5\,(\sigma_{inertial} + q_{dyn})}_{\sigma_{combined}}"
            r" + k_{relief}\,E_{mat}\,\alpha_{mat}\,\Delta T, \quad k_{relief} = 0.4"
        )
        st.markdown('</div>', unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# Materials table
# ---------------------------------------------------------------------------

def _show_materials(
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
# Diagnosis
# ---------------------------------------------------------------------------

def _show_component_zones(physics, vehicle_category: str) -> None:
    """Per-zone material recommendations.

    The headline materials table above ranks materials against the
    vehicle's worst-case envelope (typically the leading edge or
    stagnation point). Real airframes are zoned: a fuselage panel sees
    a fraction of the leading-edge temperature; an internal spar sees a
    cooler soak temperature but concentrated bending stress. This
    section runs the matching engine separately for each zone with its
    own locally-scaled (T_wall, sigma_req), so a user can see how the
    recommendation shifts across the vehicle.

    Mirrors the LaTeX section emitted by ``latex_export._sec_component_zones``
    so the UI and PDF report show the same per-zone breakdown.
    """
    from core.component_zones import evaluate_zones

    zones = evaluate_zones(physics, vehicle_category)
    if not zones:
        return  # category has no per-zone catalog

    st.markdown(
        '<div class="section-header">Per-Zone Material Recommendations</div>',
        unsafe_allow_html=True,
    )
    st.caption(
        "The materials table above ranks against the worst-zone envelope "
        "(usually the leading edge or stagnation point). Below, each "
        "geometric zone is re-evaluated with its own local thermal and "
        "structural demands — useful for hot-leading-edge / cool-fuselage "
        "compositions."
    )

    cols = st.columns(min(len(zones), 3))
    for idx, zr in enumerate(zones):
        with cols[idx % len(cols)]:
            # Pick top candidates, preferring viable but falling back to
            # marginal so a zone with no fully-viable material still
            # shows something useful (often the case for the hottest
            # zone of a TPS-protected vehicle).
            top = list(zr.match.viable[:3])
            if len(top) < 3:
                top.extend(zr.match.marginal[: 3 - len(top)])
            top_html = ""
            if top:
                rows = []
                for c in top:
                    cat = category_label(c.material.category)
                    badge = ""
                    if c in zr.match.marginal:
                        badge = (
                            ' <span style="color:#d29922;font-size:11px;'
                            'font-weight:600">marginal</span>'
                        )
                    rows.append(
                        f'<div class="card-row">'
                        f'<span class="card-row-label">{c.material.name}'
                        f'{badge}</span>'
                        f'<span class="card-row-value" '
                        f'style="font-size:11px;color:#8b949e">{cat}</span>'
                        f'</div>'
                    )
                top_html = "".join(rows)
            else:
                top_html = (
                    '<div class="card-row">'
                    '<span class="card-row-label" style="color:#8b949e">'
                    'no viable or marginal candidates</span>'
                    '<span class="card-row-value"></span>'
                    '</div>'
                )

            body = ""
            body += (
                f'<div style="font-size:12px;color:#8b949e;line-height:1.4;'
                f'margin:2px 0 8px">{zr.zone.description}</div>'
            )
            body += card_row(
                "σ_req (local)",
                f"{zr.sigma_req_zone_MPa:.0f}",
                "MPa",
            )
            body += (
                '<div style="border-top:1px solid #21262d;margin-top:6px;'
                'padding-top:6px;color:#8b949e;font-size:11px;'
                'text-transform:uppercase;letter-spacing:0.5px">'
                'Top candidates</div>'
            )
            body += top_html

            st.markdown(
                instrument_card(
                    zr.zone.name,
                    f"{zr.T_wall_zone_K:.0f}",
                    "K  (T_wall local)",
                    body,
                ),
                unsafe_allow_html=True,
            )


def _show_diagnosis(result) -> None:
    if result.no_material_viable:
        msg = result.diagnosis or "No viable materials for this flight condition."
        if result.impossible:
            st.error(f"**INFEASIBLE DESIGN SPACE** — {msg}")
        else:
            st.warning(f"**NO VIABLE MATERIALS** — {msg}")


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
        _show_category_mode_badge(vehicle_category)
        st.markdown(
            '<div class="section-header">Physics Analysis</div>',
            unsafe_allow_html=True,
        )
        _show_physics(physics, vehicle_category=vehicle_category)
        st.divider()
        _show_equations()
        st.divider()
        _show_materials(
            result, physics=physics,
            vehicle_category=vehicle_category,
            cost_ceiling_usd=cost_ceiling_usd,
            sensitivity=sensitivity_result,
            design_lifetime_hours=float(session.design_lifetime_hours),
            panel_thickness_m=float(session.panel_thickness_m),
        )
        st.divider()
        _show_component_zones(physics, vehicle_category)
        _show_diagnosis(result)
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
