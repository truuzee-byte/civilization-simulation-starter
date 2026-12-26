"""Controlled regression checks using the actual simulation; no mock outcome claims."""
import os, sys, tempfile, unittest, math, json
from pathlib import Path
from collections import defaultdict
os.environ["SDL_VIDEODRIVER"]="dummy"
os.environ["SDL_AUDIODRIVER"]="dummy"
os.environ["PYGAME_HIDE_SUPPORT_PROMPT"]="1"
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import simulation as s
from persistence import save,load,canonical_state,export_ledger

def fixture():
    w=s.World(42,governance_enabled=False,wildlife_enabled=False,advancement_enabled=False)
    w.agents=[];w.animals=[];w.settlements=[];w.buildings=[]
    w.ledger=[];w.dependencies={};w.metrics=defaultdict(int);w.events.clear()
    w.tiles=[[s.PLAINS for _ in range(s.WORLD_H)] for _ in range(s.WORLD_W)]
    w.rebuild_navigation()
    return w

def person(w,x,y,home=None):
    return w.register_agent(s.Agent(s.CIV,x,y,25*270,"F",home=home))

class Regression(unittest.TestCase):
    def test_remote_blocked_and_local_consume(self):
        w=fixture();h=w.create_settlement(s.CIV,20,20)
        a=person(w,100.5,20.5,h);a.hunger=80
        initial=h.food
        self.assertFalse(w.consume_from_home(a));self.assertEqual(h.food,initial)
        a.x,a.y=20.5,20.5
        self.assertTrue(w.consume_from_home(a));self.assertAlmostEqual(h.food,initial-.22)
        self.assertAlmostEqual(a.hunger,77.8)
        self.assertEqual(w.dependencies[f"{a.id}:{h.id}"]["transactions"],1)
    def test_water_barrier_and_detour(self):
        w=fixture()
        for y in range(s.WORLD_H):w.tiles[12][y]=s.WATER
        w.rebuild_navigation();a=person(w,11.9,10.1)
        self.assertFalse(w.move_agent(a,14,10,.3));self.assertEqual(a.x,11.9)
        w.tiles[12][13]=s.PLAINS;w.rebuild_navigation()
        for i in range(100):
            self.assertTrue(w.move_agent(a,14,10,.4))
            self.assertTrue(w.passable(int(a.x),int(a.y)))
        self.assertLess(s.dist((a.x,a.y),(14.5,10.5)),.01)
        self.assertGreaterEqual(w.metrics["blocked_routes"],1)
    def test_unique_roles_stable(self):
        w=fixture();h=w.create_settlement(s.CIV,20,20)
        members=[person(w,20.5,20.5,h) for i in range(15)]
        for sk in s.SKILLS:members[0].skills[sk]=100
        # Skills alone cannot elect anyone. Witness a real delivery.
        w.assign_roles()
        self.assertEqual(h.leader_id,0)
        members[0].cargo["wood"]=1
        self.assertTrue(w.deposit(members[0],h))
        w.tick=120
        for i in range(4):w.assign_roles()
        titles=[a.title for a in members if a.title]
        self.assertEqual(set(titles),{"leader","quartermaster","general","teacher"})
        self.assertEqual(len(titles),4)
        self.assertEqual(h.leader_id,members[0].id)
        self.assertEqual(sum(e["kind"]=="leadership_changed" for e in w.ledger),1)
        self.assertTrue(all(e["data"]["evidence"] for e in w.ledger if e["kind"]=="leadership_changed"))

    def test_leadership_succession_from_local_evidence(self):
        w=fixture();h=w.create_settlement(s.CIV,20,20)
        a,b,c,d=[person(w,20.5,20.5,h) for _ in range(4)]
        remote=person(w,100.5,100.5,h)
        a.cargo["wood"]=2;w.deposit(a,h)
        self.assertFalse(remote.witnessed)
        w.assign_roles();self.assertEqual(h.leader_id,a.id)
        b.cargo["wood"]=2;w.deposit(b,h)
        w.kill_agent(a,"controlled fixture")
        w.tick=20;w.assign_roles()
        self.assertEqual(h.leader_id,b.id)
        self.assertEqual(sum(p.title=="leader" for p in w.living()),1)
        event=[e for e in w.ledger if e["kind"]=="leadership_changed"][-1]
        self.assertEqual(event["data"]["previous"],a.id)
        self.assertEqual(event["data"]["current"],b.id)
        self.assertTrue(event["data"]["evidence"])
        w.tick=600;w.assign_roles()
        self.assertEqual(h.leader_id,0)
        self.assertFalse(any(p.title=="leader" for p in w.living()))
    def test_leader_proposal_is_not_automatic_obedience(self):
        w=fixture();h=w.create_settlement(s.CIV,20,20)
        a,b,c,d=[person(w,20.5,20.5,h) for _ in range(4)]
        a.cargo["wood"]=1;w.deposit(a,h);w.assign_roles()
        self.assertEqual(h.leader_id,a.id)
        h.food=1;w.leader_work(a)
        self.assertEqual(h.leadership_priority,"food")
        proposal=h.leadership_decision_id
        self.assertGreater(proposal,0)
        b.last_role_tick=-120;c.last_role_tick=-120;d.last_role_tick=-120
        d.hunger=80
        w.assign_roles()
        follow=[e for e in w.ledger if e["kind"]=="leadership_follow"]
        self.assertTrue(any(e["actor"]==b.id and e["data"]["decision"]==proposal for e in follow))
        self.assertFalse(any(e["actor"]==d.id for e in follow))
        self.assertEqual(b.role,"forager")

    def test_resource_conservation_and_contact(self):
        w=fixture();h=w.create_settlement(s.CIV,20,20);a=person(w,30.5,20.5,h)
        w.resources[30][20]["wood"]=1.0
        self.assertAlmostEqual(w.harvest(a,"wood",(30,20),2),1)
        self.assertEqual(w.resources[30][20]["wood"],0);self.assertEqual(a.cargo["wood"],1);self.assertEqual(h.wood,0)
        self.assertFalse(w.deposit(a,h));self.assertEqual(h.wood,0)
        a.x,a.y=20.5,20.5;self.assertTrue(w.deposit(a,h));self.assertEqual(h.wood,1);self.assertEqual(a.cargo["wood"],0)
    def test_construction_requires_worker(self):
        w=fixture();h=w.create_settlement(s.CIV,20,20);a=person(w,20.5,20.5,h);h.wood=8
        w.settlement_logic();self.assertTrue(h.plan);self.assertEqual(len(w.buildings),0)
        for _ in range(10):w.settlement_logic()
        self.assertEqual(len(w.buildings),0)
        for _ in range(240):w.build(a)
        self.assertEqual(len(w.buildings),1);self.assertEqual(w.buildings[0].kind,"campfire")
        self.assertFalse(h.plan);self.assertEqual(h.wood,6)
    def test_trade_actual_two_leg_and_conservation(self):
        w=fixture();src=w.create_settlement(s.CIV,20,20);dst=w.create_settlement(s.FREE,25,20)
        src.food=12;dst.food=2;dst.wood=8
        a=person(w,20.5,20.5,src)
        w.trade(a);self.assertEqual(a.trade_phase,"outbound");self.assertEqual(src.food,9);self.assertEqual(dst.food,2)
        for i in range(100):
            w.trade(a)
            if a.trade_phase=="return":break
        self.assertEqual(a.trade_phase,"return");self.assertEqual(src.wood,0)
        self.assertEqual(dst.food,5);self.assertEqual(a.cargo["wood"],3)
        for _ in range(100):
            w.trade(a)
            if not a.trade_phase:break
        self.assertEqual(a.trade_phase,"");self.assertEqual(src.wood,3)
        self.assertEqual(src.food+dst.food+a.cargo["food"],14)
        self.assertEqual(src.wood+dst.wood+a.cargo["wood"],8)
    def test_depot_closure_records_users_and_alternative(self):
        w=fixture();h=w.create_settlement(s.CIV,20,20);a=person(w,20.5,20.5,h)
        a.hunger=70;self.assertTrue(w.consume_from_home(a));stock=h.food
        self.assertTrue(w.set_depot_open(h,False));self.assertFalse(w.consume_from_home(a));self.assertEqual(h.food,stock)
        w.resources[20][20]["plants"]=2
        w.agent_logic();self.assertEqual(a.action,"foraging")
        self.assertLess(w.resources[20][20]["plants"],2)
        close=next(e for e in w.ledger if e["kind"]=="depot_close")
        self.assertEqual(close["data"]["historical_users"],[a.id])
        self.assertTrue(w.set_depot_open(h,True)); self.assertTrue(w.consume_from_home(a))
    def test_migration_home_changes_only_after_arrival(self):
        w=fixture();h=w.create_settlement(s.CIV,20,20);a=person(w,20.5,20.5,h);a.migration=(25,20)
        w.travel_migration(a);self.assertIs(a.home,h)
        for i in range(100):
            w.travel_migration(a)
            if not a.migration:break
        self.assertNotEqual(a.home.id,h.id);self.assertEqual((a.home.x,a.home.y),(25,20))
        self.assertLess(s.dist((a.x,a.y),(25.5,20.5)),1)
    def test_save_resume_exact(self):
        w=s.World(7,governance_enabled=False,wildlife_enabled=False,advancement_enabled=False)
        for _ in range(120):w.step()
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"state.json.gz";save(w,p);v=load(p)
            self.assertEqual(canonical_state(w),canonical_state(v))
            for _ in range(40):w.step();v.step()
            self.assertEqual(canonical_state(w),canonical_state(v))
            export_ledger(v,Path(d)/"events.json")
            self.assertEqual(len(json.loads((Path(d)/"events.json").read_text())["events"]),len(v.ledger))
    def test_same_seed_reproducible(self):
        a=s.World(127,governance_enabled=False,wildlife_enabled=False,advancement_enabled=False);b=s.World(127,governance_enabled=False,wildlife_enabled=False,advancement_enabled=False)
        for _ in range(100):a.step();b.step()
        self.assertEqual(canonical_state(a),canonical_state(b))
    def test_headless_render_controls(self):
        import pygame
        from civilization import Observer
        w=s.World(42,governance_enabled=False,wildlife_enabled=False,advancement_enabled=False)
        for _ in range(120):w.step()
        o=Observer(w);o.cycle();o.draw()
        self.assertEqual(o.screen.get_size(),(1360,820))
        self.assertNotEqual(o.screen.get_at((12,12)),o.screen.get_at(o.pos(o.entity().x,o.entity().y)))
        before=w.tick
        o.control(pygame.event.Event(pygame.KEYDOWN,key=pygame.K_PERIOD,mod=0))
        self.assertEqual(w.tick,before+1);self.assertTrue(w.paused)
        o.cycle(settlement=True);o.draw()
        pygame.quit()

if __name__=="__main__":unittest.main(verbosity=2)
