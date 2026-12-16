"""
Live tests for app.py through Streamlit's AppTest harness.

Page layout under test:
  * Sidebar: example picker first (SR-71 Blackbird loaded on the first
    visit), then the vehicle category and envelope inputs, then the
    "More inputs", sensitivity and save / load expanders.
  * Main page: header (system label + envelope caption), verdict strip,
    materials table, then the detail tabs
    Physics & equations | Per-zone | Trade-offs | Export.

Run: python -m pytest tests/test_app_live.py -q
"""

import os
import unittest
from pathlib import Path

os.environ.setdefault("STREAMLIT_SERVER_HEADLESS", "true")
os.environ.setdefault("STREAMLIT_BROWSER_GATHER_USAGE_STATS", "false")

# app.py lives at the project root, one level above tests/
_APP_PATH = str(Path(__file__).resolve().parent.parent / "app.py")

from streamlit.testing.v1 import AppTest  # noqa: E402

from ui.export import show_export  # noqa: E402
from ui.state import BUNDLED_PLACEHOLDER, PRESETS_DIR  # noqa: E402
from core.session import json_to_session  # noqa: E402


def _safe_get(state, key, default=None):
    """AppTest's session_state raises KeyError on missing keys instead of
    supporting .get(). Tiny helper so individual asserts read cleanly."""
    try:
        return state[key]
    except (KeyError, AttributeError):
        return default


def _page_text(at) -> str:
    """All visible text of a run: titles, markdown, captions, alerts and
    metric labels / values, sidebar included."""
    parts = []
    for kind in ("title", "markdown", "caption", "info", "warning", "error"):
        parts += [el.value for el in getattr(at, kind)]
    parts += [f"{m.label} {m.value}" for m in at.metric]
    return "\n".join(str(p) for p in parts if p)


def _run_default():
    at = AppTest.from_file(_APP_PATH, default_timeout=30)
    at.run()
    return at


def _run_with_category_override(category):
    """Custom envelope (no example) with the category pinned."""
    at = AppTest.from_file(_APP_PATH, default_timeout=30)
    at.session_state["bundled_example_select"] = BUNDLED_PLACEHOLDER
    at.session_state["category_override"] = category
    at.run()
    return at


def _run_with_bundled_example(display_label):
    """Pick an example in the sidebar picker by its label."""
    at = AppTest.from_file(_APP_PATH, default_timeout=30)
    at.session_state["bundled_example_select"] = display_label
    at.run()
    return at


# ---------------------------------------------------------------------------
# TestSidebarSmoke — every override renders without exceptions
# ---------------------------------------------------------------------------
class TestSidebarSmoke(unittest.TestCase):
    """Default render and per-category-override render must not raise."""

    def test_default_render_no_exceptions(self):
        at = _run_default()
        self.assertEqual(list(at.exception), [])

    def test_every_category_override_renders_without_exceptions(self):
        for cat in ("__auto__", "general", "aircraft", "hypersonic_aircraft",
                    "reentry", "hypersonic_missile", "turbine"):
            with self.subTest(category=cat):
                at = _run_with_category_override(cat)
                self.assertEqual(list(at.exception), [])

    def test_example_picker_is_first_in_sidebar_and_loads_sr71(self):
        at = _run_default()
        first = at.sidebar.selectbox[0]
        self.assertEqual(first.key, "bundled_example_select")
        self.assertEqual(first.value, "SR-71 Blackbird")
        self.assertEqual(_safe_get(at.session_state, "mach"), 3.2)

    def test_custom_then_example_again_reloads_it(self):
        """Picking Custom envelope and then the same example again must
        reload the example, not keep the edited values."""
        at = _run_default()
        at.session_state["design_lifetime_hours"] = 42.0
        at.sidebar.selectbox(key="bundled_example_select").select(
            BUNDLED_PLACEHOLDER).run()
        self.assertEqual(_safe_get(at.session_state, "design_lifetime_hours"), 42.0)
        at.sidebar.selectbox(key="bundled_example_select").select(
            "SR-71 Blackbird").run()
        self.assertEqual(_safe_get(at.session_state, "design_lifetime_hours"), 3000.0)


