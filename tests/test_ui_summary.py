"""Tests for the text the verdict strip shows (ui/summary.py).

The helpers are pure functions of the engine results, so they run on
real envelopes without Streamlit.
"""

import unittest

from core.api import run_session
from core.session import SessionSchema

from ui.materials_table import failure_counts
from ui.summary import (
    envelope_caption,
    main_failure,
    top_candidate_sentence,
    wall_temperature_summary,
)


def _sr71():
    return run_session(SessionSchema(
        mach=3.2, alt_km=25.0, mass_kg=30600.0, R_n_m=0.15, g_load=2.5,
        char_len_m=32.7, flight_duration_s=5400.0, wall_emissivity=0.85,
        design_lifetime_hours=3000.0, panel_thickness_m=0.0015,
        vehicle_category="aircraft", system_label="SR-71 Blackbird",
    ), compile_pdf=False)


def _x15():
    return run_session(SessionSchema(
        mach=6.7, alt_km=31.0, mass_kg=15000.0, R_n_m=0.05, g_load=3.0,
        char_len_m=15.0, flight_duration_s=600.0, wall_emissivity=0.85,
        vehicle_category="hypersonic_aircraft", system_label="X-15",
    ), compile_pdf=False)


def _turbine():
    return run_session(SessionSchema(
        mach=0.5, alt_km=0.0, mass_kg=0.5, R_n_m=0.005, g_load=1.0,
        char_len_m=0.1, flight_duration_s=3600.0, wall_emissivity=0.85,
        vehicle_category="turbine", system_label="Turbine blade",
        options={"hot_section_temp_K": 1400.0},
    ), compile_pdf=False)


class TestEnvelopeCaption(unittest.TestCase):

    def test_sr71_caption_lists_inputs_category_and_regime(self):
        r = _sr71()
        text = envelope_caption(r.physics, "aircraft")
        for part in ("Mach 3.20", "25.0 km", "30,600 kg", "2.5 g",
                     "5,400 s", "Aircraft / airframe", "supersonic"):
            self.assertIn(part, text)


class TestWallTemperatureSummary(unittest.TestCase):

    def test_recovery_model_below_mach_5(self):
        label, value, note = wall_temperature_summary(_sr71().physics)
        self.assertEqual(label, "Nose / leading-edge temperature")
        self.assertEqual(value, "607 K")
        self.assertIn("516–699 K", note)
        self.assertIn("recovery temperature", note)

    def test_sutton_graves_from_mach_5(self):
        th = _x15().physics.thermal
        _, value, note = wall_temperature_summary(_x15().physics)
        self.assertEqual(value, f"{th.T_wall_K:.0f} K")
        self.assertIn("Sutton–Graves", note)

    def test_turbine_shows_the_input_not_aero_heating(self):
        label, value, note = wall_temperature_summary(_turbine().physics)
        self.assertEqual(label, "Hot-section metal temperature")
        self.assertEqual(value, "1400 K")
        self.assertIn("input", note)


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
        self.assertIn("lightest first", text)
        self.assertIn(f"{first.thermal_margin_K:+.0f} K", text)

    def test_none_when_nothing_viable_or_marginal(self):
        r = _sr71().match
        r.viable, r.marginal = [], []
        self.assertIsNone(top_candidate_sentence(r, "aircraft"))


if __name__ == "__main__":
    unittest.main()
