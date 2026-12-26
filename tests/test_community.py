"""System 22-inspired behavioral regressions on the actual World runtime."""
import unittest, tempfile
from pathlib import Path
from test_upgrade import fixture, person
from simulation import WATER, PLAINS
from persistence import save,load,canonical_state

def village(n=6):
    w=fixture();w.governance_enabled=True
    s=w.create_settlement("Civilized",20,20)
    w.resources[20][20]["fertility"]=2
    s.food=30;s.water=20;s.wood=12;s.stone=6
    agents=[person(w,20.5+(i%2)*.1,20.5,s) for i in range(n)]
    return w,s,agents

def elect(w,s,agents,candidate):
    candidate.cargo["wood"]=1
    w.deposit(candidate,s)
    w.review_leadership(s,agents)
    assert s.leader_id==candidate.id

class Community(unittest.TestCase):
    def test_local_reports_not_remote_omniscience(self):
        w,s,agents=village()
        remote=agents[-1];remote.x=90.5;remote.y=90.5
        self.assertIsNone(w.record_community_observation(remote,s))
        for a in agents[:-1]:w.record_community_observation(a,s)
        ev=w.community_evaluation(s,agents[0])
        self.assertNotIn(str(remote.id),s.reports)
        self.assertEqual(ev["reported_workers"],5)
        self.assertTrue(ev["report_events"])
        self.assertEqual(w.ledger[ev["event"]-1]["kind"],"collective_evaluation")

    def test_shortages_excess_and_accepted_refused(self):
        w,s,agents=village()
        for a in agents:a.role="woodcutter";w.record_community_observation(a,s)
        s.water=0;s.food=0;w.tick=40
        for a in agents:w.record_community_observation(a,s,force=True)
        ev=w.community_evaluation(s,agents[0])
        self.assertGreater(ev["shortages"]["watercollector"],0)
        self.assertGreater(ev["excess"]["woodcutter"],0)
        a=agents[1];a.thirst=80
        self.assertFalse(w.propose_responsibility(s,a,ev,"watercollector",agents[0]))
        self.assertEqual(a.role,"woodcutter")
        b=agents[2];self.assertTrue(w.propose_responsibility(s,b,ev,"watercollector",agents[0]))
        self.assertEqual(b.role,"watercollector");self.assertTrue(b.responsibility)
        w.tick+=1;w.agent_logic();self.assertEqual(b.role,"watercollector")
        self.assertTrue(any(e["kind"]=="responsibility_refused" for e in w.ledger))

    def test_independent_goals_and_succession(self):
        w,s,agents=village()
        a=agents[0];a.skills["farming"]=20;a.ambitions["farming"]=20
        elect(w,s,agents,a);ev=w.community_evaluation(s,a);w.form_strategy(s,a,ev)
        self.assertEqual(s.strategy["objective"],"farm")
        self.assertEqual(s.strategy["status"],"proposed")
        old_id=s.strategy["id"]
        b=agents[1];b.skills["building"]=30;b.ambitions["building"]=30;b.skills["farming"]=0
        w.kill_agent(a,"controlled fixture");b.cargo["wood"]=1;w.deposit(b,s)
        w.tick=20;w.review_leadership(s,agents)
        self.assertEqual(s.leader_id,b.id)
        w.evaluate_strategy(s,b);self.assertEqual(s.strategy["status"],"abandoned")
        self.assertEqual(s.institution_history[-1]["goal_id"],old_id)
        ev=w.community_evaluation(s,b);w.form_strategy(s,b,ev)
        self.assertEqual(s.strategy["objective"],"shelter")

    def test_strategic_farm_real_chain_and_conservation(self):
        w,s,agents=village()
        a=agents[0];a.skills["farming"]=20;a.ambitions["farming"]=20
        for x in range(15,26):
            for y in range(15,26):
                w.resources[x][y]["fertility"]=0
        w.resources[20][20]["fertility"]=2;w.resources[24][20]["fertility"]=2
        elect(w,s,agents,a);ev=w.community_evaluation(s,a);w.form_strategy(s,a,ev);w.evaluate_strategy(s,a)
        self.assertEqual(s.strategy["status"],"building");self.assertEqual(s.buildings,[])
        b=agents[1];initial_material=s.wood+s.plan["reserved"]["wood"]
        for i in range(400):
            w.tick+=1;w.build(b)
            if s.buildings:break
        self.assertEqual(len(s.buildings),1);farm=s.buildings[0]
        self.assertAlmostEqual(s.wood+farm.invested_wood,initial_material)
        self.assertEqual(s.strategy["status"],"cultivation")
        self.assertTrue(any(e["kind"]=="construction_material_delivered" for e in w.ledger))
        food_before=s.food
        for i in range(600):
            w.tick+=1;w.farm(b)
            if any(e["kind"]=="farm_harvest" for e in w.ledger):break
        self.assertTrue(b.cargo["food"]>0)
        self.assertEqual(s.strategy["status"],"cultivation")
        self.assertAlmostEqual(s.food,food_before-.5)
        self.assertFalse(w.deposit(b,s))
        for _ in range(100):
            w.move_agent(b,s.x,s.y,.1)
            if w.contact(b,s):break
        self.assertTrue(w.deposit(b,s))
        self.assertEqual(s.strategy["status"],"completed")
        self.assertEqual(s.institution_history[-1]["status"],"completed")
        self.assertTrue(any(e["kind"]=="farm_plant" for e in w.ledger))
        self.assertTrue(any(e["kind"]=="farm_cultivate" for e in w.ledger))
        self.assertGreater(s.food,food_before-.5)

    def test_water_source_and_dependent_delivery(self):
        w,s,agents=village()
        w.tiles[21][20]=WATER;w.resources[21][20]["water"]=4;w.rebuild_navigation()
        collector=agents[0];collector.x=20.5;collector.y=20.5
        w.collect_water(collector)
        self.assertAlmostEqual(w.resources[21][20]["water"]+collector.cargo["water"],4)
        self.assertGreater(collector.cargo["water"],0)
        stock=s.water;amount=collector.cargo["water"]
        self.assertTrue(w.deposit(collector,s));self.assertAlmostEqual(s.water,stock+amount)
        child=agents[1];child.age_days=10;child.hunger=60;child.thirst=60
        caregiver=agents[2];caregiver.role="caregiver"
        food,water=s.food,s.water
        w.care_work(caregiver);self.assertEqual(caregiver.care_target,child.id)
        self.assertAlmostEqual(s.food+caregiver.care_cargo["food"],food)
        self.assertAlmostEqual(s.water+caregiver.care_cargo["water"],water)
        w.care_work(caregiver)
        self.assertAlmostEqual(s.food+child.cargo["food"],food)
        self.assertAlmostEqual(s.water+child.cargo["water"],water)
        self.assertTrue(w.drink_cargo(child));self.assertLess(child.thirst,60)
        self.assertTrue(any(e["kind"]=="care_transfer" for e in w.ledger))

    def test_governance_save_resume_exact(self):
        from simulation import World
        w=World(128,governance_enabled=True,wildlife_enabled=False,advancement_enabled=False)
        for _ in range(140):w.step()
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"world.gz";save(w,p);v=load(p)
            self.assertTrue(v.governance_enabled)
            self.assertEqual(canonical_state(w),canonical_state(v))
            for _ in range(80):w.step();v.step()
            self.assertEqual(canonical_state(w),canonical_state(v))

    def test_governance_observer(self):
        import pygame
        from civilization import Observer
        w,s,agents=village();elect(w,s,agents,agents[0])
        ev=w.community_evaluation(s,agents[0]);w.form_strategy(s,agents[0],ev)
        o=Observer(w);o.selected=("settlement",s.id);o.governance_view=True;o.draw()
        self.assertEqual(o.screen.get_size(),(1360,820));pygame.quit()

if __name__=="__main__":unittest.main(verbosity=2)
