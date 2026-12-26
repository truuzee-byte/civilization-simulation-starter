"""Versioned, portable JSON/gzip state. No executable serialization."""
import gzip
import json
import os
from pathlib import Path
import tempfile
from dataclasses import asdict, fields
from collections import defaultdict, deque
import random
from simulation import World, Agent, Animal, Settlement, Building, WATER

SCHEMA = 5
ARRAYS = ("tiles", "resources", "road_heat", "battle_heat", "burn_heat", "old_farm",
          "elevation", "moisture", "caves")
SCALARS = ("seed","tick","day","month","year","hour","speed","paused","zoom",
           "camera_x","camera_y","next_agent_id","next_settlement_id","governance_enabled","wildlife_enabled","adaptation_enabled","next_animal_id","next_item_id","advancement_enabled")
def agent_record(a):
    record={f.name:getattr(a,f.name) for f in fields(a) if f.name!="home"}
    record["home"]=a.home.id if a.home else None
    return record

def snapshot(world):
    return {"schema":SCHEMA, **{name:getattr(world,name) for name in SCALARS},
            "rng":world.rng.getstate(), "arrays":{n:getattr(world,n) for n in ARRAYS},
            "metrics":dict(world.metrics), "ledger":world.ledger, "events":list(world.events),
            "dependencies":world.dependencies,"samples":world.samples,
            "settlements":[asdict(s) for s in world.settlements],
            "buildings":[asdict(b) for b in world.buildings],
            # Preserve exact identity of buildings across both indexes.
            "building_indices":[[next(i for i,x in enumerate(world.buildings) if x is b) for b in s.buildings] for s in world.settlements],
            "agents":[agent_record(a) for a in world.agents],
            "items":world.items,"subsurface":world.subsurface,"aquifers":world.aquifers,"animals":[asdict(a) for a in world.animals]}

def canonical_state(world):
    state=snapshot(world)
    for n in ("speed","paused","zoom","camera_x","camera_y"):state.pop(n)
    return json.dumps(state,sort_keys=True,separators=(",",":"),allow_nan=False)

def tuples(value):
    return tuple(tuples(x) for x in value) if isinstance(value,list) else value

def save(world,path):
    path=Path(path); path.parent.mkdir(parents=True,exist_ok=True)
    fd,temp=tempfile.mkstemp(prefix=path.name+".",dir=path.parent)
    os.close(fd)
    try:
        with gzip.open(temp,"wt",encoding="utf-8") as f:
            json.dump(snapshot(world),f,separators=(",",":"),allow_nan=False)
        os.replace(temp,path)
    finally:
        if os.path.exists(temp):os.unlink(temp)

def load(path):
    with gzip.open(path,"rt",encoding="utf-8") as f: data=json.load(f)
    if data.get("schema") not in (4,SCHEMA):raise ValueError("Unsupported save schema")
    w=World.__new__(World)
    for name in SCALARS:setattr(w,name,data[name])
    w.rng=random.Random();w.rng.setstate(tuples(data["rng"]))
    for name in ARRAYS:setattr(w,name,data["arrays"][name])
    w.tiles=[[tuple(t) for t in col] for col in w.tiles]
    w.resources=[[defaultdict(float,r) for r in col] for col in w.resources]
    w.caves=[tuple(c) for c in w.caves]
    w.metrics=defaultdict(int,data["metrics"])
    w.ledger=data["ledger"];w.events=deque(data["events"],maxlen=24)
    w.water_tile=WATER;w.items=data["items"];w.subsurface=data["subsurface"];w.aquifers=data["aquifers"];w._animal_cells=None
    w.dependencies=data["dependencies"];w.samples=data["samples"]
    w.buildings=[Building(**b) for b in data["buildings"]]
    w.settlements=[]
    for s,idx in zip(data["settlements"],data["building_indices"],strict=True):
        s=dict(s);s["buildings"]=[w.buildings[i] for i in idx]
        s["tools"]=defaultdict(int,s["tools"]);s["weapons"]=defaultdict(int,s["weapons"])
        w.settlements.append(Settlement(**s))
    seen={s.id:s for s in w.settlements}
    w.agents=[]
    for rec in data["agents"]:
        a=dict(rec);a["home"]=seen[a["home"]] if a["home"] is not None else None
        a["cargo"]=defaultdict(float,a["cargo"]);a["skills"]=defaultdict(float,a["skills"])
        for n in ("target","route_goal","resource_target","migration","water_target","escort_last","last_environment_tile"):
            if a[n] is not None:a[n]=tuple(a[n])
        a["route"]=[tuple(p) for p in a["route"]]
        w.agents.append(Agent(**a))
    w.animals=[Animal(**{**a,**{k:tuple(a[k]) if a[k] else None for k in ("target","territory","fear_from")}}) for a in data["animals"]]
    w.rebuild_navigation()
    return w

def export_ledger(world,path):
    Path(path).write_text(json.dumps({"seed":world.seed,"tick":world.tick,
        "events":world.ledger,"dependencies":world.dependencies,"samples":world.samples,
        "governance_enabled":world.governance_enabled,"wildlife_enabled":world.wildlife_enabled,"adaptation_enabled":world.adaptation_enabled,"advancement_enabled":world.advancement_enabled,"items":world.items,"subsurface":world.subsurface,"aquifers":world.aquifers,
        "community_state":[{"id":s.id,"strategy":s.strategy,"evaluation":s.evaluation,"delegates":s.delegates,"institution_history":s.institution_history,"leadership_support":s.leadership_support} for s in world.settlements]},indent=2),encoding="utf-8")
