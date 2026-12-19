"""Verification matrix: one row per material and requirement, restating
the screen's own pass rules with the numbers that decided each one."""

import csv
import io
import unittest
from dataclasses import replace

from core.api import run_session
from core.presets import CANONICAL_PRESETS
from core.verification_matrix import (
    COLUMNS,
    verification_csv,
    verification_rows,
)


def _match(name="SR-71 Blackbird", **changes):
    session = replace(CANONICAL_PRESETS[name], **changes)
    return run_session(session, compile_pdf=False).match


class TestCheckedTemperatures(unittest.TestCase):
    """The engine records the temperatures each material was checked at."""

    def test_direct_candidates_are_checked_over_the_band(self):
        m = _match(component_location="panel")
        th = m.physics.thermal
        for c in m.viable + m.marginal + m.not_viable:
            if c.evaluation_mode == "direct" and c.transient_status != "applied":
                self.assertAlmostEqual(c.T_checked_K, th.T_wall_K)
                self.assertAlmostEqual(c.T_checked_max_K, th.T_wall_max_K)

    def test_substructure_is_checked_at_the_soak_temperature(self):
        m = _match("X-15")
        subs = [c for c in m.viable + m.marginal if c.evaluation_mode == "substrate"]
        self.assertTrue(subs)
        for c in subs:
            self.assertEqual(c.T_checked_max_K, c.T_checked_K)
            self.assertAlmostEqual(c.thermal_margin_K,
                                   c.thermal_ceiling_K - c.T_checked_K)

    def test_category_density_limit_is_on_the_result(self):
        self.assertEqual(_match().density_limit_kgm3, 5000.0)
        self.assertIsNone(_match(vehicle_category="general").density_limit_kgm3)


class TestVerificationRows(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.match = _match(component_location="panel")
        cls.rows = verification_rows(cls.match, design_lifetime_hours=3000.0)

    def _rows_for(self, material, requirement=None):
        return [r for r in self.rows if r["Material"] == material
                and (requirement is None or r["Requirement"] == requirement)]

    def test_every_row_has_every_column(self):
        for r in self.rows:
            self.assertEqual(list(r), COLUMNS)

    def test_every_screened_material_has_temperature_and_strength_rows(self):
        names = {c.material.name for c in self.match.viable + self.match.marginal
                 + self.match.not_viable if c.evaluation_mode == "direct"}
        for name in names:
            with self.subTest(name=name):
                self.assertEqual(len(self._rows_for(name, "Temperature limit")), 1)
                self.assertEqual(len(self._rows_for(name, "Strength at temperature")), 1)

    def test_temperature_row_states_the_worst_case_requirement(self):
        """Ti-5Al-2.5Sn on the SR-71 skin panel: limit 755 K against the
        720 K top of the band -> +35 K, pass."""
        c = next(c for c in self.match.viable if c.material.name == "Ti-5Al-2.5Sn")
        (row,) = self._rows_for("Ti-5Al-2.5Sn", "Temperature limit")
        self.assertEqual(row["Required"], round(c.T_checked_max_K, 1))
        self.assertEqual(row["Actual"], round(c.thermal_ceiling_K, 1))
        self.assertEqual(row["Margin"], round(c.thermal_ceiling_K - c.T_checked_max_K, 1))
        self.assertAlmostEqual(row["Margin"], 35.0, delta=1.0)
        self.assertEqual(row["Unit"], "K")
        self.assertEqual(row["Result"], "pass")
        self.assertIn("720 K", row["Criterion"])

    def test_strength_row_is_a_margin_of_safety(self):
        c = next(c for c in self.match.viable if c.material.name == "Ti-5Al-2.5Sn")
        (row,) = self._rows_for("Ti-5Al-2.5Sn", "Strength at temperature")
        self.assertEqual(row["Required"], round(c.sigma_req_material_MPa, 1))
        self.assertEqual(row["Actual"], round(c.strength_at_T_wall_MPa, 1))
        self.assertEqual(row["Margin"], round(c.structural_margin_fraction, 3))
        self.assertEqual(row["Unit"], "MPa")
        self.assertIn("MS", row["Criterion"])
        self.assertIn("0.20", row["Criterion"])

    def test_creep_row_when_creep_applies(self):
        c = next(c for c in self.match.viable if c.material.name == "Ti-5Al-2.5Sn")
        (row,) = self._rows_for("Ti-5Al-2.5Sn", "Creep rupture")
        self.assertEqual(row["Actual"], round(c.creep_rupture_stress_MPa, 1))
        self.assertEqual(row["Result"], c.creep_status)
        self.assertIn("3,000 h", row["Criterion"])

    def test_no_creep_row_when_creep_is_not_relevant(self):
        self.assertEqual(self._rows_for("C/SiC CMC", "Creep rupture"), [])

    def test_density_row_for_a_category_limit(self):
        (row,) = self._rows_for("Inconel 718", "Density limit")
        self.assertEqual(row["Required"], 5000.0)
        self.assertEqual(row["Actual"], 8190.0)
        self.assertEqual(row["Result"], "fail")

    def test_rows_cite_the_material_data_source(self):
        c = self.match.viable[0]
        for row in self._rows_for(c.material.name):
            self.assertTrue(row["Data source"])
        (row,) = self._rows_for(c.material.name, "Temperature limit")
        self.assertEqual(row["Data source"], c.material.citation)

    def test_method_is_analysis(self):
        self.assertEqual({r["Method"] for r in self.rows}, {"Analysis (screening)"})

    def test_own_design_stress_shows_in_the_criterion(self):
        rows = verification_rows(
            _match(design_stress_MPa=220.0, factor_of_safety=1.25),
            design_lifetime_hours=3000.0)
        row = next(r for r in rows if r["Requirement"] == "Strength at temperature")
        self.assertEqual(row["Required"], 275.0)
        self.assertIn("1.25 × 220.0 MPa", row["Criterion"])


class TestVerificationCsv(unittest.TestCase):

    def test_csv_round_trips_with_a_header(self):
        match = _match()
        text = verification_csv(match, design_lifetime_hours=3000.0)
        rows = list(csv.DictReader(io.StringIO(text)))
        self.assertEqual(list(rows[0]), COLUMNS)
        self.assertEqual(len(rows),
                         len(verification_rows(match, design_lifetime_hours=3000.0)))


if __name__ == "__main__":
    unittest.main()
