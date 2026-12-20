"""Tests for the text the verdict strip shows (ui/summary.py).

The helpers are pure functions of the engine results, so they run on
real envelopes without Streamlit.
"""

import unittest

from core.api import run_session
from core.session import SessionSchema

from ui.materials_table import failure_counts
from ui.physics_panel import location_caption
from ui.summary import (
    main_failure,
    top_candidate_sentence,
    wall_temperature_summary,
)


def _sr71(**overrides):
    return run_session(SessionSchema(**{**dict(
        mach=3.2, alt_km=25.0, mass_kg=30600.0, R_n_m=0.15, g_load=2.5,
        char_len_m=32.7, flight_duration_s=5400.0, wall_emissivity=0.85,
        design_lifetime_hours=3000.0, panel_thickness_m=0.0015,
        vehicle_category="aircraft", system_label="SR-71 Blackbird",
    ), **overrides}), compile_pdf=False)


def _x15(**overrides):
    return run_session(SessionSchema(**{**dict(
        mach=6.7, alt_km=31.0, mass_kg=15000.0, R_n_m=0.05, g_load=3.0,
        char_len_m=15.0, flight_duration_s=600.0, wall_emissivity=0.85,
        vehicle_category="hypersonic_aircraft", system_label="X-15",
    ), **overrides}), compile_pdf=False)


def _turbine():
    return run_session(SessionSchema(
        mach=0.5, alt_km=0.0, mass_kg=0.5, R_n_m=0.005, g_load=1.0,
        char_len_m=0.1, flight_duration_s=3600.0, wall_emissivity=0.85,
        vehicle_category="turbine", system_label="Turbine blade",
        options={"hot_section_temp_K": 1400.0},
    ), compile_pdf=False)


class TestWallTemperatureSummary(unittest.TestCase):

    def test_recovery_model_below_mach_5(self):
        # Default location: a stagnation point reaches the total temperature.
        label, value, note = wall_temperature_summary(_sr71().physics)
        self.assertEqual(label, "Stagnation-point temperature")
        self.assertEqual(value, "676 K")
        self.assertIn("574–777 K", note)
        self.assertIn("recovery factor 1.00", note)

    def test_skin_panel_below_mach_5(self):
        physics = _sr71(component_location="panel").physics
        label, value, note = wall_temperature_summary(physics)
        self.assertEqual(label, "Skin-panel temperature")
        self.assertEqual(value, "626 K")
        self.assertIn("recovery factor 0.89", note)

    def test_skin_panel_from_mach_5_says_it_uses_the_stagnation_value(self):
        physics = _x15(component_location="panel").physics
        label, _, note = wall_temperature_summary(physics)
        self.assertEqual(label, "Skin-panel temperature")
        self.assertIn("stagnation-point value", note)

    def test_sutton_graves_from_mach_5(self):
        th = _x15().physics.thermal
        _, value, note = wall_temperature_summary(_x15().physics)
        self.assertEqual(value, f"{th.T_wall_K:.0f} K")
        self.assertIn("Sutton–Graves", note)

    def test_own_temperature_is_labelled_as_an_input(self):
        label, value, note = wall_temperature_summary(
            _sr71(operating_temp_K=500.0, operating_temp_band_pct=5.0).physics)
        self.assertEqual(label, "Operating temperature")
        self.assertEqual(value, "500 K")
        self.assertIn("Your input", note)
        self.assertIn("475–525 K", note)

    def test_turbine_shows_the_input_not_aero_heating(self):
        label, value, note = wall_temperature_summary(_turbine().physics)
        self.assertEqual(label, "Hot-section metal temperature")
        self.assertEqual(value, "1400 K")
        self.assertIn("input", note)


class TestLocationCaption(unittest.TestCase):

    def test_stagnation_point_says_panels_run_cooler(self):
        text = location_caption(_sr71().physics.thermal)
        self.assertIn("stagnation-point value", text)
        self.assertIn("skin panel", text)

    def test_panel_names_the_hotter_leading_edge(self):
        text = location_caption(_sr71(component_location="panel").physics.thermal)
        self.assertIn("skin-panel value", text)
        self.assertIn("676 K", text)   # the stagnation temperature

    def test_panel_from_mach_5_is_flagged_conservative(self):
        text = location_caption(_x15(component_location="panel").physics.thermal)
        self.assertIn("conservative", text)

    def test_own_temperature_caption(self):
        text = location_caption(_sr71(operating_temp_K=500.0).physics.thermal)
        self.assertIn("your own", text)

    def test_no_caption_for_turbine(self):
        self.assertIsNone(location_caption(_turbine().physics.thermal))


class TestMainFailure(unittest.TestCase):

    def test_sr71_main_failure_is_thermal(self):
        r = _sr71().match
        name, count = main_failure(r)
        self.assertEqual(name, "thermal")
        self.assertEqual(count, failure_counts(r)["thermal"])

    def test_no_failures_returns_none(self):
        r = _sr71().match
        r.not_viable = []
        self.assertIsNone(main_failure(r))


class TestTopCandidateSentence(unittest.TestCase):

    def test_sr71_names_first_ranked_material_and_its_margin(self):
        r = _sr71().match
        first = r.viable[0]
        text = top_candidate_sentence(r, "aircraft")
        self.assertIn(first.material.name, text)
        self.assertIn("lightest strength-limited panel first", text)
        self.assertIn(f"{first.thermal_margin_K:+.0f} K", text)

    def test_none_when_nothing_viable_or_marginal(self):
        r = _sr71().match
        r.viable, r.marginal = [], []
        self.assertIsNone(top_candidate_sentence(r, "aircraft"))


if __name__ == "__main__":
    unittest.main()
