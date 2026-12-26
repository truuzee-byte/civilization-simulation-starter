# Civilization Simulation Starter v0.5 — Living ecosystem, ambition and advancement
MIT-licensed standalone simulation based on Governing Engines' original starter.
You do not have to start your game, simulation or research project from scratch.
A portable, bounded reference candidate for Cosmic Blade Systems 22–23. This
is not the full Unreal game or a claim of general intelligence/consciousness.

## Run
Python 3.10+ and Pygame. Run `python -m pip install -r requirements.txt`,
then `python civilization.py --seed 127` (Windows: run_windows.bat).
No paid API, external service, art assets or account required at runtime.

Open actual long-run state (included in the downloadable evidence package;
for a source-only Git checkout, generate these using the qualification command):
```sh
python civilization.py --load screenshots/day-100.json.gz --paused
python civilization.py --load screenshots/day-200.json.gz --paused
python civilization.py --load screenshots/natural-day2.json.gz --paused
```

### Observer
Space pause/resume, period step, 1/2/3 speed, WASD/arrows pan, Q/E or wheel zoom,
Home fit, Follow F. Tab or click NPCs, Shift+Tab or Shift-click settlements,
V or Alt-click wildlife, X cycle actual excavations. G governance. O toggles
selected settlement depot access (operator control). F5 saves, F9 reloads,
F6 exports event records. Inspect actual exposed layers, accessible groundwater,
animal lineage and pregnancy, NPC research and physical equipment. Pygame remains
a development observer, not Unreal integration.

## What changed
- Persistent resident aspirations beyond immediate survival: individually weighted
  goals, progress reviews using local reports, changes in preference from outcomes,
  and higher targets when a goal is attained. Leaders form and revise visions using
  their own interests and locally communicated resident proposals. These affect
  actual work demand and construction selection. Voluntary expansion proposals
  require reported food and water locations, adequate reserves, viable workers
  and physical travel; no supplies are granted for founding an expansion site.
- Local daily model weather: rainfall in modeled millimeters, daylight and sun
  hours, temperature, elevation, cave and terrain classification. Crop growth
  accumulates effective growth days from rain, moisture, light, fertility and
  temperature; 30 effective days is a model parameter, not a guaranteed harvest
  date. A bad growing season destroys crops. The sky and regional hydrology are
  still abstract, and surface/aquifer renewal remains a seasonal flux.
- Human fertility eligibility, individual willingness parameter, pregnancy lasting
  270 simulation days, loss under poor health and newborn parent records; child
  learning records and limited older-child assistance. Animal reproduction is
  now season-gated by species and still requires actual gestation. No forced
  successful reproduction. The model lacks rich relationships and infant care.
- Actual health, energy, reserves, education, need, pregnancy, structure and
  goal metrics in the qualification report. Observer shows aspiration, vision,
  crop development and local model climate. Physical shelter supports rest.

- Seeded underground layer generation and finite shared aquifers with seasonal
  recharge. Subsurface properties are hidden until physical work exposes them.
  Excavations consume labor, hard layers can block progress; physical samples can
  be carried and delivered. Open excavations may provide groundwater that can
  be drawn at the site and transported. This is not structural well engineering.
- Independent questions from local evidence and curiosity, material observations,
  composable shape/material prototype trials, real custody, durability, blocked
  trials and revised hypotheses. Local transmission of actual material and trial
  records. No named excavation-tool recipe is needed for these prototypes. Legacy
  protection recipes remain a separate transitional subsystem.
- Seasonal plant and surface-water renewal, independent animal water searches,
  terrain-aware travel to known shores, persistent human vital-need focus.
- Individual inherited phenotypes affect movement, metabolism, hunting yield,
  handling and animal strength. Conditional gestation and parent/offspring
  records. NPCs can observe animal traits and locally select breeding pairs based
  on individually chosen goals, while physical contact and biology govern
  conception/birth. Pair selection does not guarantee reproduction.
- Previous resource communication, leadership, occupation, physical construction,
  care, farm and survival systems are retained. Advancements are deliberately
  limited to supported simulation primitives; no claims of general science,
  philosophy, religion, language or complete culture.

The world is a finite abstract ecosystem, not a calibrated real-world climate,
agriculture or human biology model. See **WORLD_DEVELOPMENT_NEXT.md** for remaining
requirements. This bounded prototype does not establish subjective consciousness,
autonomous language/culture, broad invention, ecological stability, demographic
continuity, physical mountains or regional hydrology. The available aspirations
and work primitives are a developer-provided catalog, not unbounded goal creation.

## Reproduce tests
```sh
python -m unittest discover -s tests -v
python tests/run_long_ecosystem.py --seed 127 --days 100 200
```
Run uses one world continuously, not restarted at day 100. Long-run reports,
event records and checkpoints include failed outcomes. See VALIDATION.md.
`--no-advancement` restores previous adaptive ecology, `--no-adaptation` removes
NPC adaptation, `--legacy-wildlife` uses the legacy wildlife path. Saves now use
schema 5; schema 4 loads with new fields initialized to defaults, not identical
future dynamics. Older schemas are not automatically converted.

## Files
simulation.py authoritative world; wildlife.py animal interaction and old
equipment; advancement.py subterranean physics, experiments, regeneration and
heredity; ecology.py observation and habitat; governance.py community coordination;
development.py aspirations, community vision, local climate, crop and human life history;
persistence.py state and replay; civilization.py observer; tests/ and
screenshots/ actual verification evidence. DEVELOPMENT_SCOPE.md and SYSTEM22_SCOPE.md describe the implemented starter scope.

MIT license preserved; Pygame installed separately under its own license.
No private Cosmic Blade franchise assets are included. 

The original public prototype remains available in Git history. Old seed-42 smoke artifacts are historical, not v0.5 qualification.
