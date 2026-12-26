# Civilization Simulation Starter
**Governing Engines LLC — open prototype**

You do not have to start your game, simulation, or project from scratch.

This is an early, standalone Python prototype of an emergent living world. Use it as a starting point for your own game, research experiment, NPC system, or simulation. Run it, study it, modify it, and build something of your own.

It is an ancestor of Cosmic Blade, **not** the current Cosmic Blade engine, game source, or production assets. The original supplied simulation code is preserved unchanged as `civilization.py`.

![An actual captured simulation frame, seed 42 at tick 120](screenshots/seed-42-tick-120.png)

## Run it

Python 3.10 or newer is required by the source syntax. The release smoke test used Python 3.12 and Pygame 2.6.1. A desktop graphical session is needed for interactive play.

```sh
python -m venv .venv
```

Activate the virtual environment:

- Windows PowerShell: `.venv\Scripts\Activate.ps1`
- macOS/Linux: `source .venv/bin/activate`

```sh
python -m pip install -r requirements.txt
python civilization.py
```

## Controls

| Key | Action |
|---|---|
| Space | Pause or resume |
| R | Reset the world |
| W/A/S/D or arrow keys | Move the camera |
| Q / E | Zoom out / in |
| 1 / 2 / 3 | Simulation speed |
| Esc | Quit |

## What is implemented in the source

- Generated terrain, waterways, resources, and animal populations.
- Individual agents, roles, skills, needs, survival and reproduction.
- Settlement formation, migration, collapse, and social organization.
- Gathering, hunting, fishing, farming, cooking, pottery, tools, construction, and trading.
- Animal behavior and domestication, conflict and defense.
- A live 2D observer, population metrics, world time, and event history.

These mechanisms are present in the source; the starter has not undergone exhaustive feature, balance, or long-duration qualification.

## Verify it

```sh
python tests/smoke_test.py
```

The smoke test uses Pygame's dummy video/audio drivers, exercises three fixed seeds for 120 ticks, renders the actual simulation, and checks basic progression and surface output. It requires the same Pygame dependency but no display or paid services. See `VALIDATION.md` for the recorded run; this is not a proof of every feature or of interactive graphics compatibility.

## Make it your own

Ideas include replacing the tile renderer, extending NPC decisions, building persistent saves, upgrading terrain and navigation, adding a technology progression tree, or adapting the simulation to a different engine. No additional assets or commercial game files are required to launch this prototype once Pygame is installed.

## License

MIT. You may use, modify, redistribute, and commercialize this starter, subject to retaining the license and copyright notice as required by the license. No royalty or permission request is required for the licensed prototype. Pygame is a separate dependency under its own terms; it is not bundled here.

The license applies to files included in this package, not to the unpublished Cosmic Blade codebase, franchise assets, trademarks, or other Governing Engines projects.

## Continued development

This public starter can evolve independently. Improvements that are general-purpose, appropriate for public release, and separately verified can be contributed as new versions. Cosmic Blade's private code and assets are not automatically included. Preserve the original baseline and document each public change.
