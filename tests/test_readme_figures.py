"""Pin the numbers the README figure and worked example are built from.

``scripts/make_readme_figures.py`` turns the validation run into the
README's validation plot and prints the worked example (the Mach 3.2
leading edge against the skin panel). These tests check that the
plotted data says the same thing as VALIDATION.md and that the README
quotes the worked example's numbers, so neither can drift.
"""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

_PROJECT_ROOT = Path(__file__).resolve().parent.parent
_SCRIPTS_DIR = _PROJECT_ROOT / "scripts"
for _p in (_PROJECT_ROOT, _SCRIPTS_DIR):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from make_readme_figures import (  # noqa: E402
    plot_validation,
    status_label,
    validation_points,
    worked_example,
)
from run_validation import VALIDATION_CASES  # noqa: E402


class TestValidationPoints(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.points = validation_points()
        cls.by_vehicle = {p.vehicle: p for p in cls.points}

    def test_one_point_per_validation_case_in_order(self):
        self.assertEqual(
            [p.vehicle for p in self.points],
            [c.vehicle for c in VALIDATION_CASES],
        )

    def test_sr71_point_is_a_direct_viable_titanium_match(self):
        p = self.by_vehicle["SR-71 Blackbird"]
        self.assertEqual(p.material, "Ti-5Al-2.5Sn")
        self.assertEqual(p.status, "viable")
        self.assertFalse(p.as_substructure)
        # Skin panel at Mach 3.2, 25 km: recovery factor 0.89 -> 626 K
        self.assertAlmostEqual(p.T_wall_K, 625.7, delta=0.5)
        self.assertGreater(p.ceiling_K, p.T_wall_max_K)

    def test_x15_point_is_flagged_as_substructure(self):
        # Inconel X-750 only passes under an assumed ablator at 400 K;
        # its own ceiling is below the computed wall temperature, and the
        # figure must show that rather than hide it.
        p = self.by_vehicle["X-15"]
        self.assertEqual(p.material, "Inconel X-750")
        self.assertTrue(p.as_substructure)
        self.assertLess(p.ceiling_K, p.T_wall_K)

    def test_concorde_point_is_marginal(self):
        p = self.by_vehicle["Concorde"]
        self.assertEqual(p.status, "marginal")
        self.assertGreater(p.ceiling_K, p.T_wall_K)
        self.assertLess(p.ceiling_K, p.T_wall_max_K)

    def test_cfm56_point_is_the_nearest_miss(self):
        p = self.by_vehicle["CFM56-class HPT blade"]
        self.assertEqual(p.status, "miss")
        self.assertEqual(p.material, "CMSX-4")
        self.assertLess(p.ceiling_K, p.T_wall_K)

    def test_shuttle_label_says_its_limit_is_inside_the_band(self):
        # RCC counts as a strong match (positive margin at the nominal
        # wall temperature) but its limit is below the worst case; the
        # figure's label must not present it as a clean pass.
        _, text, _ = status_label(self.by_vehicle["Space Shuttle Orbiter"])
        self.assertIn("inside band", text)

    def test_sr71_label_is_a_clean_match(self):
        _, text, _ = status_label(self.by_vehicle["SR-71 Blackbird"])
        self.assertNotIn("inside band", text)


class TestValidationPlot(unittest.TestCase):

    def test_plot_writes_a_png(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "validation.png"
            plot_validation(validation_points(), out)
            self.assertTrue(out.exists())
            self.assertEqual(out.read_bytes()[:8], b"\x89PNG\r\n\x1a\n")


class TestWorkedExample(unittest.TestCase):
    """Same aircraft and flight condition, two locations on it."""

    @classmethod
    def setUpClass(cls):
        cls.text = worked_example()
        cls.leading_edge, cls.skin_panel = cls.text.split("\n\n")

    def test_location_sets_the_temperature(self):
        self.assertRegex(self.leading_edge, r"T_wall nominal\s+675\.6 K")
        self.assertRegex(self.leading_edge, r"T_wall band\s+574\.3 \.\. 776\.9 K")
        self.assertRegex(self.skin_panel, r"T_wall nominal\s+625\.7 K")
        self.assertRegex(self.skin_panel, r"T_wall band\s+531\.8 \.\. 719\.5 K")

    def test_leading_edge_passes_one_titanium_alloy(self):
        self.assertIn("viable: 1, marginal: 6", self.leading_edge)
        self.assertRegex(self.leading_edge, r"Ti-6Al-2Sn-4Zr-2Mo\s.*1\.00\s+viable")
        # 755 K clears the nominal 676 K but not the 777 K worst case.
        self.assertRegex(self.leading_edge, r"Ti-5Al-2\.5Sn\s.*marginal \(thermal marginal\)")

    def test_skin_panel_passes_two_ranked_by_mass(self):
        self.assertIn("viable: 2, marginal: 5", self.skin_panel)
        self.assertRegex(self.skin_panel, r"Ti-6Al-2Sn-4Zr-2Mo\s.*1\.00\s+viable")
        self.assertRegex(self.skin_panel, r"Ti-5Al-2\.5Sn\s.*1\.09\s+viable")

    def test_ti64_and_2024_fail_at_both_locations(self):
        for block in (self.leading_edge, self.skin_panel):
            self.assertRegex(block, r"Ti-6Al-4V\s.*not_viable \(thermal fail\)")
            self.assertRegex(block, r"2024-T3\s.*not_viable \(thermal fail\)")


class TestReadme(unittest.TestCase):
    """The README quotes the worked example and makes no vehicle score."""

    @classmethod
    def setUpClass(cls):
        cls.readme = (_PROJECT_ROOT / "README.md").read_text(encoding="utf-8")

    def test_quotes_the_worked_example(self):
        for number in ("676 K", "777 K", "626 K", "720 K", "1.09"):
            self.assertIn(number, self.readme)

    def test_no_historical_score(self):
        self.assertNotIn("4 of 6", self.readme)
        self.assertNotIn("strong matches", self.readme)


if __name__ == "__main__":
    unittest.main()
