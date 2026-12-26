import math
import random
import heapq
from governance import CommunityGovernance
from wildlife import WildlifeAdaptation, EQUIPMENT
from ecology import EnvironmentLearning
from advancement import Advancement, MATERIALS, LIFE_HISTORY, unit
import json
import gzip
import os
from pathlib import Path
from dataclasses import fields, asdict
from collections import deque, defaultdict
from dataclasses import dataclass, field


SCREEN_W, SCREEN_H = 1360, 820
PANEL_W = 360
VIEW_W, VIEW_H = SCREEN_W - PANEL_W, SCREEN_H
TILE = 14
WORLD_W, WORLD_H = 220, 150
FPS = 60
SPEEDS = {1: 1, 2: 4, 3: 12}

CIV = "Civilized"
FREE = "Free"
BANDIT = "Bandits"
GROUPS = (CIV, FREE, BANDIT)

GRASS = (79, 128, 69)
PLAINS = (117, 147, 76)
FOREST = (36, 92, 47)
HILL = (105, 103, 82)
STONE = (113, 113, 113)
CLAY = (151, 91, 60)
WATER = (42, 102, 165)
SHORE = (116, 139, 88)
ROAD = (132, 108, 72)
TRAIL = (107, 91, 68)
FARM = (145, 113, 52)
BURNED = (42, 38, 34)
BATTLE = (92, 54, 48)
RUIN = (73, 66, 59)
CAVE = (48, 48, 52)
BLACK = (5, 6, 7)
WHITE = (235, 235, 220)
PANEL = (25, 27, 29)
PANEL_LINE = (73, 76, 80)
NIGHT_OVERLAY = (0, 0, 18)

GROUP_COLORS = {
    CIV: (74, 145, 220),
    FREE: (231, 190, 70),
    BANDIT: (185, 55, 55),
}

ANIMAL_COLORS = {
    "deer": (172, 117, 58),
    "rabbit": (218, 212, 190),
    "goat": (184, 184, 162),
    "cow": (85, 69, 52),
    "horse": (128, 74, 43),
    "wolf": (82, 88, 96),
    "bear": (92, 55, 35),
}

MONTHS = [
    "Seedrise", "Greenmonth", "Highsun",
    "Heatfall", "Harvest", "Leafturn",
    "Frostwake", "Deepwinter", "Thaw"
]

SKILLS = [
    "farming", "hunting", "fishing", "fighting", "building", "crafting",
    "cooking", "pottery", "mining", "woodcutting", "teaching", "trading",
    "leadership", "horse_riding", "animal_handling", "scouting"
]

JOBS = [
    "leader", "quartermaster", "general", "teacher", "watercollector", "caregiver", "farmer", "fisher",
    "hunter", "cook", "potter", "woodcutter", "miner", "clay_gatherer",
    "builder", "crafter", "guard", "trainee", "trader", "scout",
    "horse_tamer", "livestock_keeper", "raider", "child", "migrant"
]

def clamp(v, a, b):
    return max(a, min(b, v))


