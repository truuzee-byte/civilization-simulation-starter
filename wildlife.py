"""System 23 portable wildlife/adaptation methods on the authoritative World.

The equipment definitions use abstract game units and work ticks; they do not
describe real-world manufacturing. No second authority or outside model.
"""
from collections import defaultdict
from math import hypot, floor
from advancement import LIFE_HISTORY, unit

EQUIPMENT={
    "club":{"slot":"weapon","stock":{"wood":1.0},"work":8,"protection":16},
    "spear":{"slot":"weapon","stock":{"wood":1.5,"stone":.5},"work":12,"protection":24},
    "axe":{"slot":"tool","stock":{"wood":1.0,"stone":1.0},"work":12,"protection":0},
    "pickaxe":{"slot":"tool","stock":{"wood":1.0,"stone":1.0},"work":12,"protection":0},
    "prototype":{"slot":"tool","stock":{},"work":0,"protection":0},
}
PREDATORS=("wolf","bear")
PREY=("rabbit","deer","goat","cow","horse")

def distance(a,b):return hypot(a.x-b.x,a.y-b.y)

class WildlifeAdaptation:
    def register_animal(self,an):
        an.id=self.next_animal_id;self.next_animal_id+=1
        if not an.territory:an.territory=(int(an.x),int(an.y))
        if an.age==0:
            an.age=500+(an.id%17)*40
            an.hunger=15+(an.id*13)%45
        if not an.sex:an.sex="F" if an.id%2 else "M"
        if self.advancement_enabled:
            self.initialize_traits(an)
            if an.age<1200:an.age=int(LIFE_HISTORY[an.species][0]*480*(1.1+unit(self.seed,"age",an.id)*2))
            an.last_birth=-LIFE_HISTORY[an.species][2]*480
        self.animals.append(an)
        return an

    def animal_by_id(self,ident):
        return next((an for an in self.animals if an.id==ident),None)

    def visible_to(self,a,b,radius):
        # Approximate short-range sight: land component and range. No omniscient lookups.
        return b.alive and distance(a,b)<=radius and self.connected((a.x,a.y),(b.x,b.y))

    def wildlife_neighbors(self,a,radius,predator=None):
        # Spatial index generated at the start of each ecology phase. NPC sensing
        # uses the same current positions (small population; bounded list scan).
        index=getattr(self,"_animal_cells",None)
        if index is None:
            candidates=self.animals
        else:
            gx,gy=int(a.x)//8,int(a.y)//8;n=int(radius)//8+1
            candidates=[v for x in range(gx-n,gx+n+1) for y in range(gy-n,gy+n+1) for v in index.get((x,y),())]
        return [b for b in candidates if b is not a and (predator is None or b.predator==predator) and self.visible_to(a,b,radius)]

    def record_sighting(self,a,animal,kind="sighting",source=None):
        if not self.adaptation_enabled or not self.visible_to(a,animal,9):return None
        key=str(animal.id)
        prior=a.wildlife_memory.get(key)
        # Record meaningful actual encounters, not every repeated frame.
        if prior and kind=="sighting" and self.tick-prior["tick"]<80 and hypot(prior["x"]-animal.x,prior["y"]-animal.y)<3:return prior["event"]
        event=self.event(f"NPC {a.id} observed {animal.species} ({kind})","wildlife_observed",actor=a,
              animal=animal.id,species=animal.species,predator=animal.predator,position=[animal.x,animal.y],observation=kind,source=source)
        a.wildlife_memory[key]={"event":event,"tick":self.tick,"animal":animal.id,"species":animal.species,
              "predator":animal.predator,"x":animal.x,"y":animal.y,"kind":kind}
        if animal.predator:
            if prior is None or self.tick-prior["tick"]>=80:a.route_goal=None
            self.learn(a,"scouting",.025)
        # Finite remembered recent observations; the authoritative ledger retains actual history.
        if len(a.wildlife_memory)>24:
            old=min(a.wildlife_memory,key=lambda k:(a.wildlife_memory[k]["tick"],k));del a.wildlife_memory[old]
        return event

    def share_wildlife_knowledge(self,a):
        s=a.home
        if not self.adaptation_enabled or not self.contact(a,s):return
        for key,m in a.wildlife_memory.items():
            if not m["predator"] or self.tick-m["tick"]>960:continue
            prior=s.threat_reports.get(key)
            if prior and prior["source_event"]==m["event"]:continue
            if prior and prior["tick"]>=m["tick"]:continue
            ev=self.event(f"NPC {a.id} reported {m['species']} danger at depot","threat_reported",actor=a,settlement=s,
                  evidence=m["event"],position=[m["x"],m["y"]],animal=m["animal"])
            s.threat_reports[key]={**m,"source_event":m["event"],"report":ev}
        # Only on physical contact with the depot register, never remote awareness.
        for key,r in s.threat_reports.items():
            if self.tick-r["tick"]>960:continue
            prior=a.wildlife_memory.get(key)
            if not prior or prior["tick"]<r["tick"]:
                a.wildlife_memory[key]={**r,"event":r["report"],"kind":"reported"}
                a.route_goal=None
        for kind,lesson in a.equipment_knowledge.items():
            if kind not in s.equipment_knowledge:
                rec=self.event(f"NPC {a.id} shared {kind} knowledge","equipment_knowledge_shared",actor=a,settlement=s,kind_name=kind,evidence=lesson)
                s.equipment_knowledge[kind]=rec
        for kind,evidence in s.equipment_knowledge.items():
            if kind not in a.equipment_knowledge:
                a.equipment_knowledge[kind]=self.event(f"NPC {a.id} learned {kind} from local record","equipment_learned",actor=a,settlement=s,kind_name=kind,evidence=evidence)
        if a.home and self.contact(a,a.home):
            # Herbivore observation remains limited to local memory and can expire.
            for key,m in a.wildlife_memory.items():
                if not m["predator"] and self.tick-m["tick"]<=960:
                    prior=s.animal_reports.get(key)
                    if not prior or prior["tick"]<m["tick"]:s.animal_reports[key]=dict(m)

    def remembered_risk(self,a):
        costs={}
        for m in a.wildlife_memory.values():
            if not m["predator"] or self.tick-m["tick"]>480:continue
            x,y=int(m["x"]),int(m["y"])
            for nx in range(x-3,x+4):
                for ny in range(y-3,y+4):
                    d=hypot(nx-x,ny-y)
                    if d<=3:costs[(nx,ny)]=max(costs.get((nx,ny),0),2.5*(1-d/4))
        return costs

    def equipped(self,a,slot):
        ident=a.weapon_id if slot=="weapon" else a.tool_id
        item=self.items.get(str(ident))
        if item and item["holder"]==a.id and item["status"]=="equipped" and item["durability"]>0:return item
        return None

    def wear_equipment(self,a,slot,action,amount=1.0):
        item=self.equipped(a,slot)
        if not item:return False
        item["durability"]=max(0,item["durability"]-amount)
        self.event(f"NPC {a.id} used {item['kind']} for {action}","equipment_used",actor=a,item=item["id"],kind_name=item["kind"],action_name=action,durability=item["durability"])
        a.equipment_experience[item["kind"]]=a.equipment_experience.get(item["kind"],0)+1
        if item["durability"]<=0:
            item["status"]="broken"
            if slot=="weapon":a.weapon_id=0;a.weapon=""
            else:a.tool_id=0;a.tool=""
            self.event(f"NPC {a.id}'s {item['kind']} broke","equipment_broken",actor=a,item=item["id"])
        return True

    def equip_local_item(self,a,slot,preferred=None):
        if not self.adaptation_enabled or not self.contact(a,a.home) or not a.adult or self.equipped(a,slot):return False
        s=a.home
        choices=[i for i in self.items.values() if i["status"]=="stored" and i["settlement"]==s.id and EQUIPMENT[i["kind"]]["slot"]==slot and (preferred is None or i["kind"]==preferred)]
        if not choices:return False
        item=min(choices,key=lambda i:i["id"])
        item["status"]="equipped";item["holder"]=a.id;item["settlement"]=None
        if slot=="weapon":a.weapon_id=item["id"];a.weapon=item["kind"];s.weapons[item["kind"]]=max(0,s.weapons[item["kind"]]-1)
        else:a.tool_id=item["id"];a.tool=item["kind"];s.tools[item["kind"]]=max(0,s.tools[item["kind"]]-1)
        self.event(f"NPC {a.id} equipped {item['kind']} from storage","equipment_equipped",actor=a,settlement=s,item=item["id"],kind_name=item["kind"])
        return True

    def craft_equipment(self,a,preferred=None):
        if not self.adaptation_enabled or not a.adult or not a.home:return False
        s=a.home
        if a.craft_job and a.craft_job["settlement"]!=s.id:
            self.event(f"NPC {a.id} abandoned reserved craft materials","equipment_abandoned",actor=a,materials=dict(a.craft_job["materials"]),former_settlement=a.craft_job["settlement"],job=a.craft_job["event"])
            a.craft_job={}
        self.move_agent(a,s.x,s.y,.075)
        if not self.contact(a,s):return True
        if not s.depot_open or s.ruined or s.abandoned:return False
        self.share_wildlife_knowledge(a)
        if not a.craft_job:
            threats=[m for m in a.wildlife_memory.values() if m["predator"] and self.tick-m["tick"]<=960]
            # Weapon exploration is motivated by actual local danger or received evidence;
            # the advanced option requires experience using an earlier prototype.
            possible=[]
            if threats or "club" in a.equipment_knowledge:possible.append("club")
            if (a.equipment_experience.get("club",0)>=2 and threats) or "spear" in a.equipment_knowledge:possible.append("spear")
            if a.skills.get("woodcutting",0)>1.6 or "axe" in a.equipment_knowledge:possible.append("axe")
            if a.skills.get("mining",0)>1.6 or "pickaxe" in a.equipment_knowledge:possible.append("pickaxe")
            if preferred:
                if preferred not in possible:return False
                possible=[preferred]
            if not possible:return False
            # Select a useful locally supportable prototype. Actual material acquisition
            # must precede a work job. No invented stock or automatic unlocking.
            kind=possible[-1] if preferred else min(possible,key=lambda k:(sum(i["kind"]==k and i["status"]=="stored" and i["settlement"]==s.id for i in self.items.values()),possible.index(k)))
            spec=EQUIPMENT[kind]
            if any(getattr(s,k)<n for k,n in spec["stock"].items()):return False
            for k,n in spec["stock"].items():setattr(s,k,getattr(s,k)-n)
            source=max(threats,key=lambda m:m["tick"])["event"] if threats else a.equipment_knowledge.get(kind)
            job={"kind":kind,"materials":dict(spec["stock"]),"work":0.0,"required":spec["work"],"settlement":s.id,"known":kind in a.equipment_knowledge,"source":source}
            job["event"]=self.event(f"NPC {a.id} began {kind} {'crafting' if job['known'] else 'experimentation'}","equipment_started",actor=a,settlement=s,job=dict(job))
            a.craft_job=job
        job=a.craft_job
        if job["settlement"]!=s.id:return False
        job["work"]+=.5*(1+a.skills.get("crafting",0)*.01)
        self.learn(a,"crafting",.02)
        if job["work"]<job["required"]:return True
        kind=job["kind"];spec=EQUIPMENT[kind]
        if not job["known"] and self.chance(max(.05,.2-a.skills.get("crafting",0)*.01)):
            self.event(f"NPC {a.id} completed unsuccessful {kind} experiment","equipment_experiment_failed",actor=a,settlement=s,materials=dict(job["materials"]),experiment=job["event"])
            a.craft_job={};self.learn(a,"crafting",.1);return True
        ident=self.next_item_id;self.next_item_id+=1
        item={"id":ident,"kind":kind,"holder":None,"settlement":s.id,"status":"stored",
              "materials":dict(job["materials"]),"durability":12.0,"creation":job["event"]}
        self.items[str(ident)]=item
        if spec["slot"]=="weapon":s.weapons[kind]+=1
        else:s.tools[kind]+=1
        evt=self.event(f"NPC {a.id} completed real {kind} item","equipment_created",actor=a,settlement=s,item=ident,kind_name=kind,materials=dict(job["materials"]),experiment=job["event"])
        if kind not in a.equipment_knowledge:
            a.equipment_knowledge[kind]=self.event(f"NPC {a.id} discovered {kind} through completed experiment","equipment_discovered",actor=a,settlement=s,kind_name=kind,evidence=evt,motivation=job["source"])
        a.craft_job={};self.metrics["weapons" if spec["slot"]=="weapon" else "tools"]+=1
        self.share_wildlife_knowledge(a)
        self.equip_local_item(a,spec["slot"],kind)
        return True

    def protection_work(self,a):
        if not self.adaptation_enabled:return
        if self.equipped(a,"weapon"):
            self.escort_work(a);return
        if a.home:
            if a.home.wood<1 and not a.craft_job:
                self.gather_wood(a);return
            self.move_agent(a,a.home.x,a.home.y,.09)
            if self.contact(a,a.home):
                self.share_wildlife_knowledge(a)
                if self.equip_local_item(a,"weapon"):return
                if self.craft_equipment(a,"club"):return
            if self.contact(a,a.home) and a.home.wood<1:self.gather_wood(a)
        else:self.wander(a)

    def weaponmaker_work(self,a):
        if not a.home:return
        # Limit inventory to actual local needs; do not consume all wood on weapons.
        if not a.craft_job and self.contact(a,a.home):
            count=sum(i["status"]=="stored" and i["settlement"]==a.home.id and EQUIPMENT[i["kind"]]["slot"]=="weapon" for i in self.items.values())
            if count>=max(1,a.home.evaluation.get("reported_workers",1)//3):
                self.decision(a,"foraging","protection stock adequate");self.gather_plants(a);return
        kind="spear" if "spear" in a.equipment_knowledge or a.equipment_experience.get("club",0)>=2 else "club"
        if a.home.wood<1 and not a.craft_job:self.gather_wood(a);return
        if kind=="spear" and a.home.stone<.5 and not a.craft_job:self.gather_stone(a);return
        if not self.craft_equipment(a,kind):self.gather_wood(a)

    def escort_work(self,a):
        # Voluntary protection of locally seen vulnerable travelers. Once a
        # partner moves out of sight, only last observed position is available.
        target=next((b for b in self.living() if b.id==a.escort_id),None)
        if not target:
            candidates=[b for b in self.living() if b is not a and b.group==a.group and self.visible_to(a,b,5) and
                        (not b.adult or b.role in ("watercollector","caregiver","woodcutter","miner","migrant"))]
            if candidates:
                target=min(candidates,key=lambda b:(b.adult,distance(a,b),b.id))
                a.escort_id=target.id;a.escort_seen_tick=self.tick;a.escort_last=(target.x,target.y)
                self.event(f"NPC {a.id} undertook nearby protection of {target.id}","escort_started",actor=a,settlement=a.home,protected=target.id)
            else:
                a.escort_id=0
                if a.home:self.move_agent(a,a.home.x,a.home.y,.075)
                return
        if self.visible_to(a,target,8):
            a.escort_last=(target.x,target.y);a.escort_seen_tick=self.tick
            threats=self.wildlife_neighbors(a,5,True)
            danger=[p for p in threats if distance(p,target)<4]
            if danger and self.equipped(a,"weapon"):
                p=min(danger,key=lambda p:distance(a,p))
                self.move_agent(a,p.x,p.y,.105)
                if distance(a,p)<=1.25:self.wildlife_counter(a,p,protected=target.id)
                return
            if distance(a,target)>1.3:self.move_agent(a,*a.escort_last,.09)
            return
        if a.escort_last and self.tick-a.escort_seen_tick<80:self.move_agent(a,*a.escort_last,.09)
        else:
            a.escort_id=0;a.escort_last=None
            self.event(f"NPC {a.id} lost contact with protection partner","escort_lost",actor=a)

    def wildlife_counter(self,a,p,protected=None):
        if not a.alive or not p.alive or not self.visible_to(a,p,1.25) or self.tick-a.last_defense_tick<8:return False
        a.last_defense_tick=self.tick
        item=self.equipped(a,"weapon")
        strength=5+min(8,a.skills.get("fighting",0)*.6)
        if item and self.adaptation_enabled:
            strength+=EQUIPMENT[item["kind"]]["protection"]
            self.wear_equipment(a,"weapon","wildlife defense")
        before=p.health;p.health=max(0,p.health-strength)
        evidence=self.event(f"NPC {a.id} resisted {p.species}","wildlife_defense",actor=a,animal=p.id,weapon=item["id"] if item else None,
                   health_before=before,health_after=p.health,protected=protected)
        self.learn(a,"fighting",.12);self.record_sighting(a,p,"defense",evidence)
        if p.health<=0:
            self.kill_wildlife(p,"human defense",a.id)
            a.cargo["food"]+=8 if p.species=="bear" else 4
            a.cargo["hides"]+=3 if p.species=="bear" else 1
        else:
            p.fear_until=self.tick+40;p.fear_from=(a.x,a.y)
        return True

    def respond_to_wildlife(self,a):
        if not self.adaptation_enabled:return False
        see=6 if self.night() else 9
        visible=self.wildlife_neighbors(a,see)
        for p in visible:
            self.record_sighting(a,p)
        self.share_wildlife_knowledge(a)
        threats=[p for p in visible if p.predator and p.fear_until<=self.tick]
        if not threats:return False
        p=min(threats,key=lambda b:distance(a,b))
        d=distance(a,p)
        if d>3.3:return False
        if self.equipped(a,"weapon") and a.adult and a.health>35 and d<=1.25:
            self.decision(a,"defending","visible predator in contact")
            self.wildlife_counter(a,p)
            return True
        if a.role in ("protector","guard") and self.equipped(a,"weapon") and a.adult and a.health>50:
            self.decision(a,"intercepting","nearby visible predator")
            self.move_agent(a,p.x,p.y,.10)
            return True
        # Retreat to a reachable position whose distance from a *visible*
        # danger increases; no teleport, invulnerability, or scripted rescue.
        self.decision(a,"evading","observed predator")
        options=[(x+.5,y+.5) for x,y in self.neighbors(int(a.x),int(a.y))]
        if not options:return False
        q=max(options,key=lambda q: (hypot(q[0]-p.x,q[1]-p.y),-hypot(q[0]-a.x,q[1]-a.y)))
        a.route=[];a.route_goal=None
        mount=self.animal_by_id(a.mount_id) if a.mounted else None
        self.safe_step(a,*q,(.11 if a.adult else .08)*(1.9 if mount and mount.alive else 1))
        if mount and mount.alive:mount.x,mount.y=a.x,a.y
        a.route_status="evading"
        if self.tick-a.last_evade_tick>=20:
            a.last_evade_tick=self.tick
            self.event(f"NPC {a.id} chose retreat from {p.species}","wildlife_avoidance",actor=a,animal=p.id,target=list(q))
        return True

    def kill_wildlife(self,an,reason,killer=None):
        if not an.alive:return
        an.alive=False;an.health=0;an.action="dead"
        if an.rider_id:
            rider=next((a for a in self.agents if a.id==an.rider_id),None)
            if rider:rider.mounted=False;rider.mount_id=0
            an.rider_id=0
        self.event(f"{an.species} {an.id} died: {reason}","wildlife_death",animal=an.id,species=an.species,reason=reason,killer=killer,position=[an.x,an.y])

    def predator_hit_human(self,p,a):
        if not self.visible_to(p,a,1.15) or self.tick-p.last_attack_tick<12:return False
        p.last_attack_tick=self.tick;before=a.health
        # Shared hazard model for BOTH adaptation comparison arms. An actual
        # contact damages health; equip/avoidance is not an immunity rule.
        damage=35 if p.species=="bear" else 22
        a.health-=damage
        event=self.event(f"{p.species} {p.id} injured NPC {a.id}","predator_attack",actor=a,animal=p.id,
                         species=p.species,damage=damage,health_before=before,health_after=max(0,a.health),position=[a.x,a.y])
        self.metrics["wildlife_attacks"]+=1
        if self.adaptation_enabled:
            for witness in self.living():
                if self.visible_to(witness,p,7):self.record_sighting(witness,p,"attack_witnessed",event)
        if a.health<=0:
            self.kill_agent(a,f"killed by {p.species}");p.hunger=max(0,p.hunger-45)
        elif self.adaptation_enabled and a.adult and self.equipped(a,"weapon"):
            self.wildlife_counter(a,p)
        return True

    def wildlife_step(self):
        cells=defaultdict(list)
        for an in self.animals:
            if an.alive:cells[(int(an.x)//8,int(an.y)//8)].append(an)
        self._animal_cells=cells
        for an in list(self.animals):
            if not an.alive:continue
            an.target_id=0;an.target_type=""
            if self.advancement_enabled:self.initialize_traits(an)
            metabolism=(1.15-.3*an.traits.get("tolerance",.5)) if self.advancement_enabled else 1.0
            an.age+=1;an.hunger+=(.025 if an.predator else .018)*metabolism;an.thirst+=.018*metabolism
            if an.thirst>45:
                for wx,wy in self.water_neighbors(int(an.x),int(an.y)):
                    q=min(.1,self.resources[wx][wy].get("water",0))
                    if q>0:
                        self.resources[wx][wy]["water"]-=q;an.thirst=max(0,an.thirst-q*12);an.action="drinking";break
            if self.advancement_enabled and an.age>=LIFE_HISTORY[an.species][3]*480:
                self.kill_wildlife(an,"old age");continue
            if an.thirst>100:
                an.health-=.06
                if an.health<=0:self.kill_wildlife(an,"dehydration");continue
            if self.season()=="Winter" and self.resources[int(an.x)][int(an.y)].get("wood",0)<1 and not self.resources[int(an.x)][int(an.y)].get("cave",0):an.health-=.005
            if an.health<=0:self.kill_wildlife(an,"exposure");continue
            if an.hunger>100:
                an.health-=.07
                if an.health<=0:self.kill_wildlife(an,"starvation");continue
            if an.rider_id:
                rider=next((a for a in self.living() if a.id==an.rider_id),None)
                if rider:
                    an.x,an.y=rider.x,rider.y;an.action="carrying rider";continue
                an.rider_id=0
            if an.fear_until>self.tick and an.fear_from:
                dx=an.x-an.fear_from[0];dy=an.y-an.fear_from[1]
                self.move_animal(an,an.x+dx,an.y+dy,.08);an.action="retreating";continue
            if an.predator:
                if self.advancement_enabled and self.animal_water_work(an):continue
                if an.hunger<25:
                    an.action="wandering";self.animal_wander(an);continue
                reach=10 if self.night() else 8
                prey=self.wildlife_neighbors(an,reach,False)
                people=[a for a in self.living() if self.visible_to(an,a,reach)]
                targets=[(distance(an,t),0,t.id,t) for t in prey]+[(distance(an,t)+.4,1,t.id,t) for t in people]
                if not targets:an.action="searching prey";self.animal_wander(an);continue
                _,human,_,target=min(targets,key=lambda r:r[:3])
                an.action="hunting human" if human else "hunting wildlife";an.target_id=target.id;an.target_type="npc" if human else "animal"
                self.move_animal(an,target.x,target.y,.075 if an.species=="wolf" else .055)
                if distance(an,target)<=1.15 and self.tick-an.last_attack_tick>=12:
                    if human:
                        if self.chance(.08 if an.species=="wolf" else .13):self.predator_hit_human(an,target)
                    else:
                        if self.chance(.18):
                            an.last_attack_tick=self.tick;target.health-=(35 if an.species=="bear" else 22)*(.7+.6*an.traits.get("strength",.5) if self.advancement_enabled else 1)
                            self.event(f"{an.species} {an.id} attacked {target.species} {target.id}","predator_prey_attack",
                                       predator=an.id,prey=target.id,remaining_health=max(0,target.health))
                            if target.health<=0:
                                self.kill_wildlife(target,"predation",an.id);an.hunger=max(0,an.hunger-55)
            else:
                predators=self.wildlife_neighbors(an,4,True)
                if predators:
                    p=min(predators,key=lambda p:distance(an,p));an.action="fleeing predator"
                    self.move_animal(an,an.x+(an.x-p.x),an.y+(an.y-p.y),.085)
                    continue
                if self.advancement_enabled and self.animal_water_work(an):continue
                if self.advancement_enabled and an.domesticated and an.herd_target and self.tick<an.herd_until and an.hunger<60:
                    an.action="following herd cue";self.move_animal(an,*an.herd_target,.06);continue
                if an.domesticated and an.owner_agent:
                    owner=next((a for a in self.living() if a.id==an.owner_agent and self.visible_to(an,a,7)),None)
                    if owner and distance(an,owner)>2.5 and an.hunger<60:
                        an.action="following keeper";self.move_animal(an,owner.x,owner.y,.06);continue
                x,y=int(an.x),int(an.y)
                if an.hunger>25 and self.tick-an.last_crop_tick>=20:
                    farm=next((b for b in self.buildings if b.kind=="farm" and not b.ruined and b.crop_seed>0 and hypot(an.x-b.x-.5,an.y-b.y-.5)<.8),None)
                    if farm:
                        an.last_crop_tick=self.tick
                        if farm.crop_yield>0:
                            loss=min(.15,farm.crop_yield);farm.crop_yield-=loss
                            if farm.crop_yield<1e-9:farm.crop_seed=0;farm.crop_progress=0;farm.crop_ready_tick=0
                        else:
                            loss=min(.05,farm.crop_seed);farm.crop_seed-=loss
                            if farm.crop_seed<1e-9:farm.crop_progress=0;farm.crop_ready_tick=0
                        an.hunger=max(0,an.hunger-loss*15);an.action="crop grazing"
                        self.event(f"{an.species} {an.id} consumed cultivated crop","wildlife_crop_damage",animal=an.id,tile=[farm.x,farm.y],quantity=loss)
                        continue
                if an.hunger>25 and self.resources[x][y].get("plants",0)>0:
                    amount=min(.02,self.resources[x][y]["plants"])
                    self.resources[x][y]["plants"]-=amount;an.hunger=max(0,an.hunger-amount*15)
                    an.action="grazing"
                    if self.tick%40==0:self.event(f"{an.species} {an.id} grazed","wildlife_grazing",animal=an.id,tile=[x,y],quantity=amount)
                else:an.action="wandering";self.animal_wander(an)
        # Local, conditional reproduction. No repopulation by species cap or
        # guaranteed births; young animals require the same resources.
        if self.advancement_enabled:self.reproduce_animals()
        elif self.tick%480==0:
            for mother in list(self.animals):
                if not mother.alive or mother.sex!="F" or mother.age<480 or mother.hunger>35 or mother.health<70:continue
                if self.tick-mother.last_birth<960:continue
                mates=[p for p in self.wildlife_neighbors(mother,3) if p.species==mother.species and p.sex=="M" and p.age>=480 and p.hunger<50]
                if mates and self.chance(.04):
                    mate=mates[0];child=type(mother)(mother.species,mother.x,mother.y)
                    self.register_animal(child);child.age=1;child.hunger=25;mother.last_birth=self.tick
                    self.event(f"{mother.species} {child.id} born","wildlife_birth",animal=child.id,parents=[mother.id,mate.id],species=mother.species)
        self._animal_cells=None

    def domestication_work(self,a):
        if not self.adaptation_enabled or not a.home:return
        species=("horse",) if a.role=="horse_tamer" else ("goat","cow")
        nearest=[p for p in self.wildlife_neighbors(a,8,False) if p.species in species and not p.domesticated]
        if self.advancement_enabled and self.husbandry_work(a):return
        if not nearest:
            self.wander(a);return
        target=min(nearest,key=lambda p:distance(a,p))
        if a.cargo.get("food",0)<.2:
            self.move_agent(a,a.home.x,a.home.y,.08)
            if self.contact(a,a.home) and a.home.food>=.4:
                a.home.food-=.4;a.cargo["food"]+=.4
                self.event(f"NPC {a.id} took animal feed from depot","animal_feed_loaded",actor=a,settlement=a.home,quantity=.4)
            return
        self.move_agent(a,target.x,target.y,.08)
        if not self.visible_to(a,target,1.2) or self.tick-target.last_taming_tick<20:return
        target.last_taming_tick=self.tick;a.cargo["food"]-=.2;self.consume_farm_lots(a,.2)
        target.hunger=max(0,target.hunger-3)
        target.trust[str(a.id)]=target.trust.get(str(a.id),0)+(.13+.14*target.traits.get("temperament",.5) if self.advancement_enabled else .2)
        self.event(f"NPC {a.id} fed {target.species} {target.id}","animal_fed",actor=a,animal=target.id,quantity=.2,trust=target.trust[str(a.id)])
        if target.trust[str(a.id)]>=.6:
            target.domesticated=True;target.owner=a.group;target.owner_agent=a.id
            target.owner_settlement=a.home.id
            self.event(f"NPC {a.id} bonded with animal {target.id}","animal_domesticated",actor=a,settlement=a.home,animal=target.id,species=target.species)
            self.learn(a,"animal_handling",.1)
            if self.advancement_enabled:self.observe_animal_traits(a,target)
            if target.species=="horse":self.mount_animal(a,target)

    def mount_animal(self,a,p):
        if not p.alive or p.species!="horse" or not p.domesticated or p.owner_agent!=a.id or p.rider_id or a.mount_id or not self.visible_to(a,p,1.2):return False
        p.rider_id=a.id;a.mount_id=p.id;a.mounted=True
        p.x,p.y=a.x,a.y
        self.event(f"NPC {a.id} mounted bonded horse {p.id}","animal_mounted",actor=a,animal=p.id)
        return True
