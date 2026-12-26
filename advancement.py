"""Bounded, inspectable physical exploration and husbandry.

Synthetic game units and primitive affordances, not real engineering recipes.
All persistent state belongs to World, agents, items, settlements and animals.
"""
import hashlib, math
from collections import Counter

MATERIALS={
    "soil":{"hardness":.12,"mass":.8,"elasticity":.1},
    "sand":{"hardness":.16,"mass":.7,"elasticity":.05},
    "clay":{"hardness":.23,"mass":.9,"elasticity":.18},
    "wood":{"hardness":.35,"mass":.45,"elasticity":.68},
    "stone":{"hardness":.82,"mass":1.2,"elasticity":.12},
    "ore_copper":{"hardness":.62,"mass":1.4,"elasticity":.2},
    "ore_iron":{"hardness":.9,"mass":1.5,"elasticity":.11},
    "coal":{"hardness":.46,"mass":.6,"elasticity":.1},
}
# General geometry primitives. No named-tool recipes.
SHAPES={"broad":(.8,.5),"compact":(.4,.85),"elongated":(.6,.65),"pointed":(.95,.32)}
TRAITS=("strength","speed","tolerance","yield","temperament")
# Simulation life-history settings in game days, not veterinary calibration.
LIFE_HISTORY={"rabbit":(45,30,6,900),"deer":(210,210,100,3000),"goat":(180,150,75,3000),"cow":(300,280,100,4500),"horse":(365,330,120,6000),"wolf":(250,60,100,2600),"bear":(700,180,180,6000)}

def unit(seed,*parts):
    h=hashlib.blake2b((":".join(map(str,(seed,*parts)))).encode(),digest_size=8).digest()
    return int.from_bytes(h,"big")/2**64

def bounded(v):return max(.15,min(1.0,v))