def dist(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


def smooth_noise(w, h, scale=18, octaves=5, rng=None):
    rng = rng or random.Random()
    grid = [[0.0 for _ in range(h)] for _ in range(w)]
    for o in range(octaves):
        step = max(2, scale // (2 ** o))
        pts = [[rng.random() for _ in range(h // step + 4)] for _ in range(w // step + 4)]
        amp = 1.0 / (o + 1)
        for x in range(w):
            gx = x / step
            ix = int(gx)
            fx = gx - ix
            for y in range(h):
                gy = y / step
                iy = int(gy)
                fy = gy - iy
                a = pts[ix][iy]
                b = pts[ix + 1][iy]
                c = pts[ix][iy + 1]
                d = pts[ix + 1][iy + 1]
                grid[x][y] += (a * (1 - fx) * (1 - fy) + b * fx * (1 - fy) + c * (1 - fx) * fy + d * fx * fy) * amp
    mn = min(min(col) for col in grid)
    mx = max(max(col) for col in grid)
    for x in range(w):
        for y in range(h):
            grid[x][y] = (grid[x][y] - mn) / max(0.0001, mx - mn)
    return grid


@dataclass
class Building:
    kind: str
    x: int
    y: int
    group: str
    hp: int = 100
    ruined: bool = False
    burned: bool = False
    age: int = 0
    objective: int | None = None
    invested_wood: float = 0.0
    invested_stone: float = 0.0
    crop_seed: float = 0.0
    crop_progress: float = 0.0
    crop_yield: float = 0.0
    crop_ready_tick: int = 0
    crop_maturity: float = 0
    crop_moisture: float = 0
    crop_stress: float = 0
    crop_last_day: int = -1


@dataclass
class Settlement:
    name: str
    group: str
    kind: str
    x: int
    y: int
    food: float = 8
    cooked_food: float = 0
    water: float = 0
    wood: float = 0
    stone: float = 0
    clay: float = 0
    hides: float = 0
    tools: dict = field(default_factory=lambda: defaultdict(int))
    weapons: dict = field(default_factory=lambda: defaultdict(int))
    pottery: int = 0
    clothes: int = 0
    livestock: int = 0
    horses: int = 0
    fire: float = 0
    stability: float = 0.25
    defense: float = 0.05
    knowledge: float = 0
    water_access: bool = False
    cave: bool = False
    ruined: bool = False
    abandoned: bool = False
    age: int = 0
    buildings: list = field(default_factory=list)
    focus: str = "survive"
    winter_risk: float = 1.0
    id: int = 0
    depot_open: bool = True
    plan: dict = field(default_factory=dict)
    leader_id: int = 0
    leader_since: int = 0
    leadership_support: dict = field(default_factory=dict)
    ballots: dict = field(default_factory=dict)
    leadership_review_tick: int = -120
    leadership_priority: str = "none"
    leadership_decision_id: int = 0
    reports: dict = field(default_factory=dict)
    work_records: dict = field(default_factory=dict)
    receipts: list = field(default_factory=list)
    evaluation: dict = field(default_factory=dict)
    strategy: dict = field(default_factory=dict)
    institution_history: list = field(default_factory=list)
    delegates: dict = field(default_factory=dict)
    resource_reports: dict = field(default_factory=dict)
    threat_reports: dict = field(default_factory=dict)
    animal_reports: dict = field(default_factory=dict)
    equipment_knowledge: dict = field(default_factory=dict)
    soil: float = 0
    sand: float = 0
    coal: float = 0
    ore_copper: float = 0
    ore_iron: float = 0
    research_records: dict = field(default_factory=dict)
    vision: dict = field(default_factory=dict)
    last_expansion_offer: int = -4800


@dataclass
class Agent:
    group: str
    x: float
    y: float
    age_days: int
    sex: str
    energy: float = 100
    hunger: float = 0
    thirst: float = 0
    health: float = 100
    role: str = "migrant"
    title: str = ""
    influence: float = 0
    combat: float = 0
    contribution: float = 0
    home: Settlement | None = None
    target: tuple | None = None
    weapon: str = ""
    tool: str = ""
    clothed: bool = False
    mounted: bool = False
    culture: dict = field(default_factory=dict)
    skills: dict = field(default_factory=lambda: defaultdict(float))
    alive: bool = True
    id: int = 0
    parents: list = field(default_factory=list)
    cargo: dict = field(default_factory=lambda: defaultdict(float))
    action: str = "idle"
    reason: str = ""
    route: list = field(default_factory=list)
    route_goal: tuple | None = None
    resource_target: tuple | None = None
    resource_key: str = ""
    migration: tuple | None = None
    trade_target: int = 0
    trade_phase: str = ""
    route_status: str = ""
    last_role_tick: int = -100
    death_reason: str = ""
    last_blocked_tick: int = -100
    witnessed: dict = field(default_factory=dict)
    ambitions: dict = field(default_factory=dict)
    responsibility: int = 0
    responsibility_proposal: int = 0
    accepted_coordinators: list = field(default_factory=list)
    water_target: tuple | None = None
    last_water_search: int = -100
    care_target: int = 0
    care_cargo: dict = field(default_factory=dict)
    work_cargo: dict = field(default_factory=dict)
    work_plan: int = 0
    farm_lots: list = field(default_factory=list)
    weapon_id: int = 0
    tool_id: int = 0
    wildlife_memory: dict = field(default_factory=dict)
    equipment_knowledge: dict = field(default_factory=dict)
    equipment_experience: dict = field(default_factory=dict)
    craft_job: dict = field(default_factory=dict)
    escort_id: int = 0
    escort_seen_tick: int = -100
    escort_last: tuple | None = None
    last_defense_tick: int = -100
    last_evade_tick: int = -100
    mount_id: int = 0
    resource_memory: dict = field(default_factory=dict)
    environment_experience: dict = field(default_factory=dict)
    last_environment_tick: int = -100
    last_environment_tile: tuple | None = None
    curiosity_until: int = 0
    last_curiosity_tick: int = -200
    ground_memory: dict = field(default_factory=dict)
    material_knowledge: dict = field(default_factory=dict)
    hypotheses: list = field(default_factory=list)
    dig_goal: list = field(default_factory=list)
    failed_excavations: int = 0
    last_dig_review: int = -100
    last_research_tick: int = -200
    prototype_job: dict = field(default_factory=dict)
    prototype_trials: dict = field(default_factory=dict)
    animal_trait_memory: dict = field(default_factory=dict)
    breeding_goal: str = ""
    last_breeding_review: int = -120
    need_focus: str = ""
    aspiration: dict = field(default_factory=dict)
    drive_weights: dict = field(default_factory=dict)
    last_aspiration_review: int = -480
    expansion_offer: int = 0
    family_desire: float = .6
    pregnancy: dict = field(default_factory=dict)
    last_birth: int = -86400
    education: dict = field(default_factory=dict)
    taught_children: list = field(default_factory=list)

    @property
    def adult(self):
        return self.age_days >= 16 * 270

    @property
    def elderly(self):
        return self.age_days >= 58 * 270


@dataclass
class Animal:
    species: str
    x: float
    y: float
    energy: float = 100
    alive: bool = True
    domesticated: bool = False
    owner: str | None = None
    target: tuple | None = None
    id: int = 0
    territory: tuple | None = None
    health: float = 100
    hunger: float = 0
    age: int = 0
    sex: str = ""
    last_attack_tick: int = -100
    action: str = "wandering"
    target_id: int = 0
    target_type: str = ""
    fear_until: int = 0
    fear_from: tuple | None = None
    last_birth: int = -1000
    owner_agent: int = 0
    owner_settlement: int = 0
    rider_id: int = 0
    trust: dict = field(default_factory=dict)
    last_taming_tick: int = -100
    thirst: float = 0
    habitat_review: int = -100
    last_crop_tick: int = -100
    traits: dict = field(default_factory=dict)
    parents: list = field(default_factory=list)
    generation: int = 0
    pregnancy: dict = field(default_factory=dict)
    selected_mate: int = 0
    selection_actor: int = 0
    selection_until: int = 0
    herd_target: list = field(default_factory=list)
    herd_until: int = 0
    drink_target: list = field(default_factory=list)
    last_water_review: int = -100
    drink_route: list = field(default_factory=list)
    water_route_goal: list = field(default_factory=list)

    @property
    def predator(self):
        return self.species in ("wolf", "bear")


from development import WorldDevelopment, CROP_DAYS

class World(CommunityGovernance, WildlifeAdaptation, EnvironmentLearning, Advancement, WorldDevelopment):
    def __init__(self, seed=None, governance_enabled=True, wildlife_enabled=True, adaptation_enabled=True, advancement_enabled=None):
        self.advancement_enabled=bool(adaptation_enabled and wildlife_enabled) if advancement_enabled is None else bool(advancement_enabled and adaptation_enabled and wildlife_enabled)
        self.wildlife_enabled=wildlife_enabled
        self.adaptation_enabled=adaptation_enabled and wildlife_enabled
        self.governance_enabled=governance_enabled
        self.seed = seed if seed is not None else random.SystemRandom().randrange(2**32)
        self.reset()

    def chance(self, p):
        return self.rng.random() < p

    def reset(self):
        self.rng = random.Random(self.seed)
        self.ledger = []
        self.dependencies = {}
        self.next_animal_id = 1
        self.next_item_id = 1
        self.items = {}
        self.water_tile=WATER
        self.subsurface = {}
        self.aquifers = {}
        self._animal_cells = None
        self.next_agent_id = 1
        self.next_settlement_id = 1
        self.samples = []
        self.tick = 0
        self.day = 1
        self.month = 1
        self.year = 1
        self.hour = 6
        self.speed = 1
        self.paused = False
        self.zoom = 1.0
        self.camera_x = 0
        self.camera_y = 0
        self.events = deque(maxlen=24)
        self.metrics = defaultdict(int)
        self.road_heat = [[0.0 for _ in range(WORLD_H)] for _ in range(WORLD_W)]
        self.battle_heat = [[0.0 for _ in range(WORLD_H)] for _ in range(WORLD_W)]
        self.burn_heat = [[0.0 for _ in range(WORLD_H)] for _ in range(WORLD_W)]
        self.old_farm = [[0.0 for _ in range(WORLD_H)] for _ in range(WORLD_W)]

        self.elevation = smooth_noise(WORLD_W, WORLD_H, 32, 5, self.rng)
        self.moisture = smooth_noise(WORLD_W, WORLD_H, 24, 5, self.rng)
        self.tiles = [[PLAINS for _ in range(WORLD_H)] for _ in range(WORLD_W)]
        self.resources = [[defaultdict(float) for _ in range(WORLD_H)] for _ in range(WORLD_W)]
        self.caves = []
        self.generate_world()
        self.rebuild_navigation()

        self.agents = []
        self.animals = []
        self.settlements = []
        self.buildings = []
        self.spawn_people()
        self.spawn_animals()
        self.sample()
        self.event("The world begins. No villages. No tools. No roads. Only people.")

    def event(self, text, kind="world", actor=None, settlement=None, **data):
        if actor and settlement and kind in ("delivery","construction_completed") and actor.id==settlement.leader_id and settlement.leadership_decision_id:
            data["leader_decision"]=settlement.leadership_decision_id
        if actor and actor.responsibility and kind in ("harvest","delivery","construction_completed","construction_material_loaded","construction_material_delivered","farm_plant","farm_cultivate","farm_harvest","water_acquired","care_transfer","teaching","water_consume"):
            data["responsibility"]=actor.responsibility
        rec = {"id": len(self.ledger)+1, "tick": self.tick, "year": self.year,
               "month": self.month, "day": self.day, "kind": kind, "text": text,
               "actor": actor.id if actor else None,
               "settlement": settlement.id if settlement else None, "data": data}
        self.ledger.append(rec)
        self.events.appendleft(f"T{self.tick}: {text}")
        if settlement and kind in ("consume","water_consume","delivery","care_transfer") and "quantity" in data:
            settlement.receipts.append({"event":rec["id"],"tick":self.tick,"kind":kind,"quantity":data["quantity"],"resource":data.get("resource","")})
            # keep a bounded practical record at the actual depot, not omniscient history
            settlement.receipts[:]=[e for e in settlement.receipts if self.tick-e["tick"]<=480]
        if actor and settlement and kind in ("delivery","construction_completed","teaching","trade_returned"):
            # Only contemporaneous local witnesses can evaluate demonstrated contribution.
            for observer in self.living():
                if observer is actor or not observer.adult or observer.home is not settlement:continue
                if not self.connected((observer.x,observer.y),(actor.x,actor.y)) or dist((observer.x,observer.y),(actor.x,actor.y))>5:continue
                records=observer.witnessed.setdefault(str(actor.id),[])
                records.append({"event":rec["id"],"tick":self.tick,"settlement":settlement.id,"kind":kind})
                del records[:-20]
        return rec["id"]

    def decision(self, a, action, reason):
        if (a.action, a.reason) != (action, reason):
            a.action, a.reason = action, reason
            self.event(f"NPC {a.id}: {action} ({reason})", "decision", actor=a)

    def sample(self):
        self.samples.append({"tick": self.tick, "population": len(self.living()),
            "food": round(sum(s.food+s.cooked_food for s in self.settlements), 3),
            "settlements": sum(not s.ruined and not s.abandoned for s in self.settlements),
            "water":round(sum(s.water for s in self.settlements),3),"wildlife":len(self.alive_animals())})

    def register_agent(self, a):
        a.id = self.next_agent_id
        self.next_agent_id += 1
        if not a.ambitions:
            # Individual preference parameters are deterministic from actual initial personal traits;
            # no group-specific civilization development path.
            a.ambitions={k:round(a.skills.get(k,0)*.7+((a.id*37+sum(map(ord,k)))%17)/17,4)
                         for k in ("farming","crafting","building","fishing","cooking","scouting","teaching")}
            a.family_desire=((a.id*23)%19)/18
        self.agents.append(a)
        return a

    def settlement_by_id(self, ident):
        return next((s for s in self.settlements if s.id == ident), None)

    def contact(self, a, s, radius=1.5):
        return bool(s and not s.ruined and not s.abandoned and
                    self.connected((a.x,a.y),(s.x,s.y)) and dist((a.x,a.y),(s.x+.5,s.y+.5)) <= radius)

    def nearest_land(self, x, y, component=None):
        ix, iy = int(clamp(x,0,WORLD_W-1)), int(clamp(y,0,WORLD_H-1))
        for r in range(0, max(WORLD_W,WORLD_H)):
            for nx in range(max(0,ix-r),min(WORLD_W,ix+r+1)):
                for ny in (iy-r,iy+r):
                    if self.passable(nx,ny) and (component is None or self.components[nx][ny]==component):
                        return nx+.5,ny+.5
            for ny in range(max(0,iy-r+1),min(WORLD_H,iy+r)):
                for nx in (ix-r,ix+r):
                    if self.passable(nx,ny) and (component is None or self.components[nx][ny]==component):
                        return nx+.5,ny+.5
        raise RuntimeError("No passable tile")

    def rebuild_navigation(self):
        self.components = [[-1]*WORLD_H for _ in range(WORLD_W)]
        number = 0
        for x in range(WORLD_W):
            for y in range(WORLD_H):
                if not self.passable(x,y) or self.components[x][y]>=0: continue
                self.components[x][y]=number
                todo=deque([(x,y)])
                while todo:
                    for nx,ny in self.neighbors(*todo.popleft()):
                        if self.components[nx][ny]<0:
                            self.components[nx][ny]=number
                            todo.append((nx,ny))
                number+=1

    def neighbors(self,x,y):
        for nx,ny in ((x+1,y),(x-1,y),(x,y+1),(x,y-1)):
            if self.passable(nx,ny): yield nx,ny

    def connected(self, p, q):
        x,y=map(int,p); tx,ty=map(int,q)
        return self.passable(x,y) and self.passable(tx,ty) and self.components[x][y]==self.components[tx][ty]

    def path(self, start, goal, risk=None):
        if not self.connected(start,goal): return None
        if start==goal: return []
        cost={start:0}; prev={}; queue=[(0,0,start)]
        while queue:
            _, g, p=heapq.heappop(queue)
            if g!=cost[p]: continue
            if p==goal:
                answer=[]
                while p!=start:
                    answer.append((p[0]+.5,p[1]+.5)); p=prev[p]
                return answer[::-1]
            for n in self.neighbors(*p):
                ng=g+1+(risk.get(n,0) if risk else 0)
                if ng<cost.get(n,10**9):
                    cost[n]=ng; prev[n]=p
                    heapq.heappush(queue,(ng+abs(n[0]-goal[0])+abs(n[1]-goal[1]),ng,n))
        return None

    def safe_step(self, entity, tx, ty, speed):
        dx,dy=tx-entity.x,ty-entity.y
        d=math.hypot(dx,dy)
        if d<1e-8: return True
        step=min(d,speed)
        nx,ny=entity.x+dx/d*step,entity.y+dy/d*step
        # Sample the entire segment, including tile-boundary corners.
        n=max(1,math.ceil(step/.08))
        if any(not self.passable(math.floor(entity.x+(nx-entity.x)*i/n),
                                  math.floor(entity.y+(ny-entity.y)*i/n)) for i in range(1,n+1)):
            return False
        entity.x,entity.y=nx,ny
        return True


    def season(self):
        if self.month in (1, 2):
            return "Spring"
        if self.month in (3, 4):
            return "Summer"
        if self.month in (5, 6):
            return "Autumn"
        return "Winter"

    def time_label(self):
        if 5 <= self.hour < 12:
            return "Morning"
        if 12 <= self.hour < 17:
            return "Day"
        if 17 <= self.hour < 21:
            return "Evening"
        return "Night"

    def night(self):
        return self.hour < 5 or self.hour >= 21

    def generate_world(self):
        rivers = []
        for _ in range(3):
            x = self.rng.randint(20, WORLD_W - 20)
            path = []
            for y in range(WORLD_H):
                x += self.rng.randint(-1, 1)
                x = clamp(x, 8, WORLD_W - 9)
                path.append((x, y))
                for dx in range(-1, 2):
                    if 0 <= x + dx < WORLD_W:
                        self.tiles[x + dx][y] = WATER
            rivers.append(path)

        for _ in range(5):
            cx = self.rng.randint(18, WORLD_W - 18)
            cy = self.rng.randint(15, WORLD_H - 15)
            rx = self.rng.randint(5, 13)
            ry = self.rng.randint(4, 9)
            for x in range(cx - rx, cx + rx + 1):
                for y in range(cy - ry, cy + ry + 1):
                    if 0 <= x < WORLD_W and 0 <= y < WORLD_H:
                        if ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2 <= 1:
                            self.tiles[x][y] = WATER

        for x in range(WORLD_W):
            for y in range(WORLD_H):
                if self.tiles[x][y] == WATER:
                    self.resources[x][y]["fish"] = self.rng.uniform(2, 6)
                    self.resources[x][y]["water"] = 80.0
                    continue

                e = self.elevation[x][y]
                m = self.moisture[x][y]
                near_water = self.near_water_tile(x, y, 2)

                if near_water:
                    self.tiles[x][y] = SHORE
                    self.resources[x][y]["fertility"] = self.rng.uniform(2.5, 4.5)
                    self.resources[x][y]["plants"] = self.rng.uniform(1, 3)
                    continue

                if e > 0.78:
                    self.tiles[x][y] = STONE
                    self.resources[x][y]["stone"] = self.rng.uniform(4, 9)
                elif e > 0.64:
                    self.tiles[x][y] = HILL
                    self.resources[x][y]["stone"] = self.rng.uniform(1, 5)
                    self.resources[x][y]["wood"] = self.rng.uniform(0, 2)
                elif 0.42 < e < 0.60 and 0.28 < m < 0.48 and self.chance(0.18):
                    self.tiles[x][y] = CLAY
                    self.resources[x][y]["clay"] = self.rng.uniform(4, 9)
                    self.resources[x][y]["fertility"] = self.rng.uniform(1, 2)
                elif m > 0.58:
                    self.tiles[x][y] = FOREST
                    self.resources[x][y]["wood"] = self.rng.uniform(5, 10)
                    self.resources[x][y]["plants"] = self.rng.uniform(1, 4)
                    self.resources[x][y]["fertility"] = self.rng.uniform(1, 2)
                else:
                    self.tiles[x][y] = PLAINS if m > 0.35 else GRASS
                    self.resources[x][y]["plants"] = self.rng.uniform(0.2, 2.2)
                    self.resources[x][y]["fertility"] = self.rng.uniform(1, 3)

        for _ in range(32):
            x = self.rng.randint(5, WORLD_W - 6)
            y = self.rng.randint(5, WORLD_H - 6)
            if self.tiles[x][y] in (HILL, STONE):
                self.caves.append((x, y))
                self.resources[x][y]["cave"] = 1

        for x in range(WORLD_W):
            for y in range(WORLD_H):
                if self.near_water_tile(x, y, 1) and self.tiles[x][y] not in (WATER,):
                    self.resources[x][y]["fish_zone"] = 1

    def near_water_tile(self, x, y, r):
        for nx in range(max(0, x - r), min(WORLD_W, x + r + 1)):
            for ny in range(max(0, y - r), min(WORLD_H, y + r + 1)):
                if self.tiles[nx][ny] == WATER:
                    return True
        return False

    def passable(self, x, y):
        return 0 <= x < WORLD_W and 0 <= y < WORLD_H and self.tiles[x][y] != WATER

    def find_spawn(self):
        for _ in range(2000):
            x = self.rng.randint(10, WORLD_W - 10)
            y = self.rng.randint(10, WORLD_H - 10)
            if self.passable(x, y) and self.tiles[x][y] in (PLAINS, GRASS, FOREST, SHORE):
                return x, y
        return self.nearest_land(WORLD_W//2,WORLD_H//2)

    def spawn_people(self):
        starts = {g: self.find_spawn() for g in GROUPS}
        for group in GROUPS:
            n = 20 if group == CIV else 16 if group == FREE else 13
            sx, sy = starts[group]
            for i in range(n):
                age = self.rng.randint(17 * 270, 42 * 270) if i < n - 4 else self.rng.randint(4 * 270, 14 * 270)
                px,py=self.nearest_land(sx+self.rng.uniform(-5,5),sy+self.rng.uniform(-5,5),self.components[int(sx)][int(sy)])
                a = Agent(group, px, py, age, "M" if i % 2 else "F")
                a.culture = {
                    "order": 0.75 if group == CIV else 0.35 if group == FREE else 0.15,
                    "mobility": 0.25 if group == CIV else 0.65 if group == FREE else 0.45,
                    "aggression": 0.15 if group == CIV else 0.25 if group == FREE else 0.85,
                    "learning": 0.65 if group == CIV else 0.35 if group == FREE else 0.20,
                }
                for s in SKILLS:
                    a.skills[s] = self.rng.uniform(0, 1.5)
                if group == BANDIT:
                    a.skills["fighting"] += self.rng.uniform(1, 3)
                    a.combat += self.rng.uniform(1, 3)
                self.register_agent(a)

    def spawn_animals(self):
        amounts = {
            "deer": 70, "rabbit": 95, "goat": 36, "cow": 24,
            "horse": 34, "wolf": 24, "bear": 9
        }
        for species, n in amounts.items():
            for _ in range(n):
                x, y = self.find_spawn()
                self.register_animal(Animal(species, x + self.rng.random(), y + self.rng.random()))

    def living(self):
        return [a for a in self.agents if a.alive]

    def group_agents(self, g):
        return [a for a in self.agents if a.alive and a.group == g]

    def alive_animals(self):
        return [a for a in self.animals if a.alive]

    def update_time(self):
        self.tick += 1
        if self.tick % 20 == 0:
            self.hour = (self.hour + 1) % 24
            if self.hour == 6:
                self.day += 1
                for a in self.living():
                    a.age_days += 1
                if self.day > 30:
                    self.day = 1
                    self.month += 1
                    self.monthly_update()
                    if self.month > 9:
                        self.month = 1
                        self.year += 1
                        self.event(f"Year {self.year} begins.")

    def monthly_update(self):
        season = self.season()
        for s in self.settlements:
            if s.ruined:
                continue
            s.age += 1
            local = self.near_agents(s.x, s.y, 18, s.group)
            pop = max(1, len(local))
            spoilage = 0.17
            spoilage -= min(0.12, s.pottery * 0.005)
            if any(b.kind in ("storage", "cave_storage") and not b.ruined for b in s.buildings):
                spoilage -= 0.04
            s.food *= max(0.72, 1 - spoilage)
            s.cooked_food *= 0.92

            if season == "Winter":
                s.fire *= 0.82
                s.food *= 0.91
                s.stability -= 0.04
                if s.fire <= 2 and not s.cave:
                    s.winter_risk += 0.25
                else:
                    s.winter_risk -= 0.08
            else:
                s.stability += 0.025
                s.winter_risk -= 0.06

            if s.water_access:
                s.stability += 0.015


            s.winter_risk = clamp(s.winter_risk, 0, 3)
            s.stability = clamp(s.stability, 0, 1.2)

        for x in range(WORLD_W):
            for y in range(WORLD_H):
                self.road_heat[x][y] *= 0.997
                self.battle_heat[x][y] *= 0.992
                self.burn_heat[x][y] *= 0.995
                self.old_farm[x][y] *= 0.999

    def add_building(self, s, kind, x=None, y=None):
        bx = int(x if x is not None else s.x + self.rng.randint(-5, 5))
        by = int(y if y is not None else s.y + self.rng.randint(-5, 5))
        if not self.passable(bx, by):
            bx, by = s.x, s.y
        b = Building(kind, bx, by, s.group)
        s.buildings.append(b)
        self.buildings.append(b)
        if kind == "farm":
            self.metrics["farms"] += 1
            self.old_farm[bx][by] = 2
        if kind in ("campfire", "hearth"):
            self.metrics["fires"] += 1
        return b

    def create_settlement(self, group, x, y, kind=None, bootstrap=True):
        ix, iy = map(int,self.nearest_land(x,y))
        water = self.near_water_tile(ix, iy, 3)
        cave = self.resources[ix][iy]["cave"] or any(dist((ix, iy), c) < 3 for c in self.caves)
        if kind is None:
            if cave:
                kind = "cave camp" if group != BANDIT else "bandit hideout"
            elif water:
                kind = "fishing camp"
            elif group == BANDIT:
                kind = "bandit camp"
            else:
                kind = "camp"
        name = f"{group[:3]}-{kind.title().replace(' ', '')}-{len(self.settlements)+1}"
        s = Settlement(name, group, kind, ix, iy, water_access=water, cave=bool(cave))
        if not bootstrap:s.food=0
        if cave:
            s.defense += 0.25
            s.stability += 0.12
        if water:
            s.stability += 0.1
        s.id=self.next_settlement_id
        self.next_settlement_id+=1
        self.settlements.append(s)
        self.event(f"{group} formed {kind} {name}.", "settlement_formed", settlement=s, bootstrap_food=s.food)
        return s

    def near_agents(self, x, y, r, group=None):
        return [a for a in self.agents if a.alive and (group is None or a.group == group) and dist((x, y), (a.x, a.y)) <= r]

    def nearest_settlement(self, a, group=None, enemy=False):
        choices = [s for s in self.settlements if not s.ruined and not s.abandoned and self.connected((a.x,a.y),(s.x,s.y))]
        if group:
            choices = [s for s in choices if s.group == group]
        if enemy:
            choices = [s for s in choices if s.group != a.group]
        if not choices:
            return None
        return min(choices, key=lambda s: dist((a.x, a.y), (s.x, s.y)))

    def nearest_resource(self, a, key, radius=24):
        if self.adaptation_enabled:return self.known_resource(a,key)
        ax, ay = int(a.x), int(a.y)
        best = None
        score = 10**9
        for x in range(max(0, ax - radius), min(WORLD_W, ax + radius + 1)):
            for y in range(max(0, ay - radius), min(WORLD_H, ay + radius + 1)):
                if self.passable(x, y) and self.components[x][y]==self.components[ax][ay] and self.resources[x][y].get(key,0) > 0.001:
                    s = abs(x - ax) + abs(y - ay) - self.resources[x][y][key] * 0.5
                    if s < score:
                        score = s
                        best = (x, y)
        return best

    def nearest_fishing_tile(self,a):
        ax,ay=int(a.x),int(a.y)
        best=None; score=10**9
        for x in range(max(0,ax-28),min(WORLD_W,ax+29)):
            for y in range(max(0,ay-28),min(WORLD_H,ay+29)):
                if self.components[x][y]!=self.components[ax][ay] or not self.passable(x,y): continue
                if any(self.resources[nx][ny].get("fish",0)>.001 for nx,ny in self.water_neighbors(x,y)):
                    d=abs(x-ax)+abs(y-ay)
                    if d<score: best=(x,y); score=d
        return best

    def water_neighbors(self,x,y):
        for nx,ny in ((x+1,y),(x-1,y),(x,y+1),(x,y-1)):
            if 0<=nx<WORLD_W and 0<=ny<WORLD_H and self.tiles[nx][ny]==WATER:
                yield nx,ny


    def move_agent(self,a,tx,ty,base=0.075):
        goal=(math.floor(tx),math.floor(ty))
        start=(math.floor(a.x),math.floor(a.y))
        if not self.connected(start,goal):
            a.route=[]; a.route_goal=None; a.route_status="blocked: unreachable"
            if self.tick-a.last_blocked_tick>=40:
                self.metrics["blocked_routes"]+=1; a.last_blocked_tick=self.tick
                self.event(f"NPC {a.id}: unreachable destination {goal}", "route_blocked", actor=a, destination=list(goal))
            return False
        if a.route_goal!=goal:
            route=self.path(start,goal,self.remembered_risk(a) if self.adaptation_enabled else None)
            if route is None: return False
            a.route=route; a.route_goal=goal
            # Align to tile center before moving through cardinal edges.
            if route: a.route.insert(0,(start[0]+.5,start[1]+.5))
        mount=self.animal_by_id(a.mount_id) if self.wildlife_enabled and a.mount_id else None
        if self.wildlife_enabled and a.mounted and (not mount or not mount.alive or mount.rider_id!=a.id):a.mounted=False;a.mount_id=0
        speed=base*(1+min(.5,a.skills["scouting"]*.015))*((1.4+mount.traits.get("speed",.5)) if self.advancement_enabled and mount and a.mounted else 1.9 if a.mounted else 1)
        waypoint=a.route[0] if a.route else (goal[0]+.5,goal[1]+.5)
        if not self.safe_step(a,*waypoint,speed):
            a.route_goal=None; a.route=[]; a.route_status="blocked: terrain"
            return False
        if a.route and dist((a.x,a.y),waypoint)<1e-7: a.route.pop(0)
        a.route_status="en route" if a.route else "arrived"
        if mount and a.mounted:mount.x,mount.y=a.x,a.y
        self.road_heat[int(a.x)][int(a.y)]+=.014
        return True


    def move_animal(self,an,tx,ty,base=.045):
        if self.advancement_enabled:base*=.8+.4*an.traits.get("speed",.5)
        self.safe_step(an,tx,ty,base)


    def learn(self, a, skill, amount):
        a.skills[skill] += amount * (1 + a.skills[skill] * 0.004)
        a.skills[skill] = min(a.skills[skill], 100)

    def consume_from_home(self,a):
        s=a.home
        if not self.contact(a,s) or not s.depot_open: return False
        for key,limit,factor in (("cooked_food",.18,18),("food",.22,10)):
            stock=getattr(s,key)
            if stock>0:
                amount=min(stock,limit,max(0,a.hunger)/factor+max(0,65-a.energy)/20)
                if amount<=0: continue
                setattr(s,key,stock-amount)
                a.hunger=max(0,a.hunger-amount*factor)
                a.energy=min(100,a.energy+amount*5)
                rec=self.event(f"NPC {a.id} consumed {amount:.2f} {key} at {s.name}", "consume", actor=a, settlement=s, resource=key, quantity=amount)
                dep=self.dependencies.setdefault(f"{a.id}:{s.id}",{"actor":a.id,"settlement":s.id,"quantity":0.0,"transactions":0,"last_event":0})
                dep["quantity"]+=amount; dep["transactions"]+=1; dep["last_event"]=rec
                return True
        return False

    def set_depot_open(self,s,is_open):
        if s.ruined or s.abandoned or s.depot_open==is_open: return False
        s.depot_open=is_open
        affected=sorted(d["actor"] for d in self.dependencies.values() if d["settlement"]==s.id and any(a.id==d["actor"] and a.alive for a in self.agents))
        self.event(f"{s.name} food depot {'opened' if is_open else 'closed'}; {len(affected)} historical users", "depot_open" if is_open else "depot_close", settlement=s, historical_users=affected)
        return True

    def eat_cargo(self,a):
        amount=min(a.cargo.get("food",0),.25,max(0,a.hunger)/10+max(0,65-a.energy)/20)
        if amount<=0:return False
        a.cargo["food"]-=amount; self.consume_farm_lots(a,amount); a.hunger=max(0,a.hunger-10*amount); a.energy=min(100,a.energy+5*amount)
        self.event(f"NPC {a.id} ate carried food", "cargo_consume", actor=a, quantity=amount)
        return True

    def deposit(self,a,s,keys=None):
        if not self.contact(a,s):return False
        for key in list(a.cargo):
            if key=="seed":continue
            if keys is not None and key not in keys: continue
            amount=a.cargo[key]
            if amount<=0:continue
            setattr(s,key,getattr(s,key)+amount); a.cargo[key]=0.0
            lots=[dict(lot) for lot in a.farm_lots] if key=="food" else []
            evidence=self.event(f"NPC {a.id} delivered {amount:.2f} {key} to {s.name}", "delivery", actor=a, settlement=s, resource=key, quantity=amount, farm_lots=lots)
            if key=="food":
                for lot in lots:
                    if s.strategy.get("status")=="cultivation" and s.strategy.get("id")==lot["objective"] and lot["settlement"]==s.id:
                        self.finish_strategy(s,"completed",evidence,"actual farm planting, cultivation, harvest and physical depot delivery")
                        break
                a.farm_lots=[]
        return True

    def harvest(self,a,key,source,quantity,output=None):
        x,y=source; output=output or key
        if not self.connected((a.x,a.y),(x+.5,y+.5)) and key!="fish":return 0
        if key=="fish" and (x,y) not in list(self.water_neighbors(int(a.x),int(a.y))):return 0
        if dist((a.x,a.y),(x+.5,y+.5))>1.6:return 0
        amount=min(max(0,quantity),self.resources[x][y].get(key,0),max(0,6-sum(a.cargo.values())))
        if amount<=0:return 0
        self.resources[x][y][key]-=amount
        a.cargo[output]+=amount
        self.event(f"NPC {a.id} gathered {amount:.2f} {output}", "harvest", actor=a, resource=key, output=output, quantity=amount, tile=[x,y])
        return amount


    def review_leadership(self,s,residents):
        # A local, evidence-based council prototype, not a universal political model.
        eligible={a.id:a for a in residents if a.adult and a.alive}
        previous=s.leader_id
        if self.tick-s.leadership_review_tick<120 and previous in eligible:return
        if self.tick-s.leadership_review_tick<20 and not previous:return
        s.leadership_review_tick=self.tick
        ballots={};ballot_evidence={}
        # Remember actual prior local endorsements until expiration. Absence on a
        # work trip isn't automatically a withdrawal of support.
        if self.governance_enabled:
            for key,record in s.ballots.items():
                if self.tick-record["tick"]<=480 and int(key) in eligible and record["candidate"] in eligible:
                    ballots[key]=record["candidate"];ballot_evidence[key]=record["evidence"]
        for voter in eligible.values():
            if self.governance_enabled and not self.contact(voter,s):continue
            scores={}
            for key,evidence in voter.witnessed.items():
                candidate=int(key)
                if candidate not in eligible or candidate==voter.id:continue
                recent=[e for e in evidence if e["settlement"]==s.id and self.tick-e["tick"]<=480]
                if recent:scores[candidate]=recent
            if scores:
                choice=max(scores,key=lambda k:(len(scores[k]),k==previous,-k))
                ballots[str(voter.id)]=choice
                ballot_evidence[str(voter.id)]=[e["event"] for e in scores[choice]]
                if self.governance_enabled:s.ballots[str(voter.id)]={"candidate":choice,"evidence":ballot_evidence[str(voter.id)],"tick":self.tick}
            elif self.governance_enabled:
                ballots.pop(str(voter.id),None);ballot_evidence.pop(str(voter.id),None);s.ballots.pop(str(voter.id),None)
        counts=defaultdict(int)
        for choice in ballots.values():counts[choice]+=1
        s.leadership_support={str(k):v for k,v in counts.items()}
        leader=max(counts,key=lambda k:(counts[k],k==previous,-k)) if counts else 0
        if counts.get(leader,0)<2:leader=0
        if previous!=leader:
            s.leadership_priority="none";s.leadership_decision_id=0
            for a in residents:
                if a.title=="leader":
                    a.title=""
                    if self.governance_enabled:a.role="migrant";a.last_role_tick=-1000
            s.leader_id=leader;s.leader_since=self.tick
            if leader:eligible[leader].title="leader";eligible[leader].role="leader"
            who=eligible.get(leader)
            self.event(f"{s.name}: leadership {previous or 'vacant'} -> {leader or 'vacant'}",
                       "leadership_changed",actor=who,settlement=s,previous=previous,current=leader,
                       ballots=ballots,evidence=ballot_evidence,support=dict(s.leadership_support))
        elif leader:eligible[leader].title="leader"
        self.event(f"{s.name}: leadership review; {len(ballots)} endorsements",
                   "leadership_review",settlement=s,leader=leader,ballots=ballots,evidence=ballot_evidence)

    def assign_roles(self):
        members=self.living()
        for a in members:
            if a.home and (a.home.ruined or a.home.abandoned):a.home=None
            if not a.home and not a.migration:
                s=self.nearest_settlement(a,group=a.group)
                if self.contact(a,s):a.home=s
            if not a.home:a.title=""
            if not a.adult:a.role="child";a.title=""
        for s in self.settlements:
            if s.ruined or s.abandoned:continue
            residents=[a for a in members if a.home is s]
            adults=[a for a in residents if a.adult]
            self.review_leadership(s,residents)
            if self.governance_enabled:
                for a in adults:
                    if a.id==s.leader_id:a.title="leader";a.role="leader"
                    elif a.title=="leader" or a.role=="leader":a.title="";a.role="migrant";a.last_role_tick=-1000
                    elif a.title:a.title=""
                self.coordinate_community(s,residents)
                continue
            needs=(["quartermaster"] if len(adults)>=8 else [])+(["general"] if len(adults)>=10 else [])+(["teacher"] if len(adults)>=12 and s.group!=BANDIT else [])
            used=set()
            for a in adults:
                if a.id==s.leader_id:a.title="leader"
                elif a.title not in needs or a.title in used:a.title=""
                if a.title:used.add(a.title)
            skills={"quartermaster":"trading","general":"fighting","teacher":"teaching"}
            for title in needs:
                eligible=[a for a in adults if not a.title]
                if title not in used and eligible:
                    a=max(eligible,key=lambda p:(p.skills[skills[title]]+p.contribution*.1,-p.id))
                    a.title=title;used.add(title)
                    self.event(f"NPC {a.id} appointed {title}", "appointment", actor=a,settlement=s)
            for a in adults:
                if a.title:a.role=a.title;continue
                if self.tick-a.last_role_tick<120 or a.trade_phase or a.migration:continue
                old=a.role
                follows=False
                # An endorsement is not blanket obedience. The resident independently
                # checks the proposed need against stocks at the settlement.
                if s.leadership_decision_id and self.contact(a,s) and a.hunger<45 and a.energy>=30 and a.witnessed.get(str(s.leader_id)):
                    if s.leadership_priority=="food" and s.food+s.cooked_food<len(residents)*2:
                        a.role="forager";follows=True
                    elif s.leadership_priority=="materials" and s.wood<8:
                        a.role="woodcutter";follows=True
                    elif s.leadership_priority=="construction" and s.plan:
                        a.role="builder";follows=True
                if follows:
                    self.event(f"NPC {a.id} accepts local priority {s.leadership_priority}",
                               "leadership_follow",actor=a,settlement=s,decision=s.leadership_decision_id,role=a.role)
                elif s.plan and not any(p.role=="builder" and p.home is s and p.alive for p in adults):a.role="builder"
                elif s.water<max(1,len(residents)*.25) and not any(p.role=="watercollector" and p.home is s for p in adults):a.role="watercollector"
                elif s.wood<2 and not any(p.role=="woodcutter" and p.home is s for p in adults):a.role="woodcutter"
                elif s.food+s.cooked_food<max(1,len(residents))*1.5:
                    a.role=self.rng.choice(["forager","fisher" if s.water_access else "hunter","forager"])
                elif s.wood<8:a.role="woodcutter"
                elif s.stone<4:a.role="miner"
                else:a.role=self.rng.choice(["farmer","builder","cook","trader","guard","crafter","potter","scout","woodcutter","horse_tamer","livestock_keeper","raider" if s.group==BANDIT else "forager"])
                a.last_role_tick=self.tick
                if old!=a.role:self.event(f"NPC {a.id}: {old} -> {a.role}", "role_change",actor=a,settlement=s)

    def settlement_logic(self):
        for group in GROUPS:
            members=self.group_agents(group)
            homes=[s for s in self.settlements if s.group==group and not s.ruined and not s.abandoned]
            if not homes and len([a for a in members if a.adult])>=4:
                founder=members[0]
                if group==CIV or self.chance(.035):
                    s=self.create_settlement(group,founder.x,founder.y)
                    for a in members:
                        if self.contact(a,s):a.home=s
                continue
            for s in homes:
                residents=[a for a in members if a.home is s]
                arrivals=[a for a in members if a.migration and tuple(a.migration[:2])==(s.x,s.y)]
                if not residents and not arrivals:
                    # Leave a newly founded site time to be reached.
                    if self.tick % 480==0 and not self.near_agents(s.x,s.y,20,group):
                        s.abandoned=True; self.event(f"{s.name} abandoned", "abandonment", settlement=s)
                    continue
                pop=len(residents)
                s.focus="food" if s.food+s.cooked_food<pop*2 else "development"
                if s.plan:continue
                # With collective governance an actual local resident proposes/executes
                # strategic work. No automatic construction competing with that plan.
                if self.governance_enabled:continue
                kinds={b.kind for b in s.buildings if not b.ruined}
                candidates=[]
                if "campfire" not in kinds:candidates.append(("campfire",2,0))
                if sum(b.kind=="shelter" and not b.ruined for b in s.buildings)<max(1,pop//5):candidates.append(("shelter",8,0))
                if "storage" not in kinds:candidates.append(("storage",5,3))
                if "farm" not in kinds and self.season()!="Winter":candidates.append(("farm",3,0))
                if s.water_access and "dock" not in kinds:candidates.append(("dock",4,0))
                for kind,wood,stone in candidates:
                    if self.queue_construction(s,kind,wood,stone):break

    def queue_construction(self,s,kind,wood,stone,objective=None):
        if s.plan or s.wood<wood or s.stone<stone:return False
        slots=[(x,y) for x in range(max(0,s.x-5),min(WORLD_W,s.x+6)) for y in range(max(0,s.y-5),min(WORLD_H,s.y+6))
               if self.connected((s.x,s.y),(x,y)) and (x,y)!=(s.x,s.y) and
               (kind!="farm" or self.resources[x][y].get("fertility",0)>0) and
               (kind!="dock" or self.near_water_tile(x,y,1)) and
               not any((b.x,b.y)==(x,y) and not b.ruined for b in self.buildings)]
        if not slots:return False
        x,y=min(slots,key=lambda p:(dist(p,(s.x,s.y)),p))
        s.wood-=wood;s.stone-=stone
        s.plan={"kind":kind,"x":x,"y":y,"wood":wood,"stone":stone,"work":0.0,"required":16.0,"objective":objective,
                "reserved":{"wood":wood,"stone":stone},"delivered":{"wood":0.0,"stone":0.0}}
        s.plan["id"]=self.event(f"{s.name} queued {kind}","construction_planned",settlement=s,plan={**s.plan,"reserved":dict(s.plan["reserved"]),"delivered":dict(s.plan["delivered"])})
        return True


    def collapse_settlement(self, s, reason):
        if s.ruined:
            return
        s.ruined = True
        s.leader_id=0;s.leadership_priority="none"
        for b in s.buildings:
            b.ruined = True
            if self.chance(0.25):
                b.burned = True
                self.burn_heat[b.x][b.y] = 3
        self.metrics["ruins"] += 1
        self.event(f"{s.name} collapsed: {reason}.")
        for a in self.near_agents(s.x, s.y, 20, s.group):
            a.home = None
            a.role = "migrant"

    def fragmentation_and_migration(self):
        if self.tick%960:return
        for s in list(self.settlements):
            if s.ruined or s.abandoned:continue
            residents=[a for a in self.living() if a.home is s and not a.migration and not a.trade_phase]
            if len(residents)<19 or s.food+s.cooked_food>=len(residents)*1.2:continue
            x,y=self.nearest_land(s.x+self.rng.randint(-25,25),s.y+self.rng.randint(-25,25),self.components[s.x][s.y])
            if dist((x,y),(s.x,s.y))<8:continue
            movers=self.rng.sample(residents,max(4,len(residents)//4))
            for a in movers:
                a.migration=(int(x),int(y))
                self.event(f"NPC {a.id} intends to relocate", "migration_started",actor=a,settlement=s,destination=[int(x),int(y)])

    def travel_migration(self,a):
        x,y=a.migration
        self.decision(a,"relocating","voluntary development" if a.expansion_offer else "food shortage")
        self.move_agent(a,x,y,.085)
        if dist((a.x,a.y),(x+.5,y+.5))<1:
            s=next((s for s in self.settlements if (s.x,s.y)==(x,y) and s.group==a.group and not s.ruined and not s.abandoned),None)
            if not s:s=self.create_settlement(a.group,x,y,"migrant camp",bootstrap=not a.expansion_offer)
            old=a.home
            if old and old.leader_id==a.id:
                old.leader_id=0;old.leadership_review_tick=-120;old.leadership_priority="none"
                self.event(f"{old.name}: leader departed","leadership_vacancy",actor=a,settlement=old)
            a.title="";a.home=s;a.migration=None
            self.event(f"NPC {a.id} arrived at {s.name}", "migration_arrived",actor=a,settlement=s,origin=old.id if old else None,offer=a.expansion_offer)
            if a.expansion_offer:
                self.deposit(a,s);a.expansion_offer=0


    def reproduce(self):
        if self.advancement_enabled:self.human_reproduction();return
        if self.tick%480:return
        for s in self.settlements:
            if s.ruined or s.abandoned:continue
            adults=[a for a in self.living() if a.home is s and a.adult and a.health>70 and a.hunger<35 and self.contact(a,s)]
            females=[a for a in adults if a.sex=="F"]
            males=[a for a in adults if a.sex=="M"]
            if not females or not males or s.food+s.cooked_food<max(5,len(adults)*2):continue
            if not self.chance(.02*len(females)):continue
            m=self.rng.choice(females)
            candidates=[f for f in males if dist((m.x,m.y),(f.x,f.y))<2]
            if not candidates:continue
            f=self.rng.choice(candidates)
            baby=Agent(s.group,m.x,m.y,0,self.rng.choice(["M","F"]),home=s,parents=[m.id,f.id])
            baby.culture=dict(m.culture)
            self.register_agent(baby); self.metrics["births"]+=1
            self.event(f"NPC {baby.id} born at {s.name}", "birth",actor=baby,settlement=s,parents=baby.parents)


    def agent_life_pressure(self, a):
        season = self.season()
        winter = season == "Winter"
        night = self.night()
        a.thirst+=.045
        if self.advancement_enabled and a.pregnancy:a.thirst+=.009;a.hunger+=.01
        if a.thirst>100:a.health-=.16
        a.hunger += 0.05 if not winter else 0.085
        a.energy -= 0.014
        if self.night() and self.contact(a,a.home) and a.home.fire>1:a.energy+=.03
        if winter:
            a.energy -= 0.04
            if a.clothed:
                a.energy += 0.025
            if self.contact(a,a.home) and (a.home.fire > 1 or a.home.cave):
                a.energy += 0.035
        if night:
            a.energy -= 0.012
            if self.contact(a,a.home) and a.home.fire > 1:
                a.energy += 0.015
        if a.hunger > 100:
            a.health -= 0.16
        if a.energy < 0:
            a.health -= 0.14
        if a.elderly:
            a.health -= 0.012

        a.hunger=max(0,a.hunger)
        a.energy=min(100,a.energy)

        if a.health <= 0:
            self.kill_agent(a,"dehydration" if a.thirst>100 else "starvation/exposure")

    def kill_agent(self, a, reason):
        if not a.alive:
            return
        a.alive = False
        self.metrics["deaths"] += 1
        self.battle_heat[int(a.x)][int(a.y)] += 1.2
        if a.home and a.home.leader_id==a.id:
            a.home.leadership_priority="none"
            # Preserve incumbent ID until the next review records the succession.
        a.death_reason=reason
        if self.wildlife_enabled:
            for slot in ("weapon","tool"):
                item=self.equipped(a,slot)
                if item:item["status"]="lost";self.event(f"Item {item['id']} lost on death","equipment_lost",actor=a,item=item["id"])
            mount=self.animal_by_id(a.mount_id)
            if mount:mount.rider_id=0
            a.mounted=False;a.mount_id=0
        self.event(f"NPC {a.id} died: {reason}.", "death",actor=a,reason=reason,position=[a.x,a.y],role=a.role,action=a.action,weapon_id=a.weapon_id,cargo=dict(a.cargo),work_cargo=dict(a.work_cargo),care_cargo=dict(a.care_cargo),hunger=a.hunger,thirst=a.thirst,health=a.health,energy=a.energy)

    def gather_plants(self,a):
        self.gather_resource(a,"plants","food",.16,"scouting",.02)

    def gather_resource(self,a,key,output,rate,skill,learning):
        if a.resource_key!=key or a.resource_target is None or (not self.adaptation_enabled and self.resources[a.resource_target[0]][a.resource_target[1]].get(key,0)<.001):
            a.resource_key=key;a.resource_target=self.nearest_resource(a,key)
        pos=a.resource_target
        if pos is None:
            self.decision(a,"searching",f"no reachable {key}");self.wander(a);return
        self.move_agent(a,*pos)
        if dist((a.x,a.y),(pos[0]+.5,pos[1]+.5))<=.8:
            gain=self.harvest(a,key,pos,rate,output)
            if not gain and self.adaptation_enabled:
                self.observe_environment(a,force=True);a.resource_target=None
            if gain:
                self.learn(a,skill,learning);a.contribution+=gain
                if self.adaptation_enabled and ((key=="wood" and a.tool=="axe") or (key=="stone" and a.tool=="pickaxe")):self.wear_equipment(a,"tool",key,.1)
                if output=="food" and a.hunger>20:self.eat_cargo(a)


    def gather_wood(self,a):
        self.gather_resource(a,"wood","wood",.07*(2.1 if a.tool=="axe" else 1)*(1+a.skills["woodcutting"]*.015),"woodcutting",.05)


    def gather_stone(self,a):
        self.gather_resource(a,"stone","stone",.05*(2.1 if a.tool=="pickaxe" else 1)*(1+a.skills["mining"]*.015),"mining",.05)


    def gather_clay(self,a):
        self.gather_resource(a,"clay","clay",.06*(2 if a.tool=="pickaxe" else 1),"pottery",.04)


    def fish(self,a):
        if a.resource_key!="fish" or a.resource_target is None or not any(self.resources[x][y].get("fish",0)>.001 for x,y in self.water_neighbors(*a.resource_target)):
            a.resource_key="fish";a.resource_target=self.nearest_fishing_tile(a)
        pos=a.resource_target
        if not pos:self.gather_plants(a);return
        self.move_agent(a,*pos)
        if dist((a.x,a.y),(pos[0]+.5,pos[1]+.5))>.55:return
        for x,y in self.water_neighbors(*pos):
            gain=self.harvest(a,"fish",(x,y),.13*(1+a.skills["fishing"]*.018)*(2 if a.tool in ("net","fishing_spear") else 1),"food")
            if gain:
                self.learn(a,"fishing",.06);a.contribution+=gain
                if a.hunger>20:self.eat_cargo(a)
                break


    def hunt(self, a):
        if self.wildlife_enabled:
            prey=[p for p in self.wildlife_neighbors(a,8,False) if not p.domesticated]
            if not prey:self.gather_plants(a);return
            target=min(prey,key=lambda p:dist((a.x,a.y),(p.x,p.y)))
            self.move_agent(a,target.x,target.y,.085)
            if not self.visible_to(a,target,1.25) or self.tick-a.last_defense_tick<8:return
            a.last_defense_tick=self.tick
            item=self.equipped(a,"weapon")
            power=8+min(12,a.skills.get("hunting",0))+(EQUIPMENT[item["kind"]]["protection"] if item else 0)
            if item:self.wear_equipment(a,"weapon","hunting")
            target.health-=power
            self.event(f"NPC {a.id} hunted {target.species}","human_hunt",actor=a,animal=target.id,weapon=item["id"] if item else None,remaining_health=max(0,target.health))
            if target.health<=0:
                self.kill_wildlife(target,"human hunting",a.id)
                a.cargo["food"]+={"rabbit":3,"deer":8,"goat":6,"cow":12,"horse":10}.get(target.species,4)*(.7+.6*target.traits.get("yield",.5) if self.advancement_enabled else 1)
                a.cargo["hides"]+=1;self.learn(a,"hunting",.12)
                if self.adaptation_enabled:
                    evidence=self.event(f"NPC {a.id} learned {target.species} yielded food","animal_food_learned",actor=a,animal=target.id,species=target.species)
                    a.environment_experience["food:"+target.species]=evidence
            else:target.fear_until=self.tick+30;target.fear_from=(a.x,a.y)
            return
        prey = [an for an in self.animals if an.alive and not an.predator and not an.domesticated and self.connected((a.x,a.y),(an.x,an.y))]
        if not prey:
            self.gather_plants(a)
            return
        target = min(prey, key=lambda an: dist((a.x, a.y), (an.x, an.y)))
        self.move_agent(a, target.x, target.y, 0.085)
        if dist((a.x, a.y), (target.x, target.y)) < 1.3 and self.connected((a.x,a.y),(target.x,target.y)):
            power = 0.28 + a.skills["hunting"] * 0.01 + a.skills["fighting"] * 0.004
            if a.weapon == "club":
                power += 0.16
            if a.weapon == "spear":
                power += 0.28
            if a.weapon == "bow":
                power += 0.42
            if self.chance(power):
                target.alive = False
                food = {"rabbit": 3, "deer": 8, "goat": 6, "cow": 12, "horse": 10}.get(target.species, 4)
                hides = {"rabbit": 1, "deer": 2, "goat": 2, "cow": 4, "horse": 3}.get(target.species, 1)
                a.cargo["food"]+=food
                a.cargo["hides"]+=hides
                self.eat_cargo(a)
                a.combat += 0.1
                a.contribution += food
                self.learn(a, "hunting", 0.12)
                self.event(f"{a.group} hunted {target.species}.")
            else:
                a.energy -= 3
                self.learn(a, "hunting", 0.04)

    def cook(self, a):
        if not a.home:
            self.gather_plants(a)
            return
        s = a.home
        self.move_agent(a, s.x, s.y, 0.07)
        if self.contact(a,s):
            if s.fire < 2 and s.wood > 0.2:
                s.wood -= 0.08
                s.fire += 0.10
                self.learn(a, "cooking", 0.02)
            if s.food > 0.4 and s.fire > 1:
                amount = min(s.food, 0.22)
                pot_bonus = 1.25 if s.tools["cooking_pot"] > 0 else 1.0
                skill_bonus = 1 + a.skills["cooking"] * 0.012
                s.food -= amount
                s.cooked_food += amount * 1.35 * pot_bonus * skill_bonus
                self.learn(a, "cooking", 0.07)
                a.contribution += amount

    def pottery_work(self, a):
        if not a.home:
            self.gather_clay(a)
            return
        s = a.home
        if s.clay < 2:
            self.gather_clay(a)
            return
        self.move_agent(a, s.x, s.y, 0.07)
        if self.contact(a,s) and s.fire > 0.8:
            s.clay -= 0.12
            if self.chance(0.05 + a.skills["pottery"] * 0.004):
                s.pottery += 1
                self.metrics["pottery"] += 1
                self.event(f"{s.name} produced pottery vessels.")
            self.learn(a, "pottery", 0.08)

    def craft(self, a):
        if self.wildlife_enabled:
            if self.adaptation_enabled:
                kind="axe" if a.skills.get("woodcutting",0)>1.6 or "axe" in a.equipment_knowledge else "pickaxe" if a.skills.get("mining",0)>1.6 or "pickaxe" in a.equipment_knowledge else None
                if kind and a.home and (a.craft_job or sum(a.home.tools.values())<2):
                    if a.home.wood<1 and not a.craft_job:self.gather_wood(a)
                    elif a.home.stone<1 and not a.craft_job:self.gather_stone(a)
                    elif not self.craft_equipment(a,kind):self.gather_plants(a)
                else:self.weaponmaker_work(a)
            else:self.gather_plants(a)
            return
        if not a.home:
            self.wander(a)
            return
        s = a.home
        self.move_agent(a, s.x, s.y, 0.07)
        if not self.contact(a,s):
            return
        made = False
        if s.wood >= 2 and s.stone >= 1 and sum(s.tools.values()) < max(2, len(self.near_agents(s.x, s.y, 20, s.group)) // 3):
            tool = self.rng.choice(["axe", "pickaxe", "fishing_spear", "net", "cooking_pot"])
            s.wood -= 2
            s.stone -= 1
            s.tools[tool] += 1
            self.metrics["tools"] += 1
            made = True
        elif s.wood >= 2 and s.stone >= 0.4 and sum(s.weapons.values()) < max(2, len(self.near_agents(s.x, s.y, 20, s.group)) // 3):
            weapon = self.rng.choice(["club", "spear", "bow"])
            s.wood -= 2
            s.stone -= 0.4
            s.weapons[weapon] += 1
            self.metrics["weapons"] += 1
            made = True
        elif s.hides >= 2 and s.clothes < len(self.near_agents(s.x, s.y, 20, s.group)) // 2:
            s.hides -= 2
            s.clothes += 1
            self.metrics["clothes"] += 1
            made = True
        if made:
            self.learn(a, "crafting", 0.09)
            a.contribution += 0.5

    def build(self,a):
        s=a.home
        if not s or not s.plan:self.gather_wood(a);return
        p=s.plan
        if a.work_cargo and a.work_plan!=p["id"]:
            # Old project cargo stays in the carrier until physically returned.
            self.move_agent(a,s.x,s.y,.075)
            if self.contact(a,s):
                for key,n in a.work_cargo.items():setattr(s,key,getattr(s,key)+n)
                self.event(f"NPC {a.id} returned obsolete project materials","construction_return",actor=a,settlement=s,cargo=dict(a.work_cargo))
                a.work_cargo={};a.work_plan=0
            return
        if a.work_cargo:
            self.move_agent(a,p["x"],p["y"],.075)
            if dist((a.x,a.y),(p["x"]+.5,p["y"]+.5))>.6:return
            for key,n in a.work_cargo.items():p["delivered"][key]+=n
            self.event(f"NPC {a.id} delivered construction materials","construction_material_delivered",actor=a,settlement=s,project=p["id"],cargo=dict(a.work_cargo),objective=p.get("objective"))
            a.work_cargo={};a.work_plan=0
            return
        if any(n>1e-9 for n in p["reserved"].values()):
            self.move_agent(a,s.x,s.y,.075)
            if not self.contact(a,s):return
            capacity=6
            for key,n in p["reserved"].items():
                amount=min(n,capacity)
                if amount>0:a.work_cargo[key]=amount;p["reserved"][key]-=amount;capacity-=amount
            a.work_plan=p["id"]
            self.event(f"NPC {a.id} picked up reserved materials","construction_material_loaded",actor=a,settlement=s,project=p["id"],cargo=dict(a.work_cargo))
            return
        if any(p["delivered"][key]<p[key]-1e-9 for key in ("wood","stone")):return
        self.move_agent(a,p["x"],p["y"],.075)
        if dist((a.x,a.y),(p["x"]+.5,p["y"]+.5))>.6:return
        p["work"]+=.5*(1+a.skills["building"]*.01)
        self.learn(a,"building",.03);a.contribution+=.02
        if p["work"]>=p["required"]:
            b=self.add_building(s,p["kind"],p["x"],p["y"])
            b.invested_wood=p["delivered"]["wood"];b.invested_stone=p["delivered"]["stone"]
            b.objective=p.get("objective")
            if b.kind=="campfire":s.fire=max(1,s.fire)
            evidence=self.event(f"{s.name} completed {b.kind}", "construction_completed",actor=a,settlement=s,plan={**p,"reserved":dict(p["reserved"]),"delivered":dict(p["delivered"])})
            if p.get("objective") and s.strategy.get("id")==p["objective"]:
                if b.kind=="farm":
                    s.strategy["status"]="cultivation";s.strategy["structure_event"]=evidence
                else:self.finish_strategy(s,"completed",evidence,"physical materials and labor completed structure")
            s.plan={}

    def tame_or_keep_animals(self, a):
        if self.wildlife_enabled:
            if self.adaptation_enabled:self.domestication_work(a)
            else:self.wander(a)
            return
        if not a.home:
            self.wander(a)
            return
        species = "horse" if a.role == "horse_tamer" else self.rng.choice(["goat", "cow"])
        candidates = [an for an in self.animals if an.alive and an.species == species and not an.domesticated]
        if not candidates:
            self.wander(a)
            return
        target = min(candidates, key=lambda an: dist((a.x, a.y), (an.x, an.y)))
        if dist((a.x, a.y), (target.x, target.y)) > 35:
            self.wander(a)
            return
        self.move_agent(a, target.x, target.y, 0.082)
        if dist((a.x, a.y), (target.x, target.y)) < 1.4 and self.connected((a.x,a.y),(target.x,target.y)):
            p = 0.06 + a.skills["animal_handling"] * 0.006
            if species == "horse":
                p += a.skills["horse_riding"] * 0.003
            if self.chance(p):
                target.domesticated = True
                target.owner = a.group
                if species == "horse":
                    a.home.horses += 1
                    if not a.mounted and self.chance(0.4):
                        a.mounted = True
                    self.metrics["horses"] += 1
                    self.event(f"{a.group} tamed a wild horse.")
                else:
                    a.home.livestock += 1
                    self.metrics["livestock"] += 1
                    self.event(f"{a.group} captured livestock.")
            self.learn(a, "animal_handling", 0.08)
            self.learn(a, "horse_riding", 0.04 if species == "horse" else 0.01)

    def farm(self,a):
        s=a.home
        farms=[b for b in s.buildings if b.kind=="farm" and not b.ruined] if s else []
        if not farms or self.season()=="Winter":self.gather_plants(a);return
        if self.advancement_enabled:
            farms=[b for b in farms if b.crop_yield>0 or b.crop_seed<=0 or b.crop_progress<16]
            if not farms:self.gather_plants(a);return
        b=min(farms,key=lambda b:(b.crop_yield<=0,b.crop_seed<=0,dist((a.x,a.y),(b.x,b.y))))
        # Seed input is existing food stock; take only physically at depot.
        if b.crop_seed<=0 and a.cargo.get("seed",0)<.5:
            self.move_agent(a,s.x,s.y,.075)
            if self.contact(a,s) and s.food>=.5:
                s.food-=.5;a.cargo["seed"]+=.5
                self.event(f"NPC {a.id} loaded seed input","seed_loaded",actor=a,settlement=s,quantity=.5)
            return
        self.move_agent(a,b.x,b.y,.075)
        if dist((a.x,a.y),(b.x+.5,b.y+.5))>.6:return
        if b.crop_seed<=0:
            a.cargo["seed"]-=.5;b.crop_seed=.5;b.crop_progress=0;b.crop_ready_tick=self.tick+(480*CROP_DAYS if self.advancement_enabled else 80)
            b.crop_maturity=0;b.crop_stress=0;b.crop_last_day=self.tick//480;b.crop_moisture=5
            self.event(f"NPC {a.id} planted farm","farm_plant",actor=a,settlement=s,quantity=.5,tile=[b.x,b.y])
            return
        if b.crop_yield<=0:
            b.crop_progress+=.5*(1+a.skills["farming"]*.01)
            self.learn(a,"farming",.03)
            if self.tick%20==0:self.event(f"NPC {a.id} cultivated farm","farm_cultivate",actor=a,settlement=s,tile=[b.x,b.y],progress=b.crop_progress)
            if not self.advancement_enabled and b.crop_progress>=16 and self.tick>=b.crop_ready_tick:
                b.crop_yield=b.crop_seed*(2+min(3,self.resources[b.x][b.y].get("fertility",0)))
            return
        amount=min(b.crop_yield,max(0,6-sum(a.cargo.values())))
        if amount<=0:return
        b.crop_yield-=amount;a.cargo["food"]+=amount
        evidence=self.event(f"NPC {a.id} harvested cultivated food","farm_harvest",actor=a,settlement=s,quantity=amount,tile=[b.x,b.y],objective=b.objective)
        if b.objective:a.farm_lots.append({"quantity":amount,"objective":b.objective,"harvest":evidence,"settlement":s.id})
        if b.crop_yield<1e-9:b.crop_seed=0;b.crop_progress=0;b.crop_yield=0;b.crop_ready_tick=0;b.crop_maturity=0;b.crop_stress=0

    def teach(self,a):
        if not a.home:self.wander(a);return
        s=a.home
        kids=[k for k in self.living() if not k.adult and k.home is s and self.connected((a.x,a.y),(k.x,k.y))]
        if not kids:self.gather_plants(a);return
        k=min(kids,key=lambda k:dist((a.x,a.y),(k.x,k.y)))
        self.move_agent(a,k.x,k.y,.065)
        if dist((a.x,a.y),(k.x,k.y))>1.4:return
        for sk in ("farming","crafting","fishing","leadership"):
            gain=min(.025,max(0,a.skills[sk]-k.skills[sk])*.01)
            self.learn(k,sk,gain)
            if gain>0:k.education[sk]=k.education.get(sk,0)+gain
        if k.education and k.id not in a.taught_children:a.taught_children.append(k.id)
        s.knowledge+=.01; self.learn(a,"teaching",.02)
        if self.tick%20==0:self.event(f"NPC {a.id} taught NPC {k.id}","teaching",actor=a,settlement=s,student=k.id)


    def trade(self,a):
        s=a.home
        if not s or s.ruined or s.abandoned:
            a.trade_phase="";a.trade_target=0;self.gather_plants(a);return
        if not a.trade_phase:
            choices=[t for t in self.settlements if t is not s and not t.ruined and not t.abandoned and self.connected((s.x,s.y),(t.x,t.y)) and t.depot_open and t.wood>1]
            if not choices or s.food<4:self.gather_plants(a);return
            a.trade_target=min(choices,key=lambda t:dist((s.x,s.y),(t.x,t.y))).id
            a.trade_phase="load"
        target=self.settlement_by_id(a.trade_target)
        if not target or target.ruined or target.abandoned or not target.depot_open:
            a.trade_phase="return"
        if a.trade_phase=="load":
            self.decision(a,"trade loading","carry stock from origin")
            self.move_agent(a,s.x,s.y)
            if self.contact(a,s):
                amount=min(3,max(0,s.food-2))
                if amount<=0:a.trade_phase="";return
                s.food-=amount;a.cargo["food"]+=amount
                a.trade_phase="outbound"
                self.event(f"NPC {a.id} loaded {amount:.2f} food","trade_loaded",actor=a,settlement=s,quantity=amount,destination=a.trade_target)
        elif a.trade_phase=="outbound":
            self.decision(a,"trade outbound","deliver food to partner")
            self.move_agent(a,target.x,target.y,.1)
            if self.contact(a,target):
                amount=a.cargo["food"]; exchange=min(target.wood,amount)
                if amount>0 and exchange>0:
                    target.food+=amount;a.cargo["food"]=0;a.farm_lots=[]
                    target.wood-=exchange;a.cargo["wood"]+=exchange
                    self.metrics["trades"]+=1
                    self.event(f"NPC {a.id} traded food for wood","trade_exchanged",actor=a,settlement=target,origin=s.id,food=amount,wood=exchange)
                a.trade_phase="return"
        elif a.trade_phase=="return":
            self.decision(a,"trade returning","deliver exchanged cargo")
            self.move_agent(a,s.x,s.y,.1)
            if self.contact(a,s):
                self.deposit(a,s);a.trade_phase="";a.trade_target=0
                self.event(f"NPC {a.id} completed return journey","trade_returned",actor=a,settlement=s)


    def raid(self, a):
        target = self.nearest_settlement(a, enemy=True)
        if not target:
            self.hunt(a)
            return
        self.move_agent(a, target.x, target.y, 0.095)
        if self.contact(a,target,2.8):
            attackers = self.near_agents(a.x, a.y, 7, a.group)
            defenders = self.near_agents(target.x, target.y, 9, target.group)
            atk = sum(1 + x.skills["fighting"] * 0.03 + (0.25 if x.weapon else 0) + (0.25 if x.mounted else 0) for x in attackers)
            dfn = sum(1 + x.skills["fighting"] * 0.03 + (0.25 if x.weapon else 0) for x in defenders) * (1 + target.defense)
            self.metrics["fights"] += 1
            self.battle_heat[target.x][target.y] += 2
            if self.chance(atk / max(1, atk + dfn)):
                steal_food = min(target.food + target.cooked_food, self.rng.uniform(4, 16))
                if target.cooked_food >= steal_food:
                    target.cooked_food -= steal_food
                else:
                    target.food -= steal_food-target.cooked_food
                    target.cooked_food = 0
                a.cargo["food"]+=steal_food
                wood=min(target.wood,self.rng.uniform(1,6))
                target.wood-=wood;a.cargo["wood"]+=wood
                self.metrics["raids"] += 1
                a.combat += 1
                self.learn(a, "fighting", 0.18)
                self.event(f"{a.group} raided {target.name}.")
                if self.chance(0.12):
                    b = self.rng.choice(target.buildings) if target.buildings else None
                    if b:
                        b.burned = True
                        b.ruined = True
                        self.burn_heat[b.x][b.y] = 3
            else:
                a.health -= self.rng.uniform(10, 28)
                self.learn(a, "fighting", 0.08)
                if a.health <= 0:
                    self.kill_agent(a, "failed raid")

    def guard_or_train(self, a):
        if self.wildlife_enabled:
            if self.adaptation_enabled:self.protection_work(a)
            else:self.wander(a)
            return
        if not a.home:
            self.wander(a)
            return
        s = a.home
        self.move_agent(a, s.x, s.y, 0.075)
        self.learn(a, "fighting", 0.025)
        predators = [p for p in self.animals if p.alive and p.predator and dist((a.x, a.y), (p.x, p.y)) < 5]
        enemies = [e for e in self.living() if e.group != a.group and e.group == BANDIT and dist((a.x, a.y), (e.x, e.y)) < 5]
        if predators:
            self.fight_predator(a, predators[0])
        elif enemies:
            self.fight_agent(a, enemies[0])

    def scout(self, a):
        self.learn(a, "scouting", 0.04)
        if a.home and self.chance(0.015):
            self.move_agent(a, a.home.x + self.rng.uniform(-35, 35), a.home.y + self.rng.uniform(-35, 35), 0.11)
        else:
            self.wander(a)

    def leader_work(self,a):
        s=a.home
        if not s or s.leader_id!=a.id:self.gather_plants(a);return
        if self.governance_enabled:
            if self.contact(a,s):
                ev=s.evaluation or self.community_evaluation(s,a)
                if ev:self.form_strategy(s,a,ev);self.evaluate_strategy(s,a)
            if s.plan:self.build(a)
            elif s.strategy and s.strategy.get("status")=="materials":
                req=s.strategy["requirements"]
                if s.wood<req["wood"]:self.gather_wood(a)
                else:self.gather_stone(a)
            elif s.water<1:self.collect_water(a)
            else:self.gather_plants(a)
            return
        if self.contact(a,s):
            pop=sum(p.home is s for p in self.living())
            priority="food" if s.food+s.cooked_food<pop*2 else "materials" if s.wood<8 else "construction"
            if priority!=s.leadership_priority:
                s.leadership_priority=priority
                s.leadership_decision_id=self.event(f"NPC {a.id} proposes {priority} priority","leadership_decision",actor=a,settlement=s,
                           priority=priority,food=s.food+s.cooked_food,wood=s.wood,residents=pop)
        else:
            priority=s.leadership_priority
            if priority=="none":self.move_agent(a,s.x,s.y,.075);return
        # Leader remains a contributor. A title doesn't create resources or stability.
        if priority=="food":self.gather_plants(a)
        elif priority=="materials":self.gather_wood(a)
        else:self.build(a)

    def quartermaster_work(self, a):
        if not a.home:
            self.wander(a)
            return
        s = a.home
        self.move_agent(a, s.x, s.y, 0.065)
        if not self.contact(a,s):return
        pop = max(1, len(self.near_agents(s.x, s.y, 20, s.group)))
        s.winter_risk = clamp((pop * 3 - (s.food + s.cooked_food)) / max(1, pop * 3) + (0.5 if s.fire < 2 else 0), 0, 3)
        self.learn(a, "leadership", 0.03)
        self.learn(a, "trading", 0.02)

    def general_work(self, a):
        self.guard_or_train(a)
        if self.contact(a,a.home):
            a.home.defense += 0.0007 * (1 + a.skills["fighting"] * 0.01)

    def issue_items(self, a):
        if self.wildlife_enabled:
            if self.adaptation_enabled and self.contact(a,a.home):
                if a.role in ("protector","guard","hunter","weaponmaker") or any(m["predator"] and self.tick-m["tick"]<960 for m in a.wildlife_memory.values()):self.equip_local_item(a,"weapon")
                if a.role in ("woodcutter","miner"):self.equip_local_item(a,"tool","axe" if a.role=="woodcutter" else "pickaxe")
            return
        if not self.contact(a,a.home):
            return
        s = a.home
        if not a.tool:
            best = None
            if a.role == "woodcutter" and s.tools["axe"] > 0:
                best = "axe"
            elif a.role in ("miner", "clay_gatherer") and s.tools["pickaxe"] > 0:
                best = "pickaxe"
            elif a.role == "fisher":
                if s.tools["net"] > 0:
                    best = "net"
                elif s.tools["fishing_spear"] > 0:
                    best = "fishing_spear"
            elif a.role == "cook" and s.tools["cooking_pot"] > 0:
                best = "cooking_pot"
            if best:
                s.tools[best] -= 1
                a.tool = best
        if not a.weapon and a.role in ("guard", "general", "raider", "hunter", "trainee"):
            for w in ("bow", "spear", "club"):
                if s.weapons[w] > 0:
                    s.weapons[w] -= 1
                    a.weapon = w
                    break
        if not a.clothed and s.clothes > 0:
            s.clothes -= 1
            a.clothed = True

    def agent_logic(self):
        if self.tick%20==1:self.assign_roles()
        actions={"protector":self.protection_work,"weaponmaker":self.weaponmaker_work,"watercollector":self.collect_water,"caregiver":self.care_work,"leader":self.leader_work,"quartermaster":self.quartermaster_work,"general":self.general_work,"teacher":self.teach,"farmer":self.farm,"fisher":self.fish,"hunter":self.hunt,"cook":self.cook,"potter":self.pottery_work,"woodcutter":self.gather_wood,"miner":self.gather_stone,"clay_gatherer":self.gather_clay,"builder":self.build,"crafter":self.craft,"guard":self.guard_or_train,"trainee":self.guard_or_train,"trader":self.trade,"scout":self.scout,"horse_tamer":self.tame_or_keep_animals,"livestock_keeper":self.tame_or_keep_animals,"raider":self.raid,"migrant":self.migrate_or_settle}
        for a in list(self.agents):
            if not a.alive:continue
            self.agent_life_pressure(a)
            if not a.alive:continue
            self.issue_items(a)
            if self.adaptation_enabled:
                self.observe_environment(a)
                if self.advancement_enabled and self.contact(a,a.home) and self.tick%30==a.id%30:self.share_research(a)
                if self.respond_to_wildlife(a):continue
            # Biological water needs and water physics are shared by both comparison arms.
            water_need=a.thirst>45;food_need=a.hunger>45 or a.energy<30
            if self.advancement_enabled:
                # Finish a real acquisition journey rather than oscillate at a threshold.
                # Extreme competing need may still interrupt it.
                if a.need_focus=="water" and a.thirst>23 and a.hunger<a.thirst+27:water_need=True;food_need=False
                elif a.need_focus=="food" and (a.hunger>24 or a.energy<45) and a.thirst<a.hunger+27:food_need=True;water_need=False
                elif water_need and food_need:
                    if a.thirst>a.hunger+4:food_need=False
                    else:water_need=False
                a.need_focus="water" if water_need else "food" if food_need else ""
            if water_need:
                self.decision(a,"seeking water","urgent thirst")
                if self.drink_cargo(a):continue
                if a.home and a.home.depot_open and a.home.water>.001 and self.connected((a.x,a.y),(a.home.x,a.home.y)):
                    if not self.drink_home(a):self.move_agent(a,a.home.x,a.home.y,.09)
                else:self.collect_water(a)
                continue
            # Keep autonomous survival distinct from an assigned occupation.
            if food_need:
                if self.eat_cargo(a):
                    self.decision(a,"eating","carried food");continue
                if a.home and a.home.depot_open and a.home.food+a.home.cooked_food>.01 and self.connected((a.x,a.y),(a.home.x,a.home.y)):
                    self.decision(a,"seeking food","home depot stock")
                    if not self.consume_from_home(a):self.move_agent(a,a.home.x,a.home.y,.09)
                else:
                    self.decision(a,"foraging","no available home food")
                    self.gather_plants(a)
                continue
            if not a.adult:
                if self.advancement_enabled and self.child_development(a):continue
                self.decision(a,"child","stay near adult or home");self.child_logic(a);continue
            if self.advancement_enabled and a.energy<55 and a.hunger<35 and a.thirst<35 and a.home:
                shelters=[b for b in a.home.buildings if b.kind=="shelter" and not b.ruined and self.connected((a.x,a.y),(b.x,b.y))]
                if shelters:
                    b=min(shelters,key=lambda b:dist((a.x,a.y),(b.x+.5,b.y+.5)))
                    self.decision(a,"resting","recover energy at physical shelter")
                    if dist((a.x,a.y),(b.x+.5,b.y+.5))<.6:a.energy=min(100,a.energy+.18)
                    else:self.move_agent(a,b.x,b.y,.075)
                    continue
            if a.migration:self.travel_migration(a);continue
            if a.trade_phase:self.trade(a);continue
            if a.work_cargo:
                if a.home and a.home.plan:self.build(a)
                elif a.home:
                    self.move_agent(a,a.home.x,a.home.y,.075)
                    if self.contact(a,a.home):
                        for k,v in a.work_cargo.items():setattr(a.home,k,getattr(a.home,k)+v)
                        self.event(f"NPC {a.id} returned unused materials","construction_return",actor=a,settlement=a.home,cargo=dict(a.work_cargo))
                        a.work_cargo={};a.work_plan=0
                continue
            if a.care_cargo or (a.role=="caregiver" and a.care_target):self.care_work(a);continue
            if a.home and sum(v for k,v in a.cargo.items() if k!="seed")>=1.0:
                self.decision(a,"returning cargo","deliver physical inventory")
                if not self.deposit(a,a.home):self.move_agent(a,a.home.x,a.home.y,.09)
                continue
            if not a.home:
                s=self.nearest_settlement(a,group=a.group)
                if s and self.connected((a.x,a.y),(s.x,s.y)):
                    self.decision(a,"joining settlement","reachable community")
                    self.move_agent(a,s.x,s.y,.09)
                    if self.contact(a,s):a.home=s
                    continue
            if self.governance_enabled and a.home and a.role=="migrant":
                self.decision(a,"seeking responsibility","return to local community")
                self.move_agent(a,a.home.x,a.home.y,.085)
                if self.contact(a,a.home) and self.tick%20==1:self.coordinate_community(a.home,[p for p in self.living() if p.home is a.home])
                continue
            if self.adaptation_enabled and a.craft_job:
                self.decision(a,"crafting","resume reserved materials");self.craft_equipment(a);continue
            if self.advancement_enabled and self.advancement_work(a):continue
            # Individual curiosity uses personal interests and local uncertainty,
            # not a script or an unrestricted global map.
            if self.adaptation_enabled and a.hunger<28 and a.thirst<28 and a.energy>55:
                if self.tick>=a.curiosity_until and self.tick-a.last_curiosity_tick>=240 and (a.role in ("scout","migrant","forager") or a.ambitions.get("scouting",0)>1.4) and self.chance(.012):
                    a.last_curiosity_tick=self.tick;a.curiosity_until=self.tick+55;a.target=None
                    self.event(f"NPC {a.id} began personal environmental exploration","curiosity_exploration",actor=a,interest=a.ambitions.get("scouting",0),known_regions=len(a.environment_experience))
                if self.tick<a.curiosity_until:
                    self.decision(a,"exploring","personal curiosity");self.wander(a);continue
            self.decision(a,a.role,"accepted responsibility" if a.responsibility else "individual occupation")
            actions.get(a.role,self.gather_plants)(a)


    def child_logic(self,a):
        if a.home and not a.home.ruined and not a.home.abandoned:
            self.move_agent(a,a.home.x,a.home.y,.065)
        else:
            adults=[p for p in self.group_agents(a.group) if p.adult and self.connected((a.x,a.y),(p.x,p.y))]
            if adults:
                p=min(adults,key=lambda p:dist((a.x,a.y),(p.x,p.y)))
                self.move_agent(a,p.x,p.y,.065)
            else:self.gather_plants(a)


    def migrate_or_settle(self, a):
        homes = [s for s in self.settlements if s.group == a.group and not s.ruined and not s.abandoned]
        if homes and self.chance(0.6):
            s = min(homes, key=lambda h: dist((a.x, a.y), (h.x, h.y)))
            self.move_agent(a, s.x, s.y, 0.08)
            if self.contact(a,s):
                a.home = s
        else:
            self.wander(a)

    def wander(self, a):
        if a.target is None or not self.connected((a.x,a.y),a.target) or dist((a.x, a.y), a.target) < 1.4 or self.chance(0.008):
            bias = 18 if a.group == FREE else 12
            if self.season() == "Winter":
                caves = self.caves
                if caves and self.chance(0.25):
                    a.target = self.rng.choice(caves)
                    return
            a.target = self.nearest_land(a.x+self.rng.uniform(-bias,bias),a.y+self.rng.uniform(-bias,bias),self.components[int(a.x)][int(a.y)])
        self.move_agent(a, a.target[0], a.target[1], 0.065)

    def fight_predator(self, a, p):
        if self.wildlife_enabled:
            if self.adaptation_enabled:self.wildlife_counter(a,p)
            return
        self.metrics["fights"] += 1
        self.battle_heat[int(a.x)][int(a.y)] += 1
        power = 0.24 + a.skills["fighting"] * 0.012 + a.combat * 0.03
        if a.weapon == "club":
            power += 0.12
        elif a.weapon == "spear":
            power += 0.24
        elif a.weapon == "bow":
            power += 0.30
        if a.mounted:
            power += 0.12
        if p.species == "bear":
            power -= 0.16
        if self.chance(power):
            p.alive = False
            a.combat += 1
            self.learn(a, "fighting", 0.14)
            a.cargo["food"] += 8 if p.species == "bear" else 4
            a.cargo["hides"] += 3 if p.species == "bear" else 1
            self.event(f"{a.group} killed a {p.species}.")
        else:
            dmg = 20 if p.species == "bear" else 11
            if self.night():
                dmg *= 1.35
            a.health -= dmg
            if a.health <= 0:
                self.kill_agent(a, f"killed by {p.species}")

    def fight_agent(self, a, b):
        self.metrics["fights"] += 1
        self.battle_heat[int(a.x)][int(a.y)] += 1
        pa = 0.45 + a.skills["fighting"] * 0.015 + (0.22 if a.weapon else 0) + (0.16 if a.mounted else 0)
        pb = 0.45 + b.skills["fighting"] * 0.015 + (0.22 if b.weapon else 0) + (0.16 if b.mounted else 0)
        if self.chance(pa / max(0.1, pa + pb)):
            b.health -= self.rng.uniform(18, 42)
            self.learn(a, "fighting", 0.12)
            if b.health <= 0:
                self.kill_agent(b, "combat")
        else:
            a.health -= self.rng.uniform(18, 42)
            self.learn(b, "fighting", 0.12)
            if a.health <= 0:
                self.kill_agent(a, "combat")

    def animal_logic(self):
        if self.wildlife_enabled:self.wildlife_step();return
        for an in self.animals:
            if not an.alive:
                continue
            if an.domesticated:
                homes = [s for s in self.settlements if s.group == an.owner and not s.ruined and not s.abandoned]
                if homes:
                    s = min(homes, key=lambda h: dist((an.x, an.y), (h.x, h.y)))
                    self.move_animal(an, s.x + self.rng.uniform(-6, 6), s.y + self.rng.uniform(-6, 6), 0.045)
                continue

            if an.predator:
                targets = [a for a in self.living() if (not a.home or dist((a.x, a.y), (a.home.x, a.home.y)) > 9)]
                livestock = [x for x in self.animals if x.alive and x.domesticated and dist((an.x, an.y), (x.x, x.y)) < 18]
                if livestock:
                    t = min(livestock, key=lambda x: dist((an.x, an.y), (x.x, x.y)))
                    self.move_animal(an, t.x, t.y, 0.075 if an.species == "wolf" else 0.055)
                    if dist((an.x, an.y), (t.x, t.y)) < 1.2 and self.chance(0.12 if not self.night() else 0.2):
                        t.alive = False
                        self.event(f"A {an.species} killed domesticated {t.species}.")
                elif targets:
                    t = min(targets, key=lambda a: dist((an.x, an.y), (a.x, a.y)))
                    if dist((an.x, an.y), (t.x, t.y)) < (15 if self.night() else 10):
                        self.move_animal(an, t.x, t.y, 0.075 if an.species == "wolf" else 0.055)
                        if dist((an.x, an.y), (t.x, t.y)) < 1.15 and self.chance(0.08 if an.species == "wolf" else 0.13):
                            self.kill_agent(t, f"killed by {an.species}")
                    else:
                        self.animal_wander(an)
                else:
                    self.animal_wander(an)
            else:
                threats = [p for p in self.animals if p.alive and p.predator and dist((an.x, an.y), (p.x, p.y)) < 7]
                if threats:
                    p = threats[0]
                    self.move_animal(an, an.x + (an.x - p.x), an.y + (an.y - p.y), 0.085)
                else:
                    self.animal_wander(an)

        if self.tick % 500 == 0:
            for species in ("rabbit", "deer", "goat", "cow", "horse", "wolf"):
                living = [a for a in self.animals if a.alive and a.species == species]
                if living and len(living) < {"rabbit": 130, "deer": 90, "goat": 55, "cow": 40, "horse": 50, "wolf": 34}[species]:
                    parent = self.rng.choice(living)
                    if self.chance(0.25):
                        self.register_animal(Animal(species, *self.nearest_land(parent.x+self.rng.uniform(-2,2),parent.y+self.rng.uniform(-2,2)), domesticated=parent.domesticated, owner=parent.owner))

    def animal_wander(self, an):
        if self.wildlife_enabled:self.habitat_move(an);return
        if an.target is None or dist((an.x, an.y), an.target) < 1 or self.chance(0.015):
            an.target = (
                clamp(an.x + self.rng.uniform(-10, 10), 1, WORLD_W - 2),
                clamp(an.y + self.rng.uniform(-10, 10), 1, WORLD_H - 2),
            )
        self.move_animal(an, an.target[0], an.target[1], 0.04 if an.species != "bear" else 0.032)

    def step(self):
        self.update_time()
        if self.advancement_enabled:
            self.recharge_groundwater();self.regenerate_surface()
            if self.tick%480==0:
                for b in self.buildings:
                    if b.kind=="farm":self.crop_day(b)
        self.settlement_logic()
        self.agent_logic()
        self.animal_logic()
        self.reproduce()
        self.fragmentation_and_migration()
        if self.tick%100==0:self.sample()

    def update(self):
        if not self.paused:
            for _ in range(SPEEDS[self.speed]):self.step()


    def drink_home(self,a):
        s=a.home
        if not self.contact(a,s) or not s.depot_open:return False
        amount=min(s.water,.2,a.thirst/12)
        if amount<=0:return False
        s.water-=amount;a.thirst=max(0,a.thirst-amount*12)
        self.event(f"NPC {a.id} drank from depot","water_consume",actor=a,settlement=s,resource="water",quantity=amount)
        return True

    def drink_cargo(self,a):
        amount=min(a.cargo.get("water",0),.2,a.thirst/12)
        if amount<=0:return False
        a.cargo["water"]-=amount;a.thirst=max(0,a.thirst-amount*12)
        self.event(f"NPC {a.id} drank carried water","cargo_water_consume",actor=a,quantity=amount)
        return True

    def collect_water(self,a):
        if self.advancement_enabled and self.known_groundwater(a) and self.groundwater_work(a):return
        # Only discover shore sites within search range of current actor. Travel there
        # and extract from finite adjacent water tile, no credits or teleportation.
        pos=a.water_target
        if pos and not self.adaptation_enabled and not any(self.resources[x][y].get("water",0)>.001 for x,y in self.water_neighbors(*pos)):pos=None
        if not pos and self.tick-a.last_water_search>=30:
            a.last_water_search=self.tick
            ax,ay=int(a.x),int(a.y); candidates=[]
            if self.adaptation_enabled:
                self.observe_environment(a)
                for m in a.resource_memory.values():
                    if m["key"]!="water" or m["quantity"]<=.001 or self.tick-m["tick"]>4800:continue
                    for x,y in ((m["x"]+1,m["y"]),(m["x"]-1,m["y"]),(m["x"],m["y"]+1),(m["x"],m["y"]-1)):
                        if self.passable(x,y) and self.connected((a.x,a.y),(x,y)):candidates.append((x,y))
            for x in range(max(0,ax-25),min(WORLD_W,ax+26)) if not self.adaptation_enabled else ():
                for y in range(max(0,ay-25),min(WORLD_H,ay+26)):
                    if not self.connected((a.x,a.y),(x,y)):continue
                    if any(self.resources[nx][ny].get("water",0)>.001 for nx,ny in self.water_neighbors(x,y)):
                        candidates.append((x,y))
            if candidates:pos=min(candidates,key=lambda p:(dist((a.x,a.y),p),p))
            a.water_target=pos
        if not pos:
            if self.advancement_enabled and self.groundwater_work(a):return
            self.decision(a,"searching","no reachable known water");self.wander(a);return
        self.move_agent(a,*pos,.09)
        if dist((a.x,a.y),(pos[0]+.5,pos[1]+.5))>.55:return
        for x,y in self.water_neighbors(*pos):
            amount=min(.26,self.resources[x][y].get("water",0),max(0,6-sum(a.cargo.values())))
            if amount<=0:continue
            self.resources[x][y]["water"]-=amount;a.cargo["water"]+=amount
            self.event(f"NPC {a.id} collected water","water_acquired",actor=a,quantity=amount,tile=[x,y])
            if a.thirst>20:self.drink_cargo(a)
            break
        else:
            if self.adaptation_enabled:self.observe_environment(a,force=True);a.water_target=None

    def care_work(self,a):
        s=a.home
        if not s:return
        # Locate a visible dependent or one whose registered local report disclosed need.
        target=next((p for p in self.living() if p.id==a.care_target and p.home is s),None)
        if not target and self.contact(a,s):
            candidates=[p for p in self.near_agents(a.x,a.y,5,s.group) if p.home is s and p is not a
                         and (not p.adult or p.elderly or p.health<65) and ((p.hunger>30 and p.cargo.get("food",0)<.5) or (p.thirst>30 and p.cargo.get("water",0)<.5))]
            if candidates:
                target=max(candidates,key=lambda p:(max(p.hunger,p.thirst),-p.id))
                a.care_target=target.id
        if not target:
            a.care_target=0
            if a.care_cargo and self.contact(a,s):
                for k,v in a.care_cargo.items():setattr(s,k,getattr(s,k)+v)
                self.event(f"NPC {a.id} returned unused care supplies","care_return",actor=a,settlement=s,cargo=dict(a.care_cargo));a.care_cargo={}
            elif a.care_cargo:self.move_agent(a,s.x,s.y,.09)
            else:self.move_agent(a,s.x,s.y,.09)
            return
        if not a.care_cargo:
            self.move_agent(a,s.x,s.y,.09)
            if not self.contact(a,s) or not s.depot_open:return
            for k in ("food","water"):
                need=target.hunger if k=="food" else target.thirst
                if need<30:continue
                n=min(max(0,.5-target.cargo.get(k,0)),getattr(s,k))
                if n>0:
                    setattr(s,k,getattr(s,k)-n);a.care_cargo[k]=n
                    self.event(f"NPC {a.id} loaded {k} for dependent","care_loaded",actor=a,settlement=s,quantity=n,resource=k,dependent=target.id)
            if not a.care_cargo:a.care_target=0
            return
        self.move_agent(a,target.x,target.y,.09)
        if not self.connected((a.x,a.y),(target.x,target.y)) or dist((a.x,a.y),(target.x,target.y))>1.2:return
        for k,n in a.care_cargo.items():
            target.cargo[k]+=n
            self.event(f"NPC {a.id} delivered {k} to dependent {target.id}","care_transfer",
                        actor=a,settlement=s,quantity=n,resource=k,dependent=target.id)
        a.care_cargo={};a.care_target=0

    def consume_farm_lots(self,a,amount):
        # Deterministically consume attributed food first so delivery cannot claim
        # a crop already eaten. Mixed untracked food remains non-attributed.
        for lot in a.farm_lots:
            n=min(lot["quantity"],amount);lot["quantity"]-=n;amount-=n
            if amount<=1e-9:break
        a.farm_lots=[lot for lot in a.farm_lots if lot["quantity"]>1e-9]
