"""Setup tab: the flight-envelope form and the envelope summary chip."""

import streamlit as st

from core.category_inference import infer_category
from core.physics_engine import envelope_summary, speed_of_sound_ms


# NOTE: the in-source EXAMPLES dict, _PRESET_NOTES dict, and image-binding
# (VEHICLE_IMG_LOCAL/URL) maps were removed when the preset dropdown was
# replaced by the bundled-JSON-files approach (presets/*.json + the
# "Load bundled example" dropdown inside the Session I/O expander).
# core.presets.CANONICAL_PRESETS remains the single source of truth for
# tests + CLI; presets/*.json are mechanically generated from it via
# scripts/generate_example_presets.py.


VEHICLE_CATEGORIES = {
    "general":             "General Structure",
    "aircraft":            "Aircraft / Airframe",
    "hypersonic_aircraft": "Hypersonic Aircraft / Spaceplane",
    "reentry":             "Reentry Vehicle",
    "hypersonic_missile":  "High-Speed Missile",
    "turbine":             "Turbine Component",
}


CATEGORY_DESCRIPTIONS = {
    "general":             "No category-specific filtering. All regime-appropriate materials evaluated with standard thermal/structural criteria.",
    "aircraft":            "Airframe and structural panels. TPS, exotic refractories, and ceramic matrix composites excluded. Recovery-temperature cap treated as hard upper bound for thermal check. Specific strength weighted 40% in score to penalise dense alloys.",
    "hypersonic_aircraft": "Rocket-powered hypersonic aircraft and spaceplanes (X-15, Space Shuttle Orbiter, X-37). TPS materials (ablative and reusable) included as hot-face options; hot-structure alloys up to 8500 kg/m³ allowed for primary structure. Structural check bypassed for TPS category. Specific strength weighted 40% in score — weight still matters, but hot-structure density is relaxed vs. sustained-cruise airframes.",
    "reentry":             "Capsule heat shield and TPS panels. Ablative TPS materials included regardless of altitude-based regime classifier. Structural check bypassed for TPS category (ablators are not load-bearing).",
    "hypersonic_missile":  "High-speed (M > 2) expendable missile body structure. TPS and polymer composites excluded. Specific strength weighted 60% to penalise heavy alloys for expendable applications.",
    "turbine":             "High-pressure turbine blades and vanes. Aluminium, polymer composites, and general engineering materials excluded. Strength derated 40% as creep proxy for sustained high-temperature loading.",
}


# ---------------------------------------------------------------------------
# Main-canvas Flight Envelope form (rendered in the Setup tab)
# ---------------------------------------------------------------------------