# ---------------------------------------------------------------------------
# TestBundledExampleLoadingLive — selecting a bundled JSON populates state
# ---------------------------------------------------------------------------
class TestBundledExampleLoadingLive(unittest.TestCase):
    """Selecting a bundled example from the Session I/O dropdown must
    propagate the envelope into alt_km / mass_kg / mach / R_n / peak_g
    AND set category_override to the loaded JSON's vehicle_category.

    Each row of PRESETS is the system_label inside a presets/*.json file
    (which the dropdown surfaces as its display label). Updates to the
    bundled set should regenerate via:
        python scripts/generate_example_presets.py
    and the corresponding row here updated to match."""

    PRESETS = [
        # (display_label, expected_alt, expected_mass, expected_category)
        # Two validation-anchored (SR-71, Concorde) + one audience-
        # relevant (Collegiate Sounding Rocket, NOT in VALIDATION.md).
        ("SR-71 Blackbird",                25.0, 30600.0, "aircraft"),
        ("Concorde",                       18.0, 78000.0, "aircraft"),
        ("Collegiate Sounding Rocket",      9.0,    30.0, "general"),
    ]

    def test_each_bundled_example_propagates(self):
        for label, expected_alt, expected_mass, expected_cat in self.PRESETS:
            with self.subTest(preset=label):
                at = _run_with_bundled_example(label)
                self.assertEqual(list(at.exception), [])
                self.assertEqual(
                    _safe_get(at.session_state, "alt_km"), expected_alt,
                    f"{label!r}: alt_km did not propagate from bundled JSON",
                )
                self.assertEqual(
                    _safe_get(at.session_state, "mass_kg"), expected_mass,
                    f"{label!r}: mass_kg did not propagate from bundled JSON",
                )
                self.assertEqual(
                    _safe_get(at.session_state, "category_override"),
                    expected_cat,
                    f"{label!r}: category_override should be {expected_cat!r}",
                )
                self.assertEqual(
                    _safe_get(at.session_state, "_last_bundled_loaded"),
                    label,
                    "_last_bundled_loaded marker did not advance after load",
                )

    def test_system_label_propagates_for_sr71(self):
        """Loading the SR-71 bundled preset should set system_label
        to 'SR-71 Blackbird' (the JSON's system_label field)."""
        at = _run_with_bundled_example("SR-71 Blackbird")
        self.assertEqual(
            _safe_get(at.session_state, "system_label"),
            "SR-71 Blackbird",
        )


# ---------------------------------------------------------------------------
# TestBundledFolderInvariants — the presets/ folder is well-formed
# ---------------------------------------------------------------------------
class TestBundledFolderInvariants(unittest.TestCase):
    """Every presets/*.json file must round-trip through json_to_session
    and surface a non-empty system_label. Catches a hand-edit gone wrong
    (or a partial run of the generation script) before it bites a user."""

    def test_presets_dir_exists(self):
        self.assertTrue(
            PRESETS_DIR.is_dir(),
            f"{PRESETS_DIR} does not exist — run "
            "scripts/generate_example_presets.py to populate it.",
        )

    def test_every_bundled_json_round_trips(self):
        for path in sorted(PRESETS_DIR.glob("*.json")):
            with self.subTest(file=path.name):
                schema = json_to_session(path.read_text(encoding="utf-8"))
                self.assertTrue(
                    schema.system_label,
                    f"{path.name}: system_label is empty",
                )

    def test_at_least_one_bundled_example(self):
        """If the folder is empty the dropdown silently disappears —
        better to fail fast in CI."""
        files = list(PRESETS_DIR.glob("*.json"))
        self.assertGreaterEqual(
            len(files), 1,
            f"{PRESETS_DIR} contains no .json files — bundled "
            "examples are missing.",
        )


