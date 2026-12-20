"""Widget state: defaults, envelope <-> widget conversion, bundled presets."""

import functools
import math
from pathlib import Path

import streamlit as st

from core.physics_engine import speed_of_sound_ms
from core.session import SessionSchema, json_to_session


# The "Example" chips above the input bar list every *.json file here. The files
# are generated from core.presets.CANONICAL_PRESETS by
# scripts/generate_example_presets.py.
PRESETS_DIR = Path(__file__).resolve().parent.parent / "presets"

# Example loaded on a visitor's first page view, so the page opens on a
# documented case instead of an empty form.
DEFAULT_EXAMPLE = "Mach 3.2 leading edge"

# Picker entry meaning "keep my own values".
BUNDLED_PLACEHOLDER = "Custom envelope"

# Envelope fields compared to decide whether the inputs still match the
# selected example (see build_session_from_widgets).
_ENVELOPE_FIELDS = (
    "mach", "alt_km", "mass_kg", "R_n_m", "g_load", "char_len_m",
    "flight_duration_s", "wall_emissivity", "design_lifetime_hours",
    "panel_thickness_m",
)


# The user's own numbers: an edit when they differ from the example's.
_OWN_NUMBER_FIELDS = (
    "operating_temp_K", "operating_temp_band_pct",
    "design_stress_MPa", "factor_of_safety",
)


def _same_optional(a: float | None, b: float | None) -> bool:
    if a is None or b is None:
        return a is b
    return math.isclose(a, b, rel_tol=1e-6)


