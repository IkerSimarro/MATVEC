"""Tests for the Pareto table on the Trade-offs tab (ui/tradeoffs.py)."""

import unittest

from core.api import run_session
from core.session import SessionSchema

from core.pareto import TradeOff

from ui.tradeoffs import PARETO_COLUMNS, pareto_frame, tradeoff_frame


def _run(category: str):
    return run_session(SessionSchema(
        mach=3.2, alt_km=25.0, mass_kg=30600.0, R_n_m=0.15, g_load=2.5,
        char_len_m=32.7, flight_duration_s=5400.0, wall_emissivity=0.85,
        design_lifetime_hours=3000.0, panel_thickness_m=0.0015,
        vehicle_category=category, system_label="SR-71 Blackbird",
    ), compile_pdf=False)


class TestParetoFrame(unittest.TestCase):

    def test_rows_are_the_direct_front_in_order(self):
        # Re-entry mode adds structure-under-heat-shield candidates, which
        # Pareto ranks in a separate partition. The table must name the
        # direct front, not index the mixed viable + marginal list.
        pareto = _run("reentry").pareto
        df, _ = pareto_frame(pareto)
        self.assertEqual(df["Material"].tolist(),
                         [c.material.name for c in pareto.pareto_front])

    def test_structure_under_heat_shield_has_its_own_front(self):
        pareto = _run("reentry").pareto
        self.assertTrue(pareto.pareto_front_substrate)
        df, _ = pareto_frame(pareto, under_heat_shield=True)
        self.assertEqual(df["Material"].tolist(),
                         [c.material.name for c in pareto.pareto_front_substrate])

    def test_values_are_the_objective_rows_of_the_front(self):
        pareto = _run("reentry").pareto
        df, _ = pareto_frame(pareto)
        rows = pareto.objective_values[pareto.pareto_mask]
        weight = PARETO_COLUMNS[0]
        self.assertEqual(df[weight].round(3).tolist(), rows[:, 0].round(3).tolist())

    def test_all_zero_objectives_are_dropped_and_reported(self):
        pareto = _run("aircraft").pareto
        df, dropped = pareto_frame(pareto)
        rows = pareto.objective_values[pareto.pareto_mask]
        for j, name in enumerate(PARETO_COLUMNS):
            if (rows[:, j] == 0).all():
                self.assertNotIn(name, df.columns)
                self.assertIn(name, dropped)
            else:
                self.assertIn(name, df.columns)

    def test_empty_front_gives_empty_frame(self):
        pareto = _run("aircraft").pareto
        pareto.pareto_front = []
        pareto.pareto_mask = pareto.pareto_mask & False
        df, dropped = pareto_frame(pareto)
        self.assertTrue(df.empty)



class TestZeroInputsNote(unittest.TestCase):

    def test_explains_zero_bars_below_mach_5(self):
        from ui.tradeoffs import zero_inputs_note
        note = zero_inputs_note({"mach": 0.17, "mass": 0.0, "R_n": 0.0, "g_load": 0.0},
                                peak_mach=3.2)
        self.assertIn("Vehicle mass, Nose radius, Peak g-load", note)
        self.assertIn("below Mach 5", note)

    def test_no_note_when_every_input_matters(self):
        from ui.tradeoffs import zero_inputs_note
        self.assertIsNone(zero_inputs_note({"mach": 0.1, "R_n": 0.2}, peak_mach=7.0))


if __name__ == "__main__":
    unittest.main()


class TestTradeoffFrame(unittest.TestCase):
    """One row per pair of neighbouring front members."""

    def test_tradeoff_frame_formats(self):
        rows = [
            TradeOff("Hi-Nicalon SiC/SiC CMC", "C/SiC CMC", weight_pct=15.909,
                     service_temp_K=-200.0, strength_pct=8.2, cost_ratio=1.25),
            TradeOff("B", "A", weight_pct=-7.25, service_temp_K=40.0,
                     strength_pct=None, cost_ratio=1.0),
            TradeOff("C", "B", weight_pct=3.0, service_temp_K=0.0,
                     strength_pct=-37.4, cost_ratio=0.6),
            TradeOff("D", "C", weight_pct=1.0, service_temp_K=10.0,
                     strength_pct=2.0, cost_ratio=None),
        ]
        df = tradeoff_frame(rows)
        self.assertEqual(list(df.columns), ["Choose", "Instead of", "Weight",
                                            "Service temperature", "Strength", "Cost"])
        self.assertEqual(df.iloc[0].tolist(), [
            "Hi-Nicalon SiC/SiC CMC", "C/SiC CMC", "+15.9 %", "−200 K", "+8 %",
            "1.2× more"])
        self.assertEqual(df.iloc[1].tolist()[2:], ["−7.2 %", "+40 K", "—", "about the same"])
        self.assertEqual(df.iloc[2].tolist()[2:], ["+3.0 %", "0 K", "−37 %", "1.7× less"])
        self.assertEqual(df["Cost"][3], "—")

    def test_empty_rows_give_empty_frame(self):
        self.assertTrue(tradeoff_frame([]).empty)