# ---------------------------------------------------------------------------
# TestGoverningEquations — the equations panel shows what the code runs
# ---------------------------------------------------------------------------
class TestGoverningEquations(unittest.TestCase):

    def _latex(self):
        return " ".join(el.value for el in _run_default().latex)

    def test_wall_temperature_model_is_chosen_by_mach(self):
        # The code uses recovery temperature below Mach 5 and Sutton-Graves
        # radiation equilibrium at Mach 5 and above; it never takes a min().
        shown = self._latex()
        self.assertIn(r"\begin{cases}", shown)
        self.assertNotIn(r"\min", shown)

    def test_no_radiative_heating_equation(self):
        self.assertNotIn("q_{rad}", self._latex())

    def test_stress_equation_shows_relief_factor(self):
        self.assertIn("k_{relief}", self._latex())


# ---------------------------------------------------------------------------
# TestPageLayout — inputs in the sidebar; header, verdict, table, tabs
# ---------------------------------------------------------------------------
class TestPageLayout(unittest.TestCase):

    EXPECTED_TAB_LABELS = ["Physics & equations", "Per-zone", "Trade-offs", "Export"]

    def test_detail_tabs_present(self):
        at = _run_default()
        self.assertEqual([t.label for t in at.tabs], self.EXPECTED_TAB_LABELS)

    def test_envelope_inputs_are_in_sidebar(self):
        at = _run_default()
        sidebar_labels = [n.label for n in at.sidebar.number_input]
        main_labels = [n.label for n in at.main.number_input]
        for label in ("Altitude (km)", "Mach number", "Vehicle mass (kg)"):
            self.assertIn(label, sidebar_labels)
            self.assertNotIn(label, main_labels)

    def test_category_override_widget_is_in_sidebar(self):
        at = _run_default()
        self.assertEqual(
            [s.key for s in at.sidebar.selectbox if s.key == "category_override"],
            ["category_override"])

    def test_header_states_envelope_and_regime(self):
        at = _run_default()
        self.assertEqual(at.title[0].value, "SR-71 Blackbird")
        caption = at.main.caption[0].value
        self.assertIn("Mach 3.20", caption)
        self.assertIn("supersonic", caption)

    def test_verdict_strip_metrics(self):
        labels = [m.label for m in _run_default().metric]
        for label in ("Nose / leading-edge temperature", "Viable materials",
                      "Main reason for rejection"):
            self.assertIn(label, labels)

    def test_turbine_verdict_shows_hot_section_input(self):
        labels = [m.label for m in _run_with_category_override("turbine").metric]
        self.assertIn("Hot-section metal temperature", labels)
        self.assertNotIn("Nose / leading-edge temperature", labels)

    def test_results_table_is_a_dataframe(self):
        table = _run_default().dataframe[0].value
        for column in ("Status", "Material", "Limit (K)", "Thermal margin (K)",
                       "Strength margin (%)", "Creep"):
            self.assertIn(column, table.columns)

    def test_charts_render(self):
        """Margin map on the main page, wall temperature against Mach in
        the Physics tab, nothing for the tornado until a sweep is run."""
        at = _run_default()
        self.assertEqual(len(at.get("vega_lite_chart")), 2)
        self.assertIn("Margin map", [h.value for h in at.subheader])

    def test_turbine_has_no_wall_temperature_chart(self):
        at = _run_with_category_override("turbine")
        self.assertEqual(len(at.get("vega_lite_chart")), 1)

    def test_tradeoffs_tab_has_property_cross_check(self):
        at = _run_default()
        labels = [e.label for e in at.expander]
        self.assertIn("Cross-check: nearest materials by properties", labels)

    def test_export_buttons_have_plain_labels(self):
        labels = [b.label for b in _run_default().button]
        self.assertIn("Build PDF report", labels)
        self.assertIn("Build LaTeX source", labels)

    def test_fuel_and_infrared_cards_removed(self):
        text = _page_text(_run_default())
        for gone in ("Kerosene", "Radiated Power", "Peak wavelength", "Kinetic Energy"):
            self.assertNotIn(gone, text)


