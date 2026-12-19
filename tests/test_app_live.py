"""
Live tests for app.py through Streamlit's AppTest harness.

Page layout under test (no sidebar):
  * Header: kicker line, system label, the example's description.
  * Example chips (Mach 3.2 leading edge loaded on the first visit), then the
    "Flight envelope" bar: vehicle category and the main inputs, a summary
    line and the "More inputs" button that opens a window with the other
    inputs, the sensitivity sweep and save / load.
  * Verdict strip, materials table, then the detail tabs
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
from ui.state import BUNDLED_PLACEHOLDER, PRESETS_DIR, bundled_presets  # noqa: E402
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
    metric labels / values."""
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
    """Pick an example chip by its label."""
    at = AppTest.from_file(_APP_PATH, default_timeout=30)
    at.session_state["bundled_example_select"] = display_label
    at.run()
    return at


def _run_custom(**values):
    """Custom envelope with the given input values."""
    at = AppTest.from_file(_APP_PATH, default_timeout=30)
    at.session_state["bundled_example_select"] = BUNDLED_PLACEHOLDER
    for key, value in values.items():
        at.session_state[key] = value
    at.run()
    return at


# ---------------------------------------------------------------------------
# TestEnvelopeBarSmoke — every override renders without exceptions
# ---------------------------------------------------------------------------
class TestEnvelopeBarSmoke(unittest.TestCase):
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

    def test_example_chips_load_sr71_on_first_visit(self):
        at = _run_default()
        chips = at.pills(key="bundled_example_select")
        self.assertEqual(chips.value, "Mach 3.2 leading edge")
        self.assertEqual(_safe_get(at.session_state, "mach"), 3.2)

    def test_example_chips_load_concorde(self):
        at = _run_default()
        at.pills(key="bundled_example_select").set_value("Mach 2 airliner skin").run()
        self.assertEqual(list(at.exception), [])
        self.assertEqual(at.title[0].value, "Mach 2 airliner skin")

    def test_component_location_defaults_to_the_stagnation_point(self):
        at = _run_default()
        control = at.segmented_control(key="component_location")
        self.assertEqual(control.value, "stagnation")
        labels = [m.label for m in at.metric]
        self.assertIn("Stagnation-point temperature", labels)

    def test_switching_to_skin_panel_reruns_the_screen(self):
        at = _run_default()
        at.segmented_control(key="component_location").set_value("panel").run()
        self.assertEqual(list(at.exception), [])
        temperature = next(m for m in at.metric if m.label == "Skin-panel temperature")
        self.assertEqual(temperature.value, "626 K")
        # The leading-edge example screens a stagnation point, so this is an edit.
        self.assertEqual(at.title[0].value, "Mach 3.2 leading edge (edited)")

    def test_load_case_defaults_to_a_strength_limited_panel(self):
        at = _run_default()
        self.assertEqual(at.segmented_control(key="load_case").value, "panel_bending")
        self.assertIn("lightest strength-limited panel first", _page_text(at))

    def test_switching_load_case_reranks_the_screen(self):
        at = _run_default()
        at.segmented_control(key="load_case").set_value("tension").run()
        self.assertEqual(list(at.exception), [])
        self.assertIn("lightest tension member first", _page_text(at))
        self.assertEqual(at.title[0].value, "Mach 3.2 leading edge (edited)")

    def test_custom_then_example_again_reloads_it(self):
        """Picking Custom envelope and then the same example again must
        reload the example, not keep the edited values."""
        at = _run_default()
        at.session_state["design_lifetime_hours"] = 42.0
        at.pills(key="bundled_example_select").set_value(BUNDLED_PLACEHOLDER).run()
        self.assertEqual(_safe_get(at.session_state, "design_lifetime_hours"), 42.0)
        at.pills(key="bundled_example_select").set_value("Mach 3.2 leading edge").run()
        self.assertEqual(_safe_get(at.session_state, "design_lifetime_hours"), 3000.0)

    def test_deselected_chip_means_custom(self):
        """Clicking the selected chip again clears it (value None): that is
        Custom envelope, and the inputs keep their values."""
        at = _run_default()
        at.pills(key="bundled_example_select").set_value(None).run()
        self.assertEqual(list(at.exception), [])
        self.assertEqual(_safe_get(at.session_state, "bundled_example_select"),
                         BUNDLED_PLACEHOLDER)
        self.assertEqual(_safe_get(at.session_state, "mach"), 3.2)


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
        # One component at one flight condition each: the SR-71 cruise
        # (leading edge and skin panel), Concorde's cruise (skin panel)
        # and a student competition rocket (nose cone).
        ("Mach 3.2 leading edge",      25.0, 30600.0, "aircraft"),
        ("Mach 3.2 skin panel",        25.0, 30600.0, "aircraft"),
        ("Mach 2 airliner skin",       18.0, 78000.0, "aircraft"),
        ("Sounding-rocket nose cone",   9.0,    30.0, "general"),
    ]

    def test_examples_are_components_with_their_location(self):
        expected = {
            "Mach 3.2 leading edge": "stagnation",
            "Mach 3.2 skin panel": "panel",
            "Mach 2 airliner skin": "panel",
            "Sounding-rocket nose cone": "stagnation",
        }
        presets = bundled_presets()
        self.assertEqual(set(presets), set(expected))
        for label, location in expected.items():
            self.assertEqual(presets[label].component_location, location, label)

    def test_example_notes_give_the_historical_context(self):
        """The real vehicles used materials MATVEC does not hold; the notes
        say so instead of implying the screen reproduces them."""
        presets = bundled_presets()
        self.assertIn("Ti-13V-11Cr-3Al", presets["Mach 3.2 leading edge"].notes)
        self.assertIn("not in MATVEC's database", presets["Mach 3.2 leading edge"].notes)
        self.assertIn("RR58", presets["Mach 2 airliner skin"].notes)

    def test_default_example_is_the_leading_edge(self):
        at = _run_default()
        self.assertEqual(at.pills(key="bundled_example_select").value,
                         "Mach 3.2 leading edge")
        self.assertIn("Ti-13V-11Cr-3Al", _page_text(at))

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
                # Freshly loaded, the inputs match the file exactly, so the
                # title must not say "(edited)".
                self.assertEqual(at.title[0].value, label)

    def test_system_label_propagates_for_sr71(self):
        """Loading a bundled example sets system_label to the JSON's
        system_label field."""
        at = _run_with_bundled_example("Mach 3.2 leading edge")
        self.assertEqual(
            _safe_get(at.session_state, "system_label"),
            "Mach 3.2 leading edge",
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
# TestPageLayout — no sidebar; header, input bar, verdict, table, tabs
# ---------------------------------------------------------------------------
class TestPageLayout(unittest.TestCase):

    EXPECTED_TAB_LABELS = ["Physics & equations", "Per-zone", "Trade-offs", "Export"]

    def test_detail_tabs_present(self):
        at = _run_default()
        self.assertEqual([t.label for t in at.tabs], self.EXPECTED_TAB_LABELS)

    def test_no_sidebar(self):
        at = _run_default()
        self.assertEqual(len(at.sidebar.number_input), 0)
        self.assertEqual(len(at.sidebar.selectbox), 0)

    def test_bar_inputs_on_main_page(self):
        at = _run_default()
        labels = [n.label for n in at.main.number_input]
        for label in ("Mach", "Altitude (km)", "Mass (kg)", "Nose radius (m)",
                      "Load (g)", "Flight (s)"):
            self.assertIn(label, labels)
        self.assertEqual(
            [s.key for s in at.main.selectbox if s.key == "category_override"],
            ["category_override"])

    def test_header_shows_kicker_title_and_notes(self):
        at = _run_default()
        self.assertEqual(at.title[0].value, "Mach 3.2 leading edge")
        self.assertTrue(any("concept-phase materials screening" in m.value
                            for m in at.markdown))
        self.assertTrue(any("SR-71" in c.value for c in at.caption))

    def test_title_says_edited_once_an_input_changes(self):
        """The title must not claim the example's name for other values."""
        at = _run_default()
        at.number_input(key="mach").set_value(3.0).run()
        self.assertEqual(list(at.exception), [])
        self.assertEqual(at.title[0].value, "Mach 3.2 leading edge (edited)")
        at.number_input(key="mach").set_value(3.2).run()
        self.assertEqual(at.title[0].value, "Mach 3.2 leading edge")

    def test_custom_chip_drops_the_example_name(self):
        at = _run_default()
        at.pills(key="bundled_example_select").set_value(BUNDLED_PLACEHOLDER).run()
        self.assertEqual(list(at.exception), [])
        self.assertEqual(at.title[0].value, "Custom envelope")
        at.pills(key="bundled_example_select").set_value("Mach 2 airliner skin").run()
        self.assertEqual(at.title[0].value, "Mach 2 airliner skin")

    def test_no_material_survives_message(self):
        """A turbine hot section at 2,500 K leaves no viable or marginal
        material, and the page says so."""
        at = _run_custom(category_override="turbine", hot_section_temp_K=2500.0)
        self.assertEqual(list(at.exception), [])
        self.assertTrue(any("No material survives this envelope" in e.value
                            for e in at.error))

    def test_kmh_mode_shows_speed_box(self):
        """Speed in km/h: the bar shows a Speed box, the summary line
        the Mach it converts to, and the results use that Mach."""
        at = _run_custom(vel_mode="km/h", speed_kmh=3438.0, alt_km=25.0)
        self.assertEqual(list(at.exception), [])
        labels = [n.label for n in at.main.number_input]
        self.assertIn("Speed (km/h)", labels)
        self.assertNotIn("Mach", labels)
        self.assertIn("= Mach 3.2", _page_text(at))
        temperature = next(m for m in at.metric
                           if m.label == "Stagnation-point temperature")
        self.assertEqual(temperature.value, "676 K")  # as SR-71 at Mach 3.2

    def test_switching_speed_unit_keeps_the_speed(self):
        """Mach 3.20 shown in km/h is 3,438 km/h, not a default value, and
        switching back gives Mach 3.20 again; the results do not change."""
        at = _run_default()
        at.button(key="open_more_inputs").click().run()
        at.radio(key="vel_mode").set_value("km/h").run()
        at.button(key="apply_more_inputs").click().run()
        self.assertEqual(list(at.exception), [])
        self.assertEqual(round(_safe_get(at.session_state, "speed_kmh")), 3438)
        self.assertIn("= Mach 3.20", _page_text(at))
        self.assertEqual(at.title[0].value, "Mach 3.2 leading edge")  # not "(edited)"
        temperature = next(m for m in at.metric
                           if m.label == "Stagnation-point temperature")
        self.assertEqual(temperature.value, "676 K")
        at.button(key="open_more_inputs").click().run()
        at.radio(key="vel_mode").set_value("Mach").run()
        at.button(key="apply_more_inputs").click().run()
        self.assertAlmostEqual(_safe_get(at.session_state, "mach"), 3.2, places=6)
        # The browser shows the value sent with the box; without one it
        # shows the minimum, 0.05, while the results still use 3.2.
        box = at.number_input(key="mach").proto
        self.assertTrue(box.set_value)
        self.assertAlmostEqual(box.value, 3.2, places=6)

    def test_auto_category_uses_the_speed_in_kmh_mode(self):
        """Auto guesses the category from the Mach the km/h speed gives:
        7,277 km/h at 30 km is Mach 6.7 (X-15), a hypersonic aircraft."""
        at = _run_custom(vel_mode="km/h", speed_kmh=7277.0, alt_km=30.0,
                         mass_kg=15000.0, category_override="__auto__")
        self.assertEqual(list(at.exception), [])
        self.assertIn("Hypersonic aircraft mode", _page_text(at))

    def test_turbine_shows_hot_section_input(self):
        at = _run_custom(category_override="turbine")
        at.number_input(key="hot_section_temp_K").set_value(1450.0).run()
        self.assertEqual(list(at.exception), [])
        labels = [n.label for n in at.main.number_input]
        self.assertIn("Hot-section temp (K)", labels)
        temperature = next(m for m in at.metric
                           if m.label == "Hot-section metal temperature")
        self.assertEqual(temperature.value, "1450 K")

    def test_popup_value_survives_closing(self):
        """Streamlit forgets a widget's value on a run that does not draw
        it; the window's values must survive while it is closed."""
        at = _run_default()
        at.button(key="open_more_inputs").click().run()
        at.number_input(key="design_lifetime_hours").set_value(5000.0).run()
        at.run()
        at.run()
        self.assertEqual(_safe_get(at.session_state, "design_lifetime_hours"), 5000.0)
        self.assertIn("Design lifetime 5,000 h",
                      "\n".join(el.value for el in at.info))

    def test_json_loaded_in_window_applies_once(self):
        """A file loaded in the window sets the inputs once; later edits
        are not overwritten by the same file on the next run."""
        at = _run_default()
        at.button(key="open_more_inputs").click().run()
        concorde = (PRESETS_DIR / "mach_2_airliner_skin.json").read_bytes()
        at.file_uploader(key="session_json_upload").upload(
            "mach_2_airliner_skin.json", concorde, "application/json").run()
        self.assertEqual(list(at.exception), [])
        self.assertEqual(_safe_get(at.session_state, "mass_kg"), 78000.0)
        self.assertEqual(_safe_get(at.session_state, "bundled_example_select"),
                         BUNDLED_PLACEHOLDER)
        self.assertEqual(at.title[0].value, "Mach 2 airliner skin")
        at.number_input(key="mass_kg").set_value(70000.0).run()
        at.run()
        self.assertEqual(_safe_get(at.session_state, "mass_kg"), 70000.0)

    def test_json_with_a_skin_panel_sets_the_location(self):
        import dataclasses
        from core.session import session_to_json
        at = _run_default()
        at.button(key="open_more_inputs").click().run()
        concorde = json_to_session((PRESETS_DIR / "mach_2_airliner_skin.json").read_text(encoding="utf-8"))
        panel = session_to_json(dataclasses.replace(concorde, component_location="panel"))
        at.file_uploader(key="session_json_upload").upload(
            "panel.json", panel.encode("utf-8"), "application/json").run()
        self.assertEqual(list(at.exception), [])
        self.assertEqual(at.segmented_control(key="component_location").value, "panel")
        self.assertIn("Skin-panel temperature", [m.label for m in at.metric])

    def test_json_with_a_load_case_sets_the_control(self):
        import dataclasses
        from core.session import session_to_json
        at = _run_default()
        at.button(key="open_more_inputs").click().run()
        concorde = json_to_session((PRESETS_DIR / "mach_2_airliner_skin.json").read_text(encoding="utf-8"))
        tension = session_to_json(dataclasses.replace(concorde, load_case="tension"))
        at.file_uploader(key="session_json_upload").upload(
            "tension.json", tension.encode("utf-8"), "application/json").run()
        self.assertEqual(list(at.exception), [])
        self.assertEqual(at.segmented_control(key="load_case").value, "tension")

    def test_own_numbers_in_the_window_change_the_screen(self):
        at = _run_default()
        at.button(key="open_more_inputs").click().run()
        at.checkbox(key="use_own_temp").check().run()
        at.number_input(key="own_temp_K").set_value(500.0).run()
        at.checkbox(key="use_own_stress").check().run()
        at.number_input(key="design_stress_MPa").set_value(220.0).run()
        at.button(key="apply_more_inputs").click().run()
        self.assertEqual(list(at.exception), [])
        temperature = next(m for m in at.metric if m.label == "Operating temperature")
        self.assertEqual(temperature.value, "500 K")
        self.assertIn("Design stress (your input)", [m.label for m in at.metric])
        self.assertEqual(at.title[0].value, "Mach 3.2 leading edge (edited)")
        self.assertIn("your T 500 K", _page_text(at))
        # Per-zone estimates are skipped, with the reason.
        self.assertTrue(any("Per-zone estimates are not computed" in el.value
                            for el in at.info))

    def test_skin_panel_skips_per_zone_estimates(self):
        at = _run_default()
        at.segmented_control(key="component_location").set_value("panel").run()
        self.assertTrue(any("not computed for a skin panel" in el.value
                            for el in at.info))

    def test_no_sliders_in_window(self):
        at = _run_default()
        at.button(key="open_more_inputs").click().run()
        self.assertEqual(list(at.exception), [])
        self.assertEqual(len(at.slider), 0)
        self.assertEqual(at.selectbox(key="sens_n_samples").options,
                         [str(n) for n in range(3, 22, 2)])

    def test_verdict_strip_metrics(self):
        labels = [m.label for m in _run_default().metric]
        for label in ("Stagnation-point temperature", "Viable materials",
                      "Main reason for rejection"):
            self.assertIn(label, labels)

    def test_turbine_verdict_shows_hot_section_input(self):
        labels = [m.label for m in _run_with_category_override("turbine").metric]
        self.assertIn("Hot-section metal temperature", labels)
        self.assertNotIn("Stagnation-point temperature", labels)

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

    def test_tradeoffs_shown_as_a_table(self):
        at = _run_default()
        tables = [d.value for d in at.dataframe]
        self.assertTrue(any("Instead of" in df.columns for df in tables))
        self.assertFalse(any(m.value.startswith("- Choosing") for m in at.markdown))

    def test_sensitivity_margin_label(self):
        """The sweep's headline figure says what it is: the smaller of the
        two margins (core/sensitivity.py _candidate_min_margin)."""
        at = AppTest.from_file(_APP_PATH, default_timeout=60)
        at.session_state["run_sensitivity"] = True
        at.session_state["sens_n_samples"] = 3
        at.run()
        self.assertEqual(list(at.exception), [])
        # The headline is for the first-ranked material of the default
        # example (the Mach 3.2 leading edge).
        from core.api import run_session
        sr71 = json_to_session((PRESETS_DIR / "mach_3_2_leading_edge.json").read_text(encoding="utf-8"))
        first = run_session(sr71, compile_pdf=False).match.viable[0].material.name
        self.assertIn(f"Smallest margin, {first}", [m.label for m in at.metric])
        self.assertTrue(any(
            "Smaller of thermal margin ÷ wall temperature and strength margin"
            in c.value for c in at.caption))

    def test_pareto_caption_says_what_is_compared(self):
        """The front compares viable and marginal materials at the nominal
        wall temperature, so for the SR-71 Ti-6Al-4V (marginal) beats both
        viable titanium alloys. The caption has to say so."""
        captions = [c.value for c in _run_default().caption]
        self.assertTrue(any(
            "Viable and marginal materials, compared at the nominal wall "
            "temperature" in c for c in captions))

    def test_tradeoffs_tab_has_property_cross_check(self):
        at = _run_default()
        labels = [e.label for e in at.expander]
        self.assertIn("Cross-check: nearest materials by properties", labels)

    def test_export_buttons_have_plain_labels(self):
        labels = [b.label for b in _run_default().button]
        self.assertIn("Build PDF report", labels)
        self.assertIn("Build LaTeX source", labels)

    def test_export_tab_offers_the_verification_matrix(self):
        at = _run_default()
        buttons = at.get("download_button")
        labels = [b.proto.label for b in buttons]
        self.assertIn("Download verification matrix (CSV)", labels)
        self.assertIn("One row per material and requirement", _page_text(at))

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

        at = _run_with_bundled_example("Mach 3.2 leading edge")
        self.assertEqual(list(at.exception), [])
        text = _page_text(at)
        for zone in CATEGORY_ZONES["aircraft"]:
            self.assertIn(zone.name, text)

    def test_per_zone_metrics_are_labelled_local(self):
        at = _run_with_bundled_example("Mach 3.2 leading edge")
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
        at = _run_with_bundled_example("Mach 2 airliner skin")
        self.assertEqual(list(at.exception), [])
        self.assertIn("Lifecycle screening active", self._info(at))
        self.assertIn("Creep", at.dataframe[0].value.columns)

    def test_collegiate_sounding_rocket_does_not_show_creep_banner(self):
        at = _run_with_bundled_example("Sounding-rocket nose cone")
        self.assertEqual(list(at.exception), [])
        self.assertNotIn("Lifecycle screening active", self._info(at))

    def test_collegiate_sounding_rocket_shows_transient_banner(self):
        at = _run_with_bundled_example("Sounding-rocket nose cone")
        self.assertEqual(list(at.exception), [])
        self.assertIn("Transient screening active", self._info(at))
        self.assertIn("Soak (K)", at.dataframe[0].value.columns)

    def test_concorde_does_not_show_transient_banner(self):
        at = _run_with_bundled_example("Mach 2 airliner skin")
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
    step to the very TOP of the input code (before any widget renders)
    so the values land directly into ``session_state`` without
    bouncing through ``_pending_session_values``.
    """

    def test_sr71_lifetime_and_thickness_stage_without_reload(self):
        # Simulate the dropdown-pick selecting SR-71 by pre-seeding
        # the example picker's session key. The top-of-run stager
        # should observe the choice, find the matching JSON, and
        # write design_lifetime_hours + panel_thickness_mm directly.
        at = AppTest.from_file(_APP_PATH, default_timeout=60)
        at.session_state["bundled_example_select"] = "Mach 3.2 leading edge"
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
        widget edits would be clobbered on the next rerun."""
        at = AppTest.from_file(_APP_PATH, default_timeout=60)
        at.session_state["bundled_example_select"] = "Mach 3.2 leading edge"
        at.session_state["_last_bundled_loaded"] = "Mach 3.2 leading edge"
        # Simulate the user having edited the lifetime AFTER the
        # preset loaded; the gate should preserve their edit.
        at.session_state["design_lifetime_hours"] = 42.0
        at.run()
        self.assertEqual(
            _safe_get(at.session_state, "design_lifetime_hours"),
            42.0,
            "Stager must respect _last_bundled_loaded gate so manual "
            "edits to design_lifetime_hours survive a rerun.",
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
