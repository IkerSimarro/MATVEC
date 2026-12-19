# MATVEC — Bundled Example Envelopes

Each `.json` file in this folder is a complete `SessionSchema` payload describing one component at one flight condition: a flight envelope, where the part sits (stagnation point or skin panel) and a note on what the example shows and how the real vehicle compares. They are the same artefact the CLI consumes:

```bash
python -m matvec run presets/mach_3_2_leading_edge.json --out report.pdf
```

…and the same files the app shows as the **Example** chips above the input bar. UI and CLI consume identical bytes.

| Example | Envelope from | Component |
|---|---|---|
| Mach 3.2 leading edge | SR-71 cruise | stagnation point |
| Mach 3.2 skin panel | SR-71 cruise | skin panel |
| Mach 2 airliner skin | Concorde cruise | skin panel |
| Sounding-rocket nose cone | student competition rocket | stagnation point |

## How to add your own example

1. Save your envelope from the app's **More inputs → Save / load envelope** section (or hand-author one — the schema is `core/session.py:SessionSchema`).
2. Drop the file in this folder.
3. Restart Streamlit. A new Example chip appears automatically — no code change required.

The `system_label` field inside the JSON becomes the chip label and the page title. The optional `notes` field is shown under the title.

## How the bundled set is maintained

The 4 files in this folder are **mechanically generated** from `core.presets.CANONICAL_PRESETS` by the helper script:

```bash
python scripts/generate_example_presets.py
```

The script takes an envelope from the canonical dict for each example, sets the component location, embeds the description in the `notes` field, writes one JSON per entry and removes files no entry names. Re-run after editing `CANONICAL_PRESETS`; commit the resulting diff.

If you hand-edit a bundled JSON file, `test_session.py::TestPresetParity` will fail until you either revert the edit or update `CANONICAL_PRESETS` and re-run the generator. That's intentional — the file system and the canonical dict can't silently drift.

## Why these four?

They are chosen to show what the screen is for: the shortlist for **one
part** at **one flight condition**, and how it changes when the part
changes.

- **Leading edge vs skin panel at Mach 3.2.** Same flight condition, two
  parts. The leading edge is a stagnation point (recovery factor 1); the
  skin panel sits under a turbulent boundary layer (0.89) and runs about
  50 K cooler, so the shortlists differ.
- **Mach 2 airliner skin.** A 25,000 h life brings in creep: 2024-T3
  clears the nominal temperature but fails creep rupture, while 2219-T87
  clears creep with a 13 % margin, under the 20 % asked for, so it is
  marginal.
- **Sounding-rocket nose cone.** A flight of under a minute: the transient
  check screens each panel at the temperature it actually reaches, not
  the steady wall temperature.

The envelopes come from real vehicles because their flight conditions
are published. The examples are **not** reconstructions of those
vehicles: a real airframe uses many materials, chosen for reasons the
screen does not model (forming, joining, cost, supply), and its main
alloys are often not in the database. Each example's notes say how the
real vehicle compares. Where MATVEC's numbers can be checked against
flight measurements, that comparison is in [`VALIDATION.md`](../VALIDATION.md).

## The envelopes

| | Mach 3.2 (SR-71 cruise) | Mach 2.04 (Concorde cruise) | Student rocket |
|---|---|---|---|
| Mach / altitude | 3.2 / 25 km | 2.04 / 18 km | 2.0 / 9 km |
| Mass / load factor | 30,600 kg / 2.5 g | 78,000 kg / 2.0 g | 30 kg / 15 g |
| Flight duration | 5,400 s | 10,800 s | 25 s |
| Design life | 3,000 h | 25,000 h | 1 h |
| Panel thickness | 1.5 mm | 2.0 mm | 3.0 mm |
| Category | aircraft | aircraft | general |
| Sources | SR-71A flight manual; Goodall, *SR-71 Blackbird* (1995) | Owen, *Concorde and the Americans* (1997) | IREC / Spaceport America Cup rules (30,000 ft class) |

The load factor and mass barely matter here: the mechanical stress in
MATVEC's model is small, so the screen is driven by temperature and
thermal stress (see the README, Limitations).
