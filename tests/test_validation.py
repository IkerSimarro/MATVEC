"""Pin the historical-match results from VALIDATION.md so future
matching-engine tweaks cannot silently break the credibility document.

Each test reuses the corresponding ``ValidationCase`` from
``scripts/run_validation.py`` and asserts that one of the
``expected_materials`` appears as a *strong* match (viable list, OR
tps_coatings bucket with positive thermal margin) for vehicles that
historically used TPS, OR in the viable / marginal list otherwise.

The bar is deliberately tolerant — we are pinning that the right
material *family* survives at the right envelope, not that ranking
order or score values are stable. If a future change to the matching
engine moves a hit from "viable" to "marginal" we want the test to
pass; if a change makes the historical material disappear from all
three buckets we want the test to fail loudly.
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

_PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

# Make the script-side VALIDATION_CASES importable without putting
# scripts/ on the package path. The script is self-contained and re-
# importing it just runs its module body once (no side effects beyond
# defining VALIDATION_CASES + helpers).
_SCRIPTS_DIR = _PROJECT_ROOT / "scripts"
if str(_SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(_SCRIPTS_DIR))

from run_validation import VALIDATION_CASES, evaluate_case, render_table  # noqa: E402


class TestHistoricalValidation(unittest.TestCase):
    """One test per validation case; the test name embeds the vehicle
    so a failure in CI points at exactly which historical match broke."""

    def _assert_strong_match(self, case_index: int) -> None:
        case = VALIDATION_CASES[case_index]
        result = evaluate_case(case)
        # "viable" and "tps" both count as strong; "marginal" counts as
        # acceptable for vehicles where the DB lacks the actual grade
        # (Concorde / Al 2618). None counts as a regression.
        self.assertIsNotNone(
            result.matched_material,
            f"{case.vehicle}: no expected material from {case.expected_materials} "
            f"appeared in viable, tps_coatings (T_marg>0), or marginal. "
            f"Top-5 viable was: {result.top_5_viable}",
        )

    def test_sr71_titanium(self):
        # SR-71: viable hit on a Ti-6Al-4V family member.
        self._assert_strong_match(0)

    def test_x15_inconel(self):
        # X-15: viable hit on the Inconel family.
        self._assert_strong_match(1)

    def test_concorde_2xxx_aluminum(self):
        # Concorde: marginal-list hit on a 2xxx aluminum analogue
        # (Al 2618 itself is not in the DB).
        self._assert_strong_match(2)

    def test_apollo_ablator(self):
        # Apollo CM: TPS-bucket hit with positive thermal margin on
        # AVCOAT / PICA / Carbon phenolic.
        self._assert_strong_match(3)

    def test_shuttle_tps(self):
        # Shuttle Orbiter: TPS-bucket hit with positive margin on RCC,
        # LI-900, AETB-8, or PICA.
        self._assert_strong_match(4)

    def test_cfm56_is_an_honest_miss(self):
        # CFM56-class HPT blade: MATVEC does NOT reproduce the historical
        # choice. CMSX-4's 1255 K database ceiling is below the 1400 K
        # metal temperature, and MATVEC does not model film cooling or
        # thermal-barrier coatings. The report must say which check
        # rejected the historical alloy instead of hiding the miss.
        result = evaluate_case(VALIDATION_CASES[5])
        self.assertIsNone(result.matched_material)
        self.assertEqual(result.nearest_miss, "CMSX-4")
        self.assertIn("thermal", result.nearest_miss_failed_checks)


class TestMatchProvenance(unittest.TestCase):
    """A match that only exists because a metal was re-checked as the
    substructure under an ablative layer (at an assumed 400 K soak) is a
    much weaker result than a direct pass. The report must say which."""

    def test_x15_match_is_reported_as_substructure(self):
        result = evaluate_case(VALIDATION_CASES[1])
        self.assertEqual(result.matched_mode, "substrate")
        self.assertIn("substructure", render_table([result]))

    def test_sr71_match_is_direct(self):
        result = evaluate_case(VALIDATION_CASES[0])
        self.assertEqual(result.matched_mode, "direct")
        self.assertNotIn("substructure", render_table([result]))


class TestValidationCoverage(unittest.TestCase):
    """The validation suite must continue to cover all 6 reference
    vehicles. If someone adds or removes a case in run_validation.py
    without updating this file, fail fast."""

    def test_six_validation_cases_present(self):
        self.assertEqual(
            len(VALIDATION_CASES), 6,
            "VALIDATION_CASES must contain exactly 6 entries — update "
            "test_validation.py if intentionally changing the count.",
        )


if __name__ == "__main__":
    unittest.main()


_VALIDATION_MD = (_PROJECT_ROOT / "VALIDATION.md").read_text(encoding="utf-8")


class TestHandCalculation(unittest.TestCase):
    """VALIDATION.md section 2 works Ti-5Al-2.5Sn on the Mach 3.2 skin
    panel by hand. Each step here recomputes it from the database values
    and the formulas, checks the engine agrees, and checks the document
    quotes the same number."""

    @classmethod
    def setUpClass(cls):
        from dataclasses import replace
        from core.api import run_session
        from core.presets import CANONICAL_PRESETS
        result = run_session(replace(CANONICAL_PRESETS["SR-71 Blackbird"],
                                     component_location="panel"), compile_pdf=False)
        cls.physics = result.physics
        cls.ti = next(c for c in result.match.viable if c.material.name == "Ti-5Al-2.5Sn")
        cls.first = result.match.viable[0]
        cls.T_amb = 221.65                                   # ISA, 25 km
        cls.T_w = cls.T_amb * (1 + 0.89 * 0.2 * 3.2 ** 2)    # 625.66 K

    def test_recovery_temperature(self):
        self.assertAlmostEqual(self.physics.atmosphere.temperature_K, self.T_amb, places=2)
        self.assertAlmostEqual(self.physics.thermal.T_wall_K, self.T_w, places=2)
        self.assertAlmostEqual(self.physics.thermal.T_wall_max_K, 1.15 * self.T_w, places=2)
        self.assertIn("625.7 K", _VALIDATION_MD)
        self.assertIn("719.5 K", _VALIDATION_MD)

    def test_temperature_limit(self):
        self.assertEqual(self.ti.thermal_ceiling_K, 755.0)
        self.assertAlmostEqual(755.0 - 1.15 * self.T_w, 35.5, places=1)
        self.assertIn("+35.5 K", _VALIDATION_MD)

    def test_required_stress(self):
        thermal = 0.4 * 110e3 * 9.4e-6 * (self.T_w - self.T_amb)
        self.assertAlmostEqual(thermal, 167.10, places=2)
        self.assertAlmostEqual(self.physics.structural.sigma_combined_MPa, 0.0283, places=4)
        self.assertAlmostEqual(self.ti.sigma_req_material_MPa,
                               self.physics.structural.sigma_combined_MPa + thermal, places=6)
        self.assertIn("167.1 MPa", _VALIDATION_MD)

    def test_strength_at_temperature_is_interpolated(self):
        strength = 620 + (self.T_w - 589) / (755 - 589) * (310 - 620)
        self.assertAlmostEqual(self.ti.strength_at_T_wall_MPa, strength, places=6)
        self.assertIn("551.5 MPa", _VALIDATION_MD)

    def test_margin_of_safety(self):
        self.assertAlmostEqual(self.ti.structural_margin_fraction, 2.30, places=2)
        self.assertEqual(self.ti.structural_status, "pass")
        self.assertIn("MS = 2.30", _VALIDATION_MD)

    def test_creep(self):
        import math
        lmp = self.T_w * (20 + math.log10(3000))
        self.assertAlmostEqual(self.ti.creep_lmp_value, lmp, places=3)
        self.assertEqual(self.ti.creep_rupture_stress_MPa, 480.0)
        self.assertAlmostEqual(self.ti.creep_margin_fraction, 480 / self.ti.sigma_req_material_MPa - 1)
        self.assertIn("14,689", _VALIDATION_MD)

    def test_relative_mass(self):
        self.assertEqual(self.first.material.name, "Ti-6Al-2Sn-4Zr-2Mo")
        self.assertAlmostEqual(self.ti.relative_mass, 1.09, places=2)
        self.assertIn("1.09", _VALIDATION_MD)


class TestFlightDataComparison(unittest.TestCase):
    """VALIDATION.md section 1: Concorde at Mach 2.04, 18 km (ISA)."""

    def test_concorde_temperatures(self):
        from core.physics_engine import run_analysis
        stag = run_analysis(2.04, 18.0, 78000.0, 0.15, component_location="stagnation")
        panel = run_analysis(2.04, 18.0, 78000.0, 0.15, component_location="panel")
        self.assertAlmostEqual(stag.thermal.T_wall_K, 397.0, delta=0.05)
        self.assertAlmostEqual(panel.thermal.T_wall_K, 377.1, delta=0.05)
        self.assertIn("397.0 K", _VALIDATION_MD)
        self.assertIn("377.1 K", _VALIDATION_MD)


class TestNoMatchHeadline(unittest.TestCase):
    """The historical vehicles are sanity checks, not a scored validation."""

    def test_no_score_or_acceptance_criterion(self):
        self.assertNotIn("4 of 6", _VALIDATION_MD)
        self.assertNotIn("Acceptance criterion", _VALIDATION_MD)
        self.assertIn("Sanity checks", _VALIDATION_MD)
