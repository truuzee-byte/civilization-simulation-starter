"""Community coordination attached to the authoritative World.

All persistent state belongs to agents, settlements, buildings, or the world's
event ledger. Observations happen at a real place; proposals are not effects.
"""
import math
from collections import Counter
from math import ceil

REVIEW=120
FRESH=360
HORIZON=240
CAPACITY=6
PROJECTS={
    "farm":(3,0,"farming"),
    "storage":(5,3,"crafting"),
    "shelter":(8,0,"building"),
    "dock":(4,0,"fishing"),
    "campfire":(2,0,"cooking"),
}
ROLE_SKILL={"forager":"scouting","watercollector":"scouting","woodcutter":"woodcutting",
            "miner":"mining","builder":"building","farmer":"farming","fisher":"fishing",
            "caregiver":"teaching","teacher":"teaching","scout":"scouting","crafter":"crafting","protector":"fighting","weaponmaker":"crafting","livestock_keeper":"animal_handling","horse_tamer":"animal_handling","hunter":"hunting"}

class CommunityGovernance:
    def record_community_observation(self,a,s,force=False):
        # Local depot register: residents disclose own work and needs, inspect visible
        # supplies and structures. The reports are world records, not global access.
        if not self.contact(a,s):return None
        prior=s.reports.get(str(a.id))
        if not force and prior and self.tick-prior["tick"]<20:return prior
        visible=[p for p in self.near_agents(a.x,a.y,5,s.group) if p.home is s]
        structures=[b.kind for b in s.buildings if not b.ruined and self.connected((a.x,a.y),(b.x,b.y)) and math.hypot(a.x-b.x-.5,a.y-b.y-.5)<=7]
        r={"actor":a.id,"tick":self.tick,"role":a.role,"adult":a.adult,"elderly":a.elderly,
           "health":round(a.health,2),"hunger":round(a.hunger,2),"thirst":round(a.thirst,2),
           "energy":round(a.energy,2),"visible":[p.id for p in visible],
           "dependents":[p.id for p in visible if not p.adult or p.elderly or p.health<65],
           "food":round(s.food+s.cooked_food,4),"water":round(s.water,4),
           "wood":round(s.wood,4),"stone":round(s.stone,4),
           "structures":structures,"plan":s.plan.get("kind",""),"season":self.season(),
           "depot_open":s.depot_open,"water_near":self.near_water_tile(s.x,s.y,3),
           "fertile":self.resources[s.x][s.y].get("fertility",0)>0,
           "tools":sum(s.tools.values()),"weapons":sum(s.weapons.values()),"threats":[r["report"] for r in s.threat_reports.values() if self.tick-r["tick"]<=960],"wildlife_species":sorted({r["species"] for r in s.animal_reports.values() if self.tick-r["tick"]<=960}),"position":[round(a.x,3),round(a.y,3)]}
        r["event"]=self.event(f"NPC {a.id} filed local community report","community_observation",actor=a,settlement=s,report=dict(r))
        s.reports[str(a.id)]=r
        return r

    def community_evaluation(self,s,coordinator,force=False):
        if not self.contact(coordinator,s) or not coordinator.adult:return None
        own=self.record_community_observation(coordinator,s,force=force)
        if not own:return None
        reports=[r for r in s.reports.values() if self.tick-r["tick"]<=FRESH]
        # Last accepted work records are legitimate knowledge even while workers are away.
        # Retain last report for longer than a round trip, marking its age, not treating
        # distant workers as suddenly absent from the workforce.
        roster={r["actor"]:r for r in s.reports.values() if self.tick-r["tick"]<=960}
        for key,record in s.work_records.items():
            if self.tick-record["tick"]<=960 and int(key) in roster:
                roster[int(key)]={**roster[int(key)],"role":record["role"]}
        # Reports may be stale; never silently replace them with actual world population.
        reported_adults=[r for r in roster.values() if r["adult"] and r["health"]>=45 and r["energy"]>=25]
        roles=Counter(r["role"] for r in reported_adults)
        estimated_pop=max(len(roster),len(set(own["visible"])),1)
        dependent_ids=set(own["dependents"])
        for r in reports:
            dependent_ids.update(r["dependents"])
            if not r["adult"] or r["elderly"] or r["health"]<65:dependent_ids.add(r["actor"])
        # Public depot transaction journal. Count only recorded consumption, not predicted outcomes.
        recent=[e for e in s.receipts if self.tick-e["tick"]<=HORIZON]
        food_used=sum(e["quantity"] for e in recent if e["kind"]=="consume")
        water_used=sum(e["quantity"] for e in recent if e["kind"]=="water_consume")
        elapsed=max(20,min(HORIZON,self.tick+1))
        # Estimated requirements use actual recent depot usage plus a disclosed planning floor.
        food_need=max(estimated_pop*.05/10*HORIZON,food_used/elapsed*HORIZON)
        water_need=max(estimated_pop*.045/12*HORIZON,water_used/elapsed*HORIZON)
        workforce=max(1,len(reported_adults))
        demand={}
        def request(role,n):
            if n>0:demand[role]=min(workforce,int(n))
        request("forager",max(1,ceil(max(0,food_need-own["food"])/3)))
        if "farm" in own["structures"] and own["season"]!="Winter":
            request("farmer",max(1,ceil(own["structures"].count("farm")/2)))
        if own["water_near"] and own["food"]<food_need:request("fisher",1)
        water_delivered=sum(e["quantity"] for e in recent if e["kind"]=="delivery" and e["resource"]=="water")
        # A missing supply route is not evidence that assigning every resident fixes it.
        # Commit a limited scouting/collection team until delivery evidence exists.
        water_limit=max(1,workforce//2) if water_delivered>0 else max(1,min(2,workforce//3))
        request("watercollector",min(water_limit,max(1,ceil(max(0,water_need-own["water"])/3))))
        if dependent_ids:request("caregiver",max(1,ceil(len(dependent_ids)/4)))
        if own["plan"]:request("builder",1)
        active=s.strategy if s.strategy.get("status") in ("proposed","materials","building","cultivation") else {}
        required=active.get("requirements",{})
        if own["wood"]<max(2,required.get("wood",0)):request("woodcutter",max(1,ceil((max(2,required.get("wood",0))-own["wood"])/2)))
        if own["stone"]<required.get("stone",0):request("miner",1)
        if len(reported_adults)>4 and own["wood"]>=2 and own["stone"]>=1 and own["tools"]<workforce//3:request("crafter",1)
        if dependent_ids and len(reported_adults)>5:request("teacher",1)
        if self.adaptation_enabled:
            if own["threats"]:
                request("protector",max(1,min(2,workforce//4+1)))
                if own["weapons"]<max(1,workforce//4):request("weaponmaker",1)
            if own["food"]>=food_need and own["wildlife_species"]:
                if "horse" in own["wildlife_species"]:request("horse_tamer",1)
                if any(k in own["wildlife_species"] for k in ("cow","goat")):request("livestock_keeper",1)
            if own["food"]<food_need and own["wildlife_species"]:request("hunter",1)
        emergency=own["food"]<estimated_pop*.35 or own["water"]<estimated_pop*.25
        # Scarcity can leave genuine gaps. Requests do not grant workers.
        priority=["watercollector","forager","caregiver","fisher","farmer","woodcutter","miner","builder","crafter","teacher"] if emergency else ["builder","farmer","caregiver","watercollector","forager","woodcutter","miner","fisher","crafter","teacher"]
        if self.adaptation_enabled:
            if own["threats"]:priority=["protector","weaponmaker"]+priority
            priority+=["hunter","livestock_keeper","horse_tamer"]
        need={k:max(0,n-roles.get(k,0)) for k,n in demand.items()}
        excess={k:n-demand.get(k,0) for k,n in roles.items() if n>demand.get(k,0) and k not in ("leader","migrant","child")}
        result={"tick":self.tick,"report_events":[r["event"] for r in reports],"roster_events":[r["event"] for r in roster.values()],"observed":dict(own),
                "estimated_population":estimated_pop,"reported_workers":len(reported_adults),
                "estimated_food_use":round(food_need,4),"estimated_water_use":round(water_need,4),"observed_water_delivery":round(water_delivered,4),
                "dependents":sorted(dependent_ids),"roles":dict(roles),"demand":demand,
                "shortages":need,"excess":excess,"priority":priority,"emergency":emergency}
        if self.advancement_enabled:self.development_demand(s,result)
        result["event"]=self.event(f"{s.name}: collective evaluation; {len(reports)} reports",
            "collective_evaluation",actor=coordinator,settlement=s,evaluation=dict(result))
        s.evaluation=result
        return result

    def form_strategy(self,s,leader,evaluation):
        if not self.contact(leader,s) or s.leader_id!=leader.id:return
        if s.strategy and s.strategy.get("status") in ("proposed","materials","building","cultivation"):return
        obs=evaluation["observed"]
        # Development opportunities are executable actions, not civilization templates.
        # Leaders rank the same opportunities with individual learned capabilities and preferences.
        choices={}
        previous=Counter(x["objective"] for x in s.institution_history if x.get("status")=="completed")
        for project,(wood,stone,skill) in PROJECTS.items():
            count=obs["structures"].count(project)
            if project=="farm" and (not obs["fertile"] or obs["season"]=="Winter"):continue
            if project=="dock" and not obs["water_near"]:continue
            if project in ("campfire","storage","dock") and count:continue
            if project=="shelter" and count>=max(1,ceil(evaluation["estimated_population"]/(3 if self.advancement_enabled and s.vision.get("kind")=="housing" else 4))):continue
            if project=="farm" and count>=max(1,ceil(evaluation["estimated_population"]/(3 if self.advancement_enabled and s.vision.get("kind")=="food_security" else 4))):continue
            skill_value=leader.skills.get(skill,0)
            # Explicit preferences vary with individual experience, not group identifiers.
            preference=leader.ambitions.get(skill,0)
            shortage_bonus=2 if project in ("farm","storage") and obs["food"]<evaluation["estimated_food_use"] else 0
            cost_penalty=max(0,wood-obs["wood"])*.1+max(0,stone-obs["stone"])*.1
            vision_bonus=3 if self.advancement_enabled and s.vision.get("kind") in ({"farm":"food_security","storage":"food_security","shelter":"housing"}.get(project),) else 0
            score=skill_value+preference+shortage_bonus+vision_bonus-cost_penalty-previous[project]*.25
            choices[project]={"score":round(score,4),"skill":skill,"preference":preference,
                              "observed_count":count,"cost_penalty":round(cost_penalty,4)}
        if not choices:return
        project=max(choices,key=lambda key:(choices[key]["score"],key))
        wood,stone,skill=PROJECTS[project]
        strategic={"leader":leader.id,"objective":project,"status":"proposed","created":self.tick,
                   "evaluation":evaluation["event"],"requirements":{"wood":wood,"stone":stone},
                   "rationale":choices,"goal":f"Develop {project} capacity",
                   "vision":s.vision.get("event",0),"expected_benefit":{"farm":"cultivated food","storage":"food preservation","shelter":"available shelter",
                      "dock":"shore infrastructure","campfire":"warmth"}[project]}
        strategic["id"]=self.event(f"NPC {leader.id} sets development objective: {project}","strategic_goal",
             actor=leader,settlement=s,objective=dict(strategic))
        s.strategy=strategic
        s.leadership_priority=project
        s.leadership_decision_id=strategic["id"]

    def evaluate_strategy(self,s,leader):
        g=s.strategy
        if not g or not self.contact(leader,s):return
        if g["status"] not in ("proposed","materials","building","cultivation"):return
        if g["leader"]!=leader.id:
            # A successor assesses and explicitly retains or abandons a predecessor's unfinished plan.
            retain=bool(s.plan) or leader.skills.get(PROJECTS[g["objective"]][2],0)>=.5
            ev=self.event(f"NPC {leader.id} {'retained' if retain else 'abandoned'} inherited objective","strategy_succession",
                          actor=leader,settlement=s,objective=g["id"],previous=g["leader"],retained=retain)
            if not retain:
                self.finish_strategy(s,"abandoned",ev,"successor chose another direction");return
            g["leader"]=leader.id
        if self.tick-g["created"]>2400 and not s.plan:
            self.finish_strategy(s,"failed",self.event(f"{s.name}: development objective timed out","strategy_failure",
                actor=leader,settlement=s,objective=g["id"]),"materials or coordination unavailable");return
        if s.plan:return
        if g["status"] in ("building","cultivation"):return
        # Only legitimate physical supply inspection can reserve materials.
        req=g["requirements"]
        if s.wood<req["wood"] or s.stone<req["stone"]:
            g["status"]="materials";return
        if self.queue_construction(s,g["objective"],req["wood"],req["stone"],objective=g["id"]):
            g["status"]="building"
        else:
            self.finish_strategy(s,"failed",self.event(f"{s.name}: no valid site","strategy_failure",actor=leader,
                     settlement=s,objective=g["id"]),"no accessible site")

    def finish_strategy(self,s,status,evidence,reason):
        if not s.strategy:return
        g=s.strategy
        g["status"]=status
        history={"objective":g["objective"],"goal_id":g["id"],"leader":g["leader"],"status":status,
                 "evidence":evidence,"tick":self.tick,"reason":reason}
        history["record"]=self.event(f"{s.name} recorded {status}: {g['objective']}","institution_learning",
                  settlement=s,lesson=dict(history))
        s.institution_history.append(history)

    def propose_responsibility(self,s,a,evaluation,role,proposer=None):
        if not self.contact(a,s):return False
        if proposer and not self.contact(proposer,s):return False
        if role not in ROLE_SKILL:return False
        proposal=self.event(f"{s.name}: proposed {role} to NPC {a.id}","responsibility_proposed",
            actor=proposer,settlement=s,resident=a.id,role=role,evaluation=evaluation["event"])
        personal_urgent=a.hunger>45 or a.thirst>45 or a.energy<30 or a.health<45
        # Local checking is legitimate: the applicant is at the same depot and can review the public evaluation.
        current=(a.role in evaluation["demand"] and evaluation["excess"].get(a.role,0)==0)
        familiar=a.skills.get(ROLE_SKILL[role],0)
        trust=not proposer or proposer is a or bool(a.witnessed.get(str(proposer.id))) or proposer.id in a.accepted_coordinators
        # A resident with an essential existing task can refuse; urgent survival always wins.
        reject=personal_urgent or (not trust and not evaluation["emergency"]) or (current and a.role!=role and not evaluation["emergency"] and familiar<.5)
        outcome="refused" if reject else "accepted"
        reason="personal survival" if personal_urgent else "insufficient trusted evidence" if not trust and not evaluation["emergency"] else "existing responsibility" if reject else "local need and available capacity"
        ev=self.event(f"NPC {a.id} {outcome} {role}: {reason}","responsibility_"+outcome,actor=a,
            settlement=s,proposal=proposal,role=role,reason=reason,proposer=proposer.id if proposer else 0)
        if reject:return False
        old=a.role
        a.role=role;a.last_role_tick=self.tick;a.responsibility=ev;a.responsibility_proposal=proposal
        s.work_records[str(a.id)]={"role":role,"tick":self.tick,"acceptance":ev}
        if proposer and proposer.id not in a.accepted_coordinators:a.accepted_coordinators.append(proposer.id)
        if old!=role:self.event(f"NPC {a.id}: {old} -> {role}","labor_redistributed",actor=a,settlement=s,previous=old,role=role,acceptance=ev)
        return True

    def coordinate_community(self,s,residents):
        local=[a for a in residents if a.adult and self.contact(a,s)]
        for a in residents:
            if self.contact(a,s):self.record_community_observation(a,s)
        if not local:return
        leader=next((a for a in local if a.id==s.leader_id and a.alive),None)
        # Local participants can self-organize even if the recognized office is vacant/absent.
        coordinator=leader or next((a for a in local if a.role=="migrant"),local[0])
        if not s.evaluation or self.tick-s.evaluation["tick"]>=40:
            evaluation=self.community_evaluation(s,coordinator)
        else:evaluation=s.evaluation
        if not evaluation:return
        if self.advancement_enabled:
            self.review_vision(s,leader,evaluation,local)
            if leader:self.offer_expansion(s,leader,evaluation,local)
        if leader:
            self.form_strategy(s,leader,evaluation)
            self.evaluate_strategy(s,leader)
        remaining=dict(evaluation["shortages"])
        excess=dict(evaluation["excess"])
        # Actual recent acceptances since the evaluation are already allocated, do not duplicate requests.
        for a in residents:
            if a.last_role_tick>=evaluation["tick"] and a.responsibility and a.role in remaining:
                remaining[a.role]=max(0,remaining[a.role]-1)
        for a in sorted(local,key=lambda p:(p.last_role_tick,p.id)):
            if a.id==s.leader_id or a.migration or a.trade_phase:continue
            if a.role!="migrant" and self.tick-a.last_role_tick<REVIEW and not evaluation["emergency"]:continue
            if self.tick-a.last_role_tick<20:continue
            if a.role in remaining and excess.get(a.role,0)<=0 and a.role!="migrant":continue
            possible=[r for r in evaluation["priority"] if remaining.get(r,0)>0 and r!=a.role]
            if not possible:continue
            if not leader and a.role!="migrant" and not evaluation["emergency"] and excess.get(a.role,0)<=0:continue
            role=possible[0]
            old=a.role
            if self.propose_responsibility(s,a,evaluation,role,leader):
                remaining[role]-=1
                excess[old]=max(0,excess.get(old,0)-1)
        # Delegation is contingent on actual successful local work and workload.
        if leader and not evaluation["emergency"]:
            for role in ("forager","watercollector","builder","farmer"):
                if evaluation["roles"].get(role,0)<3 or role in s.delegates:continue
                candidates=[a for a in local if a.role==role and a.id!=leader.id and leader.witnessed.get(str(a.id)) and a.hunger<35 and a.thirst<35]
                if not candidates:continue
                delegate=max(candidates,key=lambda a:(len(leader.witnessed[str(a.id)]),-a.id))
                event=self.event(f"NPC {delegate.id} accepted coordination of {role}","delegation_accepted",actor=delegate,settlement=s,
                    from_leader=leader.id,role=role,evaluation=evaluation["event"])
                s.delegates[role]={"actor":delegate.id,"event":event,"leader":leader.id}
        # A delegate can only propose a shortage in that exact job when both are present.
        for role,record in list(s.delegates.items()):
            if record["leader"]!=s.leader_id or not any(a.id==record["actor"] and a.role==role for a in residents):
                del s.delegates[role];continue
            delegate=next((a for a in local if a.id==record["actor"]),None)
            if not delegate or remaining.get(role,0)<=0:continue
            candidate=next((a for a in local if a.role=="migrant" and a.id!=delegate.id),None)
            if candidate and self.propose_responsibility(s,candidate,evaluation,role,delegate):remaining[role]-=1
