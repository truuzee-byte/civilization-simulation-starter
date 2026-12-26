"""Local environmental learning and habitat policy for the same World."""
from math import hypot

class EnvironmentLearning:
    def observe_environment(self,a,force=False):
        if not self.adaptation_enabled:return
        x,y=int(a.x),int(a.y)
        if not force and self.tick-a.last_environment_tick<30 and a.last_environment_tile==(x,y):return
        if not force and self.tick-a.last_environment_tick<12:return
        a.last_environment_tick=self.tick;a.last_environment_tile=(x,y)
        r=3; found=[]
        for nx in range(max(0,x-r),min(len(self.tiles),x+r+1)):
            for ny in range(max(0,y-r),min(len(self.tiles[0]),y+r+1)):
                if hypot(nx-x,ny-y)>r:continue
                resources=self.resources[nx][ny];terrain=self.tiles[nx][ny]
                keys=("plants","wood","stone","clay","water","fish")
                for key in keys:
                    ident=f"{key}:{nx}:{ny}";v=resources.get(key,0)
                    old=a.resource_memory.get(ident)
                    if v<=.001 and not old:continue
                    if old and self.tick-old["tick"]<150 and (v>.001)==(old["quantity"]>.001):continue
                    found.append({"key":key,"x":nx,"y":ny,"quantity":round(v,4),"tick":self.tick,"season":self.season(),"terrain":list(terrain)})
        if self.advancement_enabled:
            # Open surface-water visibility extends further than identifying mineral samples.
            for nx in range(max(0,x-8),min(len(self.tiles),x+9)):
                for ny in range(max(0,y-8),min(len(self.tiles[0]),y+9)):
                    if hypot(nx-x,ny-y)>8 or hypot(nx-x,ny-y)<=3:continue
                    v=self.resources[nx][ny].get("water",0)
                    ident=f"water:{nx}:{ny}";old=a.resource_memory.get(ident)
                    if v<=.001 and not old:continue
                    if old and self.tick-old["tick"]<150 and (v>.001)==(old["quantity"]>.001):continue
                    found.append({"key":"water","x":nx,"y":ny,"quantity":round(v,4),"tick":self.tick,"season":self.season(),"terrain":list(self.tiles[nx][ny])})
            # Existing openings are observed locally only, not hidden aquifers.
            for nx in range(max(0,x-2),min(len(self.tiles),x+3)):
                for ny in range(max(0,y-2),min(len(self.tiles[0]),y+3)):
                    c=self.subsurface.get(f"{nx}:{ny}")
                    if c and self.at_site(a,c):self.record_groundwater(a,c)
        biome="river/shore" if self.near_water_tile(x,y,1) else "forest" if self.resources[x][y].get("wood",0)>3 else "rocky highland" if self.elevation[x][y]>.64 else "dry grassland" if self.moisture[x][y]<.35 else "plains"
        mark=f"{biome}:{self.season()}"
        if mark not in a.environment_experience:
            evidence=self.event(f"NPC {a.id} experienced {biome} in {self.season()}","environment_learned",actor=a,biome=biome,season=self.season(),position=[x,y])
            a.environment_experience[mark]=evidence
        if found:
            event=self.event(f"NPC {a.id} inspected {len(found)} local resource observations","resource_observed",actor=a,observations=found)
            for m in found:a.resource_memory[f"{m['key']}:{m['x']}:{m['y']}"]={**m,"event":event}
        self.trim_resource_memory(a.resource_memory,180)
        if self.contact(a,a.home):self.exchange_resource_reports(a)
    def trim_resource_memory(self,memory,limit):
        if len(memory)>limit:
            # Reserve a bounded portion for each vital resource; water knowledge must
            # not crowd every plant/material observation out of memory.
            protected=set()
            if self.advancement_enabled:
                for keys,budget in ((("water","groundwater"),limit//3),(("plants",),limit//3)):
                    latest=sorted((k for k,m in memory.items() if m["key"] in keys and m["quantity"]>.001 and self.tick-m["tick"]<4800),key=lambda k:(memory[k]["tick"],k),reverse=True)
                    protected.update(latest[:budget])
            for k in sorted(memory,key=lambda k:(k in protected,memory[k]["tick"],k))[:len(memory)-limit]:del memory[k]
    def exchange_resource_reports(self,a):
        s=a.home
        if not self.contact(a,s):return
        updates={k:m for k,m in a.resource_memory.items() if k not in s.resource_reports or m["tick"]>s.resource_reports[k]["tick"]}
        if updates:
            ev=self.event(f"NPC {a.id} communicated {len(updates)} resource locations","resource_reported",actor=a,settlement=s,sources=sorted({m["event"] for m in updates.values()}))
            for key,m in updates.items():s.resource_reports[key]={**m,"event":ev}
        self.trim_resource_memory(s.resource_reports,400)
        learned={k:m for k,m in s.resource_reports.items() if k not in a.resource_memory or m["tick"]>a.resource_memory[k]["tick"]}
        if learned:
            ev=self.event(f"NPC {a.id} received {len(learned)} resource locations","resource_report_received",actor=a,settlement=s,sources=sorted({m["event"] for m in learned.values()}))
            for key,m in learned.items():a.resource_memory[key]={**m,"event":ev}
        self.trim_resource_memory(a.resource_memory,180)
    def known_resource(self,a,key):
        self.observe_environment(a)
        ax,ay=int(a.x),int(a.y)
        possible=[m for m in a.resource_memory.values() if m["key"]==key and m["quantity"]>.001 and self.tick-m["tick"]<4800 and self.connected((ax,ay),(m["x"],m["y"]))]
        if not possible:return None
        m=min(possible,key=lambda m:(hypot(ax-m["x"],ay-m["y"])-min(3,m["quantity"])*.5,m["x"],m["y"]))
        return m["x"],m["y"]
    def habitat_move(self,an):
        """Habitat/territory based movement; scarcity can induce a real relocation."""
        x,y=int(an.x),int(an.y)
        winter=self.season()=="Winter"
        if an.predator:radius=15
        else:radius=12
        tx,ty=an.territory
        if an.target is None or self.tick-an.habitat_review>=80 or hypot(an.x-an.target[0],an.y-an.target[1])<.8:
            an.habitat_review=self.tick
            candidates=[]
            # Local reachable samples only. No fixed migration lines, guaranteed food or shelter.
            for _ in range(10):
                nx=max(0,min(len(self.tiles)-1,x+self.rng.randint(-8,8)))
                ny=max(0,min(len(self.tiles[0])-1,y+self.rng.randint(-8,8)))
                if not self.connected((x,y),(nx,ny)):continue
                r=self.resources[nx][ny]
                sheltered=r.get("wood",0)>3 or r.get("cave",0)>0 or self.elevation[nx][ny]>.64
                food=r.get("plants",0) if not an.predator else 1
                water=self.near_water_tile(nx,ny,1)
                pressure=an.hunger>65 or an.thirst>60 or winter
                territory=0 if pressure else max(0,hypot(nx-tx,ny-ty)-radius)*2
                value=food+(self.moisture[nx][ny]*4 if self.advancement_enabled and an.thirst>50 else 0)+(3 if sheltered and (winter or self.night()) else 0)+(4 if water and an.thirst>40 else 0)-territory-hypot(nx-x,ny-y)*.12
                candidates.append((value,nx,ny))
            if candidates:
                _,nx,ny=max(candidates);an.target=(nx+.5,ny+.5)
            else:an.target=(an.x,an.y)
        if hypot(x-tx,y-ty)>radius and (an.hunger>65 or an.thirst>60 or winter):
            old=an.territory;an.territory=(x,y)
            self.event(f"{an.species} {an.id} shifted territory under environmental pressure","wildlife_migration",animal=an.id,previous=list(old),position=[x,y],season=self.season(),hunger=an.hunger,thirst=an.thirst)
        self.move_animal(an,*an.target,.04 if an.species!="bear" else .032)