def render_setup_tab() -> dict:
    """Render the Flight Envelope form on the main canvas.

    Layout:
      Row 1 — Vehicle category override widget (full width). Defaults to
              "(Auto-detect)"; selecting a specific category pins a
              sticky override.
      Row 2 — Four horizontal metric chips: Speed of sound | Recovery
              T_wall | Dynamic pressure | Flight regime.
      Row 3 — Three-column input form:
                Velocity & altitude  | Geometry        | Loads & conditions
                (vel mode / alt /    | (mass / R_n)    | (peak g / hot-section
                 mach OR speed)      |                 |  if turbine)

    Returns a dict with keys: mach, alt_km, mass_kg, R_n, peak_g,
    vehicle_category, hot_section_temp_K, vel_mode. main() merges
    this with the sidebar's secondary inputs.
    """
    # Pre-resolve the effective category from the prior committed
    # session_state values so the "Auto: X" label and the conditional
    # hot-section input render correctly on the FIRST pass of this
    # rerun (before the form widgets re-bind their values).
    s = st.session_state
    _mach_prev = float(s.get("mach", 1.8))
    _alt_prev  = float(s.get("alt_km", 12.0))
    _mass_prev = float(s.get("mass_kg", 19700.0))
    _cat_override = s.get("category_override", "general")
    _inferred_cat_pre = infer_category(_mach_prev, _alt_prev, _mass_prev)
    vehicle_category = (
        _inferred_cat_pre if _cat_override == "__auto__" else _cat_override
    )

    # ── Row 1: VEHICLE CATEGORY override ──
    cat_options = ["__auto__"] + list(VEHICLE_CATEGORIES.keys())

    def _fmt_cat(opt: str) -> str:
        if opt == "__auto__":
            return f"Auto: {VEHICLE_CATEGORIES[_inferred_cat_pre]}"
        return VEHICLE_CATEGORIES[opt]

    st.selectbox(
        "VEHICLE CATEGORY",
        options=cat_options,
        format_func=_fmt_cat,
        key="category_override",
        help=(
            "Defaults to General (no category-specific exclusions or "
            "ranking penalties). Pick a specific category to apply that "
            "category's exclusions and ranking — e.g., Aircraft for "
            "specific-strength sorting, Turbine to opt into the hot-"
            "section temperature input. Auto uses a Mach + altitude + "
            "mass heuristic that can be wrong; explicit is safer."
        ),
    )
    st.markdown(
        f'<p style="font-size:11px;color:#8b949e;margin-top:-4px">'
        f'{CATEGORY_DESCRIPTIONS[vehicle_category]}</p>',
        unsafe_allow_html=True,
    )

    # ── Row 2: live envelope summary metrics (chip strip) ──
    # Turbine analysis is special: the flight envelope (Mach, altitude)
    # is a placeholder — there's no freestream flow at a turbine blade.
    # The binding parameter is the hot-section metal-face temperature,
    # which the materials pipeline applies via apply_turbine_override.
    # Showing freestream-derived metrics here is misleading (e.g. it'd
    # report Recovery T_wall = 300 K when the pipeline actually uses
    # 1100 K from the override). So for category=turbine we display a
    # turbine-specific strip with the override + creep-derate context.
    if vehicle_category == "turbine":
        _hot_K = float(s.get("hot_section_temp_K", 1400.0))
        m1, m2, m3 = st.columns([1.2, 1.0, 1.0])
        with m1:
            st.metric(
                "Hot-section metal-face T",
                f"{_hot_K:.0f} K",
                help=(
                    "Turbine blade metal-face temperature. This is the "
                    "binding parameter for material selection — it "
                    "overrides the aerodynamic recovery temperature via "
                    "apply_turbine_override. Modern cooled HPT blades: "
                    "1350–1500 K. Uncooled small turbojets: 1100–1250 K."
                ),
            )
        with m2:
            st.metric(
                "Strength derate",
                "0.4× (creep proxy)",
                help=(
                    "All material strengths are derated to 40% of their "
                    "room-temperature yield as a proxy for sustained "
                    "high-temperature creep loading. Aluminium, polymer "
                    "composites, and general-engineering materials are "
                    "filtered out for the turbine category."
                ),
            )
        with m3:
            st.metric(
                "Reference frame",
                "Compressor exit",
                help=(
                    "Mach 0.5 / sea-level placeholder — there is no "
                    "freestream flow at a turbine blade. Mass and "
                    "characteristic length are scaled to drive the "
                    "structural / thermal envelope; the binding number "
                    "is the hot-section temperature above."
                ),
            )
    else:
        # Non-turbine (default) metric strip — the freestream envelope
        # quantities are operationally meaningful here.
        # Pass R_n + epsilon so envelope_summary uses the same T_wall
        # model as run_analysis (Sutton-Graves at M≥5 instead of the
        # recovery formula, which over-predicts by ~10x at hypersonic).
        _R_n_prev    = float(s.get("R_n", 0.30))
        _epsilon_prev = float(s.get("epsilon", 0.85))
        summary_pre = envelope_summary(
            _mach_prev, _alt_prev,
            R_n_m=_R_n_prev, epsilon=_epsilon_prev,
        )
        # Wall-temperature label flips between "Recovery T_wall" and
        # "Wall T (SG model)" depending on which model produced the
        # value. This avoids the previous bug where the recovery
        # formula produced 18,000 K for M=22 reentry capsules.
        if summary_pre["T_wall_model"] == "recovery":
            twall_label = "Recovery T_wall"
        else:
            twall_label = "Wall T (SG model)"
        m1, m2, m3, m4 = st.columns(4)
        with m1:
            st.metric(
                f"Speed of sound at {_alt_prev:.1f} km",
                f"{summary_pre['a_ms']:.0f} m/s",
                help=(
                    "ISA standard-atmosphere speed of sound at the current "
                    "altitude. a = √(γRT); T drops with altitude in the "
                    "troposphere, then rises in the stratosphere — that's "
                    "why this number changes between presets."
                ),
            )
        with m2:
            st.metric(
                twall_label,
                f"{summary_pre['T_wall_K']:.0f} K",
                help=(
                    "Predicted leading-edge / nose-tip wall temperature. "
                    "M < 5: turbulent flat-plate recovery temperature. "
                    "M ≥ 5: Sutton-Graves convective heat flux balanced by "
                    "surface re-radiation."
                ),
            )
        with m3:
            st.metric(
                "Dynamic pressure",
                f"{summary_pre['q_inf_Pa']:,.0f} Pa",
                help="Freestream dynamic pressure q∞ = ½ρV². Drives aerodynamic loads.",
            )
        with m4:
            st.metric(
                "Flight regime",
                summary_pre["flight_regime"].capitalize(),
            )

    st.divider()

    # ── Row 3: 3-column input form ──
    col_vel, col_geom, col_loads = st.columns(3)

    with col_vel:
        st.markdown(
            '<p style="font-size:11px;font-weight:600;color:#58a6ff;'
            'text-transform:uppercase;letter-spacing:0.08em;margin:0 0 0.5rem">'
            'Velocity &amp; altitude</p>',
            unsafe_allow_html=True,
        )
        vel_mode = st.radio(
            "vel_mode_radio",
            ["Mach", "km/h"],
            horizontal=True,
            key="vel_mode",
            label_visibility="collapsed",
        )
        alt_km = st.number_input(
            "CRUISE ALTITUDE (km)",
            min_value=0.0, max_value=86.0, step=0.5, format="%.1f",
            key="alt_km",
        )
        a_ms = speed_of_sound_ms(alt_km)
        if vel_mode == "Mach":
            mach = st.number_input(
                "MACH NUMBER",
                min_value=0.05, max_value=25.0, step=0.05, format="%.2f",
                key="mach",
            )
            v_kmh = mach * a_ms * 3.6
            st.markdown(
                f'<div class="computed-metric">≡ <span>{v_kmh:,.0f} km/h</span> at {alt_km:.1f} km</div>',
                unsafe_allow_html=True,
            )
        else:
            speed_kmh = st.number_input(
                "VELOCITY (km/h)",
                min_value=18.0, max_value=30000.0, step=10.0, format="%.0f",
                key="speed_kmh",
            )
            mach = (speed_kmh / 3.6) / a_ms
            st.markdown(
                f'<div class="computed-metric">≡ Mach <span>{mach:.3f}</span> at {alt_km:.1f} km</div>',
                unsafe_allow_html=True,
            )

    with col_geom:
        st.markdown(
            '<p style="font-size:11px;font-weight:600;color:#58a6ff;'
            'text-transform:uppercase;letter-spacing:0.08em;margin:0 0 0.5rem">'
            'Geometry</p>',
            unsafe_allow_html=True,
        )
        mass_kg = st.number_input(
            "VEHICLE MASS (kg)",
            # Min lowered to 0.1 to accept the new low-mass presets
            # (Consumer FPV Drone is 0.7 kg, Consumer Quadcopter 1 kg).
            # Step stays at 100 since most realistic envelopes are >>1 kg.
            min_value=0.1, max_value=1_000_000.0, step=100.0, format="%.1f",
            key="mass_kg",
        )
        R_n = st.number_input(
            "LEADING EDGE RADIUS (m)",
            min_value=0.001, max_value=20.0, step=0.005, format="%.3f",
            key="R_n",
            help=(
                "Radius of curvature at the stagnation point. "
                "Blunt bodies (capsules, rounded noses): 0.5–5 m. "
                "Fighter jets and moderate shapes: 0.1–0.5 m. "
                "Sharp hypersonic leading edges: 0.01–0.1 m."
            ),
        )

    with col_loads:
        st.markdown(
            '<p style="font-size:11px;font-weight:600;color:#58a6ff;'
            'text-transform:uppercase;letter-spacing:0.08em;margin:0 0 0.5rem">'
            'Loads &amp; conditions</p>',
            unsafe_allow_html=True,
        )
        peak_g = st.number_input(
            "PEAK STRUCTURAL LOAD (g)",
            min_value=0.1, max_value=30.0, step=0.5, format="%.1f",
            key="peak_g",
        )
        hot_section_temp_K: float | None = None
        if vehicle_category == "turbine":
            hot_section_temp_K = st.number_input(
                "HOT-SECTION TEMPERATURE (K)",
                min_value=500.0, max_value=2500.0, step=25.0, format="%.0f",
                key="hot_section_temp_K",
                help=(
                    "Turbine blade metal-face temperature (TIT minus film-cooling delta). "
                    "Modern cooled HPT blades: 1350–1500 K. "
                    "Uncooled industrial turbines: 1100–1250 K. "
                    "Research / next-gen cooled: up to ~1700 K."
                ),
            )

    return {
        "mach": mach,
        "alt_km": alt_km,
        "mass_kg": mass_kg,
        "R_n": R_n,
        "peak_g": peak_g,
        "vehicle_category": vehicle_category,
        "hot_section_temp_K": hot_section_temp_K,
        "vel_mode": vel_mode,
    }


