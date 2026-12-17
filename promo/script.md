# MATVEC: one-minute video script

Drafted from the README, VALIDATION.md and a live run of the SR-71 example.
Every number below was checked against the code (see "Sources" at the end).

## Voiceover (about 150 words, about 60 seconds)

> Mach 3.2, at 25 kilometres. The leading edge heats to 607 kelvin.
> Which materials survive that?
>
> MATVEC answers in a fraction of a second. You describe the flight: speed,
> altitude, mass, g-load and design life. It runs the physics: aerodynamic
> heating, structural loads, creep over thousands of hours, heat soak through
> the skin, even the infrared signature.
>
> Then it screens 97 aerospace materials. For the SR-71, forty are the wrong
> class for an airframe. Twenty-four run too hot. Five creep to rupture.
> Twenty are too heavy. Only two pass every check, and both are titanium: the
> same family the real Blackbird was built from.
>
> It has been checked against six historical vehicles. For five, the material
> actually flown makes the list. It has 490 passing tests and exports a full
> PDF report.
>
> MATVEC. Try it at matvec.streamlit.app.

## On-screen text, scene by scene

| Time | Scene | On screen |
|---|---|---|
| 0:00–0:06 | Hook | Mach 3.2 at 25 km · leading-edge wall temperature counts up to **607 K** · "Which of 97 materials survive it?" |
| 0:06–0:11 | Title | **MATVEC** · "Aerospace materials feasibility, in a fraction of a second." · 97 materials · 5 physics models · 0.15 s per run · *Concept-phase screening tool* |
| 0:11–0:18 | 01 Describe the flight | Mach 3.2 · 25 km · 30,600 kg · 2.5 g · 3,000 h · Aircraft / airframe, next to the real Setup tab |
| 0:18–0:29 | 02 Run the physics | Aerodynamic heating 607 K · Structural loads 370 MPa · Creep over 3,000 h · Transient heat soak (flights under 300 s) · Infrared signature 4.77 µm |
| 0:29–0:42 | 03 Screen 97 materials | The 97 names, struck out in waves: wrong class −40 · too hot −24 · creep −5 · too heavy −20 · marginal −6 → **2 pass every check**: Ti-5Al-2.5Sn, Ti-6Al-2Sn-4Zr-2Mo. "The SR-71 was built from titanium." |
| 0:42–0:49 | 04 Read the results | Real app: the ranked viable table, then the Pareto trade-off table |
| 0:49–0:55 | 05 Checked against history | **5 of 6** · SR-71, X-15, Concorde (marginal), Apollo CM, Space Shuttle, CFM56 blade · 490 tests passing |
| 0:55–1:00 | Close | MATVEC · matvec.streamlit.app · github.com/ikersimarro/matvec · Built by Iker Simarro |

## Sources for each claim

- **607 K, 370 MPa, 4.77 µm, 2 viable of 97:** `run_session()` on `presets/sr_71_blackbird.json`
  (T_wall 607.5 K; tensile requirement 370.4 MPa; peak emission 4.770 µm;
  2 viable, 6 marginal, 49 not viable, 40 regime-rejected).
- **The rejection waves** come from each material's verdict and notes in that run. 40 are
  regime-rejected. 24 fail the thermal ceiling. 5 more fail Larson–Miller creep at 3,000 h.
  20 more exceed the 5,000 kg/m³ aircraft density ceiling. 6 are marginal.
- **97 materials:** `len(core.materials_db.MATERIALS_DB)`. The README still says "~60", which is out of date.
- **0.15 s per run:** median of 5 runs of `run_session(compile_pdf=False)` in this container.
- **5 of 6 historical vehicles:** VALIDATION.md results table (3 in the viable list, 2 in the
  heat-shield list with positive margin, Concorde marginal).
- **490 tests passing:** `pytest`: 490 passed, 3 skipped.

## Re-rendering the video

The video is an HTML page (`index.html`) with a frame-exact timeline, rendered with
Playwright and ffmpeg:

```bash
node render.js matvec-promo.mp4 30
```

Open `index.html?play` in a browser to preview it in real time, or `index.html?t=31.5`
to jump to a moment. To change the wording, edit the text in `index.html`. The
screenshots in `shots/` come from the app running the SR-71 example. The material
verdicts in `materials.js` come from `run_session()` on the same preset.
