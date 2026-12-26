"""Matched adaptation qualification; both arms use the same ecology."""
import json, time, sys, hashlib, gzip, argparse
from pathlib import Path
from collections import Counter
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from simulation import World
from persistence import canonical_state,save
def run(seed,enabled,ticks):
    start=time.monotonic()
    w=World(seed,adaptation_enabled=enabled,advancement_enabled=False)
    initial=json.loads(canonical_state(w));initial.pop("adaptation_enabled")
    digest=hashlib.sha256(json.dumps(initial,sort_keys=True).encode()).hexdigest()
    for i in range(ticks):
        w.step()
        if i%100==0 or i==ticks-1:
            assert all(w.passable(int(a.x),int(a.y)) for a in w.living()+w.alive_animals())
            assert all(getattr(s,k)>=-1e-8 for s in w.settlements for k in ("food","water","wood","stone","clay","cooked_food"))
            for item in w.items.values():
                if item["status"]=="equipped":
                    a=next(a for a in w.agents if a.id==item["holder"])
                    assert a.alive and item["id"] in (a.weapon_id,a.tool_id)
            for s in w.settlements:
                for k,v in s.weapons.items():
                    assert v==sum(i["kind"]==k and i["status"]=="stored" and i["settlement"]==s.id for i in w.items.values())
    counts=Counter(e["kind"] for e in w.ledger)
    result={"seed":seed,"adaptation":enabled,"ticks":w.tick,"initial_hash":digest,"population":len(w.living()),"births":w.metrics["births"],"deaths":w.metrics["deaths"],"death_reasons":dict(Counter(a.death_reason for a in w.agents if not a.alive)),"animals_alive":dict(Counter(a.species for a in w.alive_animals())),"event_counts":dict(counts),"items":len(w.items),"elapsed_seconds":round(time.monotonic()-start,2)}
    trace=ROOT/"tests"/"wildlife_traces";trace.mkdir(exist_ok=True)
    label=f"{seed}-{enabled}-{ticks}"
    with gzip.open(trace/f"{label}.json.gz","wt") as f:json.dump(w.ledger,f,separators=(",",":"))
    if enabled and seed==127:save(w,ROOT/"screenshots"/f"natural-{ticks}.json.gz")
    print(json.dumps({k:v for k,v in result.items() if k!="event_counts"}|{k:counts[k] for k in ("equipment_created","equipment_used","wildlife_defense","wildlife_avoidance","predator_attack","predator_prey_attack","animal_domesticated")}),flush=True)
    return result
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--ticks",type=int,default=4800);p.add_argument("--seeds",type=int,nargs="+",default=[127,128,129]);a=p.parse_args()
    results=[];out=ROOT/"tests"/f"wildlife_matched_{a.ticks}.json"
    for seed in a.seeds:
        pair=[run(seed,enabled,a.ticks) for enabled in (False,True)]
        assert pair[0]["initial_hash"]==pair[1]["initial_hash"]
        results+=pair;out.write_text(json.dumps(results,indent=2))
