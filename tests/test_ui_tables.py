"""The data behind the results table, verdict strip and "why" panel.

These helpers turn a MatchResult into the rows and sentences the web UI
shows. They are pure functions (no Streamlit calls), so they are tested
directly against real pipeline runs.
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

_PROJECT_ROOT = Path(__file__).resolve().parent.parent
_SCRIPTS_DIR = _PROJECT_ROOT / "scripts"
for _p in (_PROJECT_ROOT, _SCRIPTS_DIR):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from core.api import run_session  # noqa: E402
from core.session import json_to_session  # noqa: E402
from run_validation import VALIDATION_CASES  # noqa: E402
from ui.materials_table import (  # noqa: E402
    STRENGTH_MARGIN_CAP_PCT,
    candidates_frame,
    explain,
    failure_counts,
    filtered_frame,
    ranking_rule,
)


def _run(vehicle: str):
    case = next(c for c in VALIDATION_CASES if c.vehicle == vehicle)
    return run_session(case.envelope, compile_pdf=False)


def _run_preset(filename: str):
    path = _PROJECT_ROOT / "presets" / filename
    return run_session(json_to_session(path.read_text(encoding="utf-8")),
                       compile_pdf=False)


class TestCandidatesFrame(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.sr71 = _run("SR-71 Blackbird").match

    def test_creep_column_uses_words_not_status_codes(self):
        df = candidates_frame(self.sr71.viable + self.sr71.marginal)
        cmc = df[df["Material"] == "C/SiC CMC"].iloc[0]
        self.assertEqual(cmc["Creep"], "not relevant")
        self.assertNotIn("not_applicable", set(df["Creep"]))

    def test_one_row_per_candidate_in_engine_order(self):
        shortlist = self.sr71.viable + self.sr71.marginal
        df = candidates_frame(shortlist)
        self.assertEqual(list(df["Material"]), [c.material.name for c in shortlist])
        self.assertEqual(list(df["Status"][:2]), ["✓ viable", "✓ viable"])
        self.assertEqual(df["Status"][2], "⚠ marginal")

    def test_columns(self):
        df = candidates_frame(self.sr71.viable)
        for col in ("Status", "Material", "Family", "Density (kg/m³)", "Limit (K)",
                    "Thermal margin (K)", "Strength at T (MPa)",
                    "Required stress (MPa)", "Strength margin (%)", "Creep"):
            self.assertIn(col, df.columns)
        self.assertNotIn("Soak (K)", df.columns)
        self.assertNotIn("Robustness", df.columns)

    def test_strength_margin_is_capped(self):
        everything = self.sr71.viable + self.sr71.marginal + self.sr71.not_viable
        raw = [c.structural_margin_fraction * 100 for c in everything]
        self.assertGreater(max(raw), STRENGTH_MARGIN_CAP_PCT)  # cap is exercised
        df = candidates_frame(everything)
        self.assertLessEqual(df["Strength margin (%)"].max(), STRENGTH_MARGIN_CAP_PCT)

    def test_values_match_the_candidate(self):
        c = self.sr71.viable[0]
        row = candidates_frame([c]).iloc[0]
        self.assertEqual(row["Limit (K)"], round(c.thermal_ceiling_K))
        self.assertEqual(row["Thermal margin (K)"], round(c.thermal_margin_K))
        self.assertEqual(row["Creep"], c.creep_status)

    def test_substructure_rows_are_labelled(self):
        x15 = _run("X-15").match
        names = list(candidates_frame(x15.viable)["Material"])
        self.assertIn("Inconel X-750 (under heat shield)", names)

    def test_soak_column_only_for_short_flights(self):
        rocket = _run_preset("collegiate_sounding_rocket.json").match
        df = candidates_frame(rocket.viable + rocket.marginal, show_soak=True)
        self.assertIn("Soak (K)", df.columns)


class TestFilteredFrame(unittest.TestCase):

    def test_lists_each_filtered_material_with_its_regimes(self):
        match = _run("SR-71 Blackbird").match
        df = filtered_frame(match.regime_rejected)
        self.assertEqual(len(df), len(match.regime_rejected))
        first = match.regime_rejected[0]
        self.assertEqual(df["Rated for"][0], ", ".join(first.applicable_regimes))


class TestFailureCounts(unittest.TestCase):

    def test_sr71_fails_mostly_on_thermal(self):
        counts = failure_counts(_run("SR-71 Blackbird").match)
        self.assertEqual(max(counts, key=counts.get), "thermal")

    def test_every_not_viable_material_has_a_reason(self):
        match = _run("SR-71 Blackbird").match
        counts = failure_counts(match)
        # each material counts once per failed check, at least once overall
        self.assertGreaterEqual(sum(counts.values()), len(match.not_viable))


class TestExplain(unittest.TestCase):

    def test_marginal_titanium_explains_the_worst_case(self):
        match = _run("SR-71 Blackbird").match
        ti64 = next(c for c in match.marginal if c.material.name == "Ti-6Al-4V")
        text = "\n".join(explain(ti64, design_lifetime_hours=3000.0))
        self.assertIn("625 K", text)        # its limit
        self.assertIn("699 K", text)        # the worst case it misses (engine note)
        self.assertIn("marginal", text)

    def test_creep_line_names_the_lifetime(self):
        match = _run("SR-71 Blackbird").match
        text = "\n".join(explain(match.viable[0], design_lifetime_hours=3000.0))
        self.assertIn("3,000 h", text)


if __name__ == "__main__":
    unittest.main()


class TestRankingRule(unittest.TestCase):
    """The caption above the table states the order the rows are in."""

    def test_mass_critical_categories_rank_lightest_first(self):
        self.assertEqual(ranking_rule("aircraft"), "lightest first")
        self.assertEqual(ranking_rule("general"), "smallest adequate margin first")

    def test_says_when_ceramic_composites_are_moved_last(self):
        # Below Mach 5 the engine moves CMCs to the end of their list
        # (MaterialCandidate.deprioritised), so "lightest first" alone
        # would contradict the SR-71 table (C/SiC at 2,200 kg/m3 listed
        # after Ti-6Al-4V at 4,430 kg/m3).
        self.assertEqual(
            ranking_rule("aircraft", deprioritised=True),
            "lightest first, except that ceramic-matrix composites "
            "go last below Mach 5",
        )

    def test_sr71_shortlist_contains_deprioritised_rows(self):
        m = _run("SR-71 Blackbird").match
        self.assertTrue(any(c.deprioritised for c in m.viable + m.marginal))