class Advancement:
    def surface_ground(self,a):
        x,y=int(a.x),int(a.y);key=f"{x}:{y}"
        if key in a.ground_memory:return a.ground_memory[key]
        # Surface conditions are observable only beneath the observer's feet.
        wet=round(self.moisture[x][y],3);rock=round(self.elevation[x][y],3)
        ev=self.event(f"NPC {a.id} inspected soil at {x},{y}","ground_observed",actor=a,position=[x,y],surface_moisture=wet,rockiness=rock)
        rec={"x":x,"y":y,"dampness":wet,"rockiness":rock,"event":ev,"tick":self.tick}
        a.ground_memory[key]=rec
        if len(a.ground_memory)>80:del a.ground_memory[min(a.ground_memory,key=lambda k:(a.ground_memory[k]["tick"],k))]
        return rec

    def ground_column(self,x,y):
        # Engine-only physical data. Creating a column is not an NPC discovery.
        key=f"{x}:{y}"
        if key in self.subsurface:return self.subsurface[key]
        wet=self.moisture[x][y];rock=self.elevation[x][y]
        ore_zone=unit(self.seed,"ore",x//5,y//5)
        layers=[]
        for depth in range(1,7):
            u=unit(self.seed,"layer",x,y,depth)
            mat=("clay" if wet>.65 else "sand" if wet<.32 else "soil") if depth==1 else ("clay" if depth==2 and wet>.52 else "stone")
            if depth>=3 and u<.44:
                mat="ore_copper" if ore_zone<.28 else "ore_iron" if ore_zone>.72 else "coal" if .46<ore_zone<.56 else "stone"
            quantity=round(1.2+unit(self.seed,"mass",x,y,depth),5)
            layers.append({"material":mat,"initial":quantity,"remaining":quantity,"hardness":MATERIALS[mat]["hardness"]})
        # Groundwater depth is a hidden physical condition, correlated imperfectly with moisture.
        aquifer=f"{x//8}:{y//8}"
        if aquifer not in self.aquifers:
            u=unit(self.seed,"aquifer",aquifer);capacity=round(18+92*u,5)
            self.aquifers[aquifer]={"capacity":capacity,"water":capacity,"initial":capacity,"withdrawn":0.0,"recharged":0.0}
        depth=max(1,min(6,round(5-5*wet+2*unit(self.seed,"water",x,y))))
        if unit(self.seed,"dry",aquifer)<.13:depth=7
        col={"x":x,"y":y,"layers":layers,"water_depth":depth,"aquifer":aquifer,"depth":0,"progress":0.0,"spoil":{},"collected":{},"lining":0.0,"collapsed":False}
        self.subsurface[key]=col
        return col

    def record_groundwater(self,a,c):
        if not self.at_site(a,c) or c["depth"]<c["water_depth"] or c["collapsed"]:return False
        aq=self.aquifers[c["aquifer"]];q=aq["water"]
        key=f"groundwater:{c['x']}:{c['y']}"
        prior=a.resource_memory.get(key)
        if prior and self.tick-prior["tick"]<80 and (prior["quantity"]>0)==(q>0):return True
        ev=self.event(f"NPC {a.id} observed accessible groundwater","groundwater_observed",actor=a,position=[c["x"],c["y"]],depth=c["depth"],quantity=q)
        a.resource_memory[key]={"key":"groundwater","x":c["x"],"y":c["y"],"quantity":q,"tick":self.tick,"season":self.season(),"event":ev}
        return True

    def at_site(self,a,c):
        return a.alive and self.connected((a.x,a.y),(c["x"],c["y"])) and math.hypot(a.x-c["x"]-.5,a.y-c["y"]-.5)<=.8

    def excavation_power(self,a):
        item=self.equipped(a,"tool")
        if not item:return .42
        return item.get("properties",{}).get("excavation",.95 if item["kind"]=="pickaxe" else .55)

    def excavate(self,a,x,y):
        # Must be present before generating/reading hidden material.
        if not self.advancement_enabled or not a.adult or not self.passable(x,y) or math.hypot(a.x-x-.5,a.y-y-.5)>.8:return False
        c=self.ground_column(x,y);key=f"{x}:{y}"
        if c["collapsed"] or c["depth"]>=len(c["layers"]):return False
        layer=c["layers"][c["depth"]];power=self.excavation_power(a)
        # Higher hardness requires more effort. Bare hands can fail on hard rock.
        if layer["hardness"]>power+.18:
            prev=a.ground_memory.get(key) or self.surface_ground(a)
            if prev.get("blocked_depth")!=c["depth"]:
                ev=self.event(f"NPC {a.id} could not penetrate exposed layer","excavation_blocked",actor=a,position=[x,y],depth=c["depth"],observed_hardness=layer["hardness"],effort=power)
                prev.update({"blocked_depth":c["depth"],"hardness":layer["hardness"],"event":ev,"tick":self.tick})
                a.failed_excavations+=1
            item=self.equipped(a,"tool")
            if item and item["kind"]=="prototype":
                props=item["properties"];tag=f"{props['material']}:{props['shape']}"
                prior=a.prototype_trials.get(tag,{})
                if not prior.get("blocked"):
                    evidence=self.event("Prototype failed to penetrate an exposed layer","prototype_evaluated",actor=a,item=item["id"],rate=power,comparison=.42,blocked=True,position=[x,y],depth=c["depth"])
                    a.prototype_trials[tag]={"event":evidence,"rate":power,"tested":True,"blocked":True}
            return False
        a.energy=max(0,a.energy-.025)
        c["progress"]+=max(.03,.3*power*(1-layer["hardness"]*.65))
        if self.equipped(a,"tool"):self.wear_equipment(a,"tool","excavation",.025)
        if self.equipped(a,"tool") and self.equipped(a,"tool")["kind"]=="prototype":
            item=self.equipped(a,"tool");k=f"{item['properties']['material']}:{item['properties']['shape']}"
            if not a.prototype_trials.get(k,{}).get("tested"):
                ev=self.event("Prototype moved actual excavation work","prototype_work_measured",actor=a,item=item["id"],position=[x,y],depth=c["depth"],work=c["progress"])
                self.evaluate_tool_use(a,item,power,ev)
        if c["progress"]<layer["initial"]:return True
        amount=layer["remaining"];layer["remaining"]=0.0;c["progress"]=0.0;c["depth"]+=1
        mat=layer["material"];c["spoil"][mat]=c["spoil"].get(mat,0)+amount
        ev=self.event(f"NPC {a.id} exposed {mat} through digging","layer_exposed",actor=a,position=[x,y],depth=c["depth"],material=mat,quantity=amount,hardness=layer["hardness"],item=a.tool_id or None)
        rec=a.ground_memory.get(key) or self.surface_ground(a);rec.update({"depth":c["depth"],"material":mat,"hardness":layer["hardness"],"event":ev,"tick":self.tick})
        if mat not in a.material_knowledge:
            a.material_knowledge[mat]={"event":ev,"hardness":layer["hardness"],"source":"excavation"}
            self.event(f"NPC {a.id} learned an exposed material","material_discovered",actor=a,material=mat,evidence=ev)
        a.hypotheses.append({"question":"What lies below the surface?","evidence":ev,"result":mat,"tick":self.tick})
        del a.hypotheses[:-30]
        self.learn(a,"mining",.1)
        if c["depth"]>=c["water_depth"]:self.record_groundwater(a,c)
        return True

    def collect_exposed(self,a,x,y,material,quantity):
        c=self.subsurface.get(f"{x}:{y}")
        if not c or not self.at_site(a,c):return 0.0
        q=min(max(quantity,0),c["spoil"].get(material,0),max(0,6-sum(a.cargo.values())))
        if q<=0:return 0.0
        c["spoil"][material]-=q;c["collected"][material]=c["collected"].get(material,0)+q;a.cargo[material]+=q
        self.event(f"NPC {a.id} collected exposed {material}","subsurface_extracted",actor=a,position=[x,y],material=material,quantity=q)
        return q

    def draw_groundwater(self,a,x,y):
        c=self.subsurface.get(f"{x}:{y}")
        if not c or not self.at_site(a,c) or c["collapsed"] or c["depth"]<c["water_depth"]:return 0.0
        aq=self.aquifers[c["aquifer"]];q=min(.26,aq["water"],max(0,6-sum(a.cargo.values())))
        if q>0:
            aq["water"]-=q;aq["withdrawn"]+=q;a.cargo["water"]+=q
            self.event(f"NPC {a.id} drew groundwater from open excavation","groundwater_drawn",actor=a,quantity=q,position=[x,y],aquifer=c["aquifer"],depth=c["depth"])
        self.record_groundwater(a,c)
        return q

    def recharge_groundwater(self):
        if self.tick%480:return
        for key,aq in self.aquifers.items():
            # Explicit seasonal recharge flux, shared across every opening in the same region.
            rain=.8 if self.season()=="Spring" else .35 if self.season()=="Autumn" else .12
            q=min(rain,aq["capacity"]-aq["water"]);aq["water"]+=q;aq["recharged"]+=q
            if q>0:self.event("Aquifer received environmental recharge","aquifer_recharge",aquifer=key,quantity=q)

    def known_groundwater(self,a):
        candidates=[m for m in a.resource_memory.values() if m["key"]=="groundwater" and m["quantity"]>.001 and self.connected((a.x,a.y),(m["x"],m["y"]))]
        if not candidates:return None
        m=min(candidates,key=lambda m:(math.hypot(a.x-m["x"],a.y-m["y"]),m["x"],m["y"]))
        return m["x"],m["y"]

    def groundwater_work(self,a):
        if not self.advancement_enabled or not a.adult:return False
        pos=self.known_groundwater(a)
        if pos:
            self.move_agent(a,*pos,.09)
            if math.hypot(a.x-pos[0]-.5,a.y-pos[1]-.5)<=.8:
                if self.draw_groundwater(a,*pos):
                    if a.thirst>20:self.drink_cargo(a)
                else:
                    # An empty observed source cannot remain a positive claim.
                    key=f"groundwater:{pos[0]}:{pos[1]}"
                    if key in a.resource_memory:a.resource_memory[key]["quantity"]=0
                    a.dig_goal=[];return False
            return True
        if not a.dig_goal:
            observed=self.surface_ground(a)
            # Inference from observed surface dampness, not water-table access.
            if observed["dampness"]<.40 or self.tick-a.last_dig_review<100:return False
            if observed.get("blocked_depth") is not None and not self.equipped(a,"tool"):return False
            a.dig_goal=[observed["x"],observed["y"]];a.last_dig_review=self.tick
            self.event(f"NPC {a.id} hypothesized damp ground might reveal water","hypothesis_formed",actor=a,question="Can water be found beneath damp ground?",evidence=observed["event"],position=list(a.dig_goal))
        x,y=a.dig_goal
        if math.hypot(a.x-x-.5,a.y-y-.5)>.8:self.move_agent(a,x,y,.09);return True
        if self.excavate(a,x,y):
            self.decision(a,"excavating","test ground water hypothesis");return True
        a.dig_goal=[];return False

    def inspect_material(self,a,key):
        # Must possess a sample, or inspect stocked material at the depot.
        if key not in MATERIALS or (a.cargo.get(key,0)<=0 and (not self.contact(a,a.home) or getattr(a.home,key,0)<=0)):return False
        if key in a.material_knowledge:return True
        properties=dict(MATERIALS[key]);ev=self.event(f"NPC {a.id} examined material sample","material_examined",actor=a,material=key,properties=properties)
        a.material_knowledge[key]={"event":ev,**properties,"source":"sample"};return True

    def prototype_work(self,a,material=None,shape=None):
        """Compose a single-material object with chosen geometry; no named-tool unlock."""
        if not self.advancement_enabled or not a.adult or not a.home:return False
        s=a.home
        self.move_agent(a,s.x,s.y,.075)
        if not self.contact(a,s):return True
        if not s.depot_open:return False
        if a.prototype_job and a.prototype_job["settlement"]!=s.id:
            self.event("Prototype investment stranded","prototype_abandoned",actor=a,job=dict(a.prototype_job));a.prototype_job={}
        if not a.prototype_job:
            current=self.equipped(a,"tool")
            if current:
                pr=current.get("properties",{});trial=a.prototype_trials.get(f"{pr.get('material')}:{pr.get('shape')}",{})
                if current["kind"]!="prototype" or not trial.get("blocked"):return False
                # Relinquish a failed prototype into actual storage before trying another.
                current["status"]="stored";current["settlement"]=s.id;current["holder"]=None;s.tools["prototype"]+=1;a.tool_id=0;a.tool=""
                self.event("NPC stored an inadequate prototype before revising hypothesis","prototype_rejected",actor=a,settlement=s,item=current["id"],evidence=trial["event"])
            usable=[k for k in MATERIALS if getattr(s,k,0)>=.5]
            if not usable:return False
            for k in usable:self.inspect_material(a,k)
            # rank hypotheses using observed material characteristics and previous actual trials.
            options=[]
            for m in usable:
                for f in SHAPES:
                    k=f"{m}:{f}";trial=a.prototype_trials.get(k)
                    learned=trial["rate"] if trial else 0
                    expected=a.material_knowledge[m].get("hardness",.2)*SHAPES[f][0]+learned*.6
                    novelty= .18 if not trial else -.65 if trial.get("blocked") else -.1
                    options.append((expected+novelty+unit(self.seed,a.id,self.tick,m,f)*.1,m,f))
            _,m,f=max(options)
            m=material or m;f=shape or f
            if m not in usable or f not in SHAPES:return False
            setattr(s,m,getattr(s,m)-.5)
            ev=self.event(f"NPC {a.id} reserved material for geometry trial","prototype_started",actor=a,settlement=s,material=m,shape=f,quantity=.5,question="Can a shaped object improve work?",evidence=a.material_knowledge[m]["event"])
            a.prototype_job={"event":ev,"material":m,"shape":f,"work":0.0,"settlement":s.id}
        j=a.prototype_job;j["work"]+=.5
        if j["work"]<6:return True
        m,f=j["material"],j["shape"];p=MATERIALS[m];contact,stability=SHAPES[f]
        # Emergent property from chosen physical traits, not a recipe lookup or luck.
        rate=round(.25+1.25*p["hardness"]*contact*stability,4)
        durability=round(3+10*p["hardness"]*stability,3)
        ident=self.next_item_id;self.next_item_id+=1
        item={"id":ident,"kind":"prototype","holder":a.id,"settlement":None,"status":"equipped","materials":{m:.5},"durability":durability,"creation":j["event"],"properties":{"excavation":rate,"shape":f,"material":m}}
        self.items[str(ident)]=item;a.tool_id=ident;a.tool="prototype"
        ev=self.event(f"NPC {a.id} formed an experimental object","prototype_created",actor=a,settlement=s,item=ident,material=m,shape=f,quantity=.5,experiment=j["event"])
        a.prototype_trials[f"{m}:{f}"]={"event":ev,"rate":0.0,"tested":False}
        a.prototype_job={};self.metrics["tools"]+=1;return True

    def evaluate_tool_use(self,a,item,rate,evidence):
        if not item or item["kind"]!="prototype":return
        prop=item["properties"];k=f"{prop['material']}:{prop['shape']}"
        previous=a.prototype_trials.get(k,{})
        if previous.get("tested"):return
        ev=self.event(f"NPC {a.id} evaluated prototype during actual work","prototype_evaluated",actor=a,item=item["id"],rate=rate,evidence=evidence,comparison=.42)
        a.prototype_trials[k]={"event":ev,"rate":rate,"tested":True}

    def advancement_work(self,a):
        if not self.advancement_enabled or not a.adult:return False
        if a.prototype_job:return self.prototype_work(a)
        if a.dig_goal:
            x,y=a.dig_goal
            if math.hypot(a.x-x-.5,a.y-y-.5)>.8:self.move_agent(a,x,y);return True
            c=self.subsurface.get(f"{x}:{y}")
            if c and c["depth"]>=c["water_depth"] and self.known_groundwater(a):a.dig_goal=[];return False
            item=self.equipped(a,"tool");prior=len(self.ledger)
            if self.excavate(a,x,y):
                self.decision(a,"excavating","independent ground investigation")
                # Actual use is recorded within excavate, not inferred from intent.
                c=self.subsurface.get(f"{x}:{y}")
                if c and c["depth"]>=1:
                    mat=c["layers"][c["depth"]-1]["material"]
                    if mat not in ("soil","sand") and a.cargo.get(mat,0)<.3:self.collect_exposed(a,x,y,mat,.3)
                return True
            a.dig_goal=[];return False
        # The opportunity is selected from personal curiosity and observed obstacles,
        # not an assigned technological stage.
        tool=self.equipped(a,"tool")
        pr=tool.get("properties",{}) if tool else {}
        reconsider=bool(tool and tool["kind"]=="prototype" and a.prototype_trials.get(f"{pr.get('material')}:{pr.get('shape')}",{}).get("blocked"))
        if a.failed_excavations and (not tool or reconsider) and a.home and self.tick-a.last_research_tick>100:
            a.last_research_tick=self.tick
            if self.prototype_work(a):self.decision(a,"experimenting","previous digging obstacle");return True
        if a.hunger>32 or a.thirst>32 or a.energy<45 or self.tick-a.last_research_tick<180:return False
        if not self.chance(.003+min(.012,a.ambitions.get("mining",0)*.003)):return False
        a.last_research_tick=self.tick;rec=self.surface_ground(a)
        a.dig_goal=[rec["x"],rec["y"]]
        self.event(f"NPC {a.id} asked what lies underfoot","hypothesis_formed",actor=a,question="What can be exposed beneath the soil?",evidence=rec["event"],position=list(a.dig_goal))
        return True

    def share_research(self,a):
        if not self.contact(a,a.home):return
        s=a.home
        for key,value in a.material_knowledge.items():
            tag="material:"+key
            if tag not in s.research_records:
                ev=self.event(f"NPC {a.id} shared material observation","research_shared",actor=a,settlement=s,topic=tag,evidence=value["event"])
                s.research_records[tag]={**value,"event":ev}
        for key,value in a.prototype_trials.items():
            tag="trial:"+key
            if value.get("tested") and tag not in s.research_records:
                ev=self.event(f"NPC {a.id} shared measured trial","research_shared",actor=a,settlement=s,topic=tag,evidence=value["event"])
                s.research_records[tag]={**value,"event":ev}
        for tag,value in s.research_records.items():
            mode,key=tag.split(":",1);dest=a.material_knowledge if mode=="material" else a.prototype_trials
            if key not in dest:
                ev=self.event(f"NPC {a.id} learned research report","research_received",actor=a,settlement=s,topic=tag,evidence=value["event"])
                dest[key]={**value,"event":ev}

    def regenerate_surface(self):
        # Daily seasonal productivity and precipitation are explicit fluxes.
        # No reserve increases simply because humans or animals are dying.
        if self.tick%480:return
        plant_growth=water_inflow=0.0
        seasonal={"Spring":1.0,"Summer":.55,"Autumn":.45,"Winter":.05}[self.season()]
        for x,col in enumerate(self.resources):
            for y,r in enumerate(col):
                if self.tiles[x][y]==self.water_tile:
                    q=max(0,min(80-r.get("water",0),.18+.55*seasonal))
                    if q:r["water"]+=q;water_inflow+=q
                elif r.get("fertility",0)>0:
                    cap=1+r["fertility"]*.8
                    q=max(0,min(cap-r.get("plants",0),(.06+.075*r["fertility"])*seasonal*(.4+self.moisture[x][y])))
                    if q:r["plants"]+=q;plant_growth+=q
        self.event("Seasonal resource flux","environmental_regeneration",plants=round(plant_growth,6),surface_water=round(water_inflow,6),season=self.season())

    def animal_water_work(self,an):
        if an.thirst<38:
            an.drink_target=[];an.drink_route=[];an.water_route_goal=[];return False
        if (not an.drink_target or self.tick-an.last_water_review>=160) and self.tick-an.last_water_review>=45:
            an.last_water_review=self.tick;x,y=int(an.x),int(an.y);candidates=[]
            for nx in range(max(0,x-6),min(len(self.tiles),x+7)):
                for ny in range(max(0,y-6),min(len(self.tiles[0]),y+7)):
                    if not self.connected((x,y),(nx,ny)):continue
                    if any(self.resources[wx][wy].get("water",0)>.001 for wx,wy in self.water_neighbors(nx,ny)):
                        candidates.append((math.hypot(an.x-nx-.5,an.y-ny-.5),nx,ny))
            if candidates:
                _,nx,ny=min(candidates)
                if an.drink_target!=[nx,ny]:an.drink_target=[nx,ny];an.drink_route=[];an.water_route_goal=[]
        if not an.drink_target:
            if an.thirst>52:
                an.action="searching water";self.habitat_move(an);return True
            return False
        nx,ny=an.drink_target
        if math.hypot(an.x-nx-.5,an.y-ny-.5)>.6:
            # Reach the sensed shore along actual passable land, not a blocked straight line.
            if an.water_route_goal!=[nx,ny]:
                route=self.path((int(an.x),int(an.y)),(nx,ny))
                if route is None:an.drink_target=[];return False
                an.drink_route=[[int(an.x)+.5,int(an.y)+.5]]+[list(k) for k in route];an.water_route_goal=[nx,ny]
            target=an.drink_route[0] if an.drink_route else [nx+.5,ny+.5]
            self.move_animal(an,*target,.07);an.action="seeking water"
            if an.drink_route and math.hypot(an.x-target[0],an.y-target[1])<1e-7:an.drink_route.pop(0)
            return True
        for wx,wy in self.water_neighbors(nx,ny):
            q=min(.16,self.resources[wx][wy].get("water",0))
            if q>0:
                self.resources[wx][wy]["water"]-=q;an.thirst=max(0,an.thirst-q*12);an.action="drinking";return True
        an.drink_target=[];an.drink_route=[];an.water_route_goal=[];return False

    def initialize_traits(self,an):
        if not an.traits:
            an.traits={k:round(.35+.6*unit(self.seed,"trait",an.id,k),4) for k in TRAITS}

    def offspring_traits(self,child,mother,father):
        child.parents=[mother.id,father.id];child.generation=max(mother.generation,father.generation)+1
        child.traits={k:round(bounded((mother.traits[k]+father.traits[k])/2+(unit(self.seed,"mutation",child.id,k)-.5)*.12),4) for k in TRAITS}

    def observe_animal_traits(self,a,p):
        if not self.visible_to(a,p,1.5):return False
        key=str(p.id)
        if key in a.animal_trait_memory:return True
        # Measurable phenotype, not access to a genome.
        phenotype=dict(p.traits)
        ev=self.event(f"NPC {a.id} inspected animal characteristics","animal_traits_observed",actor=a,animal=p.id,phenotype=phenotype)
        a.animal_trait_memory[key]={"event":ev,"traits":phenotype,"species":p.species,"tick":self.tick}
        return True

    def husbandry_work(self,a):
        if not self.advancement_enabled or not a.home:return False
        herd=[p for p in self.wildlife_neighbors(a,8,False) if p.domesticated and p.owner_settlement==a.home.id]
        if not herd:return False
        for p in herd:
            if self.visible_to(a,p,1.5):self.observe_animal_traits(a,p)
        # Care before selection: feed an actually hungry, visible animal.
        hungry=[p for p in herd if p.hunger>32]
        if hungry:
            p=max(hungry,key=lambda p:p.hunger)
            if a.cargo.get("food",0)<.2:
                self.move_agent(a,a.home.x,a.home.y,.08)
                if self.contact(a,a.home) and a.home.food>=.25:
                    a.home.food-=.25;a.cargo["food"]+=.25
                    self.event("Actual feed loaded for herd","animal_feed_loaded",actor=a,settlement=a.home,quantity=.25)
                return True
            self.move_agent(a,p.x,p.y,.08)
            if self.visible_to(a,p,1.2) and self.tick-p.last_taming_tick>=20:
                a.cargo["food"]-=.2;self.consume_farm_lots(a,.2);p.hunger=max(0,p.hunger-3);p.last_taming_tick=self.tick
                self.event("Keeper supplied physical feed","animal_fed",actor=a,animal=p.id,quantity=.2)
            return True
        if self.tick-a.last_breeding_review<120:return False
        a.last_breeding_review=self.tick
        known=[p for p in herd if str(p.id) in a.animal_trait_memory and p.age>=LIFE_HISTORY[p.species][0]*480 and p.health>70]
        if len(known)<2:
            unknown=next((p for p in herd if str(p.id) not in a.animal_trait_memory),None)
            if unknown:self.move_agent(a,unknown.x,unknown.y,.075);return True
            return False
        # Goal derived from personal interests and locally observed husbandry outcomes.
        if not a.breeding_goal:
            choices={"strength":a.ambitions.get("building",0),"speed":a.ambitions.get("scouting",0),"yield":a.ambitions.get("farming",0),"temperament":a.ambitions.get("teaching",0),"tolerance":a.ambitions.get("animal_handling",0)}
            a.breeding_goal=max(choices,key=lambda k:(choices[k],unit(self.seed,a.id,k)))
            self.event(f"NPC {a.id} formed a herd development objective","breeding_goal",actor=a,trait=a.breeding_goal,evidence=[a.animal_trait_memory[str(p.id)]["event"] for p in known])
        trait=a.breeding_goal
        pairs=[(f,m) for f in known if f.sex=="F" for m in known if m.sex=="M" and f.species==m.species and not f.pregnancy and f.id not in m.parents and m.id not in f.parents and not set(f.parents)&set(m.parents)]
        if not pairs:return False
        f,m=max(pairs,key=lambda pair:sum(a.animal_trait_memory[str(p.id)]["traits"][trait] for p in pair))
        self.move_agent(a,f.x,f.y,.075)
        if not self.visible_to(a,f,1.5) or not self.visible_to(a,m,5):return True
        if math.hypot(f.x-m.x,f.y-m.y)>2.5:
            # Move only by actual animal following via existing locomotion; never teleport.
            m.herd_target=[f.x,f.y];m.herd_until=self.tick+100
        f.selected_mate=m.id;f.selection_actor=a.id;f.selection_until=self.tick+480
        self.event(f"NPC {a.id} selected observed breeding pair","breeding_pair_selected",actor=a,parents=[f.id,m.id],trait=trait,evidence=[a.animal_trait_memory[str(p.id)]["event"] for p in (f,m)])
        return True

    def reproduce_animals(self):
        # Gestation remains real elapsed game time; birth is not an instant selection reward.
        for mother in list(self.animals):
            if not mother.alive or mother.sex!="F":continue
            if mother.pregnancy:
                if mother.health<30 or mother.hunger>95:
                    mother.pregnancy={};self.event("Animal pregnancy lost under biological pressure","animal_pregnancy_lost",animal=mother.id);continue
                if self.tick>=mother.pregnancy["due"]:
                    gest=mother.pregnancy;father=self.animal_by_id(gest["father"])
                    if not father:mother.pregnancy={};continue
                    child=type(mother)(mother.species,mother.x,mother.y)
                    self.register_animal(child);child.age=1;child.hunger=25;self.offspring_traits(child,mother,father)
                    # Birth into a managed herd isn't an inherited bond or rider readiness.
                    if mother.domesticated:child.owner_settlement=mother.owner_settlement
                    mother.pregnancy={};mother.last_birth=self.tick
                    self.event(f"{mother.species} offspring born after gestation","wildlife_birth",animal=child.id,parents=child.parents,traits=dict(child.traits),generation=child.generation,selection=gest.get("selection"))
                continue
            if self.tick%480 or mother.age<LIFE_HISTORY[mother.species][0]*480 or mother.health<70 or mother.hunger>45 or self.tick-mother.last_birth<LIFE_HISTORY[mother.species][2]*480:continue
            from development import MATING_SEASONS
            if self.season() not in MATING_SEASONS[mother.species]:continue
            mates=[p for p in self.wildlife_neighbors(mother,2.5) if p.species==mother.species and p.sex=="M" and p.age>=LIFE_HISTORY[p.species][0]*480 and p.hunger<50 and p.health>65 and p.id not in mother.parents and mother.id not in p.parents and not set(mother.parents)&set(p.parents)]
            if mother.selected_mate and self.tick<=mother.selection_until:mates=[p for p in mates if p.id==mother.selected_mate]
            if not mates or not self.chance(.12):continue
            father=mates[0];duration=LIFE_HISTORY[mother.species][1]*480
            selection=mother.selection_actor if father.id==mother.selected_mate and self.tick<=mother.selection_until else 0
            mother.pregnancy={"father":father.id,"due":self.tick+duration,"selection":selection}
            self.event("Animal conceived after local contact","animal_conceived",animal=mother.id,father=father.id,due=mother.pregnancy["due"],selection=selection)
