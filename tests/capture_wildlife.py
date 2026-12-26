"""Render actual seeded runtime and an explicitly controlled wildlife encounter."""
import os,sys
from pathlib import Path
os.environ["SDL_VIDEODRIVER"]="dummy";os.environ["SDL_AUDIODRIVER"]="dummy";os.environ["PYGAME_HIDE_SUPPORT_PROMPT"]="1"
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from simulation import World,Animal
from civilization import Observer
from persistence import save
from test_wildlife import setup
import pygame
def render(w,name,selected=None):
    w.paused=True;o=Observer(w)
    if selected:
        o.selected=selected;ent=o.entity();o.cx,o.cy=ent.x,ent.y;o.scale=12;o.pan()
    o.draw();pygame.image.save(o.screen,ROOT/"screenshots"/name);pygame.quit()
w=World(128)
for _ in range(900):w.step()
save(w,ROOT/"screenshots"/"natural-900.json.gz")
render(w,"natural-world.png")
if w.living():
    a=max(w.living(),key=lambda a:(bool(w.equipped(a,"weapon")),len(a.resource_memory)))
    render(w,"natural-npc.png",("npc",a.id))
p=next((a for a in w.alive_animals() if a.predator and a.action.startswith("hunting")),None)
if p:render(w,"natural-predator.png",("animal",p.id))
w,s,a=setup();s.wood=1;p=w.register_animal(Animal("wolf",25.5,20.5));w.record_sighting(a,p);w.rng.seed(0)
for _ in range(20):
    w.tick+=1;w.craft_equipment(a,"club")
    if w.items:break
assert w.equipped(a,"weapon")
p.x,p.y=a.x+.7,a.y;w.predator_hit_human(p,a)
render(w,"controlled-defense.png",("npc",a.id))
render(w,"controlled-predator.png",("animal",p.id))
save(w,ROOT/"screenshots"/"controlled-defense.json.gz")
