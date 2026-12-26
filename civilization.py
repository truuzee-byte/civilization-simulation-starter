import math
import random
import sys
from collections import deque, defaultdict
from dataclasses import dataclass, field

import pygame

pygame.init()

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
    "leader", "quartermaster", "general", "teacher", "farmer", "fisher",
    "hunter", "cook", "potter", "woodcutter", "miner", "clay_gatherer",
    "builder", "crafter", "guard", "trainee", "trader", "scout",
    "horse_tamer", "livestock_keeper", "raider", "child", "migrant"
]

screen = pygame.display.set_mode((SCREEN_W, SCREEN_H))
pygame.display.set_caption("Civilization Sim - Emergent Living World")
clock = pygame.time.Clock()
font = pygame.font.SysFont("consolas", 14)
small = pygame.font.SysFont("consolas", 12)
big = pygame.font.SysFont("consolas", 18, bold=True)


def clamp(v, a, b):
    return max(a, min(b, v))


def chance(p):
    return random.random() < p


def dist(a, b):
    return math.hypot(a[0] - b[0], a[1] - b[1])


def smooth_noise(w, h, scale=18, octaves=5):
    grid = [[0.0 for _ in range(h)] for _ in range(w)]
    for o in range(octaves):
        step = max(2, scale // (2 ** o))
        pts = [[random.random() for _ in range(h // step + 4)] for _ in range(w // step + 4)]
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


@dataclass
class Settlement:
    name: str
    group: str
    kind: str
    x: int
    y: int
    food: float = 8
    cooked_food: float = 0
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


@dataclass
class Agent:
    group: str
    x: float
    y: float
    age_days: int
    sex: str
    energy: float = 100
    hunger: float = 0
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

    @property
    def adult(self):
        return self.age_days >= 16 * 90

    @property
    def elderly(self):
        return self.age_days >= 58 * 90


@dataclass
class Animal:
    species: str
    x: float
    y: float
    energy: float = 100
    alive: bool = True
    domesticated: bool = False
    owner: str | None = None

    @property
    def predator(self):
        return self.species in ("wolf", "bear")


class World:
    def __init__(self):
        self.reset()

    def reset(self):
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

        self.elevation = smooth_noise(WORLD_W, WORLD_H, 32, 5)
        self.moisture = smooth_noise(WORLD_W, WORLD_H, 24, 5)
        self.tiles = [[PLAINS for _ in range(WORLD_H)] for _ in range(WORLD_W)]
        self.resources = [[defaultdict(float) for _ in range(WORLD_H)] for _ in range(WORLD_W)]
        self.caves = []
        self.generate_world()

        self.agents = []
        self.animals = []
        self.settlements = []
        self.buildings = []
        self.spawn_people()
        self.spawn_animals()
        self.event("The world begins. No villages. No tools. No roads. Only people.")

    def event(self, text):
        self.events.appendleft(f"Y{self.year} M{self.month} D{self.day} {self.time_label()}: {text}")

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
            x = random.randint(20, WORLD_W - 20)
            path = []
            for y in range(WORLD_H):
                x += random.randint(-1, 1)
                x = clamp(x, 8, WORLD_W - 9)
                path.append((x, y))
                for dx in range(-1, 2):
                    if 0 <= x + dx < WORLD_W:
                        self.tiles[x + dx][y] = WATER
            rivers.append(path)

        for _ in range(5):
            cx = random.randint(18, WORLD_W - 18)
            cy = random.randint(15, WORLD_H - 15)
            rx = random.randint(5, 13)
            ry = random.randint(4, 9)
            for x in range(cx - rx, cx + rx + 1):
                for y in range(cy - ry, cy + ry + 1):
                    if 0 <= x < WORLD_W and 0 <= y < WORLD_H:
                        if ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2 <= 1:
                            self.tiles[x][y] = WATER

        for x in range(WORLD_W):
            for y in range(WORLD_H):
                if self.tiles[x][y] == WATER:
                    self.resources[x][y]["fish"] = random.uniform(2, 6)
                    continue

                e = self.elevation[x][y]
                m = self.moisture[x][y]
                near_water = self.near_water_tile(x, y, 2)

                if near_water:
                    self.tiles[x][y] = SHORE
                    self.resources[x][y]["fertility"] = random.uniform(2.5, 4.5)
                    self.resources[x][y]["plants"] = random.uniform(1, 3)
                    continue

                if e > 0.78:
                    self.tiles[x][y] = STONE
                    self.resources[x][y]["stone"] = random.uniform(4, 9)
                elif e > 0.64:
                    self.tiles[x][y] = HILL
                    self.resources[x][y]["stone"] = random.uniform(1, 5)
                    self.resources[x][y]["wood"] = random.uniform(0, 2)
                elif 0.42 < e < 0.60 and 0.28 < m < 0.48 and chance(0.18):
                    self.tiles[x][y] = CLAY
                    self.resources[x][y]["clay"] = random.uniform(4, 9)
                    self.resources[x][y]["fertility"] = random.uniform(1, 2)
                elif m > 0.58:
                    self.tiles[x][y] = FOREST
                    self.resources[x][y]["wood"] = random.uniform(5, 10)
                    self.resources[x][y]["plants"] = random.uniform(1, 4)
                    self.resources[x][y]["fertility"] = random.uniform(1, 2)
                else:
                    self.tiles[x][y] = PLAINS if m > 0.35 else GRASS
                    self.resources[x][y]["plants"] = random.uniform(0.2, 2.2)
                    self.resources[x][y]["fertility"] = random.uniform(1, 3)

        for _ in range(32):
            x = random.randint(5, WORLD_W - 6)
            y = random.randint(5, WORLD_H - 6)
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
            x = random.randint(10, WORLD_W - 10)
            y = random.randint(10, WORLD_H - 10)
            if self.passable(x, y) and self.tiles[x][y] in (PLAINS, GRASS, FOREST, SHORE):
                return x, y
        return WORLD_W // 2, WORLD_H // 2

    def spawn_people(self):
        starts = {g: self.find_spawn() for g in GROUPS}
        for group in GROUPS:
            n = 20 if group == CIV else 16 if group == FREE else 13
            sx, sy = starts[group]
            for i in range(n):
                age = random.randint(17 * 90, 42 * 90) if i < n - 4 else random.randint(4 * 90, 14 * 90)
                a = Agent(group, sx + random.uniform(-5, 5), sy + random.uniform(-5, 5), age, "M" if i % 2 else "F")
                a.culture = {
                    "order": 0.75 if group == CIV else 0.35 if group == FREE else 0.15,
                    "mobility": 0.25 if group == CIV else 0.65 if group == FREE else 0.45,
                    "aggression": 0.15 if group == CIV else 0.25 if group == FREE else 0.85,
                    "learning": 0.65 if group == CIV else 0.35 if group == FREE else 0.20,
                }
                for s in SKILLS:
                    a.skills[s] = random.uniform(0, 1.5)
                if group == BANDIT:
                    a.skills["fighting"] += random.uniform(1, 3)
                    a.combat += random.uniform(1, 3)
                self.agents.append(a)

    def spawn_animals(self):
        amounts = {
            "deer": 70, "rabbit": 95, "goat": 36, "cow": 24,
            "horse": 34, "wolf": 24, "bear": 9
        }
        for species, n in amounts.items():
            for _ in range(n):
                x, y = self.find_spawn()
                self.animals.append(Animal(species, x + random.random(), y + random.random()))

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

            if season == "Autumn":
                farms = sum(1 for b in s.buildings if b.kind == "farm" and not b.ruined)
                s.food += farms * random.uniform(8, 15) * (1 + s.knowledge * 0.01)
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
                if season != "Winter":
                    s.food += random.uniform(1, 4)

            s.winter_risk = clamp(s.winter_risk, 0, 3)
            s.stability = clamp(s.stability, 0, 1.2)

        for x in range(WORLD_W):
            for y in range(WORLD_H):
                self.road_heat[x][y] *= 0.997
                self.battle_heat[x][y] *= 0.992
                self.burn_heat[x][y] *= 0.995
                self.old_farm[x][y] *= 0.999

    def add_building(self, s, kind, x=None, y=None):
        bx = int(x if x is not None else s.x + random.randint(-5, 5))
        by = int(y if y is not None else s.y + random.randint(-5, 5))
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

    def create_settlement(self, group, x, y, kind=None):
        ix, iy = int(clamp(x, 1, WORLD_W - 2)), int(clamp(y, 1, WORLD_H - 2))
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
        if cave:
            s.defense += 0.25
            s.stability += 0.12
        if water:
            s.stability += 0.1
        self.settlements.append(s)
        self.event(f"{group} formed {kind} {name}.")
        return s

    def near_agents(self, x, y, r, group=None):
        return [a for a in self.agents if a.alive and (group is None or a.group == group) and dist((x, y), (a.x, a.y)) <= r]

    def nearest_settlement(self, a, group=None, enemy=False):
        choices = [s for s in self.settlements if not s.ruined and not s.abandoned]
        if group:
            choices = [s for s in choices if s.group == group]
        if enemy:
            choices = [s for s in choices if s.group != a.group]
        if not choices:
            return None
        return min(choices, key=lambda s: dist((a.x, a.y), (s.x, s.y)))

    def nearest_resource(self, a, key, radius=24):
        ax, ay = int(a.x), int(a.y)
        best = None
        score = 10**9
        for x in range(max(0, ax - radius), min(WORLD_W, ax + radius + 1)):
            for y in range(max(0, ay - radius), min(WORLD_H, ay + radius + 1)):
                if self.passable(x, y) and self.resources[x][y][key] > 0:
                    s = abs(x - ax) + abs(y - ay) - self.resources[x][y][key] * 0.5
                    if s < score:
                        score = s
                        best = (x, y)
        return best

    def nearest_fishing_tile(self, a):
        ax, ay = int(a.x), int(a.y)
        best = None
        score = 10**9
        for x in range(max(0, ax - 28), min(WORLD_W, ax + 29)):
            for y in range(max(0, ay - 28), min(WORLD_H, ay + 29)):
                if self.passable(x, y) and self.near_water_tile(x, y, 1):
                    s = abs(x - ax) + abs(y - ay)
                    if s < score:
                        score = s
                        best = (x, y)
        return best

    def move_agent(self, a, tx, ty, base=0.075):
        if not self.passable(int(tx), int(ty)):
            tx = a.x + random.uniform(-4, 4)
            ty = a.y + random.uniform(-4, 4)
        dx, dy = tx - a.x, ty - a.y
        d = math.hypot(dx, dy)
        if d > 0.01:
            spd = base
            spd *= 1 + min(0.5, a.skills["scouting"] * 0.015)
            if a.mounted:
                spd *= 1.9
            a.x += dx / d * spd
            a.y += dy / d * spd
            a.x = clamp(a.x, 1, WORLD_W - 2)
            a.y = clamp(a.y, 1, WORLD_H - 2)
            self.road_heat[int(a.x)][int(a.y)] += 0.014 if not a.mounted else 0.022

    def move_animal(self, an, tx, ty, base=0.045):
        dx, dy = tx - an.x, ty - an.y
        d = math.hypot(dx, dy)
        if d > 0.01:
            an.x = clamp(an.x + dx / d * base, 1, WORLD_W - 2)
            an.y = clamp(an.y + dy / d * base, 1, WORLD_H - 2)

    def learn(self, a, skill, amount):
        a.skills[skill] += amount * (1 + a.skills[skill] * 0.004)
        a.skills[skill] = min(a.skills[skill], 100)

    def consume_from_home(self, a):
        if not a.home:
            return False
        if a.home.cooked_food > 0:
            eat = min(a.home.cooked_food, 0.18)
            a.home.cooked_food -= eat
            a.hunger -= eat * 18
            a.energy += eat * 9
            return True
        if a.home.food > 0:
            eat = min(a.home.food, 0.22)
            a.home.food -= eat
            a.hunger -= eat * 10
            a.energy += eat * 5
            return True
        return False

    def assign_roles(self):
        for group in GROUPS:
            members = self.group_agents(group)
            adults = [a for a in members if a.adult]
            homes = [s for s in self.settlements if s.group == group and not s.ruined and not s.abandoned]

            for a in members:
                if a.home and (a.home.ruined or a.home.abandoned):
                    a.home = None
                if not a.home:
                    s = self.nearest_settlement(a, group=group)
                    if s and dist((a.x, a.y), (s.x, s.y)) < 35:
                        a.home = s

            if adults:
                titled = [a for a in adults if a.title]
                titles = {a.title for a in titled}
                needs = ["leader"]
                if len(adults) >= 8:
                    needs.append("quartermaster")
                if len(adults) >= 10:
                    needs.append("general")
                if len(adults) >= 12 and group != BANDIT:
                    needs.append("teacher")
                for t in needs:
                    if t not in titles:
                        if t == "leader":
                            cand = max(adults, key=lambda a: a.influence + a.contribution * 0.3 + a.skills["leadership"] + a.combat * 0.4)
                        elif t == "quartermaster":
                            cand = max(adults, key=lambda a: a.skills["leadership"] + a.skills["trading"] + a.contribution)
                        elif t == "general":
                            cand = max(adults, key=lambda a: a.combat + a.skills["fighting"])
                        else:
                            cand = max(adults, key=lambda a: a.skills["teaching"] + a.skills["leadership"])
                        cand.title = t
                        cand.role = t
                        cand.influence += 8
                        self.event(f"A {group} {t} emerged.")

            for a in members:
                if not a.adult:
                    a.role = "child"
                    continue
                if a.title:
                    a.role = a.title
                    continue
                s = a.home
                if group == BANDIT:
                    if s and s.food < len(self.near_agents(s.x, s.y, 18, group)) * 1.5:
                        a.role = random.choice(["raider", "hunter", "fisher", "scout"])
                    else:
                        a.role = random.choice(["raider", "guard", "hunter", "horse_tamer", "trainee"])
                    continue
                if not s:
                    a.role = "migrant" if chance(0.5) else random.choice(["forager", "hunter", "scout"])
                    continue
                pop = max(1, len(self.near_agents(s.x, s.y, 18, group)))
                if s.food + s.cooked_food < pop * 2:
                    a.role = random.choice(["farmer", "fisher", "hunter", "livestock_keeper"])
                elif s.wood < pop * 1.2:
                    a.role = "woodcutter"
                elif s.stone < pop * 0.7:
                    a.role = "miner"
                elif s.clay < pop * 0.5 and self.nearest_resource(a, "clay", 30):
                    a.role = "clay_gatherer"
                elif s.fire < 3:
                    a.role = random.choice(["woodcutter", "cook"])
                elif s.pottery < pop // 3:
                    a.role = "potter"
                elif s.clothes < pop // 2 and s.hides >= 2:
                    a.role = "crafter"
                elif s.water_access and chance(0.16):
                    a.role = "fisher"
                elif s.horses < max(1, pop // 10) and chance(0.08):
                    a.role = "horse_tamer"
                else:
                    a.role = random.choice(["farmer", "builder", "cook", "trader", "guard", "teacher", "crafter", "scout"])

    def settlement_logic(self):
        for group in GROUPS:
            members = self.group_agents(group)
            adults = [a for a in members if a.adult]
            if len(adults) < 4:
                continue
            homes = [s for s in self.settlements if s.group == group and not s.ruined and not s.abandoned]
            if not homes:
                cx = sum(a.x for a in members) / len(members)
                cy = sum(a.y for a in members) / len(members)
                group_bias = 0.035 if group == CIV else 0.018 if group == FREE else 0.025
                if group == CIV or chance(group_bias):
                    self.create_settlement(group, cx, cy)
                continue

            for s in homes:
                local = self.near_agents(s.x, s.y, 20, s.group)
                pop = len(local)
                if pop == 0:
                    s.abandoned = True
                    self.event(f"{s.name} was abandoned.")
                    continue

                leader = next((a for a in local if a.title == "leader"), None)
                quartermaster = next((a for a in local if a.title == "quartermaster"), None)
                general = next((a for a in local if a.title == "general"), None)

                if quartermaster:
                    need_food = s.food + s.cooked_food < pop * (2.5 if self.season() != "Winter" else 4)
                    need_warmth = self.season() == "Winter" and s.fire < 4
                    need_defense = s.defense < 0.25 and s.group != FREE
                    if need_food:
                        s.focus = "food"
                    elif need_warmth:
                        s.focus = "fire"
                    elif need_defense:
                        s.focus = "defense"
                    else:
                        s.focus = "growth"
                    quartermaster.influence += 0.01
                    self.learn(quartermaster, "leadership", 0.02)

                if leader:
                    s.stability += 0.0015 * (1 + leader.skills["leadership"] * 0.02)
                    leader.influence += 0.01
                    self.learn(leader, "leadership", 0.025)

                if general:
                    s.defense += 0.0008
                    for trainee in local:
                        if trainee.role in ("guard", "trainee", "raider"):
                            self.learn(trainee, "fighting", 0.015)
                    self.metrics["trained_fighters"] += 1 if chance(0.006) else 0

                if s.wood >= 5 and s.fire < 8:
                    s.fire += 0.5
                    if not any(b.kind in ("campfire", "hearth") and not b.ruined for b in s.buildings):
                        s.wood -= 2
                        self.add_building(s, "campfire")
                        self.event(f"{s.name} started a maintained fire.")

                shelter_count = sum(1 for b in s.buildings if b.kind in ("shelter", "cave_shelter") and not b.ruined)
                if s.cave and shelter_count < max(1, pop // 8):
                    if s.wood >= 2:
                        s.wood -= 2
                        self.add_building(s, "cave_shelter")
                elif s.wood >= 8 and shelter_count < max(1, pop // 5):
                    s.wood -= 8
                    self.add_building(s, "shelter")
                    self.event(f"{s.name} built shelter.")

                if s.wood >= 5 and s.stone >= 3 and not any(b.kind in ("storage", "cave_storage") and not b.ruined for b in s.buildings):
                    s.wood -= 5
                    s.stone -= 3
                    self.add_building(s, "cave_storage" if s.cave else "storage")
                    self.event(f"{s.name} built storage.")

                if s.water_access and s.wood >= 4 and not any(b.kind == "dock" and not b.ruined for b in s.buildings):
                    s.wood -= 4
                    self.add_building(s, "dock")
                    s.kind = "fishing village" if pop >= 12 else s.kind
                    self.event(f"{s.name} built fishing docks.")

                farms = sum(1 for b in s.buildings if b.kind == "farm" and not b.ruined)
                if s.wood >= 3 and self.season() in ("Spring", "Summer") and self.resources[s.x][s.y]["fertility"] > 0:
                    if farms < max(1, pop // 5):
                        s.wood -= 3
                        self.add_building(s, "farm")
                        if pop > 16:
                            s.kind = "farming village"
                        self.event(f"{s.name} cleared farm plots.")

                if s.wood >= 7 and (s.livestock > 0 or s.horses > 0) and not any(b.kind == "pen" and not b.ruined for b in s.buildings):
                    s.wood -= 7
                    self.add_building(s, "pen")
                    self.event(f"{s.name} built animal pens.")

                if s.wood >= 6 and s.stone >= 2 and s.group != FREE:
                    guards = sum(1 for b in s.buildings if b.kind == "guardpost" and not b.ruined)
                    if guards < max(1, pop // 12):
                        s.wood -= 6
                        s.stone -= 2
                        self.add_building(s, "guardpost")
                        s.defense += 0.08
                        self.event(f"{s.name} raised guard posts.")

                if s.wood >= 8 and s.stone >= 4 and pop >= 22 and not any(b.kind == "hearth" and not b.ruined for b in s.buildings):
                    s.wood -= 8
                    s.stone -= 4
                    self.add_building(s, "hearth")
                    s.fire += 3
                    self.event(f"{s.name} built a central hearth.")

                if s.food < -15 or (self.season() == "Winter" and s.winter_risk > 2.5 and s.food + s.cooked_food < pop):
                    self.collapse_settlement(s, "famine and winter failure")
                elif s.stability < -0.2:
                    self.collapse_settlement(s, "continuity collapse")
                elif pop >= 28 and s.stability > 0.55 and s.water_access:
                    s.kind = "trade hub" if s.age > 12 else s.kind

    def collapse_settlement(self, s, reason):
        if s.ruined:
            return
        s.ruined = True
        for b in s.buildings:
            b.ruined = True
            if chance(0.25):
                b.burned = True
                self.burn_heat[b.x][b.y] = 3
        self.metrics["ruins"] += 1
        self.event(f"{s.name} collapsed: {reason}.")
        for a in self.near_agents(s.x, s.y, 20, s.group):
            a.home = None
            a.role = "migrant"

    def fragmentation_and_migration(self):
        if self.tick % 260 != 0:
            return
        for s in list(self.settlements):
            if s.ruined or s.abandoned:
                continue
            local = self.near_agents(s.x, s.y, 22, s.group)
            if len(local) > 18 and (s.food + s.cooked_food < len(local) * 1.2 or s.stability < 0.2):
                movers = random.sample(local, max(4, len(local) // 4))
                nx = clamp(s.x + random.randint(-35, 35), 4, WORLD_W - 5)
                ny = clamp(s.y + random.randint(-28, 28), 4, WORLD_H - 5)
                if self.passable(nx, ny):
                    new_group = FREE if s.group == CIV and chance(0.35) else s.group
                    ns = self.create_settlement(new_group, nx, ny, "migrant camp")
                    for a in movers:
                        a.group = new_group
                        a.home = ns
                    s.stability -= 0.08
                    self.event(f"People migrated from {s.name} and formed {ns.name}.")

    def reproduce(self):
        if self.tick % 100 != 0:
            return
        for group in GROUPS:
            adults = [a for a in self.group_agents(group) if a.adult and a.energy > 55 and a.health > 60]
            females = [a for a in adults if a.sex == "F"]
            males = [a for a in adults if a.sex == "M"]
            if not females or not males:
                continue
            homes = [s for s in self.settlements if s.group == group and not s.ruined and not s.abandoned]
            if homes:
                s = max(homes, key=lambda h: h.stability + (h.food + h.cooked_food) / 100 + h.fire / 40)
                local = self.near_agents(s.x, s.y, 22, group)
                capacity = 4 + sum(5 for b in s.buildings if b.kind in ("shelter", "cave_shelter") and not b.ruined)
                stable = s.food + s.cooked_food > len(local) * 2.6 and s.stability > 0.35 and capacity > len(local) * 0.55
                rate = 0.002 + (0.006 if stable else -0.001)
                if s.water_access:
                    rate += 0.0015
                if s.fire > 2:
                    rate += 0.001
            else:
                s = None
                rate = 0.0008 if self.season() != "Winter" else 0.0001
            if self.season() == "Winter":
                rate *= 0.35
            if chance(max(0, rate * len(females))):
                mother = random.choice(females)
                baby = Agent(group, mother.x + random.uniform(-1, 1), mother.y + random.uniform(-1, 1), 0, random.choice(["M", "F"]), home=mother.home or s)
                baby.culture = dict(mother.culture)
                for sk in SKILLS:
                    baby.skills[sk] = mother.skills[sk] * random.uniform(0.05, 0.12)
                self.agents.append(baby)
                self.metrics["births"] += 1
                self.event(f"A child was born among the {group}.")

    def agent_life_pressure(self, a):
        season = self.season()
        winter = season == "Winter"
        night = self.night()
        a.hunger += 0.05 if not winter else 0.085
        a.energy -= 0.014
        if winter:
            a.energy -= 0.04
            if a.clothed:
                a.energy += 0.025
            if a.home and (a.home.fire > 1 or a.home.cave):
                a.energy += 0.035
        if night:
            a.energy -= 0.012
            if a.home and a.home.fire > 1:
                a.energy += 0.015
        if a.hunger > 100:
            a.health -= 0.16
        if a.energy < 0:
            a.health -= 0.14
        if a.elderly:
            a.health -= 0.012

        if a.home and (a.hunger > 45 or a.energy < 35):
            self.consume_from_home(a)

        if a.health <= 0:
            self.kill_agent(a, "starvation/exposure")

    def kill_agent(self, a, reason):
        if not a.alive:
            return
        a.alive = False
        self.metrics["deaths"] += 1
        self.battle_heat[int(a.x)][int(a.y)] += 1.2
        self.event(f"{a.group} person died: {reason}.")

    def gather_plants(self, a):
        pos = self.nearest_resource(a, "plants", 22)
        if pos:
            self.move_agent(a, *pos)
            if dist((a.x, a.y), pos) < 1.2:
                gain = 0.12 + a.skills["scouting"] * 0.003
                a.hunger -= gain * 9
                a.energy += gain * 2
                a.contribution += gain
                self.resources[pos[0]][pos[1]]["plants"] = max(0, self.resources[pos[0]][pos[1]]["plants"] - 0.002)
                if a.home:
                    a.home.food += gain * 0.6
        else:
            self.wander(a)

    def gather_wood(self, a):
        pos = self.nearest_resource(a, "wood", 24)
        if pos:
            self.move_agent(a, *pos)
            if dist((a.x, a.y), pos) < 1.2:
                gain = 0.07 * (2.1 if a.tool == "axe" else 1) * (1 + a.skills["woodcutting"] * 0.015)
                if a.home:
                    a.home.wood += gain
                a.contribution += gain
                self.learn(a, "woodcutting", 0.05)
        else:
            self.wander(a)

    def gather_stone(self, a):
        pos = self.nearest_resource(a, "stone", 26)
        if pos:
            self.move_agent(a, *pos)
            if dist((a.x, a.y), pos) < 1.2:
                gain = 0.05 * (2.1 if a.tool == "pickaxe" else 1) * (1 + a.skills["mining"] * 0.015)
                if a.home:
                    a.home.stone += gain
                a.contribution += gain
                self.learn(a, "mining", 0.05)
        else:
            self.wander(a)

    def gather_clay(self, a):
        pos = self.nearest_resource(a, "clay", 30)
        if pos:
            self.move_agent(a, *pos)
            if dist((a.x, a.y), pos) < 1.2:
                gain = 0.06 * (2.0 if a.tool == "pickaxe" else 1) * (1 + a.skills["pottery"] * 0.01)
                if a.home:
                    a.home.clay += gain
                a.contribution += gain
                self.learn(a, "pottery", 0.04)
        else:
            self.wander(a)

    def fish(self, a):
        pos = self.nearest_fishing_tile(a)
        if pos:
            self.move_agent(a, *pos, 0.073)
            if dist((a.x, a.y), pos) < 1.4:
                gain = 0.13 * (1 + a.skills["fishing"] * 0.018)
                if a.tool in ("fishing_spear", "net"):
                    gain *= 2.0
                if self.season() == "Winter":
                    gain *= 0.55
                if self.night():
                    gain *= 0.75
                a.hunger -= gain * 10
                if a.home:
                    a.home.food += gain
                self.learn(a, "fishing", 0.06)
                a.contribution += gain
        else:
            self.gather_plants(a)

    def hunt(self, a):
        prey = [an for an in self.animals if an.alive and not an.predator and not an.domesticated]
        if not prey:
            self.gather_plants(a)
            return
        target = min(prey, key=lambda an: dist((a.x, a.y), (an.x, an.y)))
        self.move_agent(a, target.x, target.y, 0.085)
        if dist((a.x, a.y), (target.x, target.y)) < 1.3:
            power = 0.28 + a.skills["hunting"] * 0.01 + a.skills["fighting"] * 0.004
            if a.weapon == "club":
                power += 0.16
            if a.weapon == "spear":
                power += 0.28
            if a.weapon == "bow":
                power += 0.42
            if chance(power):
                target.alive = False
                food = {"rabbit": 3, "deer": 8, "goat": 6, "cow": 12, "horse": 10}.get(target.species, 4)
                hides = {"rabbit": 1, "deer": 2, "goat": 2, "cow": 4, "horse": 3}.get(target.species, 1)
                if a.home:
                    a.home.food += food
                    a.home.hides += hides
                a.hunger -= food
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
        self.move_agent(a, s.x + random.uniform(-4, 4), s.y + random.uniform(-4, 4), 0.07)
        if dist((a.x, a.y), (s.x, s.y)) < 6:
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
        self.move_agent(a, s.x + random.uniform(-5, 5), s.y + random.uniform(-5, 5), 0.07)
        if dist((a.x, a.y), (s.x, s.y)) < 6 and s.fire > 0.8:
            s.clay -= 0.12
            if chance(0.05 + a.skills["pottery"] * 0.004):
                s.pottery += 1
                self.metrics["pottery"] += 1
                self.event(f"{s.name} produced pottery vessels.")
            self.learn(a, "pottery", 0.08)

    def craft(self, a):
        if not a.home:
            self.wander(a)
            return
        s = a.home
        self.move_agent(a, s.x + random.uniform(-4, 4), s.y + random.uniform(-4, 4), 0.07)
        if dist((a.x, a.y), (s.x, s.y)) > 6:
            return
        made = False
        if s.wood >= 2 and s.stone >= 1 and sum(s.tools.values()) < max(2, len(self.near_agents(s.x, s.y, 20, s.group)) // 3):
            tool = random.choice(["axe", "pickaxe", "fishing_spear", "net", "cooking_pot"])
            s.wood -= 2
            s.stone -= 1
            s.tools[tool] += 1
            self.metrics["tools"] += 1
            made = True
        elif s.wood >= 2 and s.stone >= 0.4 and sum(s.weapons.values()) < max(2, len(self.near_agents(s.x, s.y, 20, s.group)) // 3):
            weapon = random.choice(["club", "spear", "bow"])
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

    def build(self, a):
        if not a.home:
            self.wander(a)
            return
        s = a.home
        self.move_agent(a, s.x + random.uniform(-6, 6), s.y + random.uniform(-6, 6), 0.07)
        self.learn(a, "building", 0.03)
        a.contribution += 0.02

    def tame_or_keep_animals(self, a):
        if not a.home:
            self.wander(a)
            return
        species = "horse" if a.role == "horse_tamer" else random.choice(["goat", "cow"])
        candidates = [an for an in self.animals if an.alive and an.species == species and not an.domesticated]
        if not candidates:
            self.wander(a)
            return
        target = min(candidates, key=lambda an: dist((a.x, a.y), (an.x, an.y)))
        if dist((a.x, a.y), (target.x, target.y)) > 35:
            self.wander(a)
            return
        self.move_agent(a, target.x, target.y, 0.082)
        if dist((a.x, a.y), (target.x, target.y)) < 1.4:
            p = 0.06 + a.skills["animal_handling"] * 0.006
            if species == "horse":
                p += a.skills["horse_riding"] * 0.003
            if chance(p):
                target.domesticated = True
                target.owner = a.group
                if species == "horse":
                    a.home.horses += 1
                    if not a.mounted and chance(0.4):
                        a.mounted = True
                    self.metrics["horses"] += 1
                    self.event(f"{a.group} tamed a wild horse.")
                else:
                    a.home.livestock += 1
                    self.metrics["livestock"] += 1
                    self.event(f"{a.group} captured livestock.")
            self.learn(a, "animal_handling", 0.08)
            self.learn(a, "horse_riding", 0.04 if species == "horse" else 0.01)

    def farm(self, a):
        if not a.home:
            self.gather_plants(a)
            return
        s = a.home
        self.move_agent(a, s.x + random.uniform(-7, 7), s.y + random.uniform(-7, 7), 0.07)
        if dist((a.x, a.y), (s.x, s.y)) < 8 and self.season() != "Winter":
            farms = sum(1 for b in s.buildings if b.kind == "farm" and not b.ruined)
            gain = 0.025 * farms * (1 + a.skills["farming"] * 0.018)
            s.food += gain
            self.learn(a, "farming", 0.055)
            a.contribution += gain

    def teach(self, a):
        if not a.home:
            self.wander(a)
            return
        s = a.home
        self.move_agent(a, s.x + random.uniform(-5, 5), s.y + random.uniform(-5, 5), 0.065)
        kids = [k for k in self.near_agents(s.x, s.y, 14, s.group) if not k.adult]
        if kids:
            for k in kids[:5]:
                for sk in ("teaching", "farming", "crafting", "fighting", "fishing", "leadership"):
                    k.skills[sk] += 0.01 * (1 + a.skills["teaching"] * 0.02)
                k.energy += 0.004
            s.knowledge += 0.01
            self.metrics["teachers"] += 1 if chance(0.006) else 0
            self.learn(a, "teaching", 0.06)

    def trade(self, a):
        if not a.home:
            self.wander(a)
            return
        choices = [s for s in self.settlements if not s.ruined and not s.abandoned and s.group != a.group and s.group != BANDIT]
        if not choices:
            self.wander(a)
            return
        target = min(choices, key=lambda s: dist((a.x, a.y), (s.x, s.y)))
        self.move_agent(a, target.x, target.y, 0.08)
        if dist((a.x, a.y), (target.x, target.y)) < 2.2:
            src = a.home
            if src.food > 4:
                amount = min(src.food * 0.07, 8)
                src.food -= amount
                target.food += amount * 0.85
            if target.wood > 4:
                amount = min(target.wood * 0.04, 5)
                target.wood -= amount
                src.wood += amount
            if src.pottery > 1 and target.pottery < src.pottery:
                src.pottery -= 1
                target.pottery += 1
            if src.horses > 2 and chance(0.05):
                src.horses -= 1
                target.horses += 1
            self.metrics["trades"] += 1
            self.learn(a, "trading", 0.12)
            self.event(f"Trade connected {src.name} and {target.name}.")

    def raid(self, a):
        target = self.nearest_settlement(a, enemy=True)
        if not target:
            self.hunt(a)
            return
        self.move_agent(a, target.x, target.y, 0.095)
        if dist((a.x, a.y), (target.x, target.y)) < 2.8:
            attackers = self.near_agents(a.x, a.y, 7, a.group)
            defenders = self.near_agents(target.x, target.y, 9, target.group)
            atk = sum(1 + x.skills["fighting"] * 0.03 + (0.25 if x.weapon else 0) + (0.25 if x.mounted else 0) for x in attackers)
            dfn = sum(1 + x.skills["fighting"] * 0.03 + (0.25 if x.weapon else 0) for x in defenders) * (1 + target.defense)
            self.metrics["fights"] += 1
            self.battle_heat[target.x][target.y] += 2
            if chance(atk / max(1, atk + dfn)):
                steal_food = min(target.food + target.cooked_food, random.uniform(4, 16))
                if target.cooked_food >= steal_food:
                    target.cooked_food -= steal_food
                else:
                    target.food = max(0, target.food - steal_food)
                    target.cooked_food = 0
                if a.home:
                    a.home.food += steal_food
                    a.home.wood += min(target.wood, random.uniform(1, 6))
                    if target.horses > 0 and chance(0.2):
                        target.horses -= 1
                        a.home.horses += 1
                    if target.livestock > 0 and chance(0.25):
                        target.livestock -= 1
                        a.home.livestock += 1
                self.metrics["raids"] += 1
                a.combat += 1
                self.learn(a, "fighting", 0.18)
                self.event(f"{a.group} raided {target.name}.")
                if chance(0.12):
                    b = random.choice(target.buildings) if target.buildings else None
                    if b:
                        b.burned = True
                        b.ruined = True
                        self.burn_heat[b.x][b.y] = 3
            else:
                a.health -= random.uniform(10, 28)
                self.learn(a, "fighting", 0.08)
                if a.health <= 0:
                    self.kill_agent(a, "failed raid")

    def guard_or_train(self, a):
        if not a.home:
            self.wander(a)
            return
        s = a.home
        self.move_agent(a, s.x + random.uniform(-8, 8), s.y + random.uniform(-8, 8), 0.075)
        self.learn(a, "fighting", 0.025)
        predators = [p for p in self.animals if p.alive and p.predator and dist((a.x, a.y), (p.x, p.y)) < 5]
        enemies = [e for e in self.living() if e.group != a.group and e.group == BANDIT and dist((a.x, a.y), (e.x, e.y)) < 5]
        if predators:
            self.fight_predator(a, predators[0])
        elif enemies:
            self.fight_agent(a, enemies[0])

    def scout(self, a):
        self.learn(a, "scouting", 0.04)
        if a.home and chance(0.015):
            self.move_agent(a, a.home.x + random.uniform(-35, 35), a.home.y + random.uniform(-35, 35), 0.11)
        else:
            self.wander(a)

    def leader_work(self, a):
        if not a.home:
            self.wander(a)
            return
        s = a.home
        self.move_agent(a, s.x + random.uniform(-5, 5), s.y + random.uniform(-5, 5), 0.07)
        s.stability += 0.0015 * (1 + a.skills["leadership"] * 0.02)
        self.learn(a, "leadership", 0.04)
        a.influence += 0.015

    def quartermaster_work(self, a):
        if not a.home:
            self.wander(a)
            return
        s = a.home
        self.move_agent(a, s.x + random.uniform(-4, 4), s.y + random.uniform(-4, 4), 0.065)
        pop = max(1, len(self.near_agents(s.x, s.y, 20, s.group)))
        s.winter_risk = clamp((pop * 3 - (s.food + s.cooked_food)) / max(1, pop * 3) + (0.5 if s.fire < 2 else 0), 0, 3)
        self.learn(a, "leadership", 0.03)
        self.learn(a, "trading", 0.02)

    def general_work(self, a):
        self.guard_or_train(a)
        if a.home:
            a.home.defense += 0.0007 * (1 + a.skills["fighting"] * 0.01)

    def issue_items(self, a):
        if not a.home:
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
        if not a.mounted and a.role in ("scout", "trader", "raider", "general") and s.horses > 0 and a.skills["horse_riding"] > 1:
            if chance(0.03):
                a.mounted = True

    def agent_logic(self):
        self.assign_roles()
        for a in list(self.agents):
            if not a.alive:
                continue
            self.agent_life_pressure(a)
            if not a.alive:
                continue
            self.issue_items(a)

            if not a.adult:
                self.child_logic(a)
                continue

            if a.hunger > 55 or a.energy < 25:
                if a.home and self.consume_from_home(a):
                    continue
                if a.home and a.home.water_access and chance(0.45):
                    self.fish(a)
                elif chance(0.5):
                    self.gather_plants(a)
                else:
                    self.hunt(a)
                continue

            role = a.role
            if role == "leader":
                self.leader_work(a)
            elif role == "quartermaster":
                self.quartermaster_work(a)
            elif role == "general":
                self.general_work(a)
            elif role == "teacher":
                self.teach(a)
            elif role == "farmer":
                self.farm(a)
            elif role == "fisher":
                self.fish(a)
            elif role == "hunter":
                self.hunt(a)
            elif role == "cook":
                self.cook(a)
            elif role == "potter":
                self.pottery_work(a)
            elif role == "woodcutter":
                self.gather_wood(a)
            elif role == "miner":
                self.gather_stone(a)
            elif role == "clay_gatherer":
                self.gather_clay(a)
            elif role == "builder":
                self.build(a)
            elif role == "crafter":
                self.craft(a)
            elif role in ("guard", "trainee"):
                self.guard_or_train(a)
            elif role == "trader":
                self.trade(a)
            elif role == "scout":
                self.scout(a)
            elif role in ("horse_tamer", "livestock_keeper"):
                self.tame_or_keep_animals(a)
            elif role == "raider":
                if chance(0.62):
                    self.raid(a)
                else:
                    self.hunt(a)
            elif role == "migrant":
                self.migrate_or_settle(a)
            else:
                self.gather_plants(a)

    def child_logic(self, a):
        if a.home:
            self.move_agent(a, a.home.x + random.uniform(-5, 5), a.home.y + random.uniform(-5, 5), 0.06)
            teachers = [t for t in self.near_agents(a.home.x, a.home.y, 12, a.group) if t.role == "teacher"]
            if teachers:
                t = teachers[0]
                for sk in SKILLS:
                    a.skills[sk] += 0.002 * (1 + t.skills["teaching"] * 0.03)
                a.energy += 0.002
            if a.home.cooked_food + a.home.food > 0:
                a.hunger -= 0.025
        else:
            adults = [x for x in self.group_agents(a.group) if x.adult]
            if adults:
                nearest = min(adults, key=lambda x: dist((a.x, a.y), (x.x, x.y)))
                self.move_agent(a, nearest.x, nearest.y, 0.065)

    def migrate_or_settle(self, a):
        homes = [s for s in self.settlements if s.group == a.group and not s.ruined and not s.abandoned]
        if homes and chance(0.6):
            s = min(homes, key=lambda h: dist((a.x, a.y), (h.x, h.y)))
            self.move_agent(a, s.x, s.y, 0.08)
            if dist((a.x, a.y), (s.x, s.y)) < 4:
                a.home = s
        else:
            self.wander(a)

    def wander(self, a):
        if a.target is None or dist((a.x, a.y), a.target) < 1.4 or chance(0.008):
            bias = 18 if a.group == FREE else 12
            if self.season() == "Winter":
                caves = self.caves
                if caves and chance(0.25):
                    a.target = random.choice(caves)
                    return
            a.target = (
                clamp(a.x + random.uniform(-bias, bias), 1, WORLD_W - 2),
                clamp(a.y + random.uniform(-bias, bias), 1, WORLD_H - 2),
            )
        self.move_agent(a, a.target[0], a.target[1], 0.065)

    def fight_predator(self, a, p):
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
        if chance(power):
            p.alive = False
            a.combat += 1
            self.learn(a, "fighting", 0.14)
            if a.home:
                a.home.food += 8 if p.species == "bear" else 4
                a.home.hides += 3 if p.species == "bear" else 1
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
        if chance(pa / max(0.1, pa + pb)):
            b.health -= random.uniform(18, 42)
            self.learn(a, "fighting", 0.12)
            if b.health <= 0:
                self.kill_agent(b, "combat")
        else:
            a.health -= random.uniform(18, 42)
            self.learn(b, "fighting", 0.12)
            if a.health <= 0:
                self.kill_agent(a, "combat")

    def animal_logic(self):
        for an in self.animals:
            if not an.alive:
                continue
            if an.domesticated:
                homes = [s for s in self.settlements if s.group == an.owner and not s.ruined and not s.abandoned]
                if homes:
                    s = min(homes, key=lambda h: dist((an.x, an.y), (h.x, h.y)))
                    self.move_animal(an, s.x + random.uniform(-6, 6), s.y + random.uniform(-6, 6), 0.045)
                continue

            if an.predator:
                targets = [a for a in self.living() if (not a.home or dist((a.x, a.y), (a.home.x, a.home.y)) > 9)]
                livestock = [x for x in self.animals if x.alive and x.domesticated and dist((an.x, an.y), (x.x, x.y)) < 18]
                if livestock:
                    t = min(livestock, key=lambda x: dist((an.x, an.y), (x.x, x.y)))
                    self.move_animal(an, t.x, t.y, 0.075 if an.species == "wolf" else 0.055)
                    if dist((an.x, an.y), (t.x, t.y)) < 1.2 and chance(0.12 if not self.night() else 0.2):
                        t.alive = False
                        self.event(f"A {an.species} killed domesticated {t.species}.")
                elif targets:
                    t = min(targets, key=lambda a: dist((an.x, an.y), (a.x, a.y)))
                    if dist((an.x, an.y), (t.x, t.y)) < (15 if self.night() else 10):
                        self.move_animal(an, t.x, t.y, 0.075 if an.species == "wolf" else 0.055)
                        if dist((an.x, an.y), (t.x, t.y)) < 1.15 and chance(0.08 if an.species == "wolf" else 0.13):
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
                    parent = random.choice(living)
                    if chance(0.25):
                        self.animals.append(Animal(species, parent.x + random.uniform(-2, 2), parent.y + random.uniform(-2, 2), domesticated=parent.domesticated, owner=parent.owner))

    def animal_wander(self, an):
        if not hasattr(an, "target") or dist((an.x, an.y), an.target) < 1 or chance(0.015):
            an.target = (
                clamp(an.x + random.uniform(-10, 10), 1, WORLD_W - 2),
                clamp(an.y + random.uniform(-10, 10), 1, WORLD_H - 2),
            )
        self.move_animal(an, an.target[0], an.target[1], 0.04 if an.species != "bear" else 0.032)

    def update(self):
        if self.paused:
            return
        for _ in range(SPEEDS[self.speed]):
            self.update_time()
            self.agent_logic()
            self.animal_logic()
            self.settlement_logic()
            self.reproduce()
            self.fragmentation_and_migration()

    def world_to_screen(self, x, y):
        return (x * TILE - self.camera_x) * self.zoom, (y * TILE - self.camera_y) * self.zoom

    def draw_tile(self, x, y, color):
        z = self.zoom
        sx = (x * TILE - self.camera_x) * z
        sy = (y * TILE - self.camera_y) * z
        size = max(1, int(TILE * z) + 1)
        if sx > VIEW_W or sy > VIEW_H or sx + size < 0 or sy + size < 0:
            return
        pygame.draw.rect(screen, color, (sx, sy, size, size))

    def tile_color(self, x, y):
        base = self.tiles[x][y]
        if self.burn_heat[x][y] > 1:
            return BURNED
        if self.battle_heat[x][y] > 1:
            return BATTLE
        if self.old_farm[x][y] > 0.7 and base not in (WATER,):
            return (112, 91, 54)
        if self.road_heat[x][y] > 2.1 and base != WATER:
            return ROAD
        if self.road_heat[x][y] > 0.9 and base != WATER:
            return TRAIL
        return base

    def draw(self):
        screen.fill(BLACK)
        min_x = max(0, int(self.camera_x / TILE) - 2)
        max_x = min(WORLD_W, int((self.camera_x + VIEW_W / self.zoom) / TILE) + 3)
        min_y = max(0, int(self.camera_y / TILE) - 2)
        max_y = min(WORLD_H, int((self.camera_y + VIEW_H / self.zoom) / TILE) + 3)

        for x in range(min_x, max_x):
            for y in range(min_y, max_y):
                self.draw_tile(x, y, self.tile_color(x, y))

        for cx, cy in self.caves:
            sx, sy = self.world_to_screen(cx, cy)
            r = max(3, int(5 * self.zoom))
            pygame.draw.circle(screen, CAVE, (int(sx), int(sy)), r)
            pygame.draw.circle(screen, BLACK, (int(sx), int(sy)), max(2, int(2 * self.zoom)))

        for b in self.buildings:
            self.draw_building(b)

        for s in self.settlements:
            if not s.ruined and not s.abandoned:
                self.draw_settlement_label(s)

        for an in self.animals:
            if an.alive:
                self.draw_animal(an)

        for a in self.agents:
            if a.alive:
                self.draw_agent(a)

        if self.night():
            overlay = pygame.Surface((VIEW_W, VIEW_H), pygame.SRCALPHA)
            overlay.fill((0, 0, 28, 72))
            screen.blit(overlay, (0, 0))
            for s in self.settlements:
                if not s.ruined and s.fire > 1:
                    sx, sy = self.world_to_screen(s.x, s.y)
                    pygame.draw.circle(screen, (255, 154, 64), (int(sx), int(sy)), max(8, int(18 * self.zoom)), 2)

        self.draw_panel()
        pygame.display.flip()

    def draw_building(self, b):
        sx, sy = self.world_to_screen(b.x + 0.05, b.y + 0.05)
        z = self.zoom
        w = max(4, int(TILE * z * 0.85))
        color = {
            "shelter": (122, 82, 48),
            "cave_shelter": (82, 76, 70),
            "storage": (153, 117, 64),
            "cave_storage": (95, 89, 78),
            "farm": FARM,
            "pen": (151, 132, 82),
            "guardpost": (78, 74, 70),
            "campfire": (232, 99, 40),
            "hearth": (238, 116, 48),
            "dock": (105, 75, 47),
        }.get(b.kind, (120, 120, 120))
        if b.ruined:
            color = RUIN
        if b.burned:
            color = BURNED
        pygame.draw.rect(screen, color, (sx, sy, w, w))
        if b.kind == "farm":
            for i in range(3):
                pygame.draw.line(screen, (86, 66, 34), (sx + 2, sy + 3 + i * 4 * z), (sx + w - 2, sy + 3 + i * 4 * z), max(1, int(z)))
        elif b.kind in ("campfire", "hearth"):
            pygame.draw.circle(screen, (255, 190, 70), (int(sx + w / 2), int(sy + w / 2)), max(2, int(w / 3)))
        elif b.kind == "guardpost":
            pygame.draw.line(screen, BLACK, (sx, sy), (sx + w, sy + w), max(1, int(z)))
            pygame.draw.line(screen, BLACK, (sx + w, sy), (sx, sy + w), max(1, int(z)))

    def draw_settlement_label(self, s):
        sx, sy = self.world_to_screen(s.x, s.y)
        local = len(self.near_agents(s.x, s.y, 20, s.group))
        if -80 < sx < VIEW_W and -20 < sy < VIEW_H:
            text = small.render(f"{s.name} [{local}]", True, WHITE)
            screen.blit(text, (sx + 5, sy - 16))

    def draw_agent(self, a):
        sx, sy = self.world_to_screen(a.x, a.y)
        if sx < -20 or sx > VIEW_W + 20 or sy < -20 or sy > VIEW_H + 20:
            return
        z = self.zoom
        r = max(2, int((3 if a.adult else 2) * z))
        color = GROUP_COLORS[a.group]
        if a.clothed:
            color = tuple(min(255, c + 35) for c in color)
        if a.mounted:
            pygame.draw.ellipse(screen, (112, 72, 43), (sx - r * 2, sy + r * 0.4, r * 4, r * 1.8))
        pygame.draw.circle(screen, color, (int(sx), int(sy)), r)
        if a.title == "leader":
            pygame.draw.circle(screen, WHITE, (int(sx), int(sy - r - 3)), max(1, int(2 * z)))
        elif a.title == "quartermaster":
            pygame.draw.rect(screen, WHITE, (sx - 2 * z, sy - r - 4 * z, 4 * z, 3 * z))
        elif a.title == "general":
            pygame.draw.polygon(screen, WHITE, [(sx, sy - r - 5 * z), (sx - 3 * z, sy - r), (sx + 3 * z, sy - r)])
        elif a.title == "teacher":
            pygame.draw.circle(screen, (140, 255, 190), (int(sx), int(sy - r - 3)), max(1, int(2 * z)))
        if a.weapon:
            pygame.draw.line(screen, BLACK, (sx + r, sy), (sx + r + 5 * z, sy - 5 * z), max(1, int(z)))
        if not a.adult:
            pygame.draw.circle(screen, (250, 245, 210), (int(sx), int(sy)), max(1, r // 2))

    def draw_animal(self, an):
        sx, sy = self.world_to_screen(an.x, an.y)
        if sx < -20 or sx > VIEW_W + 20 or sy < -20 or sy > VIEW_H + 20:
            return
        z = self.zoom
        base = {"rabbit": 2, "deer": 4, "goat": 4, "cow": 5, "horse": 5, "wolf": 4, "bear": 6}[an.species]
        r = max(2, int(base * z))
        color = ANIMAL_COLORS[an.species]
        pygame.draw.ellipse(screen, color, (sx - r, sy - r * 0.65, r * 2, r * 1.3))
        if an.domesticated:
            pygame.draw.circle(screen, (245, 230, 100), (int(sx), int(sy - r)), max(1, int(1.6 * z)))
        if an.predator:
            pygame.draw.circle(screen, (230, 40, 40), (int(sx + r * 0.4), int(sy - r * 0.2)), max(1, int(z)))

    def draw_panel(self):
        pygame.draw.rect(screen, PANEL, (VIEW_W, 0, PANEL_W, SCREEN_H))
        pygame.draw.line(screen, PANEL_LINE, (VIEW_W, 0), (VIEW_W, SCREEN_H), 2)

        x = VIEW_W + 12
        y = 10
        living = self.living()
        pop = {g: len([a for a in living if a.group == g]) for g in GROUPS}
        livestock = len([a for a in self.animals if a.alive and a.domesticated and a.species in ("goat", "cow")])
        horses = len([a for a in self.animals if a.alive and (a.species == "horse") and a.domesticated])
        predators = len([a for a in self.animals if a.alive and a.predator])
        farms = sum(1 for b in self.buildings if b.kind == "farm" and not b.ruined)
        roads = sum(1 for ix in range(WORLD_W) for iy in range(WORLD_H) if self.road_heat[ix][iy] > 2.1)
        settlements = len([s for s in self.settlements if not s.ruined and not s.abandoned])
        ruins = len([s for s in self.settlements if s.ruined])
        fires = len([s for s in self.settlements if not s.ruined and s.fire > 1])
        teachers = len([a for a in living if a.role == "teacher"])
        trained = len([a for a in living if a.skills["fighting"] > 5])
        tools = sum(sum(s.tools.values()) for s in self.settlements)
        weapons = sum(sum(s.weapons.values()) for s in self.settlements)
        clothes = sum(s.clothes for s in self.settlements) + len([a for a in living if a.clothed])
        pottery = sum(s.pottery for s in self.settlements)

        lines = [
            "CIVILIZATION SIM",
            f"Y{self.year} {MONTHS[self.month-1]} D{self.day}",
            f"{self.season()} | {self.time_label()} | Hour {self.hour:02d}",
            f"Speed {self.speed} | {'PAUSED' if self.paused else 'RUNNING'}",
            "",
            f"Population: {len(living)}",
            f" Civilized: {pop[CIV]}",
            f" Free:      {pop[FREE]}",
            f" Bandits:   {pop[BANDIT]}",
            "",
            f"Births: {self.metrics['births']}  Deaths: {self.metrics['deaths']}",
            f"Raids: {self.metrics['raids']}  Fights: {self.metrics['fights']}",
            f"Trades: {self.metrics['trades']}  Roads: {roads}",
            "",
            f"Settlements: {settlements}  Ruins: {ruins}",
            f"Farms: {farms}  Fires: {fires}",
            f"Livestock: {livestock}  Horses: {horses}",
            f"Predators: {predators}",
            "",
            f"Tools: {tools}  Weapons: {weapons}",
            f"Clothes: {clothes}  Pottery: {pottery}",
            f"Teachers: {teachers}  Trained Fighters: {trained}",
            "",
            "CONTROLS",
            "SPACE pause | R reset | ESC quit",
            "WASD/arrows move | Q/E zoom",
            "1/2/3 speed",
            "",
            "LIVE HISTORY",
        ]

        for line in lines:
            f = big if line in ("CIVILIZATION SIM", "LIVE HISTORY") else font
            color = (235, 220, 160) if line in ("CIVILIZATION SIM", "LIVE HISTORY") else WHITE
            screen.blit(f.render(line, True, color), (x, y))
            y += 21 if f == big else 18

        for e in list(self.events)[:17]:
            wrapped = e[:43]
            screen.blit(small.render(wrapped, True, (220, 220, 210)), (x, y))
            y += 16

    def handle_input(self):
        keys = pygame.key.get_pressed()
        move = 12 / self.zoom
        if keys[pygame.K_w] or keys[pygame.K_UP]:
            self.camera_y -= move
        if keys[pygame.K_s] or keys[pygame.K_DOWN]:
            self.camera_y += move
        if keys[pygame.K_a] or keys[pygame.K_LEFT]:
            self.camera_x -= move
        if keys[pygame.K_d] or keys[pygame.K_RIGHT]:
            self.camera_x += move
        self.camera_x = clamp(self.camera_x, 0, max(0, WORLD_W * TILE - VIEW_W / self.zoom))
        self.camera_y = clamp(self.camera_y, 0, max(0, WORLD_H * TILE - VIEW_H / self.zoom))


def main():
    world = World()
    while True:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                sys.exit()
            if event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    pygame.quit()
                    sys.exit()
                if event.key == pygame.K_SPACE:
                    world.paused = not world.paused
                if event.key == pygame.K_r:
                    world.reset()
                if event.key == pygame.K_1:
                    world.speed = 1
                if event.key == pygame.K_2:
                    world.speed = 2
                if event.key == pygame.K_3:
                    world.speed = 3
                if event.key == pygame.K_q:
                    world.zoom = clamp(world.zoom * 0.88, 0.45, 2.5)
                if event.key == pygame.K_e:
                    world.zoom = clamp(world.zoom * 1.14, 0.45, 2.5)

        world.handle_input()
        world.update()
        world.draw()
        clock.tick(FPS)


if __name__ == "__main__":
    main()