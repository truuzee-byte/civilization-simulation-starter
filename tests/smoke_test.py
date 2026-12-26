"""Headless runtime smoke test; requires Pygame installed from requirements.txt."""
import json
import os
import random
import sys
from pathlib import Path

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"
os.environ["PYGAME_HIDE_SUPPORT_PROMPT"] = "1"
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import civilization as sim
import pygame

reports = []
try:
    for seed in (7, 42, 127):
        random.seed(seed)
        world = sim.World()
        start = {"population": len(world.living()),
                 "animals": len(world.alive_animals()),
                 "settlements": len(world.settlements)}
        assert start["population"] > 0 and start["animals"] > 0
        world.draw()
        for step in range(120):
            world.update()
            if (step + 1) % 30 == 0:
                world.draw()
        assert world.tick == 120
        assert len(world.settlements) > 0
        assert sim.screen.get_size() == (sim.SCREEN_W, sim.SCREEN_H)
        assert sim.screen.get_at((0, 0)) != sim.screen.get_at((sim.SCREEN_W - 1, 0))
        reports.append({"seed": seed, "start": start, "end": {
            "tick": world.tick, "population": len(world.living()),
            "animals": len(world.alive_animals()),
            "settlements": len(world.settlements)}, "status": "PASS"})
finally:
    pygame.quit()
print(json.dumps(reports, indent=2))
