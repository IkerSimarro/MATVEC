"""Sidebar: session save/load, bundled examples and advanced inputs."""

import datetime
from pathlib import Path

import streamlit as st

from core.category_inference import infer_category
from core.session import json_to_session, session_to_json

from ui.formatting import make_slug
from ui.state import (
    BUNDLED_PLACEHOLDER,
    PRESETS_DIR,
    build_session_from_widgets,
    seed_session_state_defaults,
    session_to_pending_state,
    stage_bundled_preset_if_needed,
)


def _render_session_io() -> None:
    """Render the Session I/O expander (download / load JSON).

    Reads every input value from session_state — every form / advanced /
    sensitivity widget is widget-bound and the values are committed by
    the time this expander renders. This avoids passing 11 args through
    the function signature and removes a coupling point that broke in
    the tabs/multi-page rebuild (the form widgets moved out of render_sidebar
    and aren't available as locals here)."""
    st.divider()
    with st.expander("Session I/O (download / load JSON)", expanded=False):
        st.caption(
            "Save the current flight envelope to a JSON file, or load "
            "one previously saved. Useful for sharing envelopes, "
            "CI regression snapshots, and the headless CLI "
            "(`python -m matvec run <file.json>`)."
        )

        # ---- Bundled examples ----
        # The presets/ folder ships a curated set of pre-built envelopes
        # (drone, sounding rocket, eVTOL, SR-71, etc). Same JSON format
        # as the file uploader below — this is just a 2-click shortcut
        # for the bundled set so users don't have to file-pick into the
        # project directory. Adding a new bundled example: drop a .json
        # file in presets/ and it appears here on the next Streamlit
        # restart, no code change required.
        bundled_paths = (
            sorted(PRESETS_DIR.glob("*.json"))
            if PRESETS_DIR.is_dir() else []
        )
        # Build a {display_label: filepath} map by reading each file's
        # system_label. Failures fall back to the filename stem so a
        # malformed JSON in the folder doesn't break the dropdown.
        label_to_path: dict[str, Path] = {}
        for p in bundled_paths:
            try:
                schema = json_to_session(p.read_text(encoding="utf-8"))
                label = schema.system_label or p.stem
            except Exception:
                label = p.stem
            label_to_path[label] = p
        if label_to_path:
            options = [BUNDLED_PLACEHOLDER] + sorted(label_to_path.keys())
            choice = st.selectbox(
                "LOAD BUNDLED EXAMPLE",
                options=options,
                index=0,
                key="bundled_example_select",
                help=(
                    "Pre-built calibration envelopes shipped in "
                    "presets/. Pick one and it populates the form just "
                    "like the file uploader below — no need to browse "
                    "the project directory yourself."
                ),
            )
            # Bundled-preset staging happens at the TOP of render_sidebar()
            # via stage_bundled_preset_if_needed() — no post-dropdown
            # pending+rerun handler is needed here. We just show the
            # active example's notes (if any) below the dropdown so the
            # description lives with the selection.
            if choice != BUNDLED_PLACEHOLDER:
                try:
                    schema = json_to_session(
                        label_to_path[choice].read_text(encoding="utf-8")
                    )
                    if schema.notes:
                        st.caption(schema.notes)
                except Exception:
                    pass

        # ---- Download ----
        # Read live values from session_state. Defaults match
        # _SIDEBAR_DEFAULTS (which has been seeded earlier in render_sidebar).
        # Compute current vehicle_category from the override + inference
        # rules — same logic as render_setup_tab.
        s = st.session_state
        _mach = float(s.get("mach", 1.8))
        _alt  = float(s.get("alt_km", 12.0))
        _mass = float(s.get("mass_kg", 19700.0))
        _cat_override = s.get("category_override", "general")
        if _cat_override == "__auto__":
            vehicle_category = infer_category(_mach, _alt, _mass)
        else:
            vehicle_category = _cat_override
        hot_K = float(s["hot_section_temp_K"]) if vehicle_category == "turbine" and "hot_section_temp_K" in s else None
        session = build_session_from_widgets(
            mach=_mach, alt_km=_alt, mass_kg=_mass,
            R_n=float(s.get("R_n", 0.30)),
            peak_g=float(s.get("peak_g", 9.0)),
            epsilon=float(s.get("epsilon", 0.85)),
            char_len=float(s.get("char_len", 10.0)),
            flight_duration_s=float(s.get("flight_duration_s", 600.0)),
            design_lifetime_hours=float(s.get("design_lifetime_hours", 1.0)),
            panel_thickness_m=float(s.get("panel_thickness_mm", 2.0)) / 1000.0,
            vehicle_category=vehicle_category,
            hot_section_temp_K=hot_K,
            cost_ceiling_usd=float(s.get("cost_ceiling_usd", 1_000_000.0)),
        )
        slug = make_slug(session.system_label)
        ts   = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        json_text = session_to_json(session)
        st.download_button(
            label="⬇  Download session JSON",
            data=json_text.encode("utf-8"),
            file_name=f"matvec_session_{slug}_{ts}.json",
            mime="application/json",
            key="dl_session_json",
            use_container_width=True,
        )

        # ---- Upload ----
        uploaded = st.file_uploader(
            "Load session JSON",
            type=["json"],
            key="session_json_upload",
            help=(
                "Pick a file previously saved from this sidebar or produced "
                "by the CLI. Values populate every widget above."
            ),
        )
        # Guard against re-processing the same upload on every rerun by
        # remembering the last filename+size we successfully loaded.
        # Streamlit keeps the file object in session_state until the user
        # clicks the 'x', so without this guard the sidebar would rerun
        # the staging write on every keystroke in an unrelated widget.
        if uploaded is not None:
            fingerprint = (uploaded.name, uploaded.size)
            if st.session_state.get("_last_uploaded_session") != fingerprint:
                try:
                    payload = uploaded.getvalue().decode("utf-8")
                    loaded = json_to_session(payload)
                except Exception as exc:  # noqa: BLE001
                    st.error(f"Failed to parse JSON: {exc}")
                else:
                    # Same single-rerun pattern as the bundled-example
                    # loader — pop the override key out and write it
                    # directly so the drain at the top of render_sidebar()
                    # catches it on the same rerun the envelope drains.
                    pending_up = session_to_pending_state(loaded)
                    cat_override_up = pending_up.pop(
                        "_pending_category_override", None
                    )
                    st.session_state["_pending_session_values"] = pending_up
                    if cat_override_up is not None:
                        st.session_state["_pending_category_override"] = (
                            cat_override_up
                        )
                    label_up = pending_up.get("system_label")
                    if label_up:
                        st.session_state["system_label"] = label_up
                    st.session_state["_last_uploaded_session"] = fingerprint
                    st.success(
                        f"Loaded '{loaded.system_label}' "
                        f"({loaded.vehicle_category}). Reloading…"
                    )
                    st.rerun()