@functools.cache
def bundled_presets() -> dict[str, SessionSchema]:
    """Label -> session for every readable presets/*.json file.

    Read once per server process: the files ship with the app and do not
    change while it runs. Callers must not modify the returned sessions.
    """
    presets: dict[str, SessionSchema] = {}
    for path in sorted(PRESETS_DIR.glob("*.json")) if PRESETS_DIR.is_dir() else []:
        try:
            session = json_to_session(path.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001 - a bad file should not break the page
            continue
        presets[session.system_label or path.stem] = session
    return presets


def matches_preset(session: SessionSchema, preset: SessionSchema) -> bool:
    """True when ``session`` has the preset's envelope and category.

    Floats are compared with a relative tolerance because the km/h box
    converts Mach there and back. Options (turbine hot-section temperature,
    budget) count only where the preset sets them.
    """
    if (session.vehicle_category != preset.vehicle_category
            or session.component_location != preset.component_location
            or session.load_case != preset.load_case):
        return False
    if not all(math.isclose(getattr(session, f), getattr(preset, f), rel_tol=1e-6)
               for f in _ENVELOPE_FIELDS):
        return False
    if not all(_same_optional(getattr(session, f), getattr(preset, f))
               for f in _OWN_NUMBER_FIELDS):
        return False
    return all(session.options.get(key) is not None
               and math.isclose(session.options[key], value, rel_tol=1e-6)
               for key, value in preset.options.items())


# ---------------------------------------------------------------------------
# Session JSON I/O
#
# Download/upload helpers. The *download* path builds a SessionSchema
# eagerly from the current widget values so st.download_button has the
# bytes ready at render time (one click → one file). The *upload* path
# parses the uploaded bytes, validates via json_to_session, then stages
# every resulting widget value in "_pending_session_values" and
# triggers a rerun — the staging key is drained at the very top of
# render_envelope_bar() BEFORE widgets instantiate, which is Streamlit's only
# legal way to programmatically set a widget's value.
# ---------------------------------------------------------------------------

def build_session_from_widgets(
    *, mach: float, alt_km: float, mass_kg: float, R_n: float,
    peak_g: float, epsilon: float, char_len: float,
    flight_duration_s: float, vehicle_category: str,
    hot_section_temp_K: float | None,
    design_lifetime_hours: float = 1.0,
    panel_thickness_m: float = 0.002,
    cost_ceiling_usd: float | None = None,
    component_location: str = "stagnation",
    load_case: str = "panel_bending",
    operating_temp_K: float | None = None,
    operating_temp_band_pct: float = 5.0,
    design_stress_MPa: float | None = None,
    factor_of_safety: float = 1.5,
) -> SessionSchema:
    """Project the current input widget values into a SessionSchema."""
    options: dict = {}
    if vehicle_category == "turbine" and hot_section_temp_K is not None:
        options["hot_section_temp_K"] = float(hot_section_temp_K)
    if cost_ceiling_usd is not None:
        options["cost_ceiling_usd"] = float(cost_ceiling_usd)
    system_label = st.session_state.get("system_label") or BUNDLED_PLACEHOLDER
    session = SessionSchema(
        mach=float(mach),
        alt_km=float(alt_km),
        mass_kg=float(mass_kg),
        R_n_m=float(R_n),
        g_load=float(peak_g),
        char_len_m=float(char_len),
        flight_duration_s=float(flight_duration_s),
        wall_emissivity=float(epsilon),
        design_lifetime_hours=float(design_lifetime_hours),
        panel_thickness_m=float(panel_thickness_m),
        component_location=str(component_location),
        load_case=str(load_case),
        operating_temp_K=operating_temp_K,
        operating_temp_band_pct=float(operating_temp_band_pct),
        design_stress_MPa=design_stress_MPa,
        factor_of_safety=float(factor_of_safety),
        vehicle_category=str(vehicle_category),
        system_label=str(system_label),
        options=options,
    )
    # With an example selected, the title and report carry its name only
    # while the inputs still match it.
    preset = bundled_presets().get(st.session_state.get("bundled_example_select"))
    if preset is not None and not matches_preset(session, preset):
        session.system_label = f"{preset.system_label} (edited)"
    return session


def session_to_pending_state(session: SessionSchema) -> dict:
    """Map a SessionSchema to the session_state keys the input widgets
    are bound to. Returns a dict suitable for stashing under
    ``_pending_session_values`` (drained on the next rerun).

    The velocity-mode conversion is handled here: if the current widget
    state is in km/h mode we translate Mach → speed_kmh using the ISA
    speed of sound at the loaded altitude. This keeps roundtrip correct
    in both velocity modes.

    ``flight_duration_s``, ``epsilon``, ``char_len`` are bound to the
    More inputs window (or the bar); without exposing them we'd silently
    clip non-default values on upload.
    """
    pending: dict = {
        "alt_km":            float(session.alt_km),
        "mass_kg":           float(session.mass_kg),
        "R_n":               float(session.R_n_m),
        "peak_g":            float(session.g_load),
        "char_len":          float(session.char_len_m),
        "epsilon":           float(session.wall_emissivity),
        "flight_duration_s": float(session.flight_duration_s),
        "design_lifetime_hours": float(session.design_lifetime_hours),
        # Convert metres → millimetres for the widget. The widget is
        # bound to a mm-formatted number_input; storing metres there
        # would force the user to read 0.0015 instead of 1.5.
        "panel_thickness_mm": float(session.panel_thickness_m) * 1000.0,
        "component_location": str(session.component_location),
        "load_case":         str(session.load_case),
        # Own numbers: the tick boxes follow whether the file sets one;
        # the values are kept when it does not.
        "use_own_temp":      session.operating_temp_K is not None,
        "own_temp_band_pct": float(session.operating_temp_band_pct),
        "use_own_stress":    session.design_stress_MPa is not None,
        "factor_of_safety":  float(session.factor_of_safety),
        "system_label":      str(session.system_label),
        # Category override must go through the staging key (the
        # category_override selectbox is bound to a widget key, which
        # Streamlit forbids writing after the widget renders). Setting it pins the override to the loaded
        # session's category, which suppresses the auto-inference.
        "_pending_category_override": str(session.vehicle_category),
    }
    # Velocity — respect the active input mode if one has been chosen.
    if st.session_state.get("vel_mode", "Mach") == "Mach":
        pending["mach"] = float(session.mach)
    else:
        a_ms = speed_of_sound_ms(float(session.alt_km))
        pending["speed_kmh"] = float(session.mach) * a_ms * 3.6

    if session.operating_temp_K is not None:
        pending["own_temp_K"] = float(session.operating_temp_K)
    if session.design_stress_MPa is not None:
        pending["design_stress_MPa"] = float(session.design_stress_MPa)
    hot_K = session.options.get("hot_section_temp_K")
    if hot_K is not None:
        pending["hot_section_temp_K"] = float(hot_K)
    # Cost ceiling round-trip: the widget lives in the More inputs window,
    # so a JSON download → load cycle must restore it just like flight
    # duration / emissivity / char_len.
    cost_ceiling = session.options.get("cost_ceiling_usd")
    if cost_ceiling is not None:
        pending["cost_ceiling_usd"] = float(cost_ceiling)
    return pending


def stage_bundled_preset_if_needed() -> None:
    """Direct-stage a bundled-preset's widget values into session_state.

    Runs at the very top of ``render_envelope_bar()`` BEFORE any widget renders.
    Because no widget has instantiated yet, we can write directly to
    ``st.session_state[key]`` without Streamlit's "cannot modify a
    widget-bound key in the same run that creates the widget" error.

    This replaces the older pending+rerun staging dance for bundled
    presets, which depended on a two-rerun bridge (post-dropdown handler
    stashes ``_pending_session_values`` → ``st.rerun()`` → top-of-run
    drain). That bridge was observed to drop a few specific keys
    (``design_lifetime_hours``, ``panel_thickness_mm``) in some live
    sessions even though headless AppTest reproduced the success path,
    likely a rerun-timing edge case. Writing directly here is robust
    against that timing because there is no rerun in between.

    Gate: ``_last_bundled_loaded == choice`` prevents re-staging on
    every rerun — without it, manual edits to staged widgets would be
    overwritten on the next rerun.
    """
    state = st.session_state
    choice = state.get("bundled_example_select", BUNDLED_PLACEHOLDER)
    if choice == BUNDLED_PLACEHOLDER:
        if state.get("_last_bundled_loaded") not in (None, BUNDLED_PLACEHOLDER):
            # Leaving an example: the title stops carrying its name. A
            # loaded JSON file sets its own label after this runs.
            state["system_label"] = BUNDLED_PLACEHOLDER
        # Forget the last example, so picking it again reloads it.
        state["_last_bundled_loaded"] = BUNDLED_PLACEHOLDER
        return
    if state.get("_last_bundled_loaded") == choice:
        return
    schema = bundled_presets().get(choice)
    if schema is None:
        return
    pending = session_to_pending_state(schema)
    cat_override = pending.pop("_pending_category_override", None)
    for k, v in pending.items():
        state[k] = v
    if cat_override is not None:
        state["category_override"] = cat_override
    state["_last_bundled_loaded"] = choice


# ---------------------------------------------------------------------------
# Widget defaults — seeded into st.session_state once per session.
#
# Why: every form widget binds via key= to a session_state slot. The preset
# loader and the session-JSON uploader stage values into _pending_*
# staging keys, drained at the top of render_envelope_bar() into the live widget
# slots. This drain happens BEFORE the widgets render — Streamlit then
# warns when a widget also passes value= because both paths set the
# initial value, and Streamlit can't tell which the developer intended.
#
# The fix: never pass value= on widgets that participate in the staging
# pipeline. Use setdefault() once at the top of render_envelope_bar() to seed the
# first-run default; from then on session_state holds the live value
# and the widget reads it via key= alone.
# ---------------------------------------------------------------------------
_INPUT_DEFAULTS: dict = {
    # Flight envelope bar (ui/setup_form.py)
    "vel_mode":            "Mach",
    "alt_km":              12.0,
    "mach":                1.8,
    "speed_kmh":           1944.0,
    "mass_kg":             19700.0,
    "R_n":                 0.30,
    "peak_g":              9.0,
    "hot_section_temp_K":  1400.0,
    # Component row of the bar (ui/envelope_bar.py)
    "component_location":  "stagnation",
    "load_case":           "panel_bending",
    # Default to General mode (no category-specific exclusions or
    # ranking penalties). Users can switch to a specific category to
    # opt into its behaviour, or to Auto for heuristic inference.
    # General-as-default avoids the misclassification failure mode
    # where the Auto heuristic picked hypersonic_missile for boost-
    # coast vehicles and forced sustained-flight assumptions onto
    # them.
    "category_override":   "general",
    # More inputs window (ui/envelope_bar.py)
    "epsilon":             0.85,
    "char_len":            10.0,
    "flight_duration_s":   600.0,
    # Design lifetime default 1.0 h preserves pre-creep-feature
    # behaviour (creep evaluation is a no-op at single-flight
    # lifetimes for nearly all materials). Bundled presets override
    # this on load to their per-vehicle values (SR-71 → 3000,
    # Concorde → 25000, CFM56 → 25000).
    "design_lifetime_hours": 1.0,
    # Panel thickness default 2.0 mm models a typical aerospace
    # thin-skin panel. Bundled presets override on load (SR-71 1.5,
    # Concorde 2.0, Sounding Rocket 3.0, Turbine 1.0). Widget-
    # bound in millimetres for usability; converted to metres at
    # the SessionSchema boundary.
    "panel_thickness_mm":  2.0,
    "cost_ceiling_usd":    1_000_000.0,
    # More inputs window — sensitivity sweep
    "run_sensitivity":     False,
    "sens_mach_delta_pct": 10,
    "sens_mass_delta_pct": 15,
    "sens_Rn_delta_pct":   20,
    "sens_g_delta_pct":    25,
    "sens_n_samples":      11,
    # More inputs window — your own numbers (off until ticked)
    "use_own_temp":        False,
    "own_temp_K":          500.0,
    "own_temp_band_pct":   5.0,
    "use_own_stress":      False,
    "design_stress_MPa":   200.0,
    "factor_of_safety":    1.5,
}


def seed_session_state_defaults() -> None:
    """Seed every widget-bound session_state slot with its default value.
    Called once at the top of render_envelope_bar() before any widget renders."""
    for key, default in _INPUT_DEFAULTS.items():
        st.session_state.setdefault(key, default)
