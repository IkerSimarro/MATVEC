"""Generate the bundled example presets/*.json files.

Each bundled example is one component at one flight condition: an
envelope from ``CANONICAL_PRESETS`` plus where the part sits, with notes
on what the example shows (``BUNDLED_PRESETS`` below). Writes one JSON
file per entry to ``presets/`` and removes files no entry names.

Idempotent: re-running overwrites existing files with byte-identical
content (json.dumps uses sort_keys+indent=2 → stable diffs). Safe to
commit the generated JSON files; safe to re-run after editing
``CANONICAL_PRESETS`` (just commit the resulting diff).

Run from the project root:

    python scripts/generate_example_presets.py
"""

from __future__ import annotations

import sys
from dataclasses import replace
from pathlib import Path

# Allow running from anywhere — resolve project root from this script's path.
_PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

from core.presets import CANONICAL_PRESETS  # noqa: E402
from core.session import session_to_json     # noqa: E402

PRESETS_DIR = _PROJECT_ROOT / "presets"

# Curated UI-facing subset: one component at one flight condition each.
# Each entry: (display label, file name, canonical preset key, session
# overrides, notes). The display label becomes the JSON's system_label
# (the example chip and the page title); the envelope numbers come from
# CANONICAL_PRESETS[canonical key]; the overrides set what makes it a
# component (where it sits); the notes say what the example shows and
# how the real vehicle compares, so the screen is not read as a
# reconstruction of that vehicle.
#
# Adding a new bundled example: add an entry to CANONICAL_PRESETS in
# core/presets.py (so the CLI / tests can reach it), then add an entry
# here, then re-run this script.
BUNDLED_PRESETS: list[tuple[str, str, str, dict, str]] = [
    (
        "Mach 3.2 leading edge", "mach_3_2_leading_edge", "SR-71 Blackbird",
        {"component_location": "stagnation"},
        "Wing or inlet leading edge at Mach 3.2 and 25 km for a 3,000 h "
        "service life (the SR-71's cruise). The flow stops at a leading "
        "edge, so it is a stagnation point and the hottest part of the "
        "airframe. Pick Mach 3.2 skin panel to screen a cooler part at the "
        "same flight condition. For context, the SR-71 was built mostly of "
        "titanium alloys, chiefly Ti-13V-11Cr-3Al, which is not in "
        "MATVEC's database.",
    ),
    (
        "Mach 3.2 skin panel", "mach_3_2_skin_panel", "SR-71 Blackbird",
        {"component_location": "panel"},
        "Fuselage or wing skin panel at the same Mach 3.2 / 25 km / "
        "3,000 h condition as the leading-edge example. Under a turbulent "
        "boundary layer the skin recovers less of the flow's energy "
        "(recovery factor 0.89 instead of 1), so it runs cooler and more "
        "alloys pass. Try the load case: a tension member ranks the same "
        "alloys in a different order.",
    ),
    (
        "Mach 2 airliner skin", "mach_2_airliner_skin", "Concorde",
        {"component_location": "panel"},
        "Skin panel of a Mach 2.04 airliner cruising at 18 km, with a "
        "25,000 h service life (Concorde's envelope). The long life brings "
        "in creep: aluminium alloys that survive the temperature can still "
        "fail creep rupture. For context, Concorde's skin was RR58 "
        "(Al 2618), chosen for its creep resistance and not in the "
        "database; published skin temperatures at Mach 2 are 90 to 105 "
        "degrees C (363 to 378 K).",
    ),
    (
        "Sounding-rocket nose cone", "sounding_rocket_nose_cone",
        "Collegiate Sounding Rocket",
        {"component_location": "stagnation"},
        "Nose cone of a student competition rocket (IREC / Spaceport "
        "America Cup class): Mach 2 boost to about 9 km, one flight of "
        "under a minute. The skin heats for seconds, not hours, so the "
        "transient check works out how hot the panel actually gets and "
        "screens at that temperature.",
    ),
]


def main() -> int:
    if not PRESETS_DIR.exists():
        PRESETS_DIR.mkdir()
        print(f"created {PRESETS_DIR.relative_to(_PROJECT_ROOT)}/")

    # Remove files from an older bundled set, so a renamed example does
    # not linger as a second chip.
    keep = {f"{file_name}.json" for _, file_name, _, _, _ in BUNDLED_PRESETS}
    for stale in PRESETS_DIR.glob("*.json"):
        if stale.name not in keep:
            stale.unlink()
            print(f"  removed presets/{stale.name}")

    written = 0
    skipped: list[str] = []
    for display_label, file_name, canonical_key, overrides, notes_text in BUNDLED_PRESETS:
        if canonical_key not in CANONICAL_PRESETS:
            skipped.append(canonical_key)
            continue
        schema = CANONICAL_PRESETS[canonical_key]
        # Override the display label + embed the notes. Using
        # dataclasses.replace so we don't mutate the canonical entry.
        bundled = replace(
            schema,
            system_label=display_label,
            notes=notes_text,
            **overrides,
        )
        path = PRESETS_DIR / f"{file_name}.json"
        path.write_text(session_to_json(bundled), encoding="utf-8")
        print(f"  wrote presets/{path.name}")
        written += 1

    if skipped:
        print(
            f"WARNING: {len(skipped)} bundled-preset key(s) not found in "
            f"CANONICAL_PRESETS: {skipped}",
            file=sys.stderr,
        )
        return 1

    print(f"\n{written} preset file(s) written to {PRESETS_DIR.relative_to(_PROJECT_ROOT)}/")
    return 0


if __name__ == "__main__":
    sys.exit(main())