# ---------------------------------------------------------------------------
# Persistent envelope-summary chip (rendered above the tabs)
# ---------------------------------------------------------------------------

def render_envelope_chip(physics, vehicle_category: str) -> None:
    """One-line summary chip rendered at the top of every page (above the
    tabs) so the engineer always sees what scenario the results belong
    to, even from the Trade-offs tab."""
    regime = physics.flight_regime
    cat_label = VEHICLE_CATEGORIES.get(vehicle_category, vehicle_category)
    st.markdown(
        f'<div style="display:flex;align-items:center;gap:1rem;'
        f'margin:0 0 0.6rem;padding:6px 12px;background:#161b22;'
        f'border:1px solid #30363d;border-radius:6px">'
        f'<span class="regime-badge regime-{regime}">{regime.upper()}</span>'
        f'<span style="font-size:14px;font-weight:600;color:#c9d1d9">'
        f'Mach {physics.peak_mach:.2f} &nbsp;|&nbsp; '
        f'{physics.cruise_altitude_km:.1f} km &nbsp;|&nbsp; '
        f'{physics.vehicle_mass_kg:,.0f} kg &nbsp;|&nbsp; '
        f'LE radius = {physics.nose_radius_m:.3f} m &nbsp;|&nbsp; '
        f'{cat_label}'
        f'</span>'
        f'</div>',
        unsafe_allow_html=True,
    )
