"""Development drives, local climate, life history and voluntary growth.
All decisions use the existing World, custody and work paths. Parameters are
fictional model units, not calibrated scientific estimates."""
import math
from collections import Counter

DAY=480
GESTATION=270*DAY
CROP_DAYS=30
GOALS={
    "food_security":("farming","farm","days of food reserve"),
    "water_security":("scouting",None,"days of water reserve"),
    "housing":("building","shelter","shelter capacity per resident"),
    "knowledge":("crafting",None,"observed discoveries and skills"),
    "learning":("teaching",None,"taught dependents"),
    "exploration":("scouting",None,"reported new resource locations"),
    "expansion":("building",None,"settled new site"),
}
MATING_SEASONS={"rabbit":("Spring","Summer","Autumn"),"deer":("Autumn",),
 "goat":("Autumn",),"cow":("Spring","Summer","Autumn","Winter"),
 "horse":("Spring","Summer"),"wolf":("Winter","Spring"),"bear":("Spring","Summer")}

class WorldDevelopment:
    def climate(self,x,y,day=None):
        """Local daily climate: elevation and regional moisture + coherent
        deterministic weather variation. Units are explicitly model estimates."""
        x,y=int(x),int(y);day=self.tick//DAY if day is None else day
        elevation=round(self.elevation[x][y]*2800)
        moisture=self.moisture[x][y]
        phase=2*math.pi*(day%270)/270
        # Regional latitude-like gradient; not a real planet's mapped latitude.
        latitude=20+40*y/(len(self.tiles[0])-1)
        temperature=18+11*math.sin(phase)-.006*elevation-0.13*(latitude-20)
        light=max(7,min(17,12+4*math.sin(phase)*latitude/60))
        weather=.5+.5*math.sin((x//20)*1.7+(y//20)*1.3+day*.81+self.seed*.07)
        rain=max(0, (moisture*1.5+weather-0.7))*max(.25,1+.45*math.cos(phase))*5
        cloud=min(.85,rain/12)
        sun=light*(1-cloud)
        biome=("water" if self.tiles[x][y]==self.water_tile else "mountain" if elevation>=2184 else
               "highland" if elevation>=1792 else "dryland" if moisture<.30 else
               "forest" if moisture>.58 else "plain")
        return {"temperature":round(temperature,2),"rain_mm":round(rain,2),
                "daylight_hours":round(light,2),"sun_hours":round(sun,2),"elevation_m":elevation,
                "biome":biome,"cave":bool(self.resources[x][y].get("cave",0))}

    def crop_day(self,b):
        if not b.crop_seed or b.crop_yield or b.ruined:return
        day=self.tick//DAY
        if b.crop_last_day==day:return
        b.crop_last_day=day
        c=self.climate(b.x,b.y)
        # A finite root-zone reservoir with daily rain, evaporation and growth use.
        b.crop_moisture=min(24,max(0,b.crop_moisture+c["rain_mm"]-c["sun_hours"]*.14))
        temp=max(0,1-abs(c["temperature"]-18)/22)
        light=min(1,c["sun_hours"]/10)
        water=min(1,b.crop_moisture/5)
        fertility=min(1,self.resources[b.x][b.y].get("fertility",0)/2)
        gain=temp*light*water*fertility
        b.crop_maturity+=gain
        b.crop_moisture=max(0,b.crop_moisture-gain)
        if gain<.08:b.crop_stress+=1
        else:b.crop_stress=max(0,b.crop_stress-.5)
        if b.crop_stress>=15:
            self.event("Crop failed under sustained seasonal stress","crop_failed",tile=[b.x,b.y],seed=b.crop_seed,maturity=b.crop_maturity)
            b.crop_seed=b.crop_progress=b.crop_yield=b.crop_maturity=b.crop_stress=0;b.crop_ready_tick=0
        elif b.crop_maturity>=CROP_DAYS and b.crop_progress>=16:
            b.crop_yield=b.crop_seed*(2+min(3,self.resources[b.x][b.y].get("fertility",0)))
            self.event("Cultivated crop matured through local conditions","crop_matured",tile=[b.x,b.y],effective_days=b.crop_maturity,elapsed_days=(self.tick-b.crop_ready_tick+DAY*CROP_DAYS)/DAY)
        else:
            self.event("Daily crop growth","crop_growth",tile=[b.x,b.y],maturity=round(b.crop_maturity,3),moisture=round(b.crop_moisture,3),climate=c)

    def refresh_aspiration(self,a,s,evaluation):
        if not a.adult or not self.contact(a,s) or self.tick-a.last_aspiration_review<DAY:return
        a.last_aspiration_review=self.tick
        obs=evaluation["observed"];pop=max(1,evaluation["estimated_population"])
        current={"food_security":obs["food"]/max(.01,evaluation["estimated_food_use"]*2),
                 "water_security":obs["water"]/max(.01,evaluation["estimated_water_use"]*2),
                 "housing":obs["structures"].count("shelter")*4/pop,
                 "knowledge":len(a.material_knowledge)+len(a.prototype_trials),
                 "learning":len(a.taught_children),
                 "exploration":len(a.environment_experience),
                 "expansion":0}
        prior=a.aspiration
        if prior:
            value=current[prior["kind"]];delta=value-prior["baseline"]
            self.event("NPC reviewed actual development progress","aspiration_reviewed",actor=a,settlement=s,
                       goal=prior["event"],value=value,delta=delta,evidence=evaluation["event"])
            # Experience changes priorities; failure is not a reward.
            kind=prior["kind"]
            a.drive_weights[kind]=max(.05,min(4,a.drive_weights.get(kind,1)+(.12 if delta>0 else -.06)))
        scores={}
        for k,(skill,_,_) in GOALS.items():
            interest=a.ambitions.get(skill,.5)
            gap=max(0,2-current[k]) if k in ("food_security","water_security","housing") else .6
            # A secure community can still want surplus, invention, learning or expansion.
            score=(.35+interest+a.drive_weights.get(k,.5)+gap*.35)
            if k=="learning" and not evaluation["dependents"]:score*=.35
            if k=="expansion":score*=.25 if evaluation["emergency"] or pop<6 else 1.3
            if prior and prior["kind"]==k and current[k]<prior["target"]:score+=.2
            scores[k]=round(score,4)
        kind=max(scores,key=lambda k:(scores[k],k))
        # Raise target when a prior aspiration has been met instead of ending development.
        target=max(current[kind]+(.5 if kind in ("food_security","water_security","housing") else 1),
                   prior["target"] if prior and prior["kind"]==kind else 0)
        a.aspiration={"kind":kind,"baseline":current[kind],"target":round(target,3),"scores":scores,
                      "tick":self.tick,"evidence":evaluation["event"]}
        a.aspiration["event"]=self.event("NPC formed an aspiration for a stronger community","aspiration_formed",
                    actor=a,settlement=s,aspiration=dict(a.aspiration))

    def review_vision(self,s,leader,evaluation,local):
        for a in local:self.refresh_aspiration(a,s,evaluation)
        if not leader or not leader.aspiration or not self.contact(leader,s):return
        if s.vision and self.tick-s.vision["tick"]<DAY:return
        proposals=[a.aspiration for a in local if a.aspiration and self.tick-a.aspiration["tick"]<=DAY*2]
        scores=Counter(p["kind"] for p in proposals)
        # The recognized individual has a voice; other residents are not overridden.
        for k in GOALS:scores[k]+=leader.aspiration["scores"].get(k,0)
        kind=max(scores,key=lambda k:(scores[k],k))
        if s.vision:
            self.event("Leader reviewed prior community vision","vision_reviewed",actor=leader,settlement=s,
                       vision=s.vision["event"],evaluation=evaluation["event"],completed=sum(r["status"]=="completed" for r in s.institution_history),
                       previous=s.vision["kind"],next=kind)
        s.vision={"kind":kind,"leader":leader.id,"tick":self.tick,"evaluation":evaluation["event"],
                  "proposal_events":[p["event"] for p in proposals],"scores":dict(scores),
                  "target":round(max((p["target"] for p in proposals if p["kind"]==kind),default=1),3)}
        s.vision["event"]=self.event("Leader formed community development vision","community_vision",actor=leader,settlement=s,vision=dict(s.vision))

    def development_demand(self,s,result):
        # Reprioritize existing work from the real locally observed vision. No new
        # worker, resource, or action credit is granted by a proposal.
        v=s.vision
        if not v or result["emergency"]:return
        kind=v["kind"];role={"food_security":"farmer" if "farm" in result["observed"]["structures"] else "forager",
            "water_security":"watercollector","housing":"builder" if result["observed"]["plan"] else "woodcutter",
            "knowledge":"crafter","learning":"teacher","exploration":"scout","expansion":"scout"}[kind]
        obs=result["observed"]
        if role=="teacher" and not result["dependents"]:return
        if role=="crafter" and (obs["wood"]<.5 or obs["stone"]<.5):return
        if result["reported_workers"]<3:return
        result["demand"][role]=max(result["demand"].get(role,0),1)
        result["shortages"][role]=max(0,result["demand"][role]-result["roles"].get(role,0))
        result["excess"][role]=max(0,result["roles"].get(role,0)-result["demand"][role])
        result["priority"]=[role]+[r for r in result["priority"] if r!=role]

    def offer_expansion(self,s,leader,evaluation,local):
        if not s.vision or s.vision["kind"]!="expansion" or evaluation["emergency"]:return
        if evaluation["reported_workers"]<6 or self.tick-s.last_expansion_offer<DAY*10:return
        s.last_expansion_offer=self.tick
        obs=evaluation["observed"]
        if obs["food"]<evaluation["estimated_food_use"]*2 or obs["water"]<evaluation["estimated_water_use"]*2:return
        known=[r for r in s.resource_reports.values() if r["key"]=="plants" and r["quantity"]>1 and self.tick-r["tick"]<DAY*10 and 8<=math.hypot(r["x"]-s.x,r["y"]-s.y)<=25]
        waters=[r for r in s.resource_reports.values() if r["key"]=="water" and r["quantity"]>1 and self.tick-r["tick"]<DAY*10]
        sites=[r for r in known if any(math.hypot(r["x"]-q["x"],r["y"]-q["y"])<=3 for q in waters) and self.connected((s.x,s.y),(r["x"],r["y"]))]
        if not sites:return
        site=max(sites,key=lambda r:(r["quantity"],-r["x"],-r["y"]))
        # No assigned migrant. Local adults choose individually from personal desire,
        # health, responsibility and known evidence; founding uses physical arrival.
        offer=self.event("Leader offered locally surveyed expansion","expansion_offered",actor=leader,settlement=s,
                    evidence=site["event"],destination=[site["x"],site["y"]],vision=s.vision["event"])
        for a in local:
            if a is leader or a.migration or a.trade_phase:continue
            agree=(a.aspiration.get("kind")=="expansion" and a.hunger<25 and a.thirst<25 and a.health>80 and
                   a.role in ("scout","migrant") and not a.pregnancy)
            self.event("Resident accepted expansion" if agree else "Resident declined expansion","expansion_accepted" if agree else "expansion_refused",
                       actor=a,settlement=s,offer=offer)
            if agree:
                a.migration=(site["x"],site["y"]);a.expansion_offer=offer
                # Existing real stocks, transferred into carried supplies.
                food=min(1,s.food);water=min(1,s.water)
                s.food-=food;s.water-=water;a.cargo["food"]+=food;a.cargo["water"]+=water
                self.event("Volunteer loaded expansion supplies","expansion_supplies",actor=a,settlement=s,food=food,water=water,offer=offer)

    def human_reproduction(self):
        if self.tick%DAY:return
        for mother in list(self.living()):
            if mother.sex!="F":continue
            if mother.pregnancy:
                if mother.health<35 or mother.hunger>100 or mother.thirst>100:
                    self.event("Pregnancy lost under biological pressure","human_pregnancy_lost",actor=mother,settlement=mother.home)
                    mother.pregnancy={};continue
                if self.tick>=mother.pregnancy["due"]:
                    g=mother.pregnancy;mother.pregnancy={};mother.last_birth=self.tick
                    from simulation import Agent
                    baby=self.register_agent(Agent(mother.group,mother.x,mother.y,0,self.rng.choice(["M","F"]),home=mother.home,parents=[mother.id,g["partner"]]))
                    baby.culture=dict(mother.culture);self.metrics["births"]+=1
                    self.event("Child born after gestation","birth",actor=baby,settlement=mother.home,parents=baby.parents,conception=g["event"])
                continue
            if not self.fertile_resident(mother) or self.tick-mother.last_birth<180*DAY:continue
            # Individual cycle offset + actual local health, compatible independently
            # formed willingness and no close parent/sibling relationship.
            if (self.tick//DAY+mother.id*11)%28>=5:continue
            s=mother.home
            mates=[p for p in self.near_agents(mother.x,mother.y,1.5,mother.group) if p.sex=="M" and p.home is s and self.fertile_resident(p) and p.id not in mother.parents and mother.id not in p.parents and not set(p.parents)&set(mother.parents)]
            if not mates:continue
            mate=min(mates,key=lambda p:p.id)
            if not self.chance(.15):continue
            g={"partner":mate.id,"due":self.tick+GESTATION,"start":self.tick}
            g["event"]=self.event("Adults with compatible willingness conceived","human_conceived",actor=mother,settlement=s,partner=mate.id,due=g["due"])
            mother.pregnancy=g

    def fertile_resident(self,a):
        s=a.home
        return (a.adult and not a.elderly and (a.sex!="F" or a.age_days<45*270) and s and self.contact(a,s) and
                a.health>75 and a.hunger<30 and a.thirst<30 and a.energy>50 and
                a.family_desire>.4 and s.food+s.cooked_food>2 and s.water>.5)

    def child_development(self,a):
        if a.age_days<5*270 or not a.home or a.health<65 or a.hunger>30 or a.thirst>30:return False
        # Age-appropriate assistance only; urgent needs always interrupt.
        if a.age_days<10*270:
            if self.contact(a,a.home):self.learn(a,"scouting",.003)
            return False
        if a.role!="child" or not a.education:return False
        if self.contact(a,a.home) and self.tick%120==a.id%120:
            self.event("Child practiced learned skills at home","child_practice",actor=a,settlement=a.home,skills=dict(a.education))
        # Carry a small amount from genuinely observed nearby plants; return cargo
        # before another excursion and avoid unsupervised remote tasks.
        if a.cargo.get("food",0)>.3:
            if not self.deposit(a,a.home):self.move_agent(a,a.home.x,a.home.y,.065)
            return True
        target=self.known_resource(a,"plants")
        if target and math.hypot(target[0]-a.home.x,target[1]-a.home.y)<=3:
            self.decision(a,"helping with food","age-appropriate learned responsibility")
            self.gather_plants(a);return True
        return False
