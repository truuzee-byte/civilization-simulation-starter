"""Matched short-horizon comparison. No claim of 90-day qualification."""
import json,time,sys,os,hashlib,gzip
from pathlib import Path
from collections import Counter
os.environ["SDL_VIDEODRIVER"]="dummy"
os.environ["SDL_AUDIODRIVER"]="dummy"
os.environ["PYGAME_HIDE_SUPPORT_PROMPT"]="1"
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from simulation import World
from persistence import canonical_state,save
from civilization import Observer
import pygame

def initial_hash(w):
    state=json.loads(canonical_state(w));state.pop("governance_enabled")
    return hashlib.sha256(json.dumps(state,sort_keys=True).encode()).hexdigest()

def run(seed,enabled):
    t=time.monotonic();w=World(seed,governance_enabled=enabled,wildlife_enabled=False,advancement_enabled=False);start=initial_hash(w)
    for _ in range(1200):
        w.step()
        assert all(w.passable(int(a.x),int(a.y)) for a in w.living())
        assert all(w.passable(int(a.x),int(a.y)) for a in w.alive_animals())
        assert all(getattr(s,k)>=-1e-9 for s in w.settlements for k in ("food","cooked_food","wood","stone","clay","hides","water"))
        assert all(v>=-1e-9 for a in w.agents for d in (a.cargo,a.care_cargo,a.work_cargo) for v in d.values())
        for s in w.settlements:
            if s.plan:
                for k in ("wood","stone"):
                    carried=sum(a.work_cargo.get(k,0) for a in w.agents if a.work_plan==s.plan["id"])
                    assert abs(s.plan["reserved"][k]+s.plan["delivered"][k]+carried-s.plan[k])<1e-7
    counts=Counter(e["kind"] for e in w.ledger)
    death_reasons=Counter(a.death_reason for a in w.agents if not a.alive)
    result={"seed":seed,"governance_enabled":enabled,"initial_hash":start,"tick":w.tick,
       "population":len(w.living()),"births":w.metrics["births"],"deaths":w.metrics["deaths"],
       "death_reasons":dict(death_reasons),"settlements":len(w.settlements),"buildings":len(w.buildings),
       "stored_food":round(sum(s.food+s.cooked_food for s in w.settlements),3),
       "stored_water":round(sum(s.water for s in w.settlements),3),
       "event_counts":dict(counts),"goals":[{"settlement":s.id,"leader":s.leader_id,"strategy":s.strategy,
       "prior_goals":s.institution_history,"roles":dict(Counter(a.role for a in w.living() if a.home is s))} for s in w.settlements],
       "elapsed_seconds":round(time.monotonic()-t,2),"passed_invariants":True}
    tag=f"{seed}-{'collective' if enabled else 'baseline'}"
    trace=ROOT/"tests"/"traces";trace.mkdir(exist_ok=True)
    with gzip.open(trace/f"{tag}.json.gz","wt",encoding="utf8") as f:json.dump(w.ledger,f,separators=(",",":"))
    print(json.dumps({k:v for k,v in result.items() if k not in ("goals","event_counts","initial_hash")} | {
       "goals_formed":counts["strategic_goal"],"goals_completed":sum(len([g for g in s.institution_history if g["status"]=="completed"]) for s in w.settlements),
       "accepted":counts["responsibility_accepted"],"rejected":counts["responsibility_refused"],"leaders":counts["leadership_changed"]}),flush=True)
    if seed==127 and enabled:
        w.paused=True
        save(w,ROOT/"screenshots"/"seed-127-checkpoint.json.gz")
        o=Observer(w);o.draw();pygame.image.save(o.screen,ROOT/"screenshots"/"world-overview.png")
        if w.settlements:
            settlement=max(w.settlements,key=lambda s:bool(s.strategy))
            o.selected=("settlement",settlement.id);o.cx,o.cy=settlement.x,settlement.y;o.scale=12;o.governance_view=True;o.pan()
            o.draw();pygame.image.save(o.screen,ROOT/"screenshots"/"community-governance.png")
        if w.living():
            a=w.living()[0];o.selected=("npc",a.id);o.cx,o.cy=a.x,a.y;o.pan();o.draw()
            pygame.image.save(o.screen,ROOT/"screenshots"/"npc-inspector.png")
        pygame.quit()
    return result

if __name__=="__main__":
    results=[]
    for seed in (127,128,129):
        baseline=run(seed,False);collective=run(seed,True)
        assert baseline["initial_hash"]==collective["initial_hash"]
        results.extend([baseline,collective])
    (ROOT/"tests"/"matched_results.json").write_text(json.dumps(results,indent=2),encoding="utf8")