# ---------------------------------------------------------------------------
# TestComponentZonesLive — the Per-zone tab re-screens each vehicle zone
# with its own local temperature and stress.
# ---------------------------------------------------------------------------
class TestComponentZonesLive(unittest.TestCase):

    def test_per_zone_tab_shows_every_aircraft_zone(self):
        from core.component_zones import CATEGORY_ZONES

        at = _run_with_bundled_example("SR-71 Blackbird")
        self.assertEqual(list(at.exception), [])
        text = _page_text(at)
        for zone in CATEGORY_ZONES["aircraft"]:
            self.assertIn(zone.name, text)

    def test_per_zone_metrics_are_labelled_local(self):
        at = _run_with_bundled_example("SR-71 Blackbird")
        labels = [m.label for m in at.metric]
        self.assertIn("Local wall temperature", labels)
        self.assertIn("Stress factor", labels)
        # The steel-reference stress is not what decides a zone's verdict.
        self.assertNotIn("Local required stress", labels)


# ---------------------------------------------------------------------------
# TestCategoryModeNoteLive — the verdict strip says what the active
# category changes in the screen.
# ---------------------------------------------------------------------------
class TestCategoryModeNoteLive(unittest.TestCase):

    def test_default_render_is_sr71_in_aircraft_mode(self):
        at = _run_default()
        self.assertEqual(list(at.exception), [])
        self.assertEqual(_safe_get(at.session_state, "category_override"), "aircraft")
        self.assertIn("Aircraft mode", _page_text(at))

    def test_general_category_renders_general_mode_note(self):
        at = _run_with_category_override("general")
        self.assertEqual(list(at.exception), [])
        self.assertIn("General mode", _page_text(at))


class TestCreepBannerLive(unittest.TestCase):
    """The lifecycle banner appears when design_lifetime_hours >= 1000 h;
    the transient banner and Soak column when the flight is under 300 s."""

    @staticmethod
    def _info(at) -> str:
        return "\n".join(el.value for el in at.info)

    def test_default_sr71_shows_creep_banner(self):
        at = _run_default()
        self.assertEqual(list(at.exception), [])
        self.assertIn("Lifecycle screening active", self._info(at))
        # Creep runs at each material's checked temperature (T_eval),
        # which is the soak temperature under a heat shield.
        self.assertIn("temperature each material is checked at", self._info(at))

    def test_concorde_preset_shows_creep_banner(self):
        at = _run_with_bundled_example("Concorde")
        self.assertEqual(list(at.exception), [])
        self.assertIn("Lifecycle screening active", self._info(at))
        self.assertIn("Creep", at.dataframe[0].value.columns)

    def test_collegiate_sounding_rocket_does_not_show_creep_banner(self):
        at = _run_with_bundled_example("Collegiate Sounding Rocket")
        self.assertEqual(list(at.exception), [])
        self.assertNotIn("Lifecycle screening active", self._info(at))

    def test_collegiate_sounding_rocket_shows_transient_banner(self):
        at = _run_with_bundled_example("Collegiate Sounding Rocket")
        self.assertEqual(list(at.exception), [])
        self.assertIn("Transient screening active", self._info(at))
        self.assertIn("Soak (K)", at.dataframe[0].value.columns)

    def test_concorde_does_not_show_transient_banner(self):
        at = _run_with_bundled_example("Concorde")
        self.assertEqual(list(at.exception), [])
        self.assertNotIn("Transient screening active", self._info(at))
        self.assertNotIn("Soak (K)", at.dataframe[0].value.columns)