def render_sidebar() -> dict:
    # -----------------------------------------------------------------------
    # Direct-stage bundled-preset widget values BEFORE any widget renders.
    # Replaces the older post-dropdown pending+rerun handler for bundled
    # presets — see stage_bundled_preset_if_needed() docstring. JSON-file
    # uploads still use the pending+rerun bridge below because that path
    # runs AFTER widgets render and therefore can't avoid the rerun.
    # -----------------------------------------------------------------------
    stage_bundled_preset_if_needed()

    # -----------------------------------------------------------------------
    # Apply any category-override change queued by the preset loader or by
    # the session-JSON uploader BEFORE the category_override widget
    # instantiates on the main canvas. Streamlit forbids modifying a
    # widget-bound key in the same run that creates the widget, so the
    # staging key "_pending_category_override" bridges across reruns.
    # -----------------------------------------------------------------------
    if "_pending_category_override" in st.session_state:
        st.session_state["category_override"] = st.session_state.pop(
            "_pending_category_override"
        )

    # Backward compat: legacy session JSONs (and any in-flight uploads
    # from a pre-rebuild client) may still write the old staging key
    # "_pending_vehicle_category". Translate to the new override slot
    # so existing JSON files load without surprise.
    if "_pending_vehicle_category" in st.session_state:
        st.session_state["category_override"] = st.session_state.pop(
            "_pending_vehicle_category"
        )

    # -----------------------------------------------------------------------
    # Apply any envelope values queued by the "Load Session JSON" uploader
    # (Deliverable D). The uploader runs AFTER the widgets in the current
    # rerun, so it stashes a dict of {widget_key: value} under
    # "_pending_session_values" and triggers a rerun; here, on the next
    # rerun, we drain that dict into session_state BEFORE the widgets
    # re-instantiate. This is the same staging pattern as the preset
    # loader — Streamlit forbids writing to a widget-bound key mid-run,
    # so we bridge across reruns.
    # -----------------------------------------------------------------------
    if "_pending_session_values" in st.session_state:
        pending = st.session_state.pop("_pending_session_values")
        for k, v in pending.items():
            st.session_state[k] = v

    # Seed first-run defaults into session_state. Every widget below
    # binds via key= alone (no value= argument) so that staged values
    # from the preset loader / session-JSON uploader take effect
    # without triggering Streamlit's "default + session_state" warning.
    seed_session_state_defaults()

    st.sidebar.markdown('<p style="font-size:18px;font-weight:700;color:#58a6ff;margin:0">MATVEC</p>', unsafe_allow_html=True)
    st.sidebar.markdown('<p style="font-size:11px;color:#8b949e;text-transform:uppercase;letter-spacing:0.1em;margin:0 0 0.75rem">Materials Feasibility Tool</p>', unsafe_allow_html=True)

    # ------------------------------------------------------------------
    # SIDEBAR (slim): Session I/O → Advanced → Sensitivity.
    #
    # The legacy "calibration preset" dropdown that used to live here
    # was removed when bundled examples moved to JSON files in the
    # presets/ folder. Loading a bundled example is now done via the
    # "Load bundled example" dropdown inside the Session I/O expander
    # below — same staging chain, identical downstream behaviour.
    #
    # The flight-envelope inputs and the vehicle-category control live
    # on the main canvas inside the Setup tab.
    # ------------------------------------------------------------------
    session_io_container = st.sidebar.container()
    advanced_container = st.sidebar.container()

    # ------------------------------------------------------------------
    # ADVANCED — secondary parameters in an expander at the very bottom.
    # ------------------------------------------------------------------
    with advanced_container:
        st.divider()
        with st.expander("ADVANCED PARAMETERS"):
            # Default values for these widgets are seeded into
            # session_state via seed_session_state_defaults() at the
            # top of render_sidebar(); we don't pass value= here so Streamlit
            # doesn't warn about "default + session_state" collision.
            epsilon = st.number_input(
                "WALL EMISSIVITY (ε)",
                min_value=0.05, max_value=1.0, step=0.01, format="%.2f",
                key="epsilon",
            )
            char_len = st.number_input(
                "CHARACTERISTIC LENGTH (m)",
                min_value=0.1, max_value=200.0, step=0.5, format="%.1f",
                key="char_len",
            )
            # Flight duration is also an advanced knob. Default 600 s (10 min)
            # mirrors physics_engine.run_analysis's default. Exposed here so
            # the Session JSON download/upload flow (Deliverable D) can
            # round-trip non-default durations — otherwise a user who loaded
            # a JSON with a 1800-s cruise would silently get clipped to 600.
            flight_duration_s = st.number_input(
                "FLIGHT DURATION (s)",
                min_value=1.0, max_value=86400.0, step=10.0, format="%.0f",
                key="flight_duration_s",
                help=(
                    "Mission duration. Drives the peak-power × duration scaffold "
                    "in §6; does not currently affect the thermal branch."
                ),
            )
            # Design lifetime (creep / lifecycle feature). Distinct from
            # flight_duration_s: this is total airframe / component
            # service life in hours, which drives the creep-evaluation
            # stage in the matching engine. SR-71 ~3,000 h; Concorde
            # ~25,000 h; CFM56 HPT blade overhaul ~25,000 h. Default
            # 1.0 h is single-flight, which makes creep evaluation
            # essentially a no-op (matches pre-feature behaviour).
            design_lifetime_hours = st.number_input(
                "DESIGN LIFETIME (h)",
                min_value=0.1, max_value=200_000.0, step=100.0, format="%.0f",
                key="design_lifetime_hours",
                help=(
                    "Total airframe / component service life in hours. "
                    "Drives the creep-rupture screening: at long lifetimes "
                    "(thousands of hours) materials must survive sustained "
                    "(T_wall, σ_req) without creeping out of tolerance. "
                    "Default 1 h is single-flight (creep no-op); set to "
                    "the bundled-preset value or your own design target."
                ),
            )
            # Panel thickness (Phase 7 transient-heat feature). Drives the
            # 1D heat-conduction integration through the panel; the
            # back-face peak temperature is the operative screening
            # value for short-duration boost-coast flights. Default
            # 2 mm models a typical aerospace thin-skin panel; per-
            # preset values override this on load (SR-71 1.5 mm,
            # Concorde 2 mm, Sounding Rocket 3 mm, Turbine 1 mm).
            panel_thickness_mm = st.number_input(
                "PANEL THICKNESS (mm)",
                min_value=0.1, max_value=50.0, step=0.1, format="%.1f",
                key="panel_thickness_mm",
                help=(
                    "Representative through-thickness gauge for the "
                    "1D transient heat solver. Typical aerospace thin-"
                    "skin panels are 1-3 mm. The solver integrates "
                    "convective heat flux from the surface through "
                    "this thickness to an insulated back face; the "
                    "back-face peak temperature drives the transient "
                    "thermal screen for short-duration flights."
                ),
            )
            # Material budget ceiling (Cost-Axis-on-Pareto-Front feature).
            # Carried on session.options (not a SessionSchema first-class
            # field) because it is a reporting parameter — it scales the
            # cost objective on the Pareto front and bolds rows in the
            # materials table, but does not change physics or matching.
            # Default $1M is a reasonable concept-study budget; min $10k
            # avoids divide-by-near-zero in the Pareto cost-penalty term.
            cost_ceiling_usd = st.number_input(
                "MATERIAL BUDGET CEILING (USD)",
                min_value=10_000.0, max_value=1_000_000_000.0,
                step=50_000.0, format="%.0f",
                key="cost_ceiling_usd",
                help=(
                    "Total material budget for the vehicle. Materials whose "
                    "estimated cost (cost/kg × vehicle mass) exceeds this "
                    "ceiling are flagged in red in the table below and "
                    "penalised on the Pareto front cost axis. Order-of-"
                    "magnitude estimates only — see Section 6 in the PDF."
                ),
            )

        # ------------------------------------------------------------------
        # SENSITIVITY ANALYSIS — opt-in expander (Uncertainty & Sensitivity).
        # The whole feature is pay-as-you-go: a fresh session does NOT pay
        # the 4 × n_samples sweep cost unless the user ticks the checkbox.
        # The deltas live next to the checkbox so the user can read the
        # uncertainty band that gets reported on the §N tornado.
        # ------------------------------------------------------------------
        with st.expander("SENSITIVITY ANALYSIS"):
            st.caption(
                "Sweep each input ±delta and count how often each viable "
                "material survives. Robust picks survive ≥90% of scenarios; "
                "knife-edge picks fail in >50%."
            )
            run_sensitivity_flag = st.checkbox(
                "Run sensitivity analysis",
                key="run_sensitivity",
                help=(
                    "Ticks on a 4-input × N-sample sweep (default 44 "
                    "scenarios). Adds ~2 s to the analysis. Renders a new "
                    "section below the materials table with a robustness "
                    "label per material and a tornado chart."
                ),
            )
            sens_mach_delta = st.slider(
                "Mach Δ (±%)",
                min_value=1, max_value=30, step=1,
                key="sens_mach_delta_pct",
                help="Sweep ±X% around nominal Mach.",
            )
            sens_mass_delta = st.slider(
                "Mass Δ (±%)",
                min_value=1, max_value=40, step=1,
                key="sens_mass_delta_pct",
            )
            sens_Rn_delta = st.slider(
                "Nose radius Δ (±%)",
                min_value=1, max_value=40, step=1,
                key="sens_Rn_delta_pct",
            )
            sens_g_delta = st.slider(
                "g-load Δ (±%)",
                min_value=1, max_value=50, step=1,
                key="sens_g_delta_pct",
            )
            sens_n_samples = st.slider(
                "Samples per input",
                min_value=3, max_value=21, step=2,
                key="sens_n_samples",
                help=(
                    "Number of sweep points per input (including endpoints). "
                    "Total scenarios = 4 × this value. Higher = smoother "
                    "tornado, slower run."
                ),
            )

    # ------------------------------------------------------------------
    # SESSION JSON I/O — Download / Load a canonical SessionSchema.
    # Rendered AFTER the inputs so session_state contains the current
    # widget values, which become the payload of the download.
    # ------------------------------------------------------------------
    with session_io_container:
        # _render_session_io now reads everything from session_state —
        # the form values live in session_state because the form
        # widgets in render_setup_tab() bind via key=.
        _render_session_io()

    # Sidebar returns ONLY the secondary inputs (advanced + sensitivity).
    # Form values (mach, alt_km, mass_kg, R_n, peak_g, vehicle_category,
    # hot_section_temp_K) are returned by render_setup_tab() and merged
    # into the full inputs dict in main().
    return dict(
        epsilon=epsilon,
        char_len=char_len,
        flight_duration_s=flight_duration_s,
        design_lifetime_hours=design_lifetime_hours,
        # Panel thickness is widget-bound in millimetres for usability;
        # convert to metres at the boundary so the matching pipeline /
        # solver sees SI-consistent units like the rest of the schema.
        panel_thickness_m=float(panel_thickness_mm) / 1000.0,
        cost_ceiling_usd=cost_ceiling_usd,
        # Sensitivity-analysis controls — opt-in flag + per-input deltas.
        # Carried through to main() which decides whether to call
        # run_sensitivity (the cost is borne only when the box is ticked).
        run_sensitivity=run_sensitivity_flag,
        sens_mach_delta_frac=sens_mach_delta / 100.0,
        sens_mass_delta_frac=sens_mass_delta / 100.0,
        sens_Rn_delta_frac=sens_Rn_delta / 100.0,
        sens_g_delta_frac=sens_g_delta / 100.0,
        sens_n_samples=int(sens_n_samples),
    )
