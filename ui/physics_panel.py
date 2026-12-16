"""Results tab: category badge, physics cards and governing equations."""

import streamlit as st

from core.matching_engine import TPS_UNLOCK_TEMP_K
from core.physics_engine import STRUCTURAL_SAFETY_FACTOR

from ui.formatting import card_row, instrument_card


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


def show_category_mode_badge(vehicle_category: str) -> None:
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


def show_physics(physics, vehicle_category: str = "general") -> None:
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

def show_equations() -> None:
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
