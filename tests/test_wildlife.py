"""Controlled behavior checks on the actual wildlife runtime."""
import unittest, tempfile
from pathlib import Path
from test_upgrade import fixture,person
from simulation import Animal,World,CIV
from persistence import save,load,canonical_state

def setup():
    w=fixture();w.wildlife_enabled=True;w.adaptation_enabled=True;w.governance_enabled=True
    s=w.create_settlement(CIV,20,20);a=person(w,20.5,20.5,s)
    return w,s,a

class WildlifeTests(unittest.TestCase):
    def test_discover_materials_work_and_equip(self):
        w,s,a=setup();s.wood=3
        self.assertFalse(w.craft_equipment(a,"club"))
        p=w.register_animal(Animal("wolf",80.5,80.5))
        self.assertIsNone(w.record_sighting(a,p));self.assertFalse(w.craft_equipment(a,"club"))
        p.x,p.y=25.5,20.5
        obs=w.record_sighting(a,p);self.assertIsNotNone(obs)
        w.rng.seed(0) # fixed controlled successful experiment draw
        self.assertTrue(w.craft_equipment(a,"club"));self.assertEqual(s.wood,2)
        self.assertFalse(w.items)
        for _ in range(30):
            w.tick+=1;w.craft_equipment(a,"club")
            if w.items:break
        self.assertEqual(len(w.items),1);self.assertEqual(s.wood,2)
        self.assertIsNotNone(w.equipped(a,"weapon"));self.assertEqual(sum(s.weapons.values()),0)
        self.assertIn("club",s.equipment_knowledge)
        b=person(w,100.5,100.5,s);w.share_wildlife_knowledge(b);self.assertFalse(b.equipment_knowledge)
        b.x,b.y=20.5,20.5;w.share_wildlife_knowledge(b);self.assertIn("club",b.equipment_knowledge)
        self.assertFalse(w.equip_local_item(b,"weapon"))
    def test_failed_experiment_consumes_investment(self):
        w,s,a=setup();s.wood=1
        p=w.register_animal(Animal("wolf",25.5,20.5));w.record_sighting(a,p)
        w.rng.seed(1) # documented deterministic failed trial draw
        for _ in range(20):w.tick+=1;w.craft_equipment(a,"club")
        self.assertEqual(s.wood,0);self.assertFalse(w.items)
        self.assertNotIn("club",a.equipment_knowledge)
        self.assertTrue(any(e["kind"]=="equipment_experiment_failed" for e in w.ledger))
    def test_contact_defense_and_real_damage(self):
        w,s,a=setup();p=w.register_animal(Animal("wolf",20.7,20.5));s.wood=1
        w.record_sighting(a,p)
        w.rng.seed(0) # fixed controlled successful experiment draw
        for _ in range(20):
            w.tick+=1;w.craft_equipment(a,"club")
            if w.items:break
        item=w.equipped(a,"weapon");self.assertIsNotNone(item)
        p.x=40;self.assertFalse(w.wildlife_counter(a,p));self.assertEqual(p.health,100)
        p.x=20.7;w.tick+=12
        self.assertTrue(w.predator_hit_human(p,a));self.assertEqual(a.health,78)
        self.assertLess(p.health,100);self.assertEqual(item["durability"],11)
        # A weapon does not guarantee survival.
        a.health=10;w.tick+=12;p.x=20.7
        w.predator_hit_human(p,a);self.assertFalse(a.alive);self.assertEqual(item["status"],"lost")
    def test_retreat_from_visible_threat(self):
        w,s,a=setup();p=w.register_animal(Animal("bear",21.1,20.5))
        initial=abs(p.x-a.x)
        self.assertTrue(w.respond_to_wildlife(a));self.assertGreater(abs(p.x-a.x),initial)
        self.assertTrue(any(e["kind"]=="wildlife_avoidance" for e in w.ledger))
    def test_predation_reduces_animal_health(self):
        w,s,a=setup();a.x=a.y=100.5
        p=w.register_animal(Animal("wolf",20.5,20.5));p.hunger=80
        q=w.register_animal(Animal("rabbit",20.5,20.5));q.health=10
        for i in range(200):
            if not q.alive:break
            # stationary fixture restores contact each tick, never damage
            p.x=p.y=q.x=q.y=20.5;w.tick+=1;w.wildlife_step()
        self.assertFalse(q.alive);self.assertLess(p.hunger,80)
        self.assertTrue(any(e["kind"]=="predator_prey_attack" for e in w.ledger))
    def test_feed_bond_mount_and_unmount(self):
        w,s,a=setup();a.role="horse_tamer";a.cargo["food"]=.8
        p=w.register_animal(Animal("horse",20.5,20.5))
        for i in range(3):
            w.tick+=21;w.domestication_work(a)
        self.assertTrue(p.domesticated);self.assertEqual(p.owner_agent,a.id)
        self.assertAlmostEqual(a.cargo["food"],.2)
        self.assertTrue(a.mounted);self.assertEqual(p.rider_id,a.id)
        w.move_agent(a,22,20,.2);self.assertEqual((p.x,p.y),(a.x,a.y))
        w.kill_wildlife(p,"controlled loss");self.assertFalse(a.mounted);self.assertEqual(a.mount_id,0)
    def test_reports_organize_protection(self):
        w,s,a=setup();p=w.register_animal(Animal("wolf",25,20))
        w.record_sighting(a,p);w.share_wildlife_knowledge(a)
        e=w.community_evaluation(s,a,force=True);self.assertIn("protector",e["demand"]);self.assertIn("weaponmaker",e["demand"])
        self.assertTrue(w.propose_responsibility(s,a,e,"protector",a));self.assertEqual(a.role,"protector")
    def test_environment_communication_and_stale_resource(self):
        w,s,a=setup()
        w.resources[23][20]["wood"]=4
        w.observe_environment(a,force=True)
        self.assertIn("wood:23:20",a.resource_memory)
        b=person(w,100.5,100.5,s);w.exchange_resource_reports(b)
        self.assertNotIn("wood:23:20",b.resource_memory)
        b.x,b.y=20.5,20.5;w.exchange_resource_reports(b)
        self.assertIn("wood:23:20",b.resource_memory)
        w.resources[23][20]["wood"]=0
        self.assertEqual(b.resource_memory["wood:23:20"]["quantity"],4)
        w.tick+=200;b.x,b.y=23.5,20.5;w.observe_environment(b,force=True)
        self.assertEqual(b.resource_memory["wood:23:20"]["quantity"],0)
    def test_real_crop_consumption(self):
        w,s,a=setup();farm=w.add_building(s,"farm",21,20)
        farm.crop_seed=.5;farm.crop_yield=.6
        p=w.register_animal(Animal("deer",21.5,20.5));p.hunger=60
        w.tick=21;w.wildlife_step()
        self.assertAlmostEqual(farm.crop_yield,.45)
        self.assertLess(p.hunger,60)
        self.assertTrue(any(e["kind"]=="wildlife_crop_damage" for e in w.ledger))
    def test_territory_shift_under_seasonal_pressure(self):
        w,s,a=setup();p=w.register_animal(Animal("deer",70.5,70.5))
        p.territory=(20,20);w.month=7;p.hunger=75
        w.habitat_move(p)
        self.assertEqual(p.territory,(70,70))
        self.assertTrue(any(e["kind"]=="wildlife_migration" for e in w.ledger))
    def test_checkpoint_and_replay(self):
        w,s,a=setup();p=w.register_animal(Animal("bear",25,20));s.wood=3
        w.record_sighting(a,p);w.craft_equipment(a,"club")
        for _ in range(20):w.tick+=1;w.craft_equipment(a,"club") if not w.items else None
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/"save.gz";save(w,path);other=load(path)
            self.assertEqual(canonical_state(w),canonical_state(other))
            for _ in range(20):w.step();other.step()
            self.assertEqual(canonical_state(w),canonical_state(other))

if __name__=="__main__":unittest.main()
