"""Launch the original civilization simulation's upgraded observer."""
import argparse
from types import SimpleNamespace
from collections import Counter
from pathlib import Path
import pygame
from simulation import World, WORLD_W, WORLD_H, GROUP_COLORS, ANIMAL_COLORS, GROUPS, SPEEDS, dist
from persistence import save, load, export_ledger

WIDTH, HEIGHT = 1360, 820
MAP_W, MAP_H, MAP_Y = 960, 710, 58
PANEL_X = 970
BG=(15,24,30); PANEL=(24,37,45); MUTED=(146,165,172); TEXT=(232,241,239)
ACCENT=(117,225,186); BORDER=(49,69,75); AMBER=(248,188,94); RED=(235,112,108)
SAVE_PATH=Path("saves/world-v05.json.gz")
LOG_PATH=Path("saves/world-events.json")

class Observer:
    def __init__(self,world):
        pygame.init()
        self.screen=pygame.display.set_mode((WIDTH,HEIGHT))
        pygame.display.set_caption("Civilization Simulation Starter | Living World Observer")
        self.font=pygame.font.SysFont("consolas",15)
        self.small=pygame.font.SysFont("consolas",13)
        self.title=pygame.font.SysFont("consolas",23,bold=True)
        self.world=world;self.selected=None;self.follow=False
        self.status="Ready";self.scale=3;self.cx=0;self.cy=0;self.governance_view=False
        self.fit();self.refresh_terrain()
    def refresh_terrain(self):
        self.terrain=pygame.Surface((WORLD_W,WORLD_H))
        for x in range(WORLD_W):
            for y in range(WORLD_H):self.terrain.set_at((x,y),self.world.tiles[x][y])
        self.rendered=None
    def fit(self):
        self.scale=min(MAP_W/WORLD_W,MAP_H/WORLD_H)
        self.cx=WORLD_W/2;self.cy=WORLD_H/2
    def pos(self,x,y):
        return int((x-self.cx)*self.scale+MAP_W/2),int((y-self.cy)*self.scale+MAP_Y+MAP_H/2)
    def worldpos(self,x,y):
        return (x-MAP_W/2)/self.scale+self.cx,(y-MAP_Y-MAP_H/2)/self.scale+self.cy
    def label(self,text,x,y,color=TEXT,font=None):
        self.screen.blit((font or self.font).render(str(text),True,color),(x,y))
    def lines(self,text,x,y,width=45,color=TEXT,limit=3):
        words=str(text).split();line="";count=0
        for word in words:
            if len(line)+len(word)+1>width and line:
                self.label(line,x,y,color,self.small);y+=18;count+=1;line=word
                if count>=limit:return y
            else:line=(line+" "+word).strip()
        if line and count<limit:self.label(line,x,y,color,self.small);y+=18
        return y
    def rect(self,x,y,w,h,color=PANEL):
        pygame.draw.rect(self.screen,color,(x,y,w,h),border_radius=5)
    def entity(self):
        if not self.selected:return None
        kind,ident=self.selected
        if kind=="site":
            c=self.world.subsurface.get(ident)
            return SimpleNamespace(x=c["x"]+.5,y=c["y"]+.5,site=c,id=ident) if c else None
        objects=self.world.agents if kind=="npc" else self.world.animals if kind=="animal" else self.world.settlements
        return next((p for p in objects if p.id==ident),None)
    def pick(self,x,y,settlement=False,animal=False):
        if not (0<=x<MAP_W and MAP_Y<=y<MAP_Y+MAP_H):return
        objs=self.world.alive_animals() if animal else self.world.settlements if settlement else self.world.living()
        if not objs:return
        p=min(objs,key=lambda a:dist(self.pos(a.x,a.y),(x,y)))
        if dist(self.pos(p.x,p.y),(x,y))<=max(12,self.scale*.8):
            self.selected=("animal" if animal else "settlement" if settlement else "npc",p.id);self.follow=False
        elif not settlement and not animal:self.pick(x,y,True)
    def cycle(self,settlement=False,animal=False):
        objs=self.world.alive_animals() if animal else self.world.settlements if settlement else self.world.living()
        if not objs:return
        kind="animal" if animal else "settlement" if settlement else "npc"
        ids=[a.id for a in objs]
        i=ids.index(self.selected[1])+1 if self.selected and self.selected[0]==kind and self.selected[1] in ids else 0
        self.selected=(kind,ids[i%len(ids)])
        ent=self.entity();self.cx=ent.x;self.cy=ent.y
    def cycle_site(self):
        ids=list(self.world.subsurface)
        if not ids:return
        i=ids.index(self.selected[1])+1 if self.selected and self.selected[0]=="site" and self.selected[1] in ids else 0
        self.selected=("site",ids[i%len(ids)])
        ent=self.entity();self.cx,self.cy=ent.x,ent.y
    def zoom(self,factor):
        self.scale=max(2,min(24,self.scale*factor))
    def control(self,e):
        w=self.world
        if e.type==pygame.MOUSEBUTTONDOWN:
            if e.button==1:self.pick(*e.pos,settlement=bool(pygame.key.get_mods()&pygame.KMOD_SHIFT),animal=bool(pygame.key.get_mods()&pygame.KMOD_ALT))
            if e.button==4:self.zoom(1.15)
            if e.button==5:self.zoom(.87)
        if e.type==pygame.MOUSEWHEEL:self.zoom(1.15**e.y)
        if e.type!=pygame.KEYDOWN:return
        k=e.key
        if k==pygame.K_SPACE:w.paused=not w.paused
        elif k==pygame.K_PERIOD:
            w.paused=True;w.step()
        elif k in (pygame.K_1,pygame.K_2,pygame.K_3):w.speed=k-pygame.K_0
        elif k==pygame.K_q:self.zoom(.87)
        elif k==pygame.K_e:self.zoom(1.15)
        elif k==pygame.K_HOME:self.fit();self.follow=False
        elif k==pygame.K_TAB:self.cycle(bool(e.mod&pygame.KMOD_SHIFT))
        elif k==pygame.K_v:self.cycle(animal=True)
        elif k==pygame.K_x:self.cycle_site()
        elif k==pygame.K_f:self.follow=not self.follow
        elif k==pygame.K_g:self.governance_view=not self.governance_view
        elif k==pygame.K_c:self.selected=None;self.follow=False
        elif k==pygame.K_F5:
            try:save(w,SAVE_PATH);self.status=f"Saved at tick {w.tick}"
            except (OSError,ValueError) as ex:self.status=f"Save failed: {ex}"
        elif k==pygame.K_F9:
            try:
                self.world=load(SAVE_PATH);self.selected=None;self.follow=False
                self.refresh_terrain();self.status=f"Loaded tick {self.world.tick}"
            except (OSError,ValueError,KeyError,TypeError) as ex:self.status=f"Load failed: {ex}"
        elif k==pygame.K_F6:
            try:
                LOG_PATH.parent.mkdir(exist_ok=True);export_ledger(w,LOG_PATH);self.status="Event ledger exported"
            except OSError as ex:self.status=f"Export failed: {ex}"
        elif k==pygame.K_o:
            s=self.entity()
            if self.selected and self.selected[0]=="settlement" and w.set_depot_open(s,not s.depot_open):
                self.status="Food depot "+("opened" if s.depot_open else "closed")
    def pan(self):
        keys=pygame.key.get_pressed();p=9/self.scale
        dx=int(keys[pygame.K_d] or keys[pygame.K_RIGHT])-int(keys[pygame.K_a] or keys[pygame.K_LEFT])
        dy=int(keys[pygame.K_s] or keys[pygame.K_DOWN])-int(keys[pygame.K_w] or keys[pygame.K_UP])
        if dx or dy:self.follow=False;self.cx+=dx*p;self.cy+=dy*p
        ent=self.entity()
        if self.follow and ent:self.cx,self.cy=ent.x,ent.y
        half_x=MAP_W/(2*self.scale);half_y=MAP_H/(2*self.scale)
        self.cx=max(half_x,min(WORLD_W-half_x,self.cx)) if half_x<WORLD_W/2 else WORLD_W/2
        self.cy=max(half_y,min(WORLD_H-half_y,self.cy)) if half_y<WORLD_H/2 else WORLD_H/2
    def draw(self):
        w=self.world;sc=self.screen
        sc.fill(BG)
        self.label("CIVILIZATION / WORLD OBSERVER",16,12,ACCENT,self.title)
        self.label(f"SEED {w.seed}   TICK {w.tick:,}   Y{w.year} M{w.month} D{w.day} {w.hour:02d}:00",510,13,TEXT)
        self.label(f"{'PAUSED' if w.paused else 'RUNNING'}  ×{SPEEDS[w.speed]}   {'LIVING ECOSYSTEM / ADVANCEMENT' if w.advancement_enabled else 'SYSTEM 23 ADAPTATION' if w.adaptation_enabled else 'CONTROL' if w.wildlife_enabled else 'LEGACY WILDLIFE'}",510,34,AMBER if w.paused else ACCENT,self.small)
        self.rect(PANEL_X,58,382,710)
        sc.set_clip((0,MAP_Y,MAP_W,MAP_H))
        dims=(max(1,round(WORLD_W*self.scale)),max(1,round(WORLD_H*self.scale)))
        if not self.rendered or self.rendered.get_size()!=dims:self.rendered=pygame.transform.scale(self.terrain,dims)
        sc.blit(self.rendered,self.pos(0,0))
        for b in w.buildings:
            x,y=self.pos(b.x+.5,b.y+.5);size=max(3,int(self.scale*.85))
            pygame.draw.rect(sc,(107,91,66) if b.ruined else (225,166,92),(x-size//2,y-size//2,size,size))
        for s in w.settlements:
            if s.ruined or s.abandoned:continue
            p=self.pos(s.x+.5,s.y+.5)
            pygame.draw.circle(sc,(24,35,40),p,7)
            pygame.draw.circle(sc,ACCENT if s.depot_open else RED,p,7,2)
            if s.plan:
                plan=self.pos(s.plan["x"]+.5,s.plan["y"]+.5)
                pygame.draw.rect(sc,AMBER,(plan[0]-4,plan[1]-4,8,8),1)
            self.label(f"S{s.id} {s.group[:3]}",p[0]+9,p[1]-16,TEXT,self.small)
        for c in w.subsurface.values():
            p=self.pos(c["x"]+.5,c["y"]+.5);r=max(3,min(9,int(self.scale*.5)))
            pygame.draw.rect(sc,(17,23,29),(p[0]-r,p[1]-r,2*r,2*r))
            pygame.draw.rect(sc,(74,180,244) if c["depth"]>=c["water_depth"] else AMBER,(p[0]-r,p[1]-r,2*r,2*r),2)
        for a in w.animals:
            if a.alive:
                p=self.pos(a.x,a.y);r=max(2,min(6,int(self.scale*.35)))
                if a.predator:pygame.draw.polygon(sc,RED,[(p[0],p[1]-r-2),(p[0]-r,p[1]+r),(p[0]+r,p[1]+r)])
                else:pygame.draw.circle(sc,ANIMAL_COLORS[a.species],p,r)
                if a.domesticated:pygame.draw.circle(sc,ACCENT,p,r+2,1)
        for a in w.living():
            r=max(3,min(8,int(self.scale*.5)))
            p=self.pos(a.x,a.y)
            pygame.draw.circle(sc,(22,28,32),p,r+1)
            pygame.draw.circle(sc,GROUP_COLORS[a.group],p,r)
            if not a.adult:pygame.draw.circle(sc,TEXT,p,1)
            if w.equipped(a,"weapon"):pygame.draw.line(sc,AMBER,(p[0]+r,p[1]+r),(p[0]+r+4,p[1]-r-3),2)
            if a.craft_job:pygame.draw.rect(sc,AMBER,(p[0]-r,p[1]+r+2,r*2,3))
            if a.mounted:pygame.draw.ellipse(sc,TEXT,(p[0]-r-3,p[1]+r,r*2+6,5),1)
            if a.title=="leader":pygame.draw.circle(sc,AMBER,p,r+3,2)
            if a.work_cargo or a.care_cargo or sum(a.cargo.values())>=.5:pygame.draw.circle(sc,TEXT,(p[0]+r,p[1]-r),2)
        ent=self.entity()
        if ent:
            p=self.pos(ent.x,ent.y)
            pygame.draw.circle(sc,(255,255,255),p,12,2)
            if self.selected[0]=="animal" and ent.territory:
                t=self.pos(*ent.territory);pygame.draw.circle(sc,AMBER,t,int(self.scale*(15 if ent.predator else 12)),1)
                if ent.target:pygame.draw.line(sc,AMBER,p,self.pos(*ent.target),1)
            if self.selected[0]=="npc":
                route=[p]+[self.pos(*q) for q in ent.route]
                if len(route)>1:pygame.draw.lines(sc,AMBER,False,route,2)
                if ent.home:
                    h=self.pos(ent.home.x+.5,ent.home.y+.5)
                    pygame.draw.circle(sc,ACCENT,h,13,1)
        sc.set_clip(None)
        self.panel()
        self.rect(8,776,1344,36)
        self.label("SPACE pause  . step  1/2/3 speed  WASD pan  Q/E zoom  HOME fit  TAB NPC  SHIFT+TAB settlement  F follow",20,780,TEXT,self.small)
        self.label("Alt-click / V wildlife   X excavation   G governance   O depot   F5 save   F9 load   F6 export",20,799,MUTED,self.small)
        self.label(self.status[:48],960,799,ACCENT,self.small)
        pygame.display.flip()
    def governance_panel(self,s,x,y):
        g=s.strategy;ev=s.evaluation
        self.label(f"GOVERNANCE / S{s.id:03d}",x,y,ACCENT,self.title);y+=31
        self.label(f"Leader: {s.leader_id or 'vacant'}  Support: {s.leadership_support.get(str(s.leader_id),0)}",x,y);y+=22
        self.label(f"Known reports: {len(ev.get('report_events',[]))}   T{ev.get('tick','—')}",x,y,MUTED);y+=22
        if s.vision:
            y=self.lines(f"Vision: {s.vision['kind'].replace('_',' ')} | target {s.vision['target']:.1f} | {len(s.vision['proposal_events'])} proposals",x,y,color=ACCENT,limit=2)
        self.label("CURRENT DEVELOPMENT OBJECTIVE",x,y,ACCENT);y+=22
        if g:
            y=self.lines(f"{g['goal']} | {g['status']}",x,y,color=AMBER,limit=2)
            self.label(f"Requirement: {g['requirements']['wood']} wood / {g['requirements']['stone']} stone",x,y,MUTED,self.small);y+=20
            y=self.lines(f"Reason: {g['expected_benefit']} • record {g['id']}",x,y,color=MUTED,limit=2)
            if s.plan:y=self.lines(f"Labor {s.plan['work']:.1f}/{s.plan['required']} | delivered {s.plan['delivered']}",x,y,limit=2)
        else:self.label("No accepted strategic objective",x,y,MUTED);y+=20
        y+=5
        self.label(f"LABOR {'/ EMERGENCY' if ev.get('emergency') else '/ ESTIMATE'}",x,y,RED if ev.get('emergency') else ACCENT);y+=22
        demand=ev.get("demand",{});roles=ev.get("roles",{})
        self.label("Responsibility     Seen / Need   Gap",x,y,MUTED,self.small);y+=19
        for role in sorted(set(demand)|set(roles),key=lambda r:(-ev.get("shortages",{}).get(r,0),r))[:7]:
            gap=demand.get(role,0)-roles.get(role,0)
            self.label(f"{role:<17} {roles.get(role,0):>3} / {demand.get(role,0):<3}  {gap:+3}",x,y,AMBER if gap>0 else TEXT,self.small);y+=18
        self.label(f"Delegated roles: {', '.join(s.delegates) or 'none'}",x,y,MUTED,self.small);y+=20
        self.label(f"Institution records: {len(s.institution_history)}",x,y,MUTED,self.small);y+=21
        y+=5;pygame.draw.line(self.screen,BORDER,(x,y),(x+350,y));y+=10
        self.label("GOVERNANCE EVIDENCE",x,y,ACCENT);y+=22
        kinds={"community_vision","aspiration_formed","vision_reviewed","expansion_accepted","leadership_changed","strategic_goal","labor_redistributed","responsibility_refused","institution_learning","delegation_accepted","strategy_succession"}
        for e in reversed(self.world.ledger):
            if e["settlement"]!=s.id or e["kind"] not in kinds:continue
            if y>730:break
            y=self.lines(f"T{e['tick']} / {e['text']}",x,y,color=MUTED,limit=2)+3

    def panel(self):
        w=self.world;x=PANEL_X+14;y=72
        self.label("WORLD STATE",x,y,ACCENT,self.title);y+=34
        living=w.living()
        self.label(f"{len(living)} alive   {w.metrics['births']} born   {w.metrics['deaths']} died",x,y);y+=23
        self.label(f"{len(w.settlements)} settlements  {len(w.buildings)} structures",x,y);y+=23
        self.label(f"{w.metrics['trades']} trades  {w.metrics['blocked_routes']} route blocks",x,y);y+=23
        self.label(f"{len(w.alive_animals())} wildlife  {len(w.subsurface)} dig sites  {len(w.items)} items",x,y,MUTED,self.small);y+=28
        if len(w.samples)>1:
            r=(x,y,350,52);pygame.draw.rect(self.screen,BG,r,border_radius=4)
            values=[sample["population"] for sample in w.samples[-60:]]
            wildlife=[sample.get("wildlife",0) for sample in w.samples[-60:]]
            for series,color,left in ((values,ACCENT,x),(wildlife,AMBER,x+175)):
                maximum=max(1,max(series))
                points=[(left+5+i*165/max(1,len(series)-1),y+47-v*25/maximum) for i,v in enumerate(series)]
                pygame.draw.lines(self.screen,color,False,points,2)
            self.label(f"Population {values[-1]}",x+7,y+3,ACCENT,self.small)
            self.label(f"Wildlife {len(w.alive_animals())}",x+182,y+3,AMBER,self.small)
        else:self.label("Population graph starts at tick 100",x,y+8,MUTED,self.small)
        y+=62
        pygame.draw.line(self.screen,BORDER,(x,y),(x+350,y));y+=12
        ent=self.entity()
        if not ent:
            self.label("INSPECT WORLD",x,y,ACCENT,self.title);y+=31
            y=self.lines("Select NPC, animal (V), excavation (X) or settlement. Runtime evidence only.",x,y,45,MUTED)
            y+=8
            for group in GROUPS:
                pygame.draw.circle(self.screen,GROUP_COLORS[group],(x+7,y+8),5)
                self.label(f"{group}: {sum(a.group==group for a in living)}",x+20,y);y+=23
            if w.advancement_enabled:
                self.label(f"WILDLIFE / BORN {sum(bool(a.parents) for a in w.animals)} / DEAD {len(w.animals)-len(w.alive_animals())}",x,y,ACCENT,self.small);y+=20
                counts=Counter(a.species for a in w.alive_animals())
                for species in sorted(("rabbit","deer","goat","cow","horse","wolf","bear")):
                    count=counts[species]
                    self.label(f"{species:<10} {count:>4}",x,y,MUTED,self.small);y+=17
            y=max(y,416)
        elif self.selected[0]=="settlement" and self.governance_view:
            self.governance_panel(ent,x,y)
            return
        elif self.selected[0]=="site":
            c=ent.site
            self.label(f"EXCAVATION / {c['x']},{c['y']}",x,y,ACCENT,self.title);y+=30
            self.label(f"Exposed depth: {c['depth']} / abstract layers",x,y);y+=22
            self.label(f"Work on next layer: {c['progress']:.2f}",x,y);y+=22
            for i,layer in enumerate(c["layers"][:c["depth"]]):
                self.label(f"Layer {i+1}: {layer['material']} / removed {layer['initial']-layer['remaining']:.2f}",x,y,AMBER,self.small);y+=19
            if c["depth"]>=c["water_depth"]:
                aq=w.aquifers[c["aquifer"]]
                self.label(f"Accessible water: {aq['water']:.2f}/{aq['capacity']:.2f}",x,y,(91,190,246));y+=22
                self.label(f"Total extraction {aq['withdrawn']:.2f} | recharge {aq['recharged']:.2f}",x,y,MUTED,self.small);y+=22
            else:self.label("No groundwater exposed",x,y,MUTED);y+=22
            y=self.lines("Spoil: "+", ".join(f"{k} {v:.2f}" for k,v in c["spoil"].items()),x,y,color=MUTED,limit=3)
        elif self.selected[0]=="animal":
            self.label(f"{ent.species.upper()} / {ent.id:04d}",x,y,RED if ent.predator else ACCENT,self.title);y+=30
            self.label(f"{'ALIVE' if ent.alive else 'DEAD'}  Health {ent.health:.1f}  Hunger {ent.hunger:.1f}",x,y);y+=22
            y=self.lines(f"Activity: {ent.action}",x,y,color=AMBER)
            self.label(f"Target: {ent.target_type or 'none'} {ent.target_id or ''}",x,y);y+=22
            self.label(f"Keeper: {ent.owner_agent or 'wild'} | Rider: {ent.rider_id or 'none'}",x,y);y+=22
            self.label(f"Thirst {ent.thirst:.1f} | Territory {ent.territory}",x,y,MUTED);y+=22
            self.label(f"Age {ent.age/480:.1f}d | Generation {ent.generation}",x,y,MUTED);y+=22
            self.label(f"Parents: {ent.parents or 'founder'} | Sex {ent.sex}",x,y,MUTED);y+=22
            if ent.pregnancy:
                self.label(f"Pregnant | due in {(ent.pregnancy['due']-w.tick)/480:.1f} days",x,y,AMBER);y+=22
            for k,v in ent.traits.items():
                self.label(f"{k:<12} {v:.2f}",x,y,MUTED,self.small);pygame.draw.rect(self.screen,ACCENT,(x+154,y+3,int(160*v),8));y+=17
        elif self.selected[0]=="npc":
            self.label(f"NPC {ent.id:04d}  /  {ent.group}",x,y,ACCENT,self.title);y+=30
            self.label(f"{'ALIVE' if ent.alive else 'DEAD'}  Age {ent.age_days/270:.1f}   {ent.sex}",x,y);y+=22
            self.label(f"Role: {ent.role}  |  Home: {ent.home.id if ent.home else 'none'}",x,y);y+=21
            y=self.lines(f"Action: {ent.action} — {ent.reason}",x,y,color=AMBER,limit=2)
            self.label(f"Route: {ent.route_status or 'none'} ({len(ent.route)} steps)",x,y,MUTED);y+=22
            for label,value,col in (("Health",ent.health,ACCENT),("Energy",ent.energy,AMBER),("Hunger",ent.hunger,RED),("Thirst",ent.thirst,(91,190,246))):
                self.label(f"{label:<7} {value:5.1f}",x,y);pygame.draw.rect(self.screen,BG,(x+142,y+4,195,10),border_radius=3)
                pygame.draw.rect(self.screen,col,(x+142,y+4,int(195*max(0,min(100,value))/100),10),border_radius=3);y+=20
            cargo=", ".join(f"{k} {v:.2f}" for k,v in ent.cargo.items() if v>.001) or "empty"
            y=self.lines("Cargo: "+cargo,x,y,color=TEXT,limit=2)
            if ent.work_cargo:y=self.lines("Site materials: "+str(ent.work_cargo),x,y,color=AMBER,limit=1)
            if ent.care_cargo:y=self.lines("Care supplies: "+str(ent.care_cargo),x,y,color=AMBER,limit=1)
            self.label(f"Responsibility receipt: {ent.responsibility or 'none'}",x,y,MUTED,self.small);y+=19
            item=w.equipped(ent,"weapon");tool=w.equipped(ent,"tool")
            y=self.lines(f"Weapon: {item['kind']+' #'+str(item['id'])+' / '+format(item['durability'],'.1f') if item else 'none'} | Tool: {tool['kind'] if tool else 'none'}",x,y,color=AMBER,limit=2)
            y=self.lines(f"Known resources {len(ent.resource_memory)} | Habitats {len(ent.environment_experience)}",x,y,color=MUTED,limit=1)
            y=self.lines(f"Known wildlife {len(ent.wildlife_memory)} | Recipes {', '.join(ent.equipment_knowledge) or 'none'}",x,y,color=MUTED,limit=2)
            if ent.craft_job:y=self.lines(f"Craft {ent.craft_job['kind']}: {ent.craft_job['work']:.1f}/{ent.craft_job['required']}",x,y,color=AMBER,limit=1)

            if w.advancement_enabled:
                if ent.aspiration:y=self.lines(f"Aspiration: {ent.aspiration['kind'].replace('_',' ')} | target {ent.aspiration['target']:.1f}",x,y,color=ACCENT,limit=1)
                if ent.pregnancy:y=self.lines(f"Pregnancy: {max(0,(ent.pregnancy['due']-w.tick)/480):.0f} days left",x,y,color=AMBER,limit=1)
                y=self.lines(f"Ground observations {len(ent.ground_memory)} | Materials {len(ent.material_knowledge)} | Trials {len(ent.prototype_trials)}",x,y,color=MUTED,limit=2)
                if ent.prototype_job:y=self.lines(f"Experiment: {ent.prototype_job['material']} / {ent.prototype_job['shape']} {ent.prototype_job['work']:.1f}/6",x,y,color=AMBER,limit=1)
                if ent.dig_goal:y=self.lines(f"Ground investigation: {ent.dig_goal}",x,y,color=AMBER,limit=1)
            else:self.label(f"Witnessed contributors: {len(ent.witnessed)}",x,y,MUTED,self.small);y+=19
        else:
            s=ent;self.label(f"SETTLEMENT {s.id:03d}",x,y,ACCENT,self.title);y+=30
            y=self.lines(s.name,x,y,color=TEXT);self.label(f"Depot {'OPEN' if s.depot_open else 'CLOSED'}   O toggle",x,y,ACCENT if s.depot_open else RED);y+=24
            self.label(f"Residents: {sum(a.home is s for a in living)}  Buildings: {len(s.buildings)}",x,y);y+=21
            for label,val in (("Food",s.food),("Water",s.water),("Wood",s.wood),("Stone",s.stone),("Clay",s.clay),("Copper ore",s.ore_copper),("Iron ore",s.ore_iron),("Coal",s.coal)):
                self.label(f"{label:<12} {val:8.2f}",x,y);y+=20
            deps=[d for d in w.dependencies.values() if d["settlement"]==s.id]
            self.label(f"Historical food users: {len(deps)}",x,y,MUTED);y+=21
            self.label(f"Leader: {s.leader_id or 'vacant'} | support: {s.leadership_support.get(str(s.leader_id),0)}",x,y,ACCENT);y+=21
            self.label(f"Priority: {s.leadership_priority}",x,y,MUTED);y+=21
            y=self.lines(f"Resource reports {len(s.resource_reports)} | Threat reports {len(s.threat_reports)} | Stored weapons {sum(s.weapons.values())} | Learned {', '.join(s.equipment_knowledge) or 'none'}",x,y,color=AMBER,limit=2)
            if s.plan:y=self.lines(f"Building {s.plan['kind']}: {s.plan['work']:.1f}/{s.plan['required']} labor",x,y,color=AMBER)
            if w.advancement_enabled:
                c=w.climate(s.x,s.y);y=self.lines(f"{c['biome']} {c['elevation_m']}m | {c['temperature']:.1f}C | rain {c['rain_mm']:.1f}mm/day | sun {c['sun_hours']:.1f}h",x,y,color=MUTED,limit=2)
                farms=[b for b in s.buildings if b.kind=="farm" and not b.ruined and b.crop_seed]
                if farms:y=self.lines(f"Growing crops: {len(farms)} | most mature {max(b.crop_maturity for b in farms):.1f}/30 effective days",x,y,color=AMBER,limit=1)
        if y>725:return
        y+=8;pygame.draw.line(self.screen,BORDER,(x,y),(x+350,y));y+=10
        self.label("ACTUAL EVENT HISTORY",x,y,ACCENT);y+=22
        for event in reversed(w.ledger[-20000:]):
            if ent and ((self.selected[0]=="npc" and event["actor"]!=ent.id) or (self.selected[0]=="settlement" and event["settlement"]!=ent.id)):continue
            if ent and self.selected[0]=="site" and event["data"].get("position")!=[ent.site["x"],ent.site["y"]]:continue
            if ent and self.selected[0]=="animal" and ent.id not in [event["data"].get(k) for k in ("animal","predator","prey")]:continue
            if y>732:break
            color=RED if event["kind"] in ("route_blocked","death","depot_close") else MUTED
            y=self.lines(f"T{event['tick']} · {event['text']}",x,y,color=color,limit=2)+3
        if not w.ledger:self.label("No events yet",x,y,MUTED,self.small)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed",type=int,default=42)
    parser.add_argument("--load",type=Path)
    parser.add_argument("--paused",action="store_true")
    parser.add_argument("--baseline",action="store_true",help="Use v0.2 coordination with the same v0.3 physical runtime")
    parser.add_argument("--no-adaptation",action="store_true")
    parser.add_argument("--legacy-wildlife",action="store_true")
    parser.add_argument("--no-advancement",action="store_true")
    args=parser.parse_args()
    w=load(args.load) if args.load else World(args.seed,governance_enabled=not args.baseline,wildlife_enabled=not args.legacy_wildlife,adaptation_enabled=not args.no_adaptation,advancement_enabled=not args.no_advancement)
    if args.paused:w.paused=True
    display=Observer(w);clock=pygame.time.Clock()
    running=True
    while running:
        for e in pygame.event.get():
            if e.type==pygame.QUIT or (e.type==pygame.KEYDOWN and e.key==pygame.K_ESCAPE):running=False
            else:display.control(e)
        display.pan();display.world.update();display.draw();clock.tick(30)
    pygame.quit()
if __name__=="__main__":main()
