# Component trade study: design

## Why

MATVEC screened one point per run (the hottest spot of a "vehicle") and
was showcased by asking whether it "picks what engineers actually flew".
That framing cannot be fair: a real vehicle is many parts at many
temperatures, the SR-71 match was a family not the alloy, and two of the
"matches" only passed at an assumed 400 K soak. The showcase overclaimed,
and the tool answered a question nobody in a design office asks.

The question a concept-phase engineer does ask is: *for this part, at
this temperature and stress, for this life, which materials pass, with
what margins, and which gives the lightest part?* MATVEC should answer
that, show its evidence, and say where its own estimates stop.

## Found while looking: a real model bug

Below Mach 5 the wall temperature used a recovery factor r = 0.85,
documented as "turbulent", and the app labelled the result "nose /
leading-edge temperature". Both are wrong:

- r = 0.85 is the laminar flat-plate value (sqrt(Pr)); turbulent is about
  0.89 (Pr^(1/3)).
- At a stagnation point (nose, leading edge) the flow is brought to rest,
  so the adiabatic wall temperature is the total temperature (r = 1).

So the number shown was a laminar skin-panel temperature, labelled as
the nose. Concorde shows it: total temperature at Mach 2.04 / 18 km is
397 K against the 400 K (127 °C) its nose probe read; turbulent skin is
377 K against the 363-378 K (90-105 °C) reported for most of its skin.

## Goals

1. **The part, not the vehicle.** The user says where the part sits:
   nose / leading edge (stagnation, r = 1 below Mach 5, Sutton-Graves at
   and above) or skin panel (turbulent recovery, r = 0.89; above Mach 5
   not modelled, the stagnation value is used and flagged).
2. **Bring your own numbers.** Operating temperature (with its own
   uncertainty) and limit design stress (times a factor of safety) can
   be entered from the user's own thermal / stress analysis. MATVEC's
   estimates remain the default for a first look and are labelled as
   estimates.
3. **Rank by part mass for the load case** (Ashby performance indices):
   tension member rho/sigma, panel in bending rho/sqrt(sigma),
   stiffness-limited panel rho/E^(1/3); strength at the operating
   temperature, room-temperature modulus (stated). A "relative mass"
   column, 1.00 = lightest passing part. Ceramic composites below Mach 5
   still go last.
4. **Evidence a reviewer can check.** Margins of safety in the usual
   form, and a verification matrix (one row per material and
   requirement: criterion, required, actual, margin, result, data
   source) exported as CSV.
5. **An honest showcase.** Validation becomes: temperature model against
   flight measurements, one hand calculation reproducing a material's
   margins, and the old six vehicles kept only as labelled sanity checks.
   The video and README lead with a component trade study (leading edge
   vs skin panel at the same flight condition give different shortlists).

## Non-goals

- Sizing parts, FEM, fatigue, manufacturability, joining.
- Hypersonic panel heating correlations (enter the temperature instead).
- Adding materials to match history.

## Anti-goals

- Any claim the tool cannot back with a number and a source.
- Changing a result without saying why in the commit and the docs.

## Approaches considered

1. **Component trade study (chosen).** Reuses the physics and matching
   engines; the estimate becomes one of two ways to get T and sigma.
   Matches how trade studies are done and the V&V roles the author is
   applying for.
2. **Vehicle material map.** Promote the per-zone tab. Cheaper, but zone
   temperatures are category-level guesses and the history problem
   stays.
3. **Generic material selector.** Drops the aero-heating model, the
   distinctive part.

## What changes for existing results

- Nose / leading edge temperatures rise (SR-71 cruise: 607 K -> 676 K);
  skin-panel temperatures are new (SR-71: 626 K).
- Rankings follow part mass, not material density.
- Validation headline "4 of 6" goes; the sanity-check table stays,
  regenerated with the new model.

## Left to the builder

Widget placement, column names, exact wording, and the default load
case (panel in bending, the common case for skins).

## Stretch

User-supplied materials (company allowables) as JSON/CSV upload.
