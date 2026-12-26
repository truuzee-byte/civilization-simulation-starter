"""Controlled tests for the bounded physical and biological substrate."""
import unittest,tempfile
from pathlib import Path
from test_wildlife import setup
from test_upgrade import person
from simulation import Animal
from advancement import LIFE_HISTORY
from persistence import save,load,canonical_state

def advanced_fixture():
    w,s,a=setup();w.advancement_enabled=True
    return w,s,a

class AdvancementTests(unittest.TestCase):
    def test_hidden_column_not_available_remote(self):
        w,s,a=advanced_fixture()
        self.assertFalse(w.excavate(a,60,60));self.assertFalse(w.subsurface)
        rec=w.surface_ground(a)
        self.assertNotIn("water_depth",rec);self.assertNotIn("layers",rec)
        self.assertFalse(w.subsurface)
    def test_groundwater_contact_and_shared_reservoir(self):
        w,s,a=advanced_fixture();c=w.ground_column(20,20)
        # Controlled physical terrain, not generated success: set first layer soft and water present.
        c["layers"][0]["material"]="soil";c["layers"][0]["hardness"]=.12;c["water_depth"]=1
        self.assertEqual(w.draw_groundwater(a,20,20),0)
        for i in range(70):
            w.tick+=1;w.excavate(a,20,20)
            if c["depth"]==1:break
        self.assertEqual(c["depth"],1)
        self.assertIn("groundwater:20:20",a.resource_memory)
        aq=w.aquifers[c["aquifer"]];before=aq["water"]
        self.assertAlmostEqual(w.draw_groundwater(a,20,20),.26)
        self.assertAlmostEqual(before-aq["water"],.26);self.assertAlmostEqual(a.cargo["water"],.26)
        second=w.ground_column(21,20);second["water_depth"]=1;second["depth"]=1
        self.assertEqual(second["aquifer"],c["aquifer"]);a.x=21.5
        self.assertAlmostEqual(w.draw_groundwater(a,21,20),.26)
        self.assertAlmostEqual(before-aq["water"],.52)
        a.x=60.5;self.assertEqual(w.draw_groundwater(a,20,20),0)
    def test_extraction_conservation_and_delivery(self):
        w,s,a=advanced_fixture();c=w.ground_column(20,20)
        c["layers"][0]["material"]="ore_copper";c["layers"][0]["hardness"]=.2
        for i in range(70):
            w.tick+=1;w.excavate(a,20,20)
            if c["depth"]==1:break
        self.assertEqual(c["depth"],1);self.assertIn("ore_copper",a.material_knowledge)
        before=c["spoil"]["ore_copper"];q=w.collect_exposed(a,20,20,"ore_copper",.5)
        self.assertAlmostEqual(q,.5);self.assertAlmostEqual(c["spoil"]["ore_copper"],before-.5)
        self.assertTrue(w.deposit(a,s));self.assertAlmostEqual(s.ore_copper,.5)
    def test_prototype_composition_cost_and_physical_use(self):
        w,s,a=advanced_fixture();s.stone=1;c=w.ground_column(20,20)
        c["layers"][0]["hardness"]=.82
        self.assertFalse(w.excavate(a,20,20));self.assertEqual(a.failed_excavations,1)
        for _ in range(12):w.tick+=1;self.assertTrue(w.prototype_work(a,"stone","compact"))
        item=w.equipped(a,"tool");self.assertEqual(item["kind"],"prototype");self.assertAlmostEqual(s.stone,.5)
        self.assertFalse(w.excavate(a,20,20))
        self.assertTrue(a.prototype_trials["stone:compact"]["blocked"])
        for _ in range(12):w.tick+=1;self.assertTrue(w.prototype_work(a,"stone","broad"))
        better=w.equipped(a,"tool");before=better["durability"]
        self.assertNotEqual(better["id"],item["id"]);self.assertEqual(item["status"],"stored");self.assertAlmostEqual(s.stone,0)
        self.assertTrue(w.excavate(a,20,20));self.assertGreater(c["progress"],0)
        self.assertLess(better["durability"],before)
        self.assertTrue(a.prototype_trials["stone:broad"]["tested"])
        self.assertTrue(any(e["kind"]=="prototype_evaluated" for e in w.ledger))
    def test_research_transmission_local(self):
        w,s,a=advanced_fixture();s.stone=1;w.inspect_material(a,"stone");w.share_research(a)
        b=person(w,100.5,100.5,s);w.share_research(b);self.assertFalse(b.material_knowledge)
        b.x=b.y=20.5;w.share_research(b);self.assertIn("stone",b.material_knowledge)
    def test_inheritance_after_gestation_not_instant(self):
        w,s,a=advanced_fixture();f=w.register_animal(Animal("rabbit",20.5,20.5,sex="F"));m=w.register_animal(Animal("rabbit",20.6,20.5,sex="M"))
        f.hunger=m.hunger=10;f.traits["speed"]=.8;m.traits["speed"]=.9
        w.tick=480;w.rng.seed(1) # find actual successful conception through deterministic repeated natural opportunities
        for _ in range(50):
            w.reproduce_animals()
            if f.pregnancy:break
            w.tick+=480
        self.assertTrue(f.pregnancy);self.assertEqual(len(w.animals),2)
        due=f.pregnancy["due"];self.assertEqual(due-w.tick,LIFE_HISTORY["rabbit"][1]*480)
        w.tick=due-1;w.reproduce_animals();self.assertEqual(len(w.animals),2)
        w.tick=due;w.reproduce_animals();self.assertEqual(len(w.animals),3)
        child=w.animals[-1];self.assertEqual(child.parents,[f.id,m.id]);self.assertEqual(child.generation,1)
        self.assertTrue(.79<=child.traits["speed"]<=.91)
    def test_pair_selection_does_not_force_conception(self):
        w,s,a=advanced_fixture();a.role="livestock_keeper"
        f=w.register_animal(Animal("goat",20.5,20.5,sex="F"));m=w.register_animal(Animal("goat",20.6,20.5,sex="M"))
        for p in (f,m):p.domesticated=True;p.owner_settlement=s.id;p.hunger=10;w.observe_animal_traits(a,p)
        w.tick=120;self.assertTrue(w.husbandry_work(a));self.assertEqual(f.selected_mate,m.id);self.assertFalse(f.pregnancy)
        self.assertEqual(len(w.animals),2)
    def test_checkpoint_new_state_and_replay(self):
        w,s,a=advanced_fixture();c=w.ground_column(20,20);w.surface_ground(a);w.excavate(a,20,20)
        w.register_animal(Animal("rabbit",22.5,20.5))
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"state.gz";save(w,p);q=load(p);self.assertEqual(canonical_state(w),canonical_state(q))
            for _ in range(10):w.step();q.step()
            self.assertEqual(canonical_state(w),canonical_state(q))

if __name__=="__main__":unittest.main()
