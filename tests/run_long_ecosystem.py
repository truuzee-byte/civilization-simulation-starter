"""Natural civilization + independent wildlife, 100 and 200 days on one world."""
import json,time,sys,gzip,argparse
from collections import Counter
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from simulation import World
from persistence import save
def summarize(w,start):
    counts=Counter(e["kind"] for e in w.ledger)
    living=w.living();n=max(1,len(living))
    quality={"mean_health":round(sum(a.health for a in living)/n,3),"mean_hunger":round(sum(a.hunger for a in living)/n,3),"mean_thirst":round(sum(a.thirst for a in living)/n,3),"mean_energy":round(sum(a.energy for a in living)/n,3),"children":sum(not a.adult for a in living),"children_with_lessons":sum(not a.adult and bool(a.education) for a in living),"pregnancies":sum(bool(a.pregnancy) for a in living),"food_stock":round(sum(s.food+s.cooked_food for s in w.settlements if not s.abandoned and not s.ruined),3),"water_stock":round(sum(s.water for s in w.settlements if not s.abandoned and not s.ruined),3),"structures":dict(Counter(b.kind for b in w.buildings if not b.ruined)), "resting":sum(a.action=="resting" for a in living)}
    return {"quality":quality,"visions":dict(Counter(s.vision.get("kind","none") for s in w.settlements if not s.abandoned and not s.ruined)),"aspirations":dict(Counter(a.aspiration.get("kind","none") for a in living)),"completed_projects":sum(r["status"]=="completed" for s in w.settlements for r in s.institution_history),"climate":[{"settlement":s.id,**w.climate(s.x,s.y)} for s in w.settlements],"tick":w.tick,"days_completed":w.tick/480,"humans":len(w.living()),"human_births":w.metrics["births"],"human_deaths":w.metrics["deaths"],"human_mortality":dict(Counter(a.death_reason for a in w.agents if not a.alive)),
        "animals":dict(Counter(a.species for a in w.alive_animals())),"animal_deaths":dict(Counter(e["data"]["reason"] for e in w.ledger if e["kind"]=="wildlife_death")),
        "animal_births_by_species":dict(Counter(a.species for a in w.animals if a.parents)),"animal_births":counts["wildlife_birth"],"animal_conceptions":counts["animal_conceived"],"pregnant":sum(bool(a.pregnancy) for a in w.alive_animals()),"animal_generations":max((a.generation for a in w.animals),default=0),
        "domesticated":sum(a.domesticated for a in w.alive_animals()),"breeding_selections":counts["breeding_pair_selected"],"selected_conceptions":sum(bool(e["data"].get("selection")) for e in w.ledger if e["kind"]=="animal_conceived"),"selected_births":sum(bool(e["data"].get("selection")) for e in w.ledger if e["kind"]=="wildlife_birth"),
        "discoveries":counts["material_discovered"],"material_types":sorted({e["data"]["material"] for e in w.ledger if e["kind"]=="material_discovered"}),"excavations":len(w.subsurface),"exposed_layers":counts["layer_exposed"],"groundwater_access_sites":sum(c["depth"]>=c["water_depth"] for c in w.subsurface.values()),"groundwater_draws":counts["groundwater_drawn"],"groundwater_withdrawn":round(sum(a["withdrawn"] for a in w.aquifers.values()),4),"hypotheses":counts["hypothesis_formed"],"prototypes":counts["prototype_created"],"prototype_evaluations":counts["prototype_evaluated"],"crop_damage":counts["wildlife_crop_damage"],"event_counts":dict(counts),"wall_seconds":round(time.monotonic()-start,2)}
def audit(w):
    assert all(w.passable(int(a.x),int(a.y)) for a in w.living()+w.alive_animals())
    for c in w.subsurface.values():
        for k in set(c["spoil"])|set(c["collected"]):
            mass=sum(l["initial"]-l["remaining"] for l in c["layers"] if l["material"]==k)
            assert abs(mass-c["spoil"].get(k,0)-c["collected"].get(k,0))<1e-7
    for aq in w.aquifers.values():
        assert -1e-8<=aq["water"]<=aq["capacity"]+1e-8
        assert abs(aq["initial"]+aq["recharged"]-aq["withdrawn"]-aq["water"])<1e-6
    for s in w.settlements:
        for k in ("food","water","wood","stone","clay","soil","sand","coal","ore_copper","ore_iron"):assert getattr(s,k)>=-1e-8
    for a in w.agents:
        assert all(v>=-1e-8 for v in a.cargo.values())
    for p in w.animals:
        assert all(.15<=v<=1 for v in p.traits.values())
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--seed",type=int,default=127);p.add_argument("--days",type=int,nargs="+",default=[100,200]);args=p.parse_args()
    w=World(args.seed);start=time.monotonic();reports=[];folder=ROOT/"tests"/"long_run";folder.mkdir(exist_ok=True);shots=ROOT/"screenshots";shots.mkdir(exist_ok=True)
    initial={"humans":len(w.living()),"animals":dict(Counter(a.species for a in w.alive_animals()))};(folder/"initial.json").write_text(json.dumps(initial,indent=2))
    targets=set(d*480 for d in args.days);last=0
    while w.tick<max(targets):
        w.step()
        if w.tick%480==0:audit(w)
        if w.tick%4800==0:
            row=summarize(w,start);reports.append(row)
            (folder/"ten_day_samples.json").write_text(json.dumps(reports,indent=2))
            print(json.dumps({k:row[k] for k in ("days_completed","humans","animals","animal_births","animal_deaths","discoveries","groundwater_draws","prototypes","wall_seconds")}),flush=True)
        if w.tick==900:save(w,shots/"natural-day2.json.gz")
        if w.tick in targets:
            row=summarize(w,start);(folder/f"day-{int(w.tick/480)}.json").write_text(json.dumps(row,indent=2))
            save(w,shots/f"day-{int(w.tick/480)}.json.gz")
            print(f"MILESTONE {int(w.tick/480)} DAYS VERIFIED",flush=True)
    with gzip.open(folder/"events.json.gz","wt") as f:json.dump(w.ledger,f,separators=(",",":"))
