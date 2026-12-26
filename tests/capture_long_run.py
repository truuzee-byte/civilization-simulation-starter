"""Render actual checkpoints, no scripted demonstrations."""
import os,sys
from pathlib import Path
os.environ["SDL_VIDEODRIVER"]="dummy";os.environ["SDL_AUDIODRIVER"]="dummy";os.environ["PYGAME_HIDE_SUPPORT_PROMPT"]="1"
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from persistence import load
from civilization import Observer
import pygame
for name in ("natural-day2","day-100","day-200"):
    path=ROOT/"screenshots"/f"{name}.json.gz"
    if not path.exists():continue
    w=load(path);w.paused=True
    def capture(label,selected=None,governance=False):
        o=Observer(w);o.governance_view=governance
        if selected:
            o.selected=selected;ent=o.entity();o.cx,o.cy=ent.x,ent.y;o.scale=13;o.pan()
        o.draw();pygame.image.save(o.screen,ROOT/"screenshots"/f"{name}-{label}.png");pygame.quit()
    capture("overview")
    if w.settlements:
        s=max(w.settlements,key=lambda s:(bool(s.vision),len(s.institution_history)))
        capture("governance",("settlement",s.id),True)
        capture("settlement",("settlement",s.id))
    if w.living():
        a=max(w.living(),key=lambda a:(bool(a.prototype_job),bool(w.equipped(a,"tool")),len(a.prototype_trials),len(a.material_knowledge)))
        capture("resident",("npc",a.id))
    sites=[(key,c) for key,c in w.subsurface.items() if c["depth"]>=c["water_depth"]]
    if not sites:sites=list(w.subsurface.items())
    if sites:
        key,c=max(sites,key=lambda row:row[1]["depth"])
        capture("excavation",("site",key))
    if w.alive_animals():
        animal=max(w.alive_animals(),key=lambda a:(bool(a.parents),bool(a.pregnancy),a.generation))
        capture("wildlife",("animal",animal.id))
