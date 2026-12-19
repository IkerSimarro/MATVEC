"""Tests for ui/charts.py: data -> chart, checked on real envelopes.

Charts are Altair objects; the tests read their data and their
Vega-Lite spec (chart.to_dict()) instead of rendering pixels.
"""

import json
import unittest

from core.api import run_session
from core.session import SessionSchema

from ui.charts import (
    STATUS_COLORS,
    margin_map,
    margin_map_frame,
    tornado_chart,
    wall_temperature_chart,
    wall_temperature_curve,
)


def _session(**overrides):
    fields = dict(
        mach=3.2, alt_km=25.0, mass_kg=30600.0, R_n_m=0.15, g_load=2.5,
        char_len_m=32.7, flight_duration_s=5400.0, wall_emissivity=0.85,
        design_lifetime_hours=3000.0, panel_thickness_m=0.0015,
        vehicle_category="aircraft", system_label="SR-71 Blackbird",
    )
    fields.update(overrides)
    return run_session(SessionSchema(**fields), compile_pdf=False)


def _all(match):
    return match.viable + match.marginal + match.not_viable


class TestMarginMapFrame(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.match = _session().match

    def test_one_row_per_screened_material(self):
        self.assertEqual(len(margin_map_frame(_all(self.match))), len(_all(self.match)))

    def test_values_match_the_candidate(self):
        df = margin_map_frame(_all(self.match))
        row = df[df["Material"] == "Ti-5Al-2.5Sn"].iloc[0]
        c = next(c for c in self.match.marginal if c.material.name == "Ti-5Al-2.5Sn")
        self.assertEqual(row["Status"], "⚠ marginal")
        self.assertAlmostEqual(row["Thermal margin (K)"], c.thermal_margin_K)
        self.assertAlmostEqual(row["Strength margin (%)"],
                               c.structural_margin_fraction * 100)

    def test_rejection_reason_for_marks_inside_the_pass_region(self):
        # Not-viable materials that pass thermal and strength were rejected
        # by creep or the density limit; the tooltip has to say which.
        df = margin_map_frame(_all(self.match))
        heavy = next(c for c in self.match.not_viable
                     if c.thermal_status != "fail" and c.structural_status != "fail"
                     and c.creep_status != "fail")
        row = df[df["Material"] == heavy.material.name].iloc[0]
        self.assertEqual(row["Rejected by"], "density limit")
        self.assertEqual(df[df["Material"] == "Ti-5Al-2.5Sn"].iloc[0]["Rejected by"], "—")

    def test_strength_margin_capped_like_the_table(self):
        df = margin_map_frame(_all(self.match))
        self.assertLessEqual(df["Strength margin (%)"].max(), 500.0)


class TestMarginMapChart(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        r = _session()
        th = r.physics.thermal
        cls.band = th.T_wall_max_K - th.T_wall_K
        cls.spec = margin_map(_all(r.match), band_K=cls.band).to_dict()
        cls.text = json.dumps(cls.spec)

    def test_status_colours_come_from_the_status_palette(self):
        for colour in STATUS_COLORS.values():
            self.assertIn(colour, self.text)

    def test_pass_thresholds_are_drawn(self):
        # Vertical rules at 0 K and at the upper band, horizontal at 0 % and 20 %.
        self.assertIn(f"{self.band:.0f}", self.text)
        self.assertIn("20 %", self.text)

    def test_tooltip_names_the_material(self):
        self.assertIn('"field": "Material"', self.text)


class TestWallTemperatureCurve(unittest.TestCase):

    def test_curve_matches_the_pipeline_at_the_current_point(self):
        r = _session()
        curve = wall_temperature_curve(25.0, 0.15, 0.85, mach_max=8.0)
        at_32 = curve[curve["Mach"].round(2) == 3.2].iloc[0]
        self.assertAlmostEqual(at_32["Wall temperature (K)"], r.physics.thermal.T_wall_K, places=6)

    def test_model_switches_at_mach_5(self):
        curve = wall_temperature_curve(25.0, 0.15, 0.85, mach_max=8.0)
        below = curve[curve["Mach"] < 5.0]["Model"].unique().tolist()
        above = curve[curve["Mach"] >= 5.0]["Model"].unique().tolist()
        self.assertEqual(below, ["recovery temperature"])
        self.assertEqual(above, ["Sutton–Graves"])

    def test_no_chart_for_turbine(self):
        r = _session(mach=0.5, alt_km=0.0, mass_kg=0.5, R_n_m=0.005,
                     vehicle_category="turbine",
                     options={"hot_section_temp_K": 1400.0})
        self.assertIsNone(wall_temperature_chart(r.physics))

    def test_chart_marks_the_switch(self):
        text = json.dumps(wall_temperature_chart(_session().physics).to_dict())
        self.assertIn("Mach 5", text)

    def test_panel_curve_follows_the_panel_session(self):
        r = _session(component_location="panel")
        curve = wall_temperature_curve(25.0, 0.15, 0.85, mach_max=8.0,
                                       component_location="panel")
        at_32 = curve[curve["Mach"].round(2) == 3.2].iloc[0]
        self.assertAlmostEqual(at_32["Wall temperature (K)"], r.physics.thermal.T_wall_K, places=6)

    def test_chart_axis_names_the_location(self):
        stag = json.dumps(wall_temperature_chart(_session().physics).to_dict())
        panel = json.dumps(wall_temperature_chart(
            _session(component_location="panel").physics).to_dict())
        self.assertIn("Stagnation-point temperature (K)", stag)
        self.assertIn("Skin-panel temperature (K)", panel)


class TestTornadoChart(unittest.TestCase):

    def test_bars_in_percentage_points_largest_first(self):
        chart = tornado_chart({"mach": 0.05, "mass": 0.0, "R_n": 0.2, "g_load": 0.01})
        data = chart.data
        self.assertEqual(data["Input"].tolist()[0], "Nose radius")
        self.assertAlmostEqual(data["Margin change (pp)"].tolist()[0], 20.0)


if __name__ == "__main__":
    unittest.main()
