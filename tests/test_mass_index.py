"""Ashby mass indices: which part is lightest for a given load case.

Hand values (room temperature, MATERIALS_DB):
  2024-T3   rho 2780 kg/m^3, sigma 483 MPa,  E 73.1 GPa
  Ti-6Al-4V rho 4430 kg/m^3, sigma 1000 MPa, E 114 GPa

  tension          rho/sigma      2024 5.756   Ti 4.430   Ti/Al 0.77
  panel, strength  rho/sigma^1/2  2024 126.5   Ti 140.1   Ti/Al 1.11
  panel, stiffness rho/E^1/3      2024 664.9   Ti 913.4   Ti/Al 1.37
"""

import math
import unittest

from core.mass_index import (
    DEFAULT_LOAD_CASE,
    LOAD_CASES,
    mass_index,
)
from core.materials_db import MATERIALS_DB

_DB = {m.name: m for m in MATERIALS_DB}
AL = _DB["2024-T3"]
TI = _DB["Ti-6Al-4V"]


class TestMassIndex(unittest.TestCase):

    def test_tension_member_is_density_over_strength(self):
        self.assertAlmostEqual(mass_index(AL, 483.0, "tension"), 2780.0 / 483.0)
        self.assertAlmostEqual(mass_index(TI, 1000.0, "tension"), 4.430)

    def test_strength_limited_panel_is_density_over_root_strength(self):
        self.assertAlmostEqual(mass_index(AL, 483.0, "panel_bending"),
                               2780.0 / math.sqrt(483.0))
        self.assertAlmostEqual(mass_index(TI, 1000.0, "panel_bending"), 140.09, places=2)

    def test_stiffness_limited_panel_ignores_strength(self):
        self.assertAlmostEqual(mass_index(AL, 483.0, "panel_stiffness"),
                               2780.0 / 73.1 ** (1.0 / 3.0))
        self.assertEqual(mass_index(AL, 1.0, "panel_stiffness"),
                         mass_index(AL, 483.0, "panel_stiffness"))

    def test_titanium_wins_in_tension_and_aluminium_as_a_panel(self):
        """The classic result: specific strength favours titanium, a panel
        whose thickness is free favours the lighter alloy."""
        ratio = {case: mass_index(TI, 1000.0 if case != "panel_stiffness" else 0.0, case)
                 / mass_index(AL, 483.0, case)
                 for case in LOAD_CASES}
        self.assertAlmostEqual(ratio["tension"], 0.77, places=2)
        self.assertAlmostEqual(ratio["panel_bending"], 1.11, places=2)
        self.assertAlmostEqual(ratio["panel_stiffness"], 1.37, places=2)

    def test_no_strength_means_no_part(self):
        self.assertEqual(mass_index(AL, 0.0, "tension"), math.inf)
        self.assertEqual(mass_index(AL, -5.0, "panel_bending"), math.inf)

    def test_unknown_load_case_is_rejected(self):
        with self.assertRaises(ValueError):
            mass_index(AL, 483.0, "torsion")

    def test_default_is_a_strength_limited_panel(self):
        self.assertEqual(DEFAULT_LOAD_CASE, "panel_bending")
        self.assertEqual(set(LOAD_CASES), {"tension", "panel_bending", "panel_stiffness"})


if __name__ == "__main__":
    unittest.main()
