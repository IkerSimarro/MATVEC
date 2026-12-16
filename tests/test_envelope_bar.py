"""The envelope bar's summary line and the More inputs window (ui/envelope_bar.py).

The summary line is a pure function of the input values, so it is tested
directly; the window's contents are checked through AppTest.
"""

import os
import unittest
from pathlib import Path

os.environ.setdefault("STREAMLIT_SERVER_HEADLESS", "true")
os.environ.setdefault("STREAMLIT_BROWSER_GATHER_USAGE_STATS", "false")

from streamlit.testing.v1 import AppTest  # noqa: E402

from ui.envelope_bar import POPUP_KEYS, popup_summary  # noqa: E402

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

    def test_popup_summary_says_when_sensitivity_is_on(self):
        self.assertTrue(
            popup_summary(_SR71 | {"run_sensitivity": True}).endswith("sensitivity on"))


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