class TestBundledPresetDirectStaging(unittest.TestCase):
    """Regression: selecting a bundled preset must propagate the
    lifetime and panel-thickness widget values (``design_lifetime_hours`` and
    ``panel_thickness_mm``) on the FIRST rerun, with no Reload button
    or extra user action required.

    The earlier implementation routed bundled-preset values through
    the same pending+rerun bridge used by the file uploader. That
    two-rerun dance was observed to drop these two specific keys in
    live Streamlit sessions even though it round-tripped cleanly
    under headless AppTest. The fix moved the bundled-preset stage
    step to the very TOP of ``_sidebar()`` (before any widget renders)
    so the values land directly into ``session_state`` without
    bouncing through ``_pending_session_values``.
    """

    def test_sr71_lifetime_and_thickness_stage_without_reload(self):
        # Simulate the dropdown-pick selecting SR-71 by pre-seeding
        # the selectbox's session key. The top-of-sidebar stager
        # should observe the choice, find the matching JSON, and
        # write design_lifetime_hours + panel_thickness_mm directly.
        at = AppTest.from_file(_APP_PATH, default_timeout=60)
        at.session_state["bundled_example_select"] = "SR-71 Blackbird"
        at.run()
        self.assertEqual(
            _safe_get(at.session_state, "design_lifetime_hours"),
            3000.0,
            "SR-71 lifetime (3000 h) must stage on the first rerun "
            "after picking the bundled preset — no Reload click.",
        )
        self.assertEqual(
            _safe_get(at.session_state, "panel_thickness_mm"),
            1.5,
            "SR-71 panel thickness (1.5 mm) must stage on the first "
            "rerun after picking the bundled preset.",
        )
        self.assertEqual(
            _safe_get(at.session_state, "flight_duration_s"),
            5400.0,
            "SR-71 flight duration should also stage on the first rerun.",
        )

    def test_gate_prevents_restage_after_manual_edit(self):
        """Once ``_last_bundled_loaded`` matches the dropdown choice,
        the stager must NOT re-apply preset values — otherwise manual
        widget edits would be clobbered on the next sidebar repaint."""
        at = AppTest.from_file(_APP_PATH, default_timeout=60)
        at.session_state["bundled_example_select"] = "SR-71 Blackbird"
        at.session_state["_last_bundled_loaded"] = "SR-71 Blackbird"
        # Simulate the user having edited the lifetime AFTER the
        # preset loaded; the gate should preserve their edit.
        at.session_state["design_lifetime_hours"] = 42.0
        at.run()
        self.assertEqual(
            _safe_get(at.session_state, "design_lifetime_hours"),
            42.0,
            "Stager must respect _last_bundled_loaded gate so manual "
            "edits to design_lifetime_hours survive a sidebar repaint.",
        )


class TestExportPassesLifetimeAndThickness(unittest.TestCase):
    """Regression: clicking the PDF / .tex export buttons must call
    ``generate_report`` / ``generate_tex_source`` with the live
    ``design_lifetime_hours`` and ``panel_thickness_m`` values from the
    active SessionSchema. An earlier bug had ``_show_export`` omitting
    these kwargs entirely, so exported PDFs always reported the
    function-signature defaults (1 h / 2 mm) regardless of what the
    user picked or what the on-screen materials table showed.
    """

    def test_show_export_signature_accepts_phase7_kwargs(self):
        import inspect
        sig = inspect.signature(show_export)
        self.assertIn("design_lifetime_hours", sig.parameters)
        self.assertIn("panel_thickness_m", sig.parameters)

    def test_main_passes_phase7_kwargs_to_show_export(self):
        """Static check: main() must pass design_lifetime_hours and
        panel_thickness_m into show_export. Without this the PDF
        export silently uses the function-signature defaults."""
        from pathlib import Path
        src = Path(_APP_PATH).read_text(encoding="utf-8")
        # Skip any "def show_export(" line and find the call site.
        idx = 0
        while True:
            idx = src.find("show_export(", idx)
            if idx == -1:
                self.fail("Could not find show_export(...) call site")
            # Look at the text just before the match: a "def " preface
            # marks the function definition, anything else is a call.
            prefix_start = max(0, idx - 4)
            if src[prefix_start:idx] == "def ":
                idx += len("show_export(")
                continue
            # Walk forward to the matching close-paren.
            depth = 0
            j = idx
            while j < len(src):
                if src[j] == "(":
                    depth += 1
                elif src[j] == ")":
                    depth -= 1
                    if depth == 0:
                        break
                j += 1
            call = src[idx:j + 1]
            self.assertIn("design_lifetime_hours=", call)
            self.assertIn("panel_thickness_m=", call)
            return


if __name__ == "__main__":
    unittest.main(verbosity=2)
