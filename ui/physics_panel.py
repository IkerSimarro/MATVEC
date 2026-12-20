"""Physics & equations tab: the numbers behind the verdict and the
equations that produce them."""

import streamlit as st

from core.physics_engine import STRUCTURAL_SAFETY_FACTOR

from ui.charts import wall_temperature_chart


def location_caption(th) -> str | None:
    """What the wall temperature stands for, given the component location.
    None in turbine mode, where the temperature is an input."""
    if th.thermal_source == "turbine_inlet_override":
        return None
    if th.thermal_source == "user_input":
        return ("This is your own operating temperature: MATVEC's flight-"
                "condition models and the transient panel solver are not used.")
    if th.panel_uses_stagnation_value:
        return ("Skin panel requested, but MATVEC has no skin-panel heating "
                "model at Mach ≥ 5: this is the stagnation-point value, so the "
                "screen is conservative for a panel.")
    if th.component_location == "panel":
        return ("This is a skin-panel value (turbulent boundary layer, recovery "
                f"factor 0.89). The nose cap and leading edges reach the "
                f"stagnation temperature, {th.T_stag_K:.0f} K.")
    return ("This is a stagnation-point value (nose cap, wing or inlet leading "
            "edge). A skin panel on the same vehicle runs cooler: set the "
            "component location to skin panel to screen one.")


def show_physics(physics) -> None:
    """Wall temperature, loads and free-stream conditions."""
    th = physics.thermal
    st_res = physics.structural
    atm = physics.atmosphere

    st.subheader("Wall temperature")
    if th.thermal_source == "turbine_inlet_override":
        st.caption("Turbine mode: the wall temperature is your hot-section "
                   "input (±5 %), not aerodynamic heating.")
    elif th.thermal_source == "user_input":
        st.caption("Your own operating temperature and band, not MATVEC's "
                   "flight-condition model.")
    elif th.uses_recovery_model:
        st.caption("Recovery temperature, Mach < 5. Band ±15 % on temperature.")
    else:
        st.caption("Sutton–Graves stagnation heat flux with radiative "
                   "equilibrium, Mach ≥ 5. Band ±20 % on heat flux.")
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Nominal", f"{th.T_wall_K:.0f} K")
    c2.metric("Band", f"{th.T_wall_min_K:.0f}–{th.T_wall_max_K:.0f} K")
    if th.thermal_source == "user_input":
        # Shown for comparison; the screen uses the user's temperature.
        c3.metric("Model stagnation temperature", f"{th.T_stag_K:.0f} K",
                  help="Recovery temperature at this Mach and altitude, for "
                       "comparison only: the screen uses your temperature.")
    elif th.uses_recovery_model or th.thermal_source == "turbine_inlet_override":
        c3.metric("Stagnation temperature", f"{th.T_stag_K:.0f} K")
        c4.metric("Same Mach at sea level", f"{th.T_wall_sealevel_K:.0f} K")
    else:
        c3.metric("Stagnation temperature", f"{th.T_stag_K:.0f} K")
        c4.metric("Stagnation heat flux", f"{th.q_conv_Wm2 / 1e6:.3f} MW/m²")
    chart = wall_temperature_chart(physics)
    if chart is not None:
        st.altair_chart(chart, width="stretch")
        st.caption(
            f"Nominal temperature against Mach at {physics.cruise_altitude_km:.1f} km "
            f"and {physics.nose_radius_m:.3f} m nose radius. The step at Mach 5 is "
            f"where the code changes model, not a physical effect: it shows how "
            f"far the two models disagree there."
        )
    caption = location_caption(th)
    if caption:
        st.caption(caption)

    st.subheader("Loads")
    if st_res.stress_source == "user_input":
        _show_user_stress(st_res)
    else:
        _show_model_loads(st_res)

    _show_free_stream(atm, th)


def _show_user_stress(st_res) -> None:
    st.caption(
        "Your own design stress. Each material must carry factor of safety × "
        "design stress at its operating temperature; MATVEC's load model and "
        "thermal-stress term are not used, so include thermal stress in your "
        "number if the part is restrained."
    )
    c1, c2, c3 = st.columns(3)
    c1.metric("Design stress (your input)", f"{st_res.design_stress_MPa:.1f} MPa")
    c2.metric("Factor of safety", f"{st_res.factor_of_safety:g}")
    c3.metric("Required stress", f"{st_res.sigma_tensile_required_MPa:.1f} MPa")


def _show_model_loads(st_res) -> None:
    st.caption(
        f"Mechanical stress = {STRUCTURAL_SAFETY_FACTOR} × (inertial stress + "
        f"dynamic pressure). Each material then adds its own thermal stress "
        f"(0.4 · E · α · ΔT), shown as σ req in the table."
    )
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Mechanical stress", f"{st_res.sigma_combined_MPa:.3f} MPa")
    c2.metric("Inertial stress", f"{st_res.sigma_inertial_MPa:.4f} MPa")
    c3.metric("Dynamic pressure", f"{st_res.q_dyn_Pa / 1000:.1f} kPa")
    c4.metric("Thermal stress, steel ref.", f"{st_res.sigma_thermal_ref_MPa:.0f} MPa",
              help="E = 200 GPa, α = 12e-6 /K, full restraint. Reference "
                   "only; the screen uses each material's own E and α.")
    st.caption("The load is spread over a disc the size of the vehicle, so "
               "mechanical stress is small and mass and load factor barely "
               "change the result (README, Limitations).")


def _show_free_stream(atm, th) -> None:
    st.subheader(f"Free stream (ISA, {atm.altitude_km:.1f} km)")
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Temperature", f"{atm.temperature_K:.1f} K")
    c2.metric("Pressure", f"{atm.pressure_Pa:,.0f} Pa")
    c3.metric("Density", f"{atm.density_kgm3:.4g} kg/m³")
    c4.metric("Speed", f"{th.velocity_ms:,.0f} m/s")


def show_equations() -> None:
    """The equations the code runs, with their constants."""
    st.subheader("Equations")
    st.caption("Wall temperature, model chosen by Mach number")
    st.latex(
        r"T_{wall} = \begin{cases}"
        r"T_{\infty}\left(1 + r\,\frac{\gamma-1}{2}M^2\right) & M < 5 \\[4pt]"
        r"\left(\dfrac{q_{conv}}{\varepsilon\,\sigma_{SB}}\right)^{1/4} & M \geq 5"
        r"\end{cases}"
    )
    st.caption("Recovery factor r = 1 at a stagnation point (the flow is "
               "brought to rest); r = Pr^(1/3) = 0.89 on a skin panel under a "
               "turbulent boundary layer.")
    st.caption("Sutton–Graves stagnation-point heat flux, M ≥ 5 "
               "(ρ in kg/m³, R_n in m, V in m/s, q in W/m²)")
    st.latex(r"q_{conv} = C \sqrt{\frac{\rho}{R_n}}\,V^3, \quad C = 1.7415 \times 10^{-4}")
    st.caption("Required stress for one material")
    st.latex(
        r"\sigma_{req} = \underbrace{1.5\,(\sigma_{inertial} + q_{dyn})}_{\text{mechanical}}"
        r" + k_{relief}\,E_{mat}\,\alpha_{mat}\,\Delta T, \quad k_{relief} = 0.4"
    )
    st.caption("A material is viable when its limit clears the upper end of the "
               "temperature band and its strength at temperature clears "
               "σ_req by 20 %. References for each model are in the README.")
