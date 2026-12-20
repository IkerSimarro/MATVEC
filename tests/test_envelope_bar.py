"""The envelope bar's summary line and the More inputs window (ui/envelope_bar.py).

The summary line is a pure function of the input values, so it is tested
directly; the window's contents are checked through AppTest.
"""

import unittest
from pathlib import Path

from streamlit.testing.v1 import AppTest

from ui.envelope_bar import POPUP_KEYS, popup_summary, sync_hidden_speed

_APP_PATH = str(Path(__file__).resolve().parent.parent / "app.py")

# The SR-71 example as it sits in session state after loading.
_SR71 = {
    "vel_mode": "Mach", "mach": 3.2, "speed_kmh": 1944.0, "alt_km": 25.0,
    "epsilon": 0.85, "char_len": 32.7, "design_lifetime_hours": 3000.0,
    "panel_thickness_mm": 1.5, "cost_ceiling_usd": 1_000_000.0,
    "run_sensitivity": False,
}


class TestPopupSummary(unittest.TestCase):
    """The line under the bar shows every value set in the window."""

    def test_popup_summary_mach_mode(self):
        self.assertEqual(
            popup_summary(_SR71),
            "= 3,438 km/h · ε 0.85 · L 32.7 m · life 3,000 h · panel 1.5 mm "
            "· budget $1,000,000 · sensitivity off")

    def test_popup_summary_kmh_mode(self):
        state = _SR71 | {"vel_mode": "km/h", "speed_kmh": 3438.0}
        self.assertTrue(popup_summary(state).startswith("= Mach 3.20 · "))

    def test_popup_summary_shows_own_numbers_when_used(self):
        state = _SR71 | {"use_own_temp": True, "own_temp_K": 500.0,
                         "own_temp_band_pct": 5.0, "use_own_stress": True,
                         "design_stress_MPa": 220.0, "factor_of_safety": 1.25}
        line = popup_summary(state)
        self.assertIn("your T 500 K ±5 %", line)
        self.assertIn("your σ 220 MPa × 1.25", line)

    def test_popup_summary_hides_unused_own_numbers(self):
        line = popup_summary(_SR71 | {"use_own_temp": False, "own_temp_K": 500.0})
        self.assertNotIn("your T", line)

    def test_popup_summary_says_when_sensitivity_is_on(self):
        self.assertTrue(
            popup_summary(_SR71 | {"run_sensitivity": True}).endswith("sensitivity on"))


class TestSyncHiddenSpeed(unittest.TestCase):
    """The speed box that is not shown follows the one that is."""

    def test_mach_mode_updates_kmh(self):
        state = dict(_SR71)
        sync_hidden_speed(state)
        self.assertEqual(round(state["speed_kmh"]), 3438)
        self.assertEqual(state["mach"], 3.2)

    def test_kmh_mode_updates_mach(self):
        state = _SR71 | {"vel_mode": "km/h", "speed_kmh": 3437.6}
        sync_hidden_speed(state)
        self.assertAlmostEqual(state["mach"], 3.2, places=2)
        self.assertEqual(state["speed_kmh"], 3437.6)

    def test_values_stay_inside_the_other_box_range(self):
        # Mach 25 at sea level is 30,600 km/h, above the 30,000 km/h box.
        state = {"vel_mode": "Mach", "mach": 25.0, "alt_km": 0.0}
        sync_hidden_speed(state)
        self.assertEqual(state["speed_kmh"], 30_000.0)
        # 30,000 km/h at 86 km is about Mach 30, above the Mach 25 box.
        state = {"vel_mode": "km/h", "speed_kmh": 30_000.0, "alt_km": 86.0}
        sync_hidden_speed(state)
        self.assertEqual(state["mach"], 25.0)


def _input_keys(at) -> set[str]:
    keys = set()
    for kind in ("number_input", "selectbox", "checkbox", "radio"):
        keys |= {w.key for w in getattr(at, kind) if w.key}
    return keys


class TestPopupKeys(unittest.TestCase):

    def test_popup_keys_cover_every_window_input(self):
        """POPUP_KEYS are kept while the window is closed, so it must list
        every input the window draws, and nothing else."""
        at = AppTest.from_file(_APP_PATH, default_timeout=30)
        at.run()
        before = _input_keys(at)
        at.button(key="open_more_inputs").click().run()
        in_window = _input_keys(at) - before
        self.assertEqual(set(POPUP_KEYS), in_window)


if __name__ == "__main__":
    unittest.main()
