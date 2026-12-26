"""Exercise development drives and actual physical/biological transitions."""
import unittest,tempfile
from pathlib import Path
from test_community import village,elect
from test_upgrade import person
from simulation import Animal
from development import DAY,GESTATION,CROP_DAYS
from persistence import save,load,canonical_state

class DevelopmentTests(unittest.TestCase):
    def setup_world(self):
        w,s,people=village();w.advancement_enabled=True
        for a in people:a.family_desire=.9
        leader=people[0];elect(w,s,people,leader)
        w.tick=DAY;ev=w.community_evaluation(s,leader,force=True)
        return w,s,people,leader,ev
    def test_ambitions_not_sated_by_survival_and_local_vision(self):
        w,s,people,leader,ev=self.setup_world()
        s.food=200;s.water=200
        w.tick+=DAY;ev=w.community_evaluation(s,leader,force=True)
        for a in people:a.ambitions["building"]=10;a.drive_weights["housing"]=4;a.drive_weights["expansion"]=.05
        w.review_vision(s,leader,ev,people)
        self.assertTrue(all(a.aspiration for a in people))
        self.assertEqual(leader.aspiration["kind"],"housing")
        self.assertEqual(s.vision["kind"],"housing")
        self.assertFalse(ev["emergency"])
        self.assertGreater(s.vision["target"],0)
        before=len(w.ledger);remote=person(w,100,100,s)
        w.refresh_aspiration(remote,s,ev);self.assertFalse(remote.aspiration);self.assertEqual(len(w.ledger),before)
        # Leader's vision influences actual construction selection, not a grant.
        self.assertFalse(s.buildings)
        w.form_strategy(s,leader,ev);self.assertEqual(s.strategy["vision"],s.vision["event"])
        self.assertEqual(s.strategy["objective"],"shelter")
        w.evaluate_strategy(s,leader);self.assertTrue(s.plan);self.assertFalse(s.buildings)
    def test_aspiration_revision_uses_reported_progress(self):
        w,s,people,leader,ev=self.setup_world()
        leader.ambitions["building"]=10;leader.drive_weights["housing"]=3.6;leader.drive_weights["expansion"]=.05;w.refresh_aspiration(leader,s,ev)
        self.assertEqual(leader.aspiration["kind"],"housing")
        previous=leader.aspiration["event"];w.tick+=DAY
        w.add_building(s,"shelter",21,20)
        ev=w.community_evaluation(s,leader,force=True);w.refresh_aspiration(leader,s,ev)
        review=next(e for e in reversed(w.ledger) if e["kind"]=="aspiration_reviewed")
        self.assertEqual(review["data"]["goal"],previous);self.assertGreater(review["data"]["delta"],0)
        self.assertGreater(leader.drive_weights["housing"],3.6)
    def test_expansion_voluntary_and_no_bootstrap_food(self):
        w,s,people,leader,ev=self.setup_world()
        s.food=s.water=500;w.tick=DAY*11
        for a in people:w.record_community_observation(a,s,force=True)
        ev=w.community_evaluation(s,leader,force=True)
        volunteer=people[1];volunteer.role="scout";volunteer.aspiration={"kind":"expansion"}
        for a in people[2:]:a.role="farmer";a.aspiration={"kind":"housing"}
        s.vision={"kind":"expansion","event":1}
        s.resource_reports={"plants:30:20":{"key":"plants","x":30,"y":20,"quantity":4,"tick":w.tick,"event":1},
          "water:31:20":{"key":"water","x":31,"y":20,"quantity":10,"tick":w.tick,"event":1}}
        w.offer_expansion(s,leader,ev,people)
        self.assertEqual(volunteer.migration,(30,20));self.assertEqual(sum(bool(a.migration) for a in people),1)
        self.assertEqual(s.food,499);self.assertEqual(s.water,499)
        for _ in range(300):
            w.tick+=1;w.travel_migration(volunteer)
            if not volunteer.migration:break
        self.assertIsNot(volunteer.home,s)
        self.assertLessEqual(volunteer.home.food+volunteer.cargo.get("food",0),1.000001)
        self.assertTrue(any(e["kind"]=="expansion_refused" for e in w.ledger))
    def test_growth_needs_elapsed_days_and_climate(self):
        w,s,people,leader,ev=self.setup_world()
        b=w.add_building(s,"farm",21,20)
        b.crop_seed=.5;b.crop_progress=16;b.crop_ready_tick=w.tick+DAY*CROP_DAYS;b.crop_moisture=24
        w.resources[21][20]["fertility"]=3
        w.elevation[21][20]=.02;w.moisture[21][20]=1
        for i in range(29):
            w.tick+=DAY;w.crop_day(b)
        self.assertEqual(b.crop_yield,0)
        self.assertLessEqual(b.crop_maturity,29)
        for i in range(200):
            w.tick+=DAY;w.crop_day(b)
            if b.crop_yield or not b.crop_seed:break
        self.assertTrue(any(e["kind"] in ("crop_growth","crop_matured","crop_failed") for e in w.ledger))
        self.assertTrue(0<=b.crop_moisture<=24)
        self.assertNotEqual(w.climate(21,20),w.climate(100,100))
    def test_human_conception_requires_actual_elapsed_gestation(self):
        w,s,people,leader,ev=self.setup_world()
        mother=people[0];father=people[1];father.sex="M"
        for a in people[2:]:a.family_desire=0
        s.food=s.water=100
        for i in range(280):
            w.tick+=DAY;w.human_reproduction()
            if mother.pregnancy:break
        self.assertTrue(mother.pregnancy);due=mother.pregnancy["due"]
        self.assertEqual(due-w.tick,GESTATION);self.assertEqual(len(w.agents),6)
        w.tick=due-DAY;w.human_reproduction();self.assertEqual(len(w.agents),6)
        w.tick=due;w.human_reproduction();self.assertEqual(len(w.agents),7)
        self.assertEqual(w.agents[-1].parents,[mother.id,father.id])
    def test_development_checkpoint(self):
        w,s,people,leader,ev=self.setup_world()
        w.review_vision(s,leader,ev,people)
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"save.gz";save(w,p);q=load(p)
            self.assertEqual(canonical_state(w),canonical_state(q))
            for _ in range(20):w.step();q.step()
            self.assertEqual(canonical_state(w),canonical_state(q))
