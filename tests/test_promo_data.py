"""The promo video states numbers from scripts/promo/video_data.py; these
tests pin the ones its scenes put into words."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

_PROMO = Path(__file__).resolve().parent.parent / "scripts" / "promo"
if str(_PROMO) not in sys.path:
    sys.path.insert(0, str(_PROMO))

from video_data import STEPS, concorde_temperatures, funnel_step, load  # noqa: E402

from core.api import run_session  # noqa: E402


class TestPromoData(unittest.TestCase):

    def test_concorde_temperatures_match_validation(self):
        # VALIDATION.md section 1: nose 397.0 K, skin panel 377.1 K.
        self.assertEqual(concorde_temperatures(), {"stagnation": 397, "panel": 377})

    def test_leading_edge_funnel_accounts_for_every_material(self):
        result = run_session(load("mach_3_2_leading_edge.json"), compile_pdf=False)
        match = result.match
        steps = [funnel_step(c) for c in match.viable + match.marginal + match.not_viable]
        self.assertTrue(set(steps) <= set(STEPS))
        self.assertEqual(len(steps) + len(match.regime_rejected), 97)
        self.assertEqual(steps.count("viable"), 1)

    def test_skin_panel_passes_two(self):
        result = run_session(load("mach_3_2_skin_panel.json"), compile_pdf=False)
        self.assertEqual(len(result.match.viable), 2)


if __name__ == "__main__":
    unittest.main()
