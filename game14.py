# -*- coding: utf-8 -*-
"""地牢回响 v13 · 精工版"""
import sys, math, random, array
import pygame

pygame.mixer.pre_init(22050, -16, 1, 512)
pygame.init()

LOGICAL_W, LOGICAL_H = 960, 640
TILE = 40
COLS, ROWS = LOGICAL_W // TILE, LOGICAL_H // TILE
W, H = LOGICAL_W, LOGICAL_H
FPS = 60
TAU = math.pi * 2.0

window = pygame.display.set_mode((W, H), pygame.RESIZABLE)
pygame.display.set_caption("地牢回响 v13")
clock = pygame.time.Clock()
game_surface = pygame.Surface((W, H))

# 调色板
C_BG = (10, 8, 16); C_FLOOR_A = (52, 46, 68); C_FLOOR_B = (36, 32, 48)
C_WALL = (82, 72, 108); C_WALL_HI = (118, 104, 150); C_WALL_LO = (44, 38, 62)
C_HP = (224, 64, 74); C_MP = (72, 132, 232); C_XP = (242, 200, 72); C_GOLD = (255, 205, 60)

ELEMENTS = {
    "fire": {"name": "火", "color": (255, 120, 50), "glow": (255, 180, 80), "desc": "燃烧3秒"},
    "ice": {"name": "冰", "color": (120, 200, 255), "glow": (180, 230, 255), "desc": "减速40% 2秒"},
    "shock": {"name": "雷", "color": (200, 180, 255), "glow": (255, 220, 100), "desc": "麻痹2秒"},
    "dark": {"name": "暗", "color": (200, 80, 180), "glow": (255, 120, 200), "desc": "受伤+15% 4秒"},
}

SKILL_UNLOCK = {"fire": 3, "nova": 5, "blast": 8, "ult": 12}
SKILL_INFO = {
    "fire": {"name": "火球术", "key": "Q", "mp": 15},
    "nova": {"name": "冰霜新星", "key": "E", "mp": 25},
    "blast": {"name": "环形震爆", "key": "R", "mp": 25},
    "ult": {"name": "闪电风暴", "key": "G", "mp": 40},
}

WEAPONS = {
    "sword": dict(name="长剑", dmg_mul=1.0, spd_mul=1.0, reach_mul=1.0, crit_bonus=0.0,
                  charge="arc", color=(200, 206, 226), desc="均衡之刃", element=None),
    "dagger": dict(name="匕首", dmg_mul=0.8, spd_mul=1.4, reach_mul=0.8, crit_bonus=0.2,
                   charge="dash", color=(180, 180, 220), desc="极速突刺", element=None),
    "staff": dict(name="法杖", dmg_mul=1.2, spd_mul=0.7, reach_mul=1.1, crit_bonus=0.05,
                  charge="magic", color=(200, 150, 255), desc="雷元素法杖", element="shock"),
}

GEM_CONFIG = {
    "red": {"name": "红宝石", "color": (255, 80, 80), "desc": "HP+8", "apply": "hp"},
    "blue": {"name": "蓝宝石", "color": (80, 150, 255), "desc": "MP+5", "apply": "mp"},
    "green": {"name": "绿宝石", "color": (100, 255, 120), "desc": "攻击+1", "apply": "dmg"},
    "purple": {"name": "紫宝石", "color": (200, 100, 255), "desc": "暴击+2%", "apply": "crit"},
}

def clamp(v, a, b): return a if v < a else (b if v > b else v)
def lerp(a, b, t): return a + (b - a) * t
def lerp_color(c1, c2, t):
    return (int(lerp(c1[0], c2[0], t)), int(lerp(c1[1], c2[1], t)), int(lerp(c1[2], c2[2], t)))
def darken(c, f): return (int(c[0] * f), int(c[1] * f), int(c[2] * f))
def lighten(c, f): return (min(255, int(c[0] + (255-c[0])*f)), min(255, int(c[1] + (255-c[1])*f)), min(255, int(c[2] + (255-c[2])*f)))
def dist(ax, ay, bx, by): return math.hypot(ax - bx, ay - by)
def ang_diff(a, b):
    d = (a - b) % TAU
    return d - TAU if d > math.pi else d

_font_cache = {}
def get_font(size, bold=False):
    key = (size, bold)
    if key in _font_cache: return _font_cache[key]
    chosen = None
    for name in ("microsoftyahei", "msyh", "simhei", "dengxian", "notosanscjksc",
                 "notosanscjk", "notosanssc", "wenquanyimicrohei", "pingfangsc",
                 "heiti", "arialunicodems", "dejavusans"):
        try: path = pygame.font.match_font(name, bold=bold)
        except: path = None
        if path:
            try: chosen = pygame.font.Font(path, size); break
            except: chosen = None
    if chosen is None:
        try: chosen = pygame.font.SysFont(None, size, bold=bold)
        except: chosen = pygame.font.Font(None, size)
    _font_cache[key] = chosen
    return chosen

def draw_text(surf, text, size, color, pos, center=False, bold=False, alpha=255):
    img = get_font(size, bold).render(str(text), True, color)
    if alpha < 255: img.set_alpha(int(clamp(alpha, 0, 255)))
    x, y = pos
    if center: x -= img.get_width() // 2; y -= img.get_height() // 2
    surf.blit(img, (int(x), int(y)))
    return img

def draw_text_right(surf, text, size, color, right_x, y, bold=False, alpha=255):
    img = get_font(size, bold).render(str(text), True, color)
    if alpha < 255: img.set_alpha(int(clamp(alpha, 0, 255)))
    surf.blit(img, (int(right_x - img.get_width()), int(y)))
    return img

# ===== 音效 =====
SR = 22050
def _adsr(i, n):
    a = max(1, int(SR * 0.006)); r = max(1, int(SR * 0.035))
    if i < a: return i / a
    if i >= n - r: return max(0.0, (n - i) / r)
    return 1.0
def synth_tone(freq, dur, wave="sine", vol=0.3, freq_end=None, delay=0.0):
    n = max(1, int(SR * dur)); off = int(SR * delay)
    buf = array.array("h", [0] * (off + n)); phase = 0.0
    for i in range(n):
        t = i / (n - 1) if n > 1 else 0.0
        f = freq if freq_end is None else freq * ((freq_end / freq) ** t)
        phase += TAU * f / SR
        if wave == "sine": s = math.sin(phase)
        elif wave == "square": s = 1.0 if math.sin(phase) >= 0 else -1.0
        elif wave == "saw": s = 2.0 * ((phase / TAU) % 1.0) - 1.0
        elif wave == "tri": x = (phase / TAU) % 1.0; s = 4.0 * abs(x - 0.5) - 1.0
        else: s = math.sin(phase)
        buf[off + i] = int(max(-32767, min(32767, s * vol * _adsr(i, n) * 32767)))
    return buf
def synth_noise(dur, vol=0.25, f0=2500.0, f1=200.0, delay=0.0):
    n = max(1, int(SR * dur)); off = int(SR * delay)
    buf = array.array("h", [0] * (off + n)); y = 0.0
    for i in range(n):
        t = i / (n - 1) if n > 1 else 0.0
        fc = f0 * ((f1 / f0) ** t); alpha = min(1.0, TAU * fc / SR)
        x = random.uniform(-1.0, 1.0); y += alpha * (x - y)
        buf[off + i] = int(max(-32767, min(32767, y * vol * _adsr(i, n) * 32767)))
    return buf
def mix(*bufs):
    n = max(len(b) for b in bufs); out = array.array("h", [0] * n)
    for b in bufs:
        for i, v in enumerate(b):
            s = out[i] + v; out[i] = max(-32767, min(32767, s))
    return out

class Audio:
    def __init__(self):
        self.ok = False; self.sounds = {}; self.volume = 0.7
        try:
            if pygame.mixer.get_init() is None: pygame.mixer.init(22050, -16, 1, 512)
            if pygame.mixer.get_init() is None: return
            self.ok = True; self._build()
        except: self.ok = False
    def _snd(self, buf):
        try: return pygame.mixer.Sound(buffer=buf.tobytes())
        except: return None
    def _build(self):
        S = {}
        S["swing"] = self._snd(synth_noise(0.08, 0.22, 3000, 600))
        S["hit"] = self._snd(mix(synth_noise(0.07, 0.25, 1200, 250), synth_tone(340, 0.07, "square", 0.12, 130)))
        S["crit"] = self._snd(mix(synth_noise(0.10, 0.28, 1800, 400), synth_tone(560, 0.12, "saw", 0.16, 180)))
        S["hurt"] = self._snd(mix(synth_tone(250, 0.20, "saw", 0.20, 90), synth_noise(0.10, 0.12, 800, 200)))
        S["fire"] = self._snd(mix(synth_noise(0.28, 0.20, 1800, 300), synth_tone(620, 0.26, "sine", 0.10, 200)))
        S["ice"] = self._snd(mix(synth_tone(1300, 0.30, "sine", 0.14, 2400), synth_tone(1700, 0.26, "tri", 0.08, 2800, 0.03)))
        S["blast"] = self._snd(mix(synth_noise(0.20, 0.30, 2000, 200), synth_tone(220, 0.25, "saw", 0.18, 60)))
        S["lightning"] = self._snd(mix(synth_noise(0.30, 0.35, 3000, 400), synth_tone(80, 0.35, "saw", 0.20, 40)))
        S["dash"] = self._snd(synth_noise(0.14, 0.16, 900, 3200))
        S["coin"] = self._snd(mix(synth_tone(1180, 0.05, "square", 0.10, 1500), synth_tone(1560, 0.08, "square", 0.09, 1900, 0.05)))
        S["level"] = self._snd(mix(synth_tone(523, 0.10, "sine", 0.16), synth_tone(659, 0.10, "sine", 0.16, None, 0.10),
                                    synth_tone(784, 0.10, "sine", 0.16, None, 0.20), synth_tone(1046, 0.28, "sine", 0.18, None, 0.30)))
        S["unlock"] = self._snd(mix(synth_tone(440, 0.15, "sine", 0.20), synth_tone(660, 0.15, "sine", 0.20, None, 0.12),
                                     synth_tone(880, 0.30, "sine", 0.22, None, 0.24)))
        S["die"] = self._snd(mix(synth_tone(420, 0.45, "saw", 0.20, 70), synth_noise(0.28, 0.14, 900, 200)))
        S["portal"] = self._snd(mix(synth_tone(300, 0.34, "sine", 0.14, 900), synth_tone(460, 0.34, "tri", 0.09, 1300, 0.05)))
        S["buy"] = self._snd(synth_tone(900, 0.08, "square", 0.14, 1300))
        S["error"] = self._snd(synth_tone(200, 0.12, "square", 0.14, 140))
        S["boss"] = self._snd(mix(synth_tone(110, 0.60, "saw", 0.20, 55), synth_tone(165, 0.60, "saw", 0.12, 80, 0.05)))
        S["bosshit"] = self._snd(mix(synth_noise(0.14, 0.28, 600, 120), synth_tone(170, 0.16, "square", 0.18, 70)))
        S["charge"] = self._snd(synth_tone(180, 0.5, "saw", 0.10, 480))
        S["explode"] = self._snd(mix(synth_noise(0.35, 0.30, 2000, 150), synth_tone(120, 0.30, "saw", 0.18, 40)))
        S["block"] = self._snd(mix(synth_noise(0.08, 0.25, 800, 300), synth_tone(140, 0.12, "square", 0.14, 80)))
        S["perfect"] = self._snd(mix(synth_tone(880, 0.15, "sine", 0.16, 1320), synth_tone(1320, 0.20, "tri", 0.12, 1760, 0.08)))
        S["heal"] = self._snd(mix(synth_tone(523, 0.14, "sine", 0.16, 660), synth_tone(784, 0.24, "sine", 0.14, 1046, 0.10)))
        S["gem"] = self._snd(mix(synth_tone(880, 0.1, "sine", 0.16), synth_tone(1320, 0.15, "tri", 0.14, None, 0.05),
                                 synth_tone(1760, 0.25, "sine", 0.16, None, 0.12)))
        S["pickup"] = self._snd(synth_tone(1200, 0.08, "square", 0.12, 1600))
        S["element"] = self._snd(mix(synth_tone(330, 0.20, "tri", 0.14, 660), synth_tone(880, 0.25, "sine", 0.12, 1320, 0.10)))
        S["demonic"] = self._snd(mix(synth_tone(80, 0.40, "saw", 0.20, 40), synth_tone(120, 0.40, "saw", 0.15, 60, 0.1),
                                     synth_noise(0.30, 0.15, 500, 100)))
        self.sounds = {k: v for k, v in S.items() if v is not None}
    def play(self, name):
        if not self.ok: return
        s = self.sounds.get(name)
        if s:
            try: s.set_volume(self.volume); s.play()
            except: pass

# ===== 光照 =====
_dark_cache = {}; _warm_cache = {}
def _make_dark(radius):
    size = radius * 2; surf = pygame.Surface((size, size), pygame.SRCALPHA); surf.fill((0, 0, 0, 255))
    for i in range(radius, 0, -1):
        t = i / radius; a = int(255 * (t ** 1.5))
        pygame.draw.circle(surf, (0, 0, 0, a), (radius, radius), i)
    return surf
def _make_warm(radius):
    size = radius * 2; surf = pygame.Surface((size, size)); surf.fill((0, 0, 0))
    for i in range(radius, 0, -1):
        t = i / radius; k = (1.0 - t) ** 2
        pygame.draw.circle(surf, (int(90 * k), int(45 * k), int(12 * k)), (radius, radius), i)
    return surf
def dark_light(radius):
    r = max(40, (int(radius) // 40) * 40)
    tex = _dark_cache.get(r)
    if tex is None:
        if len(_dark_cache) > 12: _dark_cache.clear()
        tex = _make_dark(r); _dark_cache[r] = tex
    return tex
def warm_light(radius):
    r = max(40, (int(radius) // 40) * 40)
    tex = _warm_cache.get(r)
    if tex is None:
        if len(_warm_cache) > 12: _warm_cache.clear()
        tex = _make_warm(r); _warm_cache[r] = tex
    return tex

# ===== 地图 =====
def gen_grid():
    g = [[0] * COLS for _ in range(ROWS)]
    for x in range(COLS): g[0][x] = 1; g[ROWS - 1][x] = 1
    for y in range(ROWS): g[y][0] = 1; g[y][COLS - 1] = 1
    for _ in range(random.randint(4, 9)):
        cx = random.randint(2, COLS - 4); cy = random.randint(2, ROWS - 4)
        w = random.choice((1, 2)); h = random.choice((1, 2))
        for dy in range(h):
            for dx in range(w):
                nx = cx + dx; ny = cy + dy
                if 0 < nx < COLS - 1 and 0 < ny < ROWS - 1: g[ny][nx] = 1
    for y in range(ROWS - 6, ROWS - 1):
        for x in range(COLS // 2 - 3, COLS // 2 + 4):
            if 0 < x < COLS - 1: g[y][x] = 0
    for y in range(1, 5):
        for x in range(COLS // 2 - 3, COLS // 2 + 4):
            if 0 < x < COLS - 1: g[y][x] = 0
    return g
def is_wall(grid, px, py):
    cx = int(px // TILE); cy = int(py // TILE)
    if cx < 0 or cy < 0 or cx >= COLS or cy >= ROWS: return True
    return grid[cy][cx] == 1
def circle_free(grid, x, y, r):
    if is_wall(grid, x, y): return False
    for i in range(8):
        a = i * math.pi / 4
        if is_wall(grid, x + math.cos(a) * r, y + math.sin(a) * r): return False
    return True
def try_move(obj, dx, dy, grid):
    if circle_free(grid, obj.x + dx, obj.y, obj.r): obj.x += dx
    if circle_free(grid, obj.x, obj.y + dy, obj.r): obj.y += dy
def find_spawn(grid, ax, ay, min_d):
    for _ in range(400):
        cx = random.randint(2, COLS - 3); cy = random.randint(2, ROWS - 3)
        if grid[cy][cx]: continue
        px = (cx + 0.5) * TILE; py = (cy + 0.5) * TILE
        if dist(px, py, ax, ay) < min_d: continue
        if not circle_free(grid, px, py, 16): continue
        return px, py
    return (COLS // 2) * TILE, (ROWS // 2) * TILE

# ===== 敌人表 =====
ENEMY_STATS = {
    "slime":  dict(hp=42, speed=58, dmg=9, r=15, color=(110, 220, 140), atk_cd=1.2, reach=38, ranged=False, xp=12, gold=7, pattern="swing"),
    "goblin": dict(hp=54, speed=128, dmg=12, r=14, color=(205, 120, 90), atk_cd=1.0, reach=44, ranged=False, xp=15, gold=9, pattern="lunge"),
    "archer": dict(hp=45, speed=88, dmg=10, r=14, color=(182, 200, 110), atk_cd=1.6, reach=340, ranged=True, xp=18, gold=12, pattern="single"),
    "mage":   dict(hp=52, speed=76, dmg=15, r=15, color=(160, 130, 240), atk_cd=2.0, reach=310, ranged=True, xp=22, gold=14, pattern="spread"),
    "brute":  dict(hp=145, speed=68, dmg=20, r=21, color=(222, 92, 92), atk_cd=1.5, reach=56, ranged=False, xp=32, gold=20, pattern="heavy"),
    "bat":    dict(hp=28, speed=165, dmg=7, r=12, color=(180, 140, 200), atk_cd=0.8, reach=34, ranged=False, xp=10, gold=5, flyer=True, pattern="dive"),
    "bomber": dict(hp=52, speed=92, dmg=24, r=16, color=(255, 170, 70), atk_cd=2.8, reach=95, ranged=False, xp=18, gold=12, pattern="bomber"),
    "shield": dict(hp=90, speed=70, dmg=14, r=18, color=(180, 180, 200), atk_cd=1.4, reach=50, ranged=False, xp=28, gold=18, pattern="shield"),
    "ghost":  dict(hp=38, speed=100, dmg=11, r=14, color=(150, 220, 220), atk_cd=1.1, reach=36, ranged=False, xp=20, gold=13, flyer=True, pattern="swing"),
    "demonling": dict(hp=75, speed=110, dmg=16, r=16, color=(200, 60, 100), atk_cd=1.4, reach=46, ranged=False, xp=30, gold=20, pattern="swing"),
}

RELICS = {
    "magnet": dict(name="聚宝磁石", desc="金币吸附翻倍", color=(200, 180, 255), rarity="common"),
    "gambler": dict(name="赌徒之骰", desc="金币+75%", color=(255, 215, 90), rarity="common"),
    "swift": dict(name="疾风之靴", desc="闪避CD-25%", color=(150, 240, 150), rarity="common"),
    "iron_will": dict(name="钢铁意志", desc="受伤减免+8%", color=(160, 160, 180), rarity="common"),
    "frostbite": dict(name="霜咬", desc="攻击20%冻结", color=(140, 200, 255), rarity="common"),
    "thorns": dict(name="荆棘甲", desc="反弹40%伤害", color=(180, 140, 90), rarity="common"),
    "guardian": dict(name="守护者", desc="格挡消耗-30%", color=(200, 220, 255), rarity="common"),
    "echo": dict(name="战斗回响", desc="三段连击冲波", color=(255, 220, 120), rarity="rare"),
    "chain": dict(name="连锁闪电", desc="命中20%弹射", color=(180, 200, 255), rarity="rare"),
    "flame_aura": dict(name="烈焰之环", desc="每秒灼烧", color=(255, 140, 60), rarity="rare"),
    "soul_harvest": dict(name="灵魂收割", desc="击杀回血1.5%", color=(180, 80, 120), rarity="rare"),
    "shadow_step": dict(name="暗影步", desc="闪避后+30%伤害", color=(120, 100, 200), rarity="rare"),
    "overload": dict(name="超载", desc="蓄力+25%范围", color=(255, 200, 80), rarity="rare"),
    "bulwark": dict(name="堡垒", desc="格挡眩晕+0.3s", color=(220, 200, 150), rarity="rare"),
    "mana_well": dict(name="魔力之泉", desc="回蓝+30%", color=(120, 160, 255), rarity="rare"),
    "thunder_lord": dict(name="雷霆之主", desc="大招CD-25%", color=(160, 200, 255), rarity="rare"),
    "bloodthirst": dict(name="血渴", desc="攻击15%暴击", color=(200, 60, 80), rarity="legendary"),
    "arcanist": dict(name="奥术精通", desc="火球+20%伤害", color=(200, 120, 255), rarity="legendary"),
    "phoenix": dict(name="不死鸟", desc="死亡复活", color=(255, 100, 60), rarity="legendary"),
    "titan": dict(name="泰坦之心", desc="HP+40+回复", color=(255, 80, 80), rarity="legendary"),
    "execute": dict(name="处决者", desc="低血伤害翻倍", color=(255, 60, 60), rarity="legendary"),
}
RARITY_COLOR = {"common": (180, 180, 200), "rare": (100, 180, 255), "legendary": (255, 180, 60)}
RARITY_NAME = {"common": "普通", "rare": "稀有", "legendary": "传说"}

ELITE_AFFIXES = [("shield", "护盾", (140, 200, 255)), ("berserk", "狂暴", (255, 80, 80)),
                 ("split", "分裂", (140, 240, 140)), ("thorns", "反伤", (200, 140, 80)),
                 ("summoner", "召唤", (160, 130, 240)), ("giant", "巨化", (255, 160, 80)),
                 ("regen", "自愈", (140, 255, 180))]

FLOOR_UNLOCK = {
    1: ["slime", "goblin", "bat"], 2: ["slime", "goblin", "bat", "archer"],
    3: ["slime", "goblin", "bat", "archer", "mage", "ghost"],
    4: ["slime", "goblin", "bat", "archer", "mage", "bomber", "shield", "ghost"],
    5: ["goblin", "bat", "archer", "mage", "bomber", "brute", "shield", "demonling"],
}

UPGRADE_POOL = [
    ("力量爆发", "攻击力+3", "dmg", 3), ("巨人血脉", "生命上限+20", "hp", 20),
    ("秘法涌泉", "魔法上限+15", "mp", 15), ("疾风步", "移速+14", "spd", 14),
    ("锐利之刃", "暴击率+8%", "crit", 0.08), ("吸血红月", "吸血+2.5%", "leech", 0.025),
    ("迅捷施法", "CD-8%", "cdr", 0.08), ("魔力之心", "回蓝+1/s", "mpregen", 1.0),
    ("幸运之子", "金币+15%", "gold", 0.15), ("坚韧意志", "受伤减免+4%", "armor", 0.04),
    ("坚守", "格挡消耗-20%", "block_eff", 0.2), ("铁壁", "完美格挡窗口+0.1s", "block_window", 0.1),
    ("雷霆专精", "大招CD-20%", "ult_cdr", 0.2), ("震爆强化", "震爆伤害+30%", "blast_up", 0.3),
    ("元素亲和", "10%概率附加元素", "element_affinity", 0.1),
    ("炎爆普攻", "普攻附加爆炸", "mech_blast", 0), ("穿透火球", "火球穿透+1", "mech_pierce", 0),
    ("永冻冰场", "冻结延长", "mech_icefield", 0), ("燃烧轨迹", "冲刺灼烧", "mech_fire_trail", 0),
    ("回旋斩", "三段连击刃风", "mech_whirl", 0), ("反制", "格挡后必暴击", "mech_counter", 0),
    ("狂战士", "攻击+40% 生命-30%", "trade_berserk", 0),
    ("玻璃大炮", "暴击+30% 受伤+45%", "trade_glass", 0),
    ("献祭", "CD-35% 魔法-40%", "trade_sacrifice", 0),
]

def roll_upgrades(player, floor, n=3):
    pool = [("up", up) for up in UPGRADE_POOL]
    for rid, rel in RELICS.items():
        if rid in player.relics: continue
        r = rel.get("rarity", "common")
        if r == "rare" and floor < 2: continue
        if r == "legendary" and floor < 4: continue
        w = {"common": 1.0, "rare": 0.55, "legendary": 0.25}.get(r, 1.0)
        pool.append(("relic", (rid, rel, w)))
    weights = [1.0 if k == "up" else d[2] for k, d in pool]
    total = sum(weights); picks = []
    for _ in range(min(n, len(pool))):
        if total <= 0: break
        r = random.uniform(0, total); acc = 0
        for i, w in enumerate(weights):
            acc += w
            if r <= acc:
                picks.append(pool.pop(i)); weights.pop(i); total -= w; break
    return picks

def apply_upgrade(player, choice, game=None):
    kind, data = choice
    if kind == "relic":
        rid, rel, _ = data
        player.relics[rid] = True
        if game: game.flash_msg("获得遗物【%s】" % rel["name"])
        return
    _, _, key, val = data
    if key == "dmg": player.bonus_dmg += val
    elif key == "hp": player.max_hp += val; player.hp = min(player.max_hp, player.hp + val)
    elif key == "mp": player.max_mp += val; player.mp = player.max_mp
    elif key == "spd": player.speed += val
    elif key == "crit": player.crit_bonus = min(0.55, player.crit_bonus + val)
    elif key == "leech": player.lifesteal = min(0.15, player.lifesteal + val)
    elif key == "cdr": player.cd_reduction = min(0.4, player.cd_reduction + val)
    elif key == "gold": player.gold_bonus += val
    elif key == "armor": player.armor = min(0.5, player.armor + val)
    elif key == "mpregen": player.mp_regen += val
    elif key == "block_eff": player.block_eff = min(0.6, player.block_eff + val)
    elif key == "block_window": player.block_window = min(0.6, player.block_window + val)
    elif key == "ult_cdr": player.ult_cdr = min(0.5, player.ult_cdr + val)
    elif key == "blast_up": player.blast_bonus += val
    elif key == "element_affinity": player.element_affinity += val
    elif key == "mech_blast": player.mech_blast += 1
    elif key == "mech_pierce": player.mech_pierce += 1
    elif key == "mech_icefield": player.mech_icefield += 1
    elif key == "mech_fire_trail": player.mech_fire_trail += 1
    elif key == "mech_whirl": player.mech_whirl += 1
    elif key == "mech_counter": player.mech_counter += 1
    elif key == "trade_berserk":
        player.trade_dmg_mul *= 1.4; player.max_hp = max(20, int(player.max_hp * 0.7))
        player.hp = min(player.hp, player.max_hp)
    elif key == "trade_glass":
        player.crit_bonus = min(0.55, player.crit_bonus + 0.30); player.trade_hp_mul *= 1.45
    elif key == "trade_sacrifice":
        player.cd_reduction = min(0.4, player.cd_reduction + 0.35)
        player.max_mp = max(20, int(player.max_mp * 0.6)); player.mp = min(player.mp, player.max_mp)

# ===== 元素状态 =====
class ElementState:
    def __init__(self):
        self.fire = 0.0; self.ice = 0.0; self.shock = 0.0; self.dark = 0.0
        self.tick_fire = 0.0; self.tick_shock = 0.0; self.shock_stun = 0.0
    def add(self, element, duration):
        if element == "fire": self.fire = max(self.fire, duration)
        elif element == "ice": self.ice = max(self.ice, duration)
        elif element == "shock": self.shock = max(self.shock, duration)
        elif element == "dark": self.dark = max(self.dark, duration)
    def update(self, dt, target, game):
        stun = False
        if self.fire > 0:
            self.fire -= dt; self.tick_fire -= dt
            if self.tick_fire <= 0:
                self.tick_fire = 0.5
                target.hp -= 3
                if hasattr(target, 'hp_bar_timer'): target.hp_bar_timer = 3.0
                game.add_damage_text(target.x, target.y - 20, "-3", False, (255, 120, 50), 14)
                if target.hp <= 0 and hasattr(target, 'die'): target.die(game)
        if self.ice > 0: self.ice -= dt
        if self.shock > 0:
            self.shock -= dt; self.tick_shock -= dt
            if self.tick_shock <= 0: self.tick_shock = 0.6; self.shock_stun = 0.15
        if self.shock_stun > 0: self.shock_stun -= dt; stun = True
        if self.dark > 0: self.dark -= dt
        return stun
    def speed_mult(self): return 0.6 if self.ice > 0 else 1.0
    def damage_mult(self): return 1.15 if self.dark > 0 else 1.0
    def active_elements(self):
        result = []
        if self.fire > 0: result.append("fire")
        if self.ice > 0: result.append("ice")
        if self.shock > 0: result.append("shock")
        if self.dark > 0: result.append("dark")
        return result
    def draw_aura(self, surf, x, y, r):
        t = pygame.time.get_ticks() / 1000.0
        for el in self.active_elements():
            cfg = ELEMENTS[el]; col = cfg["color"]
            pulse = 0.5 + 0.5 * math.sin(t * 6 + hash(el) % 10)
            glow_surf = pygame.Surface((r * 4, r * 4), pygame.SRCALPHA)
            for i in range(r * 2, 0, -1):
                a = int(50 * (i / (r * 2)) ** 2 * pulse)
                pygame.draw.circle(glow_surf, (col[0], col[1], col[2], a), (r * 2, r * 2), i)
            surf.blit(glow_surf, (int(x - r * 2), int(y - r * 2)))

# ===== 特效 =====
class Particle:
    __slots__ = ("x", "y", "vx", "vy", "life", "max_life", "color", "size", "grav")
    def __init__(self, x, y, vx, vy, life, color, size, grav=0.0):
        self.x = x; self.y = y; self.vx = vx; self.vy = vy
        self.life = life; self.max_life = life; self.color = color; self.size = size; self.grav = grav
    def update(self, dt):
        self.x += self.vx * dt; self.y += self.vy * dt
        self.vy += self.grav * dt; self.vx *= 0.97; self.vy *= 0.97; self.life -= dt
        return self.life > 0
    def draw(self, surf):
        a = clamp(self.life / self.max_life, 0, 1)
        r = max(1, int(self.size * (0.4 + 0.6 * a)))
        pygame.draw.circle(surf, self.color, (int(self.x), int(self.y)), r)

class FloatText:
    __slots__ = ("x", "y", "text", "color", "size", "life", "max_life", "vy")
    def __init__(self, x, y, text, color, size=16, vy=-52.0):
        self.x = x; self.y = y; self.text = str(text); self.color = color; self.size = size
        self.life = 0.9; self.max_life = 0.9; self.vy = vy
    def update(self, dt):
        self.y += self.vy * dt; self.vy *= 0.94; self.life -= dt
        return self.life > 0
    def draw(self, surf):
        a = clamp(self.life / self.max_life, 0, 1)
        img = get_font(self.size, True).render(self.text, True, self.color)
        img.set_alpha(int(255 * a))
        shadow = get_font(self.size, True).render(self.text, True, (0, 0, 0))
        shadow.set_alpha(int(180 * a))
        surf.blit(shadow, (int(self.x - img.get_width() / 2) + 1, int(self.y - img.get_height() / 2) + 1))
        surf.blit(img, (int(self.x - img.get_width() / 2), int(self.y - img.get_height() / 2)))

class Slash:
    __slots__ = ("x", "y", "ang", "reach", "arc", "combo", "life", "max_life", "element")
    def __init__(self, x, y, ang, reach, arc, combo, element=None):
        self.x = x; self.y = y; self.ang = ang; self.reach = reach; self.arc = arc; self.combo = combo
        self.element = element
        self.life = 0.18 if combo < 4 else 0.30; self.max_life = self.life
    def update(self, dt): self.life -= dt; return self.life > 0
    def draw(self, surf):
        a = clamp(self.life / self.max_life, 0, 1)
        rr = int(self.reach) + 10
        tmp = pygame.Surface((rr * 2, rr * 2), pygame.SRCALPHA)
        pts = []
        for i in range(17):
            ang = self.ang - self.arc / 2 + self.arc * i / 16
            r2 = self.reach * (0.72 + 0.28 * a)
            pts.append((rr + math.cos(ang) * r2, rr + math.sin(ang) * r2))
        pts.append((rr, rr))
        if self.element: base = ELEMENTS[self.element]["color"]
        else: base = (255, 200, 90) if self.combo >= 4 else ((255, 150, 90) if self.combo >= 3 else (255, 236, 160))
        pygame.draw.polygon(tmp, (base[0], base[1], base[2], int(110 * a)), pts)
        pygame.draw.polygon(tmp, (255, 255, 255, int(180 * a)), pts, 2)
        surf.blit(tmp, (int(self.x - rr), int(self.y - rr)))

class Shockwave:
    __slots__ = ("x", "y", "r", "max_r", "color", "life", "max_life")
    def __init__(self, x, y, max_r, color, life=0.5):
        self.x = x; self.y = y; self.r = 10.0; self.max_r = max_r
        self.color = color; self.life = life; self.max_life = life
    def update(self, dt):
        self.life -= dt
        t = 1.0 - self.life / self.max_life
        self.r = self.max_r * (1.0 - (1.0 - t) ** 2)
        return self.life > 0
    def draw(self, surf):
        a = clamp(self.life / self.max_life, 0, 1); R = int(self.r)
        if R < 2: return
        tmp = pygame.Surface((R * 2 + 8, R * 2 + 8), pygame.SRCALPHA)
        pygame.draw.circle(tmp, (self.color[0], self.color[1], self.color[2], int(180 * a)), (R + 4, R + 4), R, max(1, int(6 * a) + 1))
        pygame.draw.circle(tmp, (255, 255, 255, int(90 * a)), (R + 4, R + 4), max(1, int(R * 0.72)), max(1, int(3 * a) + 1))
        surf.blit(tmp, (int(self.x - R - 4), int(self.y - R - 4)))

class LightningBolt:
    def __init__(self, x, y):
        self.x = x; self.y = y
        self.life = 0.5; self.max_life = 0.5
        self.segments = [(random.uniform(-8, 8), random.uniform(-200, 100)) for _ in range(8)]
    def update(self, dt): self.life -= dt; return self.life > 0
    def draw(self, surf):
        a = clamp(self.life / self.max_life, 0, 1)
        if a < 0.2: return
        cx = int(self.x); cy = int(self.y); top_y = cy - 400
        pts = [(cx + random.uniform(-5, 5), top_y)]
        for i, (ox, oy) in enumerate(self.segments):
            pts.append((cx + ox, top_y + 400 * (i + 1) / 9))
        pts.append((cx, cy))
        pygame.draw.lines(surf, (200, 220, 255), False, pts, 6)
        pygame.draw.lines(surf, (255, 255, 255), False, pts, 3)

class FireArea:
    def __init__(self, x, y, r, life, dmg):
        self.x = x; self.y = y; self.r = r
        self.life = life; self.max_life = life; self.dmg = dmg; self.tick = 0.0
    def update(self, dt, game):
        self.life -= dt; self.tick -= dt
        if self.tick <= 0:
            self.tick = 0.4
            for e in game.room.enemies:
                if not e.dead and dist(e.x, e.y, self.x, self.y) < self.r:
                    e.hurt(self.dmg, game, self.x, self.y, 0)
                    e.elements.add("fire", 1.5)
        return self.life > 0
    def draw(self, surf):
        a = clamp(self.life / self.max_life, 0, 1)
        tmp = pygame.Surface((int(self.r * 2), int(self.r * 2)), pygame.SRCALPHA)
        pygame.draw.circle(tmp, (255, 140, 50, int(100 * a)), (int(self.r), int(self.r)), int(self.r))
        surf.blit(tmp, (int(self.x - self.r), int(self.y - self.r)))

class BloodOrb:
    def __init__(self, x, y, hp):
        self.x = x; self.y = y; self.hp = hp; self.max_hp = hp
        self.life = 6.0; self.alive = True; self.r = 16; self.spin = random.uniform(0, TAU)
    def hurt(self, dmg, game):
        if not self.alive: return
        self.hp -= dmg
        if self.hp <= 0:
            self.alive = False
            game.burst(self.x, self.y, (255, 100, 120), 20)
            game.flash_msg("血珠被击碎！")
    def update(self, dt, game):
        self.spin += dt * 8; self.life -= dt
        if self.life <= 0: self.alive = False
    def draw(self, surf):
        if not self.alive: return
        pulse = 0.6 + 0.4 * math.sin(self.spin)
        pygame.draw.circle(surf, (255, 80, 120), (int(self.x), int(self.y)), int(10 + 3 * pulse))
        pygame.draw.circle(surf, (255, 220, 220), (int(self.x), int(self.y)), int(5 + 1.5 * pulse))

class Projectile:
    __slots__ = ("x", "y", "vx", "vy", "dmg", "friendly", "color", "r", "life",
                 "trail", "dead", "age", "pierce", "bounces", "aoe_bonus",
                 "leave_fire", "shrapnel", "element")
    def __init__(self, x, y, vx, vy, dmg, friendly, color, r, life, trail=False, element=None):
        self.x = x; self.y = y; self.vx = vx; self.vy = vy; self.dmg = dmg
        self.friendly = friendly; self.color = color; self.r = r; self.life = life
        self.trail = trail; self.dead = False; self.age = 0.0
        self.pierce = 0; self.bounces = 0
        self.aoe_bonus = 1.0; self.leave_fire = False; self.shrapnel = False
        self.element = element
    def update(self, dt, game):
        self.age += dt; self.life -= dt
        self.x += self.vx * dt; self.y += self.vy * dt
        if self.trail and random.random() < 0.4: game.spawn_trail(self.x, self.y, self.color)
        if self.life <= 0: self.dead = True; return
        if self.friendly:
            for orb in game.blood_orbs:
                if orb.alive and dist(self.x, self.y, orb.x, orb.y) < self.r + orb.r:
                    orb.hurt(self.dmg, game); self.dead = True; return
        for b in game.room.barrels:
            if not b.dead and dist(self.x, self.y, b.x, b.y) < self.r + b.r:
                b.hurt(self.dmg, game); self.dead = True; return
        if is_wall(game.room.grid, self.x, self.y):
            if self.bounces > 0:
                self.bounces -= 1
                if is_wall(game.room.grid, self.x - self.vx * dt, self.y): self.vx = -self.vx
                if is_wall(game.room.grid, self.x, self.y - self.vy * dt): self.vy = -self.vy
                self.x += self.vx * dt * 2; self.y += self.vy * dt * 2; return
            self.dead = True; game.burst(self.x, self.y, self.color, 7); return
        if self.friendly:
            for e in game.room.enemies:
                if e.dead: continue
                if dist(self.x, self.y, e.x, e.y) < self.r + e.r:
                    e.hurt(self.dmg, game, self.x, self.y, 150.0)
                    if self.element: e.elements.add(self.element, 2.5)
                    game.add_damage_text(e.x, e.y - e.r - 10, int(self.dmg), False, (255, 170, 80))
                    game.burst(self.x, self.y, self.color, 10)
                    if self.leave_fire: game.fire_areas.append(FireArea(self.x, self.y, 55, 3.0, self.dmg * 0.3))
                    if self.shrapnel:
                        for i in range(6):
                            a = i * TAU / 6 + random.uniform(-0.2, 0.2)
                            game.projectiles.append(Projectile(self.x, self.y, math.cos(a) * 280, math.sin(a) * 280,
                                self.dmg * 0.4, True, (255, 140, 50), 5, 1.2, element="fire"))
                    if self.aoe_bonus > 1.0:
                        r_aoe = 55 * self.aoe_bonus
                        game.shockwaves.append(Shockwave(self.x, self.y, r_aoe, (255, 180, 80), 0.22))
                        for o in game.room.enemies:
                            if o.dead or o is e: continue
                            if dist(o.x, o.y, self.x, self.y) < r_aoe:
                                o.hurt(self.dmg * 0.4, game, self.x, self.y, r_aoe)
                    if self.pierce > 0: self.pierce -= 1; continue
                    self.dead = True; return
        else:
            p = game.player
            if p.alive and dist(self.x, self.y, p.x, p.y) < self.r + p.r:
                p.hurt(self.dmg, game, self.x - self.vx * 0.1, self.y - self.vy * 0.1)
                if self.element: p.elements.add(self.element, 2.0)
                self.dead = True
    def draw(self, surf):
        R = int(self.r * 2.6)
        if R < 2: return
        pygame.draw.circle(surf, darken(self.color, 0.35), (int(self.x), int(self.y)), R)
        pygame.draw.circle(surf, self.color, (int(self.x), int(self.y)), max(1, int(R * 0.72)))
        pygame.draw.circle(surf, (255, 255, 255), (int(self.x), int(self.y)), max(1, int(R * 0.36)))

class Coin:
    __slots__ = ("x", "y", "value", "vx", "vy", "life", "spin")
    def __init__(self, x, y, value):
        self.x = x; self.y = y; self.value = value
        self.vx = random.uniform(-110, 110); self.vy = random.uniform(-180, -60)
        self.life = 1.3; self.spin = random.uniform(0, TAU)
    def update(self, dt, game):
        self.life -= dt; self.spin += dt * 10
        p = game.player
        mr = 220 if p.relics.get("magnet") else 100
        if dist(self.x, self.y, p.x, p.y) < mr:
            dx = p.x - self.x; dy = p.y - self.y; d = math.hypot(dx, dy) or 1.0
            self.vx += dx / d * 1400 * dt; self.vy += dy / d * 1400 * dt
        self.x += self.vx * dt; self.y += self.vy * dt
        self.vx *= 0.93; self.vy *= 0.93
        if self.life <= 0 or dist(self.x, self.y, p.x, p.y) < 18:
            bonus = 1.75 if p.relics.get("gambler") else 1.0
            p.gold += int(round(self.value * (1.0 + p.gold_bonus) * bonus))
            return False
        return True
    def draw(self, surf):
        s = 5 + abs(math.sin(self.spin)) * 3; w = int(s); h = 7
        pygame.draw.ellipse(surf, C_GOLD, (int(self.x - w), int(self.y - h), w * 2, h * 2))
        pygame.draw.ellipse(surf, (255, 255, 200), (int(self.x - w), int(self.y - h), w * 2, h * 2), 1)

class Potion:
    def __init__(self, x, y, kind):
        self.x = x; self.y = y; self.kind = kind
        self.vx = random.uniform(-90, 90)
        self.life = 30.0; self.phase = random.uniform(0, TAU); self.picked = False
        self.z = 20.0; self.vz = random.uniform(80, 140)
        self.grounded = False; self.base_y = y
    def update(self, dt, game):
        if self.picked: return False
        self.life -= dt; self.phase += dt * 3
        if not self.grounded:
            self.vz -= 380 * dt; self.z += self.vz * dt
            self.x += self.vx * dt
            if is_wall(game.room.grid, self.x, self.base_y):
                self.x -= self.vx * dt; self.vx = -self.vx * 0.5
            if self.z <= 0:
                self.z = 0
                if abs(self.vz) < 60: self.grounded = True; self.vz = 0
                else: self.vz = -self.vz * 0.45
        else: self.z = 0
        return self.life > 0
    def draw(self, surf):
        x = int(self.x); y = int(self.base_y - self.z)
        shadow_a = max(30, 100 - int(self.z * 3))
        shadow_s = max(10, 18 - int(self.z * 0.4))
        shadow = pygame.Surface((shadow_s, shadow_s // 2), pygame.SRCALPHA)
        pygame.draw.ellipse(shadow, (0, 0, 0, shadow_a), (0, 0, shadow_s, shadow_s // 2))
        surf.blit(shadow, (x - shadow_s // 2, int(self.base_y) + 6))
        pulse = 0.7 + 0.3 * math.sin(self.phase)
        if self.kind == "health": col, dark_col, liquid = (255, 100, 100), (200, 50, 50), (255, 180, 180)
        else: col, dark_col, liquid = (100, 150, 255), (50, 100, 200), (180, 210, 255)
        glow = pygame.Surface((48, 48), pygame.SRCALPHA)
        for i in range(24, 0, -1):
            a = int(60 * (i / 24) ** 2 * pulse)
            pygame.draw.circle(glow, (*col, a), (24, 24), i)
        surf.blit(glow, (x - 24, y - 24))
        pygame.draw.rect(surf, dark_col, (x - 7, y - 5, 14, 16), border_radius=3)
        pygame.draw.rect(surf, col, (x - 6, y - 4, 12, 14), border_radius=3)
        pygame.draw.rect(surf, (120, 80, 60), (x - 4, y - 10, 8, 6))
        pygame.draw.ellipse(surf, liquid, (x - 5, y - 2, 10, 10))

class Gem:
    def __init__(self, x, y, kind):
        self.x = x; self.y = y; self.kind = kind
        cfg = GEM_CONFIG[kind]; self.color = cfg["color"]
        self.vx = random.uniform(-120, 120); self.vy = random.uniform(-220, -120)
        self.life = 30.0; self.spin = random.uniform(0, TAU)
    def update(self, dt, game):
        self.life -= dt; self.spin += dt * 3
        self.vy += 200 * dt
        nx = self.x + self.vx * dt; ny = self.y + self.vy * dt
        if not is_wall(game.room.grid, nx, self.y): self.x = nx
        else: self.vx = -self.vx * 0.6
        if not is_wall(game.room.grid, self.x, ny): self.y = ny
        else: self.vy = -self.vy * 0.6
        p = game.player
        if dist(self.x, self.y, p.x, p.y) < 28:
            cfg = GEM_CONFIG[self.kind]
            if cfg["apply"] == "hp": p.max_hp += 8; p.hp += 8
            elif cfg["apply"] == "mp": p.max_mp += 5; p.mp += 5
            elif cfg["apply"] == "dmg": p.bonus_dmg += 1
            elif cfg["apply"] == "crit": p.crit_bonus = min(0.55, p.crit_bonus + 0.02)
            game.flash_msg(f"★ {cfg['name']}：{cfg['desc']}")
            game.audio.play("gem"); p.gems_collected += 1
            return False
        return self.life > 0
    def draw(self, surf):
        x, y = int(self.x), int(self.y)
        pulse = 0.7 + 0.3 * math.sin(self.spin)
        glow = pygame.Surface((56, 56), pygame.SRCALPHA)
        for i in range(28, 0, -1):
            a = int(80 * (i / 28) ** 2 * pulse)
            pygame.draw.circle(glow, (*self.color, a), (28, 28), i)
        surf.blit(glow, (x - 28, y - 28))
        pts = [(x, y - 10), (x + 8, y), (x, y + 10), (x - 8, y)]
        pygame.draw.polygon(surf, self.color, pts)
        pygame.draw.polygon(surf, (255, 255, 255), pts, 1)

class Portal:
    __slots__ = ("x", "y", "r", "t")
    def __init__(self, x, y):
        self.x = x; self.y = y; self.r = 26; self.t = 0.0
    def update(self, dt): self.t += dt
    def draw(self, surf):
        puls = 0.85 + 0.15 * math.sin(self.t * 5.0)
        for i in range(4):
            rr = int((self.r - i * 6) * puls)
            if rr <= 2: continue
            pygame.draw.circle(surf, (80 + i * 30, 180 + i * 15, 255), (int(self.x), int(self.y)), rr, 3)
        pygame.draw.circle(surf, (200, 245, 255), (int(self.x), int(self.y)), max(1, int(self.r * 0.45 * puls)))

class Chest:
    def __init__(self, x, y, is_trap=None):
        self.x = x; self.y = y; self.opened = False; self.t = 0.0
        self.is_trap = random.random() < 0.25 if is_trap is None else is_trap
    def update(self, dt): self.t += dt
    def draw(self, surf):
        px, py = int(self.x), int(self.y)
        bob = math.sin(self.t * 2) * 1.5; py += int(bob)
        pygame.draw.ellipse(surf, (20, 16, 28), (px - 20, py + 12, 40, 14))
        if not self.opened:
            glow = pygame.Surface((90, 90), pygame.SRCALPHA)
            if self.is_trap: pulse = 0.5 + 0.5 * math.sin(self.t * 8); base_col = (255, 100, 100)
            else: pulse = 0.6 + 0.4 * math.sin(self.t * 4); base_col = (255, 215, 100)
            for i in range(45, 0, -1):
                a = int(60 * (i / 45) ** 2 * pulse)
                pygame.draw.circle(glow, (base_col[0], base_col[1], base_col[2], a), (45, 45), i)
            surf.blit(glow, (px - 45, py - 45))
        if self.is_trap and not self.opened: body, lid = (140, 60, 60), (180, 80, 80)
        else: body = (160, 110, 60) if not self.opened else (90, 70, 50); lid = (200, 150, 80) if not self.opened else (120, 90, 60)
        pygame.draw.rect(surf, body, (px - 18, py - 8, 36, 26))
        pygame.draw.rect(surf, (80, 50, 30), (px - 18, py - 8, 36, 26), 2)
        pygame.draw.rect(surf, lid, (px - 20, py - 18, 40, 12))
        pygame.draw.rect(surf, (80, 50, 30), (px - 20, py - 18, 40, 12), 2)
        pygame.draw.circle(surf, (255, 215, 100) if not self.opened else (100, 90, 70), (px, py - 8), 4)
        if self.is_trap and not self.opened:
            draw_text(surf, "!", 16, (255, 80, 80), (px, py - 32), center=True, bold=True)

class SpikeTrap:
    def __init__(self, x, y):
        self.x = x; self.y = y; self.cd = random.uniform(0, 1.2)
        self.active = False; self.t = 0.0; self.tick = 0.0
    def update(self, dt, game):
        self.t += dt; self.tick = max(0, self.tick - dt); self.cd -= dt
        if self.cd <= 0:
            self.active = True
            p = game.player
            if p.alive and dist(p.x, p.y, self.x, self.y) < 22: p.hurt(12, game, self.x, self.y)
            for e in game.room.enemies:
                if not e.dead and dist(e.x, e.y, self.x, self.y) < 22:
                    e.hurt(20, game, self.x, self.y, 60.0)
            self.cd = 1.2; self.tick = 0.35
    def draw(self, surf):
        cx, cy = int(self.x), int(self.y)
        base = (60, 60, 70) if not self.active else (200, 60, 60)
        pygame.draw.circle(surf, (20, 18, 26), (cx, cy), 20)
        pygame.draw.circle(surf, base, (cx, cy), 18, 2)
        for i in range(4):
            a = i * (TAU / 4); px = cx + math.cos(a) * 10; py = cy + math.sin(a) * 10
            h = 6 if self.active else 3
            pygame.draw.polygon(surf, (200, 200, 210), [(px - 3, py + 3), (px + 3, py + 3), (px, py - h)])

class Barrel:
    def __init__(self, x, y):
        self.x = x; self.y = y; self.r = 14; self.hp = 20; self.dead = False; self.flash = 0.0
    def hurt(self, dmg, game):
        if self.dead: return
        self.hp -= dmg; self.flash = 0.1
        if self.hp <= 0: self.explode(game)
    def explode(self, game):
        self.dead = True
        game.shockwaves.append(Shockwave(self.x, self.y, 100, (255, 180, 80), 0.4))
        game.shake = min(15, game.shake + 5)
        p = game.player
        if p.alive and dist(p.x, p.y, self.x, self.y) < 100: p.hurt(22, game, self.x, self.y)
        for e in game.room.enemies:
            if not e.dead and dist(e.x, e.y, self.x, self.y) < 100:
                e.hurt(40, game, self.x, self.y, 200.0); e.elements.add("fire", 3.0)
        game.burst(self.x, self.y, (255, 180, 80), 24)
    def update(self, dt): self.flash = max(0, self.flash - dt)
    def draw(self, surf):
        cx, cy = int(self.x), int(self.y)
        pygame.draw.ellipse(surf, (20, 16, 28), (cx - 12, cy + 10, 24, 10))
        col = (255, 255, 255) if self.flash > 0 else (150, 100, 60)
        pygame.draw.rect(surf, col, (cx - 11, cy - 12, 22, 26))
        pygame.draw.rect(surf, (90, 60, 40), (cx - 11, cy - 12, 22, 26), 2)

class Altar:
    def __init__(self, x, y, kind):
        self.x = x; self.y = y; self.kind = kind; self.t = 0.0; self.used = False
        self.colors = {"hp": (255, 80, 120), "gold": (255, 220, 80), "curse": (180, 60, 220)}
    def update(self, dt): self.t += dt
    def draw(self, surf):
        cx, cy = int(self.x), int(self.y)
        bob = math.sin(self.t * 2) * 2
        col = self.colors.get(self.kind, (200, 200, 200))
        if not self.used:
            glow = pygame.Surface((100, 100), pygame.SRCALPHA)
            pulse = 0.6 + 0.4 * math.sin(self.t * 3)
            for i in range(50, 0, -1):
                a = int(70 * (i / 50) ** 2 * pulse)
                pygame.draw.circle(glow, (col[0], col[1], col[2], a), (50, 50), i)
            surf.blit(glow, (cx - 50, cy - 50 + int(bob)))
        pygame.draw.ellipse(surf, (50, 40, 60), (cx - 28, cy + 10, 56, 18))
        pygame.draw.polygon(surf, (100, 90, 120), [(cx - 22, cy + 10), (cx + 22, cy + 10), (cx + 16, cy - 10), (cx - 16, cy - 10)])
        bob = int(bob)
        pygame.draw.polygon(surf, col, [(cx, cy - 40 + bob), (cx + 10, cy - 20 + bob), (cx, cy - 8 + bob), (cx - 10, cy - 20 + bob)])

class ElementAltar:
    def __init__(self, x, y, element):
        self.x = x; self.y = y; self.element = element
        self.t = random.uniform(0, TAU); self.used = False
        cfg = ELEMENTS[element]
        self.color = cfg["color"]; self.glow = cfg["glow"]
    def update(self, dt): self.t += dt
    def draw(self, surf):
        cx, cy = int(self.x), int(self.y)
        bob = math.sin(self.t * 2) * 3
        if not self.used:
            glow = pygame.Surface((120, 120), pygame.SRCALPHA)
            pulse = 0.5 + 0.5 * math.sin(self.t * 3)
            for i in range(60, 0, -1):
                a = int(80 * (i / 60) ** 2 * pulse)
                pygame.draw.circle(glow, (self.glow[0], self.glow[1], self.glow[2], a), (60, 60), i)
            surf.blit(glow, (cx - 60, cy - 60 + int(bob)))
        pygame.draw.ellipse(surf, (40, 30, 50), (cx - 30, cy + 15, 60, 16))
        pygame.draw.polygon(surf, (70, 60, 90), [(cx - 25, cy + 15), (cx + 25, cy + 15), (cx + 20, cy - 10), (cx - 20, cy - 10)])
        offset_y = int(bob)
        pts = [(cx, cy - 45 + offset_y), (cx + 14, cy - 20 + offset_y), (cx, cy + 5 + offset_y), (cx - 14, cy - 20 + offset_y)]
        pygame.draw.polygon(surf, self.color, pts)
        pygame.draw.polygon(surf, (255, 255, 255), pts, 2)
        draw_text(surf, ELEMENTS[self.element]["name"], 14, self.glow, (cx, cy + 30), center=True, bold=True)

class FateDice:
    def __init__(self, x, y):
        self.x = x; self.y = y
        self.t = 0.0; self.used = False
        self.result = None; self.result_color = (255, 255, 255)
        self.result_t = 0.0; self.roll_anim = 0.0
    def update(self, dt):
        self.t += dt; self.result_t = max(0, self.result_t - dt)
        if self.roll_anim > 0: self.roll_anim = max(0, self.roll_anim - dt)
    def draw(self, surf):
        cx, cy = int(self.x), int(self.y)
        pygame.draw.ellipse(surf, (40, 30, 50), (cx - 30, cy + 15, 60, 16))
        pygame.draw.polygon(surf, (70, 60, 90), [(cx - 25, cy + 15), (cx + 25, cy + 15), (cx + 20, cy - 10), (cx - 20, cy - 10)])
        if not self.used:
            glow = pygame.Surface((140, 140), pygame.SRCALPHA)
            pulse = 0.5 + 0.5 * math.sin(self.t * 3)
            for i in range(70, 0, -1):
                a = int(90 * (i / 70) ** 2 * pulse)
                pygame.draw.circle(glow, (255, 220, 100, a), (70, 70), i)
            surf.blit(glow, (cx - 70, cy - 70))
        dsize = 32; dy = cy - 10
        if self.roll_anim > 0: dy += int(math.sin(self.t * 30) * 6); n = random.randint(1, 6)
        elif self.used: n = 0
        else: n = 1
        pygame.draw.rect(surf, (240, 240, 240), (cx - dsize//2, dy - dsize//2, dsize, dsize), border_radius=4)
        pygame.draw.rect(surf, (60, 60, 60), (cx - dsize//2, dy - dsize//2, dsize, dsize), 2, border_radius=4)
        if n > 0:
            dots = {1: [(0, 0)], 2: [(-6, -6), (6, 6)], 3: [(-6, -6), (0, 0), (6, 6)],
                    4: [(-6, -6), (6, -6), (-6, 6), (6, 6)],
                    5: [(-6, -6), (6, -6), (0, 0), (-6, 6), (6, 6)],
                    6: [(-6, -6), (6, -6), (-6, 0), (6, 0), (-6, 6), (6, 6)]}
            for dx, dyy in dots.get(n, [(0, 0)]):
                pygame.draw.circle(surf, (20, 20, 20), (cx + dx, dy + dyy), 3)
        else:
            draw_text(surf, "已使用", 12, (150, 140, 130), (cx, dy), center=True)
        if self.result_t > 0 and self.result:
            a = int(255 * min(1.0, self.result_t))
            draw_text(surf, self.result, 18, self.result_color, (cx, cy - 55), center=True, bold=True, alpha=a)
        draw_text(surf, "命运之骰", 12, (255, 220, 100), (cx, cy + 32), center=True, bold=True)

# ===== v13 新房间：恶魔祭坛 =====
class DemonicAltar:
    """恶魔祭坛：3选1强力交易"""
    def __init__(self, x, y):
        self.x = x; self.y = y
        self.t = 0.0; self.used = False
    def update(self, dt): self.t += dt
    def draw(self, surf):
        cx, cy = int(self.x), int(self.y)
        # 恶魔火焰
        for i in range(3):
            a = self.t * 3 + i * 2.0
            fx = cx + math.sin(a) * 3
            fy = cy - 20 - i * 8 + math.sin(a * 1.5) * 4
            size = 20 - i * 5
            if size > 2:
                col = [(200, 30, 60), (255, 60, 80), (255, 150, 100)][i]
                fl = pygame.Surface((size * 2, size * 2), pygame.SRCALPHA)
                for j in range(size, 0, -1):
                    alpha = int(90 * (j / size) ** 2)
                    pygame.draw.circle(fl, (*col, alpha), (size, size), j)
                surf.blit(fl, (int(fx - size), int(fy - size)))
        # 祭坛底座
        pygame.draw.ellipse(surf, (20, 10, 20), (cx - 35, cy + 10, 70, 20))
        pygame.draw.polygon(surf, (60, 30, 50), [(cx - 30, cy + 10), (cx + 30, cy + 10), (cx + 25, cy - 15), (cx - 25, cy - 15)])
        pygame.draw.polygon(surf, (100, 40, 60), [(cx - 30, cy + 10), (cx + 30, cy + 10), (cx + 25, cy - 15), (cx - 25, cy - 15)], 2)
        # 恶魔符号
        pygame.draw.circle(surf, (180, 30, 50), (cx, cy - 3), 8)
        pygame.draw.circle(surf, (255, 100, 100), (cx, cy - 3), 8, 2)
        pygame.draw.polygon(surf, (255, 100, 100), [(cx - 8, cy - 3), (cx - 12, cy - 8), (cx - 4, cy - 5)])
        pygame.draw.polygon(surf, (255, 100, 100), [(cx + 8, cy - 3), (cx + 12, cy - 8), (cx + 4, cy - 5)])
        draw_text(surf, "恶魔祭坛", 12, (255, 120, 120), (cx, cy + 32), center=True, bold=True)

class GambleTable:
    def __init__(self, x, y, max_bets=3):
        self.x = x; self.y = y; self.t = 0.0
        self.result = None; self.result_t = 0.0
        self.bets_used = 0; self.max_bets = max_bets
    def update(self, dt):
        self.t += dt; self.result_t = max(0, self.result_t - dt)
    def can_bet(self): return self.bets_used < self.max_bets
    def draw(self, surf):
        cx, cy = int(self.x), int(self.y)
        if self.can_bet():
            pygame.draw.rect(surf, (80, 50, 30), (cx - 30, cy - 15, 60, 35))
            pygame.draw.rect(surf, (120, 80, 50), (cx - 30, cy - 20, 60, 10))
            for i in range(2):
                dx = cx - 15 + i * 30
                pygame.draw.rect(surf, (240, 240, 240), (dx - 10, cy - 10, 20, 20), border_radius=3)
                if self.t % 2 < 1: pygame.draw.circle(surf, (20, 20, 20), (dx, cy), 3)
        else:
            pygame.draw.rect(surf, (50, 40, 40), (cx - 30, cy - 15, 60, 35))
            draw_text(surf, "已耗尽", 11, (140, 120, 120), (cx, cy), center=True)
        if self.result_t > 0:
            a = clamp(self.result_t, 0, 1)
            col = (255, 220, 80) if self.result == "win" else (255, 80, 80)
            txt = "赢！" if self.result == "win" else "输！"
            draw_text(surf, txt, 24, col, (cx, cy - 60), center=True, bold=True, alpha=int(255 * a))
        for i in range(self.max_bets):
            xx = cx - 20 + i * 20
            col = (255, 220, 80) if i < self.max_bets - self.bets_used else (80, 70, 60)
            pygame.draw.circle(surf, col, (xx, cy + 30), 4)

class RestCrystal:
    def __init__(self, x, y):
        self.x = x; self.y = y; self.t = 0.0; self.used = False
    def update(self, dt): self.t += dt
    def draw(self, surf):
        cx, cy = int(self.x), int(self.y)
        bob = math.sin(self.t * 2) * 3
        col = (140, 240, 180) if not self.used else (100, 120, 110)
        if not self.used:
            glow = pygame.Surface((120, 120), pygame.SRCALPHA)
            pulse = 0.6 + 0.4 * math.sin(self.t * 3)
            for i in range(60, 0, -1):
                a = int(80 * (i / 60) ** 2 * pulse)
                pygame.draw.circle(glow, (col[0], col[1], col[2], a), (60, 60), i)
            surf.blit(glow, (cx - 60, cy - 60 + int(bob)))
        pygame.draw.ellipse(surf, (30, 50, 40), (cx - 25, cy + 15, 50, 16))
        pygame.draw.polygon(surf, col, [(cx, cy - 35 + int(bob)), (cx + 15, cy - 10 + int(bob)), (cx, cy + 15 + int(bob)), (cx - 15, cy - 10 + int(bob))])

class MirrorPedestal:
    def __init__(self, x, y):
        self.x = x; self.y = y; self.t = 0.0; self.used = False
    def update(self, dt): self.t += dt
    def draw(self, surf):
        cx, cy = int(self.x), int(self.y)
        col = (180, 160, 255) if not self.used else (90, 80, 110)
        pygame.draw.ellipse(surf, (40, 30, 50), (cx - 28, cy + 15, 56, 14))
        pygame.draw.polygon(surf, (60, 50, 80), [(cx - 20, cy + 15), (cx + 20, cy + 15), (cx + 14, cy - 10), (cx - 14, cy - 10)])
        if not self.used:
            pygame.draw.circle(surf, col, (cx, cy - 10), 22)
            pygame.draw.circle(surf, (255, 255, 255), (cx, cy - 10), 22, 2)

class Fountain:
    def __init__(self, x, y):
        self.x = x; self.y = y; self.t = 0.0; self.used = False
    def update(self, dt): self.t += dt
    def draw(self, surf):
        cx, cy = int(self.x), int(self.y)
        col = (120, 220, 255) if not self.used else (100, 100, 100)
        pygame.draw.ellipse(surf, (30, 50, 80), (cx - 40, cy + 10, 80, 26))
        pygame.draw.ellipse(surf, col, (cx - 36, cy + 12, 72, 22))

class ArenaCore:
    def __init__(self, x, y):
        self.x = x; self.y = y; self.t = 0.0; self.used = False
    def update(self, dt): self.t += dt
    def draw(self, surf):
        cx, cy = int(self.x), int(self.y)
        col = (255, 180, 120) if not self.used else (100, 80, 60)
        pygame.draw.circle(surf, (60, 40, 30), (cx, cy + 8), 24)
        pygame.draw.circle(surf, (100, 70, 50), (cx, cy + 8), 20)
        pulse = 0.6 + 0.4 * math.sin(self.t * 4)
        pygame.draw.circle(surf, col, (cx, cy - 10), int(12 * pulse))

# ===== 玩家 =====
class Player:
    def __init__(self, x, y):
        self.x = x; self.y = y; self.r = 12
        self.speed = 195.0
        self.max_hp = 100; self.hp = 100
        self.max_mp = 60; self.mp = 60.0; self.mp_regen = 3.0
        self.base_dmg = 8; self.bonus_dmg = 0
        self.level = 1; self.xp = 0; self.xp_next = 80
        self.gold = 25
        self.facing = -math.pi / 2
        self.attack_cd = 0.0; self.attack_anim = 0.0
        self.combo = 0; self.combo_timer = 0.0
        self.iframe = 0.0; self.flash = 0.0
        self.dash_cd = 0.0; self.dash_time = 0.0; self.dash_ang = 0.0
        self.cd = {"fire": 0.0, "nova": 0.0, "blast": 0.0}
        self.ult_cd = 0.0
        self.walk_phase = 0.0; self.walk_dir = 0.0; self.leg_phase = 0.0
        self.alive = True; self.kills = 0
        self.crit_bonus = 0.0; self.lifesteal = 0.0
        self.cd_reduction = 0.0; self.gold_bonus = 0.0; self.armor = 0.0
        self.perfect_dodge_used = True
        self.attack_held = False; self.attack_hold = 0.0
        self.charging = False; self.charge = 0.0; self.heavy_bonus = 0.0
        self.relics = {}
        self.mech_blast = 0; self.mech_pierce = 0; self.mech_icefield = 0
        self.mech_fire_trail = 0; self.mech_whirl = 0; self.mech_counter = 0
        self.aura_timer = 0.0; self.dmg_bonus_timer = 0.0; self.counter_timer = 0.0
        self.trade_dmg_mul = 1.0; self.trade_hp_mul = 1.0
        self.max_stamina = 100.0; self.stamina = 100.0
        self.blocking = False; self.block_start = 0.0
        self.block_eff = 0.0; self.block_window = 0.28; self.block_cd = 0.0
        self.block_stagger = 0.0
        self.perfect_used_this_block = False
        self.weapon = "sword"
        self.owned_weapons = {"sword"}
        self.unlocked_skills = set()
        self.weapon_hardlock = 0.0
        self.companion = None
        self.total_damage = 0; self.total_heal = 0; self.total_blocks = 0
        self.speed_penalty = 1.0; self.hit_shake = 0.0
        self.ult_cdr = 0.0; self.blast_bonus = 0.0; self.element_affinity = 0.0
        self.gems_collected = 0
        self.elements = ElementState()
        self.element_affinity_type = None
        self.potions = {"health": 0, "mana": 0}
        self.potion_max = 5
        self.afterimages = []
        self.afterimage_timer = 0.0
        # 动画
        self.arm_swing = 0.0
        self.hurt_shake = 0.0

    @property
    def dmg(self): return self.base_dmg + self.bonus_dmg
    @property
    def weapon_data(self): return WEAPONS.get(self.weapon, WEAPONS["sword"])
    def _cap_damage(self, raw): return min(raw, self.dmg * 3.5 + 25)

    def start_attack_hold(self):
        if not self.alive or self.dash_time > 0 or self.blocking: return
        if self.weapon_hardlock > 0 or self.attack_held: return
        self.attack_held = True; self.attack_hold = 0.0
        self.charging = False; self.charge = 0.0

    def end_attack_hold(self, game):
        if not self.attack_held: return
        if self.charging: self.release_charge(game)
        else: self.attack(game)
        self.attack_held = False; self.attack_hold = 0.0
        self.charging = False; self.charge = 0.0

    def start_block(self):
        if not self.alive or self.block_stagger > 0 or self.block_cd > 0: return
        if self.stamina < 5: return
        if self.dash_time > 0 or self.charging: return
        self.blocking = True; self.block_start = 0.0; self.perfect_used_this_block = False

    def stop_block(self):
        self.blocking = False; self.block_start = 0.0

    def _roll_element(self):
        if self.weapon_data["element"]: return self.weapon_data["element"]
        if self.element_affinity_type: return self.element_affinity_type
        if self.element_affinity > 0 and random.random() < self.element_affinity:
            return random.choice(["fire", "ice", "shock", "dark"])
        return None

    def release_charge(self, game):
        if not self.alive: return
        w = self.weapon_data
        self.attack_cd = 1.1
        overload = self.relics.get("overload", False)
        base_reach = (82 + 35 * self.charge) * w["reach_mul"]
        if overload: base_reach *= 1.25
        arc = math.pi * (0.55 + 0.35 * self.charge)
        mul = (1.2 + 0.7 * self.charge)
        if overload: mul *= 1.15
        mul *= self.trade_dmg_mul * (1.0 + self.heavy_bonus)
        self.attack_anim = 0.30
        element = self._roll_element()
        game.slashes.append(Slash(self.x, self.y, self.facing, base_reach, arc, 4, element))
        game.audio.play("crit"); game.shake = min(15, game.shake + 4 + 5 * self.charge)
        ctype = w["charge"]
        if ctype == "dash":
            self.dash_time = 0.12; self.dash_ang = self.facing
            self.iframe = max(self.iframe, 0.15)
            for e in game.room.enemies:
                if not e.dead and dist(self.x, self.y, e.x, e.y) < base_reach * 1.2:
                    dmg = self._cap_damage(self.dmg * mul)
                    e.hurt(dmg, game, self.x, self.y, 200)
                    if element: e.elements.add(element, 2.5)
                    game.add_damage_text(e.x, e.y - e.r - 12, int(dmg), False, (255, 200, 180))
                    self.total_damage += dmg
        elif ctype == "magic":
            dmg = self.dmg * mul * 1.2
            proj = Projectile(self.x + math.cos(self.facing) * 20, self.y + math.sin(self.facing) * 20,
                              math.cos(self.facing) * 420, math.sin(self.facing) * 420, dmg, True,
                              (200, 150, 255), 10, 1.6, True, element=element or "shock")
            proj.pierce = 2
            game.projectiles.append(proj)
        else:
            game.shockwaves.append(Shockwave(self.x, self.y, base_reach * 0.7, (255, 220, 120), 0.35))
            for e in game.room.enemies:
                if e.dead: continue
                d = dist(self.x, self.y, e.x, e.y)
                if d > base_reach + e.r: continue
                a = math.atan2(e.y - self.y, e.x - self.x)
                if abs(ang_diff(a, self.facing)) > arc / 2 + 0.18: continue
                dmg = self._cap_damage(self.dmg * mul)
                e.hurt(dmg, game, self.x, self.y, 240)
                if element: e.elements.add(element, 2.5)
                game.add_damage_text(e.x, e.y - e.r - 12, int(dmg), False, (255, 220, 120))
                self.total_damage += dmg
        for orb in game.blood_orbs:
            if orb.alive and dist(self.x, self.y, orb.x, orb.y) < base_reach + orb.r:
                orb.hurt(self.dmg * mul, game)

    def attack(self, game):
        if self.attack_cd > 0 or self.dash_time > 0 or not self.alive or self.blocking: return
        if self.weapon_hardlock > 0: return
        w = self.weapon_data
        if self.combo >= 3: self.combo = 1
        else: self.combo += 1
        self.combo_timer = 0.78
        if self.combo == 3: self.attack_cd = 0.48 / w["spd_mul"]; reach = 86 * w["reach_mul"]; arc = math.pi * 0.72; mul = 1.65 * w["dmg_mul"]
        elif self.combo == 2: self.attack_cd = 0.30 / w["spd_mul"]; reach = 68 * w["reach_mul"]; arc = math.pi * 0.46; mul = 1.10 * w["dmg_mul"]
        else: self.attack_cd = 0.28 / w["spd_mul"]; reach = 62 * w["reach_mul"]; arc = math.pi * 0.40; mul = 1.0 * w["dmg_mul"]
        self.attack_anim = 0.16
        element = self._roll_element()
        game.slashes.append(Slash(self.x, self.y, self.facing, reach, arc, self.combo, element))
        game.audio.play("swing")
        if self.weapon == "staff":
            dmg = self.dmg * 0.5 * w["dmg_mul"] * 2
            proj = Projectile(self.x + math.cos(self.facing) * 20, self.y + math.sin(self.facing) * 20,
                              math.cos(self.facing) * 500, math.sin(self.facing) * 500, dmg, True,
                              (200, 150, 255), 6, 1.2, True, element="shock")
            game.projectiles.append(proj)
        crit_base = self.crit_bonus + w["crit_bonus"]
        total = 0
        for e in game.room.enemies:
            if e.dead: continue
            d = dist(self.x, self.y, e.x, e.y)
            if d > reach + e.r: continue
            a = math.atan2(e.y - self.y, e.x - self.x)
            if abs(ang_diff(a, self.facing)) > arc / 2 + 0.18: continue
            dmg = self.dmg * mul * random.uniform(0.92, 1.08) * self.trade_dmg_mul
            if self.dmg_bonus_timer > 0: dmg *= 1.3
            base_crit = (0.20 if self.combo == 3 else 0.08) + crit_base
            crit = random.random() < min(0.85, base_crit) or self.counter_timer > 0
            if crit: dmg *= 1.5
            if self.relics.get("bloodthirst") and random.random() < 0.15: dmg *= 1.5; crit = True
            if self.relics.get("execute") and e.hp < e.max_hp * 0.2: dmg *= 2.0
            dmg = self._cap_damage(dmg)
            e.hurt(dmg, game, self.x, self.y, 190 if self.combo == 3 else 95)
            if element: e.elements.add(element, 2.5)
            if self.relics.get("frostbite") and random.random() < 0.2: e.elements.add("ice", 1.0)
            game.add_damage_text(e.x, e.y - e.r - 10, int(dmg), crit, (255, 220, 90) if crit else (255, 255, 255))
            total += dmg; self.total_damage += dmg
            if self.relics.get("chain") and random.random() < 0.2:
                others = [o for o in game.room.enemies if not o.dead and o is not e]
                if others:
                    t = random.choice(others)
                    t.hurt(dmg * 0.4, game, e.x, e.y, 60.0); t.elements.add("shock", 1.5)
            if self.mech_blast > 0:
                game.shockwaves.append(Shockwave(e.x, e.y, 45, (255, 160, 60), 0.25))
                for o in game.room.enemies:
                    if o.dead or o is e: continue
                    if dist(o.x, o.y, e.x, e.y) < 45: o.hurt(dmg * 0.3, game, e.x, e.y, 40.0)
        if self.lifesteal > 0 and total > 0:
            heal = int(total * self.lifesteal); self.hp = min(self.max_hp, self.hp + heal); self.total_heal += heal
        game.audio.play("crit" if self.combo == 3 else "hit")

    def dash(self, game):
        if self.dash_cd > 0 or self.dash_time > 0 or not self.alive: return
        self.dash_cd = 1.7 * (0.75 if self.relics.get("swift") else 1.0)
        self.dash_time = 0.16; self.perfect_dodge_used = False
        k = game.keys; mx = my = 0
        if pygame.K_a in k or pygame.K_LEFT in k: mx -= 1
        if pygame.K_d in k or pygame.K_RIGHT in k: mx += 1
        if pygame.K_w in k or pygame.K_UP in k: my -= 1
        if pygame.K_s in k or pygame.K_DOWN in k: my += 1
        self.dash_ang = math.atan2(my, mx) if (mx or my) else self.facing
        self.iframe = max(self.iframe, 0.30)
        if self.relics.get("shadow_step"): self.dmg_bonus_timer = 0.7
        if self.mech_counter > 0: self.counter_timer = 1.5
        game.audio.play("dash"); game.burst(self.x, self.y, (140, 210, 255), 10)

    def cast(self, name, game):
        if not self.alive: return
        if name not in self.unlocked_skills:
            game.flash_msg(f"[{SKILL_INFO[name]['name']}] 需 Lv{SKILL_UNLOCK[name]}")
            game.audio.play("error"); return
        if getattr(game.room, "no_skills", False):
            game.flash_msg("试炼房：禁用技能！"); game.audio.play("error"); return
        costs = {"fire": 15, "nova": 25, "blast": 25}
        cds = {"fire": 1.4, "nova": 6.0, "blast": 6.0}
        if self.cd[name] > 0: game.audio.play("error"); return
        if self.mp < costs[name]: game.audio.play("error"); game.flash_msg("魔法值不足！"); return
        self.mp -= costs[name]; self.cd[name] = cds[name] * (1 - self.cd_reduction)
        if name == "fire":
            a = self.facing
            base_dmg = (self.dmg * 1.4 + 5) * (1.2 if self.relics.get("arcanist") else 1.0)
            dmg = base_dmg * (1.0 + self.level * 0.03)
            proj = Projectile(self.x + math.cos(a) * 20, self.y + math.sin(a) * 20,
                              math.cos(a) * 470, math.sin(a) * 470, dmg, True, (255, 140, 50), 9, 1.7, True, element="fire")
            proj.pierce = self.mech_pierce
            if self.level >= 5: proj.aoe_bonus = 1.4
            if self.level >= 10: proj.leave_fire = True
            if self.level >= 15: proj.shrapnel = True
            game.projectiles.append(proj)
            game.audio.play("fire"); game.shake = min(15, game.shake + 2)
        elif name == "nova":
            game.shockwaves.append(Shockwave(self.x, self.y, 215, (120, 205, 255), 0.55))
            game.audio.play("ice"); game.shake = min(15, game.shake + 5)
            fd = 1.2 + 0.5 * self.mech_icefield
            for e in game.room.enemies:
                if e.dead: continue
                if dist(self.x, self.y, e.x, e.y) < 215:
                    e.hurt(self.dmg * 1.1, game, self.x, self.y, 140.0)
                    e.elements.add("ice", fd)
            game.burst(self.x, self.y, (150, 220, 255), 34)
        elif name == "blast":
            game.audio.play("blast"); game.shake = min(15, game.shake + 6)
            game.shockwaves.append(Shockwave(self.x, self.y, 220, (255, 240, 180), 0.5))
            dmg_mul = 1.5 * (1.0 + self.blast_bonus)
            for e in game.room.enemies:
                if e.dead: continue
                if dist(self.x, self.y, e.x, e.y) < 220:
                    dmg = self.dmg * dmg_mul
                    e.hurt(dmg, game, self.x, self.y, 400.0)
                    self.total_damage += dmg

    def ult(self, game):
        if not self.alive: return
        if "ult" not in self.unlocked_skills:
            game.flash_msg(f"[闪电风暴] 需 Lv{SKILL_UNLOCK['ult']}")
            game.audio.play("error"); return
        if self.ult_cd > 0: game.audio.play("error"); game.flash_msg("大招冷却中！"); return
        if self.mp < 40: game.audio.play("error"); game.flash_msg("魔法值不足！"); return
        self.mp -= 40
        self.ult_cd = 25.0 * (1 - self.ult_cdr)
        game.audio.play("lightning"); game.shake = min(20, game.shake + 15); game.flash_screen = 0.4
        game.flash_msg("⚡ 闪电风暴！")
        center_ang = self.facing; arc = math.pi / 2; n_bolts = 8
        total_dmg = 0
        for i in range(n_bolts):
            a = center_ang - arc / 2 + arc * i / (n_bolts - 1)
            r = random.uniform(80, 320)
            tx = self.x + math.cos(a) * r; ty = self.y + math.sin(a) * r
            game.lightnings.append(LightningBolt(tx, ty))
            for e in game.room.enemies:
                if e.dead: continue
                if dist(tx, ty, e.x, e.y) < 60:
                    dmg = self.dmg * 3.0
                    e.hurt(dmg, game, tx, ty, 100.0)
                    e.elements.add("shock", 2.5)
                    total_dmg += dmg
        self.total_damage += total_dmg
        game.shockwaves.append(Shockwave(self.x, self.y, 350, (150, 200, 255), 0.6))

    def use_potion(self, kind, game):
        if self.potions.get(kind, 0) <= 0:
            game.flash_msg("没有" + ("血瓶" if kind == "health" else "蓝瓶")); game.audio.play("error"); return
        if kind == "health":
            if self.hp >= self.max_hp: game.flash_msg("生命已满"); game.audio.play("error"); return
            self.potions["health"] -= 1
            self.hp = min(self.max_hp, self.hp + 25); self.total_heal += 25
            game.add_damage_text(self.x, self.y - 40, "+25", False, (130, 255, 160), 20)
            game.flash_msg("血瓶 +25 HP"); game.audio.play("heal")
        elif kind == "mana":
            if self.mp >= self.max_mp: game.flash_msg("魔法已满"); game.audio.play("error"); return
            self.potions["mana"] -= 1
            self.mp = min(self.max_mp, self.mp + 20)
            game.add_damage_text(self.x, self.y - 40, "+20MP", False, (130, 180, 255), 20)
            game.flash_msg("蓝瓶 +20 MP"); game.audio.play("heal")

    def hurt(self, dmg, game, src_x=None, src_y=None):
        if not self.alive: return
        if self.dash_time > 0:
            if not self.perfect_dodge_used:
                self.perfect_dodge_used = True
                self.mp = min(self.max_mp, self.mp + 8)
                game.flash_msg("完美闪避！+8 魔法"); game.audio.play("level")
                game.burst(self.x, self.y, (150, 220, 255), 15)
            return
        if self.iframe > 0: return
        if self.blocking and src_x is not None and src_y is not None:
            ang_to_src = math.atan2(src_y - self.y, src_x - self.x)
            if abs(ang_diff(ang_to_src, self.facing)) < math.pi / 3:
                if self.block_start <= self.block_window and not self.perfect_used_this_block:
                    self.perfect_used_this_block = True
                    self.total_blocks += 1
                    game.audio.play("perfect"); game.flash_msg("完美格挡！")
                    game.shake = min(15, game.shake + 4)
                    self.stamina = min(self.max_stamina, self.stamina + 10)
                    stun_dur = 0.5 + (0.3 if self.relics.get("bulwark") else 0)
                    for e in game.room.enemies:
                        if not e.dead and dist(e.x, e.y, src_x, src_y) < e.r + 20:
                            e.elements.add("shock", stun_dur)
                    if self.mech_counter > 0: self.counter_timer = 1.5
                    game.shockwaves.append(Shockwave(self.x, self.y, 100, (200, 220, 255), 0.3))
                    return
                else:
                    cost = 15 * (1 - self.block_eff)
                    if self.stamina >= cost: self.stamina -= cost; dmg *= 0.3
                    else: self.blocking = False; self.block_stagger = 1.2; dmg *= 1.2
        dmg = dmg * (1 - min(0.5, self.armor)) * self.trade_hp_mul
        self.hp -= dmg
        self.iframe = 0.6; self.flash = 0.28; self.hit_shake = 0.3; self.hurt_shake = 0.3
        game.add_damage_text(self.x, self.y - 28, int(dmg), False, (255, 90, 90), 18)
        game.shake = min(15, game.shake + 8); game.audio.play("hurt")
        game.burst(self.x, self.y, (255, 90, 90), 12)
        if self.relics.get("thorns"):
            for e in game.room.enemies:
                if not e.dead and dist(self.x, self.y, e.x, e.y) < 60:
                    e.hurt(dmg * 0.4, game, self.x, self.y, 40.0)
        if self.hp <= 0 and self.relics.get("phoenix"):
            del self.relics["phoenix"]
            self.hp = int(self.max_hp * 0.25); self.iframe = 1.5
            game.flash_msg("不死鸟复活！"); game.audio.play("level")
            return
        if self.hp <= 0:
            self.hp = 0; self.alive = False
            game.audio.play("die"); game.on_player_death()

    def gain_xp(self, amount, game):
        self.xp += amount * 0.7
        while self.xp >= self.xp_next:
            self.xp -= self.xp_next
            self.level += 1
            self.xp_next = int(self.xp_next * 1.65)
            self.max_hp += 10; self.hp = min(self.max_hp, self.hp + 25)
            self.max_mp += 5; self.mp = self.max_mp
            self.base_dmg += 1.5
            game.add_damage_text(self.x, self.y - 46, "LV " + str(self.level), False, (255, 232, 120), 24)
            game.flash_msg("升级！等级 " + str(self.level)); game.audio.play("level")
            for skill, lv in SKILL_UNLOCK.items():
                if self.level >= lv and skill not in self.unlocked_skills:
                    self.unlocked_skills.add(skill)
                    info = SKILL_INFO[skill]
                    game.flash_msg(f"★ 解锁 [{info['key']}] {info['name']}")
                    game.audio.play("unlock")
            game.queue_upgrade()

    def switch_weapon(self, weapon):
        if weapon not in self.owned_weapons: return False
        if weapon == self.weapon: return False
        self.weapon = weapon; self.weapon_hardlock = 0.5
        return True

    def update(self, dt, game):
        k = game.keys
        mx = my = 0
        if pygame.K_a in k or pygame.K_LEFT in k: mx -= 1
        if pygame.K_d in k or pygame.K_RIGHT in k: mx += 1
        if pygame.K_w in k or pygame.K_UP in k: my -= 1
        if pygame.K_s in k or pygame.K_DOWN in k: my += 1
        if mx or my:
            l = math.hypot(mx, my); mx /= l; my /= l
            self.walk_phase += dt * 10; self.leg_phase += dt * 14
            self.walk_dir = math.atan2(my, mx)
        else:
            self.walk_phase *= 0.9; self.leg_phase *= 0.9
        self.facing = math.atan2(game.mouse_y - self.y, game.mouse_x - self.x)
        self.weapon_hardlock = max(0, self.weapon_hardlock - dt)
        if self.attack_held:
            self.attack_hold += dt
            if self.attack_hold >= 0.35 and not self.charging:
                self.charging = True; game.audio.play("charge")
            if self.charging:
                self.charge = min(1.0, self.charge + dt * 1.3)
        if self.blocking:
            if self.stamina > 0:
                self.block_start += dt
                self.stamina -= 20 * (1 - self.block_eff) * dt
                if self.stamina <= 0:
                    self.stamina = 0; self.blocking = False
                    self.block_stagger = 0.8; self.block_cd = 1.0
                    game.flash_msg("精力耗尽！")
        else:
            if self.block_stagger > 0: self.block_stagger -= dt
            else: self.stamina = min(self.max_stamina, self.stamina + 18 * dt)
        self.block_cd = max(0, self.block_cd - dt)
        speed = self.speed * self.speed_penalty * self.elements.speed_mult()
        if self.blocking: speed *= 0.4
        elif self.charging: speed *= 0.6
        if self.block_stagger > 0: speed *= 0.2
        if self.dash_time > 0:
            self.dash_time -= dt
            dx = math.cos(self.dash_ang) * 640 * dt; dy = math.sin(self.dash_ang) * 640 * dt
            game.spawn_trail(self.x, self.y, (120, 200, 255))
        else:
            dx = mx * speed * dt; dy = my * speed * dt
        try_move(self, dx, dy, game.room.grid)
        for key in self.cd:
            if self.cd[key] > 0: self.cd[key] = max(0, self.cd[key] - dt)
        self.ult_cd = max(0, self.ult_cd - dt)
        self.attack_cd = max(0, self.attack_cd - dt)
        self.attack_anim = max(0, self.attack_anim - dt)
        self.combo_timer = max(0, self.combo_timer - dt)
        if self.combo_timer <= 0: self.combo = 0
        self.iframe = max(0, self.iframe - dt)
        self.flash = max(0, self.flash - dt)
        self.hit_shake = max(0, self.hit_shake - dt)
        self.hurt_shake = max(0, self.hurt_shake - dt)
        self.dash_cd = max(0, self.dash_cd - dt)
        mp_bonus = 1.3 if self.relics.get("mana_well") else 1.0
        self.mp = min(self.max_mp, self.mp + self.mp_regen * mp_bonus * dt)
        self.dmg_bonus_timer = max(0, self.dmg_bonus_timer - dt)
        self.counter_timer = max(0, self.counter_timer - dt)
        self.elements.update(dt, self, game)
        if self.relics.get("flame_aura"):
            self.aura_timer -= dt
            if self.aura_timer <= 0:
                self.aura_timer = 1.0
                for e in game.room.enemies:
                    if not e.dead and dist(self.x, self.y, e.x, e.y) < 75:
                        e.hurt(self.dmg * 0.08, game, self.x, self.y, 20.0)
        if self.relics.get("titan"): self.hp = min(self.max_hp, self.hp + dt)
        self.afterimage_timer -= dt
        if self.afterimage_timer <= 0 and (mx or my or self.dash_time > 0):
            self.afterimage_timer = 0.06
            self.afterimages.append([self.x, self.y, 0.35, self.facing])
        self.afterimages = [[x, y, life - dt, fa] for x, y, life, fa in self.afterimages if life > dt]

    # ===== 精细化玩家绘制 =====
    def draw(self, surf):
        # 残影
        for ax, ay, life, fa in self.afterimages:
            a = clamp(life / 0.35, 0, 1) * 0.3
            ghost = pygame.Surface((30, 40), pygame.SRCALPHA)
            pygame.draw.circle(ghost, (72, 132, 214, int(255 * a)), (15, 20), 12)
            surf.blit(ghost, (int(ax - 15), int(ay - 20)))
        bob = math.sin(self.walk_phase) * 2
        shake_x = random.uniform(-2, 2) if self.hit_shake > 0 else 0
        px = int(self.x + shake_x); py = int(self.y + bob)
        # 元素光环
        self.elements.draw_aura(surf, self.x, self.y, self.r + 8)
        # 阴影
        pygame.draw.ellipse(surf, (20, 16, 28), (px - 13, int(self.y) + 8, 26, 12))
        # 受击红晕
        if self.flash > 0:
            gr = pygame.Surface((44, 44), pygame.SRCALPHA)
            for i in range(22, 0, -1):
                a = int(80 * (i / 22) ** 2 * (self.flash / 0.28))
                pygame.draw.circle(gr, (255, 80, 80, a), (22, 22), i)
            surf.blit(gr, (px - 22, py - 22))
        # 蓄力光晕
        if self.charging:
            r = int(28 + 22 * self.charge)
            glow = pygame.Surface((r * 2, r * 2), pygame.SRCALPHA)
            for i in range(r, 0, -1):
                a = int(120 * (i / r) ** 2 * (0.5 + 0.5 * self.charge))
                pygame.draw.circle(glow, (255, 200, 100, a), (r, r), i)
            surf.blit(glow, (px - r, py - r))
        # 分部位绘制
        self._draw_legs(surf, px, py)
        self._draw_cape(surf, px, py)
        self._draw_body(surf, px, py)
        self._draw_head(surf, px, py)
        if self.blocking or self.block_stagger > 0: self._draw_shield(surf, px, py)
        self._draw_weapon(surf, px, py)

    def _draw_legs(self, surf, px, py):
        leg_swing = math.sin(self.leg_phase) * 4
        # 靴子颜色渐变
        boot_col = (60, 45, 30)
        leg_col = (50, 70, 110)
        # 左腿
        pygame.draw.line(surf, leg_col, (px - 4, py + 8), (px - 4 - leg_swing, py + 14), 4)
        pygame.draw.circle(surf, boot_col, (int(px - 4 - leg_swing), py + 15), 4)
        # 右腿
        pygame.draw.line(surf, leg_col, (px + 4, py + 8), (px + 4 + leg_swing, py + 14), 4)
        pygame.draw.circle(surf, boot_col, (int(px + 4 + leg_swing), py + 15), 4)

    def _draw_cape(self, surf, px, py):
        cape_swing = math.sin(self.walk_phase * 0.8) * 3
        # 双层披风：外层深色轮廓，内层亮色
        outer = [(px - 15, py + 15), (px - 17 + cape_swing, py - 5), (px, py - 13),
                 (px + 17 - cape_swing, py - 5), (px + 15, py + 15)]
        pygame.draw.polygon(surf, (25, 45, 85), outer)
        inner = [(px - 13, py + 13), (px - 14 + cape_swing, py - 4), (px, py - 11),
                 (px + 14 - cape_swing, py - 4), (px + 13, py + 13)]
        pygame.draw.polygon(surf, (55, 90, 155), inner)

    def _draw_body(self, surf, px, py):
        body_col = (80, 145, 230) if self.flash <= 0 else (255, 140, 140)
        dark_body = darken(body_col, 0.65)
        # 身体轮廓（描边）
        pts = [(px - 13, py + 13), (px - 14, py - 6), (px, py - 14),
               (px + 14, py - 6), (px + 13, py + 13)]
        pygame.draw.polygon(surf, dark_body, pts)
        # 内部亮区
        inner = [(px - 11, py + 12), (px - 12, py - 5), (px, py - 12),
                 (px + 12, py - 5), (px + 11, py + 12)]
        pygame.draw.polygon(surf, body_col, inner)
        # 高光
        highlight = [(px - 8, py - 8), (px - 2, py - 10), (px - 1, py + 3), (px - 8, py + 2)]
        pygame.draw.polygon(surf, lighten(body_col, 0.3), highlight)
        # 肩章
        pygame.draw.circle(surf, (60, 100, 170), (px - 11, py - 5), 3)
        pygame.draw.circle(surf, (60, 100, 170), (px + 11, py - 5), 3)
        # 腰带
        pygame.draw.line(surf, (140, 100, 50), (px - 10, py + 3), (px + 10, py + 3), 2)
        pygame.draw.circle(surf, (220, 180, 80), (px, py + 3), 2)
        # 手臂（跟随攻击摆动）
        arm_swing = math.sin(self.attack_anim / 0.16 * math.pi) if self.attack_anim > 0 else 0
        pygame.draw.line(surf, darken(body_col, 0.7), (px - 12, py - 3),
                         (px - 16 - arm_swing * 2, py + 6), 3)
        pygame.draw.line(surf, darken(body_col, 0.7), (px + 12, py - 3),
                         (px + 16 + arm_swing * 2, py + 6), 3)

    def _draw_head(self, surf, px, py):
        head_col = (245, 220, 185) if self.flash <= 0 else (255, 170, 170)
        # 头（双层）
        pygame.draw.circle(surf, (40, 30, 30), (px, py - 16), 10)
        pygame.draw.circle(surf, head_col, (px, py - 16), 9)
        # 头发/兜帽
        hood_col = (55, 100, 175)
        pygame.draw.arc(surf, hood_col, (px - 11, py - 28, 22, 22), math.pi * 1.02, math.pi * 1.98, 5)
        pygame.draw.arc(surf, hood_col, (px - 10, py - 27, 20, 20), math.pi * 1.05, math.pi * 1.95, 3)
        # 眼睛（元素光晕）
        eye_color = (26, 26, 42)
        glow_eye = False
        if self.elements.active_elements():
            eye_color = ELEMENTS[self.elements.active_elements()[0]]["glow"]
            glow_eye = True
        elif self.element_affinity_type:
            eye_color = ELEMENTS[self.element_affinity_type]["glow"]
            glow_eye = True
        ex = math.cos(self.facing) * 3; ey = math.sin(self.facing) * 2
        if glow_eye:
            # 眼睛光晕
            glow = pygame.Surface((16, 16), pygame.SRCALPHA)
            for i in range(8, 0, -1):
                a = int(60 * (i / 8) ** 2)
                pygame.draw.circle(glow, (*eye_color, a), (8, 8), i)
            surf.blit(glow, (int(px - 3 + ex) - 8, int(py - 16 + ey) - 8))
            surf.blit(glow, (int(px + 3 + ex) - 8, int(py - 16 + ey) - 8))
        pygame.draw.circle(surf, eye_color, (int(px - 3 + ex), int(py - 16 + ey)), 2)
        pygame.draw.circle(surf, eye_color, (int(px + 3 + ex), int(py - 16 + ey)), 2)
        pygame.draw.circle(surf, (255, 255, 255), (int(px - 2 + ex), int(py - 17 + ey)), 1)
        pygame.draw.circle(surf, (255, 255, 255), (int(px + 4 + ex), int(py - 17 + ey)), 1)

    def _draw_shield(self, surf, px, py):
        sx = px + math.cos(self.facing) * 15
        sy = py + math.sin(self.facing) * 15
        # 盾牌光晕
        if self.block_start <= self.block_window:
            glow = pygame.Surface((40, 40), pygame.SRCALPHA)
            for i in range(20, 0, -1):
                a = int(70 * (i / 20) ** 2)
                pygame.draw.circle(glow, (255, 255, 200, a), (20, 20), i)
            surf.blit(glow, (int(sx) - 20, int(sy) - 20))
        shield_col = (215, 235, 255) if self.block_start <= self.block_window else (140, 170, 220)
        pygame.draw.circle(surf, (40, 60, 100), (int(sx), int(sy)), 15)
        pygame.draw.circle(surf, shield_col, (int(sx), int(sy)), 13)
        # 十字徽记
        pygame.draw.line(surf, (40, 60, 100), (int(sx - 6), int(sy)), (int(sx + 6), int(sy)), 2)
        pygame.draw.line(surf, (40, 60, 100), (int(sx), int(sy - 6)), (int(sx), int(sy + 6)), 2)

    def _draw_weapon(self, surf, px, py):
        if self.attack_anim > 0:
            prog = 1.0 - self.attack_anim / 0.16
            swing = math.sin(prog * math.pi) * 0.9
            offset = -0.8 if self.combo >= 3 else -0.5
            w_ang = self.facing + offset + swing * 1.6
        else:
            w_ang = self.facing + 0.7
        w = self.weapon_data; col = w["color"]
        if self.weapon == "staff":
            hx = px + math.cos(w_ang) * 12; hy = py + math.sin(w_ang) * 12
            tx = px + math.cos(w_ang) * 36; ty = py + math.sin(w_ang) * 36
            pygame.draw.line(surf, (100, 70, 120), (int(hx), int(hy)), (int(tx), int(ty)), 3)
            pulse = 0.6 + 0.4 * math.sin(self.walk_phase * 3)
            pygame.draw.circle(surf, col, (int(tx), int(ty)), int(6 + 2 * pulse))
            pygame.draw.circle(surf, ELEMENTS["shock"]["glow"], (int(tx), int(ty)), 2)
        elif self.weapon == "dagger":
            hx = px + math.cos(w_ang) * 14; hy = py + math.sin(w_ang) * 14
            tx = px + math.cos(w_ang) * 26; ty = py + math.sin(w_ang) * 26
            pygame.draw.line(surf, (60, 60, 80), (int(hx), int(hy)), (int(tx), int(ty)), 3)
            pygame.draw.line(surf, col, (int(hx), int(hy)), (int(tx), int(ty)), 2)
            pygame.draw.line(surf, (255, 255, 255), (int(hx), int(hy)), (int(tx), int(ty)), 1)
        else:
            hx = px + math.cos(w_ang) * 16; hy = py + math.sin(w_ang) * 16
            tx = px + math.cos(w_ang) * 42; ty = py + math.sin(w_ang) * 42
            pygame.draw.line(surf, (100, 110, 140), (int(hx), int(hy)), (int(tx), int(ty)), 6)
            pygame.draw.line(surf, (160, 170, 200), (int(hx), int(hy)), (int(tx), int(ty)), 4)
            pygame.draw.line(surf, col, (int(hx), int(hy)), (int(tx), int(ty)), 2)
            # 剑柄护手
            gx1 = hx + math.cos(w_ang + 1.57) * 7; gy1 = hy + math.sin(w_ang + 1.57) * 7
            gx2 = hx + math.cos(w_ang - 1.57) * 7; gy2 = hy + math.sin(w_ang - 1.57) * 7
            pygame.draw.line(surf, (170, 140, 90), (int(gx1), int(gy1)), (int(gx2), int(gy2)), 3)
            # 剑尖高光
            pygame.draw.circle(surf, (255, 255, 255), (int(tx), int(ty)), 2)

# ===== 敌人 =====
class Enemy:
    def __init__(self, x, y, kind, floor):
        st = ENEMY_STATS[kind]
        self.kind = kind; self.x = x; self.y = y; self.r = st["r"]
        scale = (1.0 + 0.5 * (floor - 1)) * 1.4
        self.max_hp = int(st["hp"] * scale); self.hp = self.max_hp
        self.speed = st["speed"] * (1.0 + 0.08 * (floor - 1)) * 1.1
        self.dmg = st["dmg"] * (1.0 + 0.40 * (floor - 1)) * 1.3
        self.color = st["color"]; self.reach = st["reach"]
        self.ranged = st["ranged"]; self.flyer = st.get("flyer", False)
        self.atk_cd = st["atk_cd"]; self.atk_timer = random.uniform(0.4, 1.3)
        self.xp_val = st["xp"]; self.gold_val = st["gold"]
        self.pattern = st["pattern"]
        self.facing = 0.0; self.flash = 0.0
        self.kx = 0.0; self.ky = 0.0
        self.wobble = random.uniform(0, TAU)
        self.dead = False; self.is_boss = False
        self.hp_bar_timer = 0.0
        self.strafe_dir = random.choice((-1, 1))
        self.strafe_timer = 1.5 + random.random() * 1.5
        self.affix = None; self.affix_color = None
        self.shield = 0; self.max_shield = 0
        self.summon_timer = 0.0
        self.windup = 0.0; self.windup_angle = 0.0
        self.is_elite = False
        self.attack_combo = 0
        self.lunge_vx = 0.0; self.lunge_vy = 0.0; self.lunge_timer = 0.0
        self.shield_facing = 0.0
        self.regen_timer = 0.0
        self.elements = ElementState()

    def make_elite(self, game):
        if self.is_boss or self.is_elite: return
        self.is_elite = True
        key, name, col = random.choice(ELITE_AFFIXES)
        self.affix = key; self.affix_color = col
        self.max_hp = int(self.max_hp * 1.6); self.hp = self.max_hp
        self.xp_val = int(self.xp_val * 2); self.gold_val = int(self.gold_val * 2)
        if key == "shield": self.max_shield = int(self.max_hp * 0.4); self.shield = self.max_shield
        elif key == "giant": self.r = int(self.r * 1.35); self.max_hp = int(self.max_hp * 1.5); self.hp = self.max_hp
        elif key == "summoner": self.summon_timer = 4.0
        elif key == "regen": self.regen_timer = 0.0
        game.burst(self.x, self.y, col, 20)

    def _move(self, dx, dy, dt, game):
        spd_mult = self.elements.speed_mult()
        if self.flyer:
            self.x += dx * dt * spd_mult; self.y += dy * dt * spd_mult
            self.x = clamp(self.x, TILE * 1.5, W - TILE * 1.5)
            self.y = clamp(self.y, TILE * 1.5, H - TILE * 1.5)
        else:
            try_move(self, dx * dt * spd_mult, dy * dt * spd_mult, game.room.grid)

    def _sep(self, game):
        for other in game.room.enemies:
            if other is self or other.dead: continue
            od = dist(self.x, self.y, other.x, other.y)
            min_sep = self.r + other.r + 2
            if 0.01 < od < min_sep:
                push = (min_sep - od) * 0.5
                nxx = (self.x - other.x) / od; nyy = (self.y - other.y) / od
                if self.flyer: self.x += nxx * push; self.y += nyy * push
                else:
                    if circle_free(game.room.grid, self.x + nxx * push, self.y, self.r): self.x += nxx * push
                    if circle_free(game.room.grid, self.x, self.y + nyy * push, self.r): self.y += nyy * push

    def update(self, dt, game):
        if self.dead: return
        p = game.player
        self.flash = max(0, self.flash - dt)
        self.wobble += dt * 3
        self.hp_bar_timer = max(0, self.hp_bar_timer - dt)
        self.strafe_timer -= dt
        if self.strafe_timer <= 0:
            self.strafe_timer = 1.5 + random.random() * 2
            self.strafe_dir *= -1
        stunned = self.elements.update(dt, self, game)
        if self.hp <= 0 or self.dead: return
        if self.affix == "regen":
            self.regen_timer -= dt
            if self.regen_timer <= 0:
                self.regen_timer = 1.0
                self.hp = min(self.max_hp, self.hp + int(self.max_hp * 0.03))
        if self.affix == "summoner":
            self.summon_timer -= dt
            if self.summon_timer <= 0 and p.alive:
                self.summon_timer = 8.0
                sx, sy = find_spawn(game.room.grid, p.x, p.y, 100)
                game.room.enemies.append(Enemy(sx, sy, "bat", game.floor))
                game.burst(sx, sy, (180, 140, 200), 8)
        if stunned: return
        if abs(self.kx) > 3 or abs(self.ky) > 3:
            if self.flyer: self.x += self.kx * dt; self.y += self.ky * dt
            else: try_move(self, self.kx * dt, self.ky * dt, game.room.grid)
            self.kx *= 0.86; self.ky *= 0.86
        else: self.kx = self.ky = 0.0
        if self.lunge_timer > 0:
            self.lunge_timer -= dt
            self._move(self.lunge_vx, self.lunge_vy, dt, game)
            if dist(self.x, self.y, p.x, p.y) < self.r + p.r + 8:
                p.hurt(self.dmg * self.elements.damage_mult() * 0.8, game, self.x, self.y)
                self.lunge_timer = 0
            return
        if not p.alive: return
        self.atk_timer = max(0, self.atk_timer - dt)
        dx = p.x - self.x; dy = p.y - self.y
        d = math.hypot(dx, dy) or 0.001
        self.facing = math.atan2(dy, dx)
        self._sep(game)
        if self.windup > 0:
            self.windup -= dt
            if self.windup <= 0: self._do_attack(game, p)
            return
        if self.pattern == "swing": self._melee(dt, game, p, dx, dy, d)
        elif self.pattern == "lunge": self._lunge(dt, game, p, dx, dy, d)
        elif self.pattern == "heavy": self._heavy(dt, game, p, dx, dy, d)
        elif self.pattern == "shield": self._shield(dt, game, p, dx, dy, d)
        elif self.pattern == "dive": self._dive(dt, game, p, dx, dy, d)
        elif self.pattern == "bomber": self._bomber(dt, game, p, dx, dy, d)
        elif self.pattern in ("single", "spread"): self._ranged(dt, game, p, dx, dy, d)

    def _melee(self, dt, game, p, dx, dy, d):
        if d > self.reach * 0.72: self._move(dx / d * self.speed, dy / d * self.speed, dt, game)
        elif self.atk_timer <= 0 and d < self.reach + p.r:
            self.atk_timer = self.atk_cd; self.windup = 0.35
            self.windup_angle = math.atan2(dy, dx)

    def _lunge(self, dt, game, p, dx, dy, d):
        if d > self.reach * 3 and d < self.reach * 6 and self.atk_timer <= 0:
            self.windup = 0.5; self.windup_angle = math.atan2(dy, dx)
            self.atk_timer = self.atk_cd * 1.5; self.attack_combo = 1; return
        if d > self.reach * 0.72: self._move(dx / d * self.speed, dy / d * self.speed, dt, game)
        elif self.atk_timer <= 0 and d < self.reach + p.r:
            self.atk_timer = self.atk_cd; self.windup = 0.25
            self.windup_angle = math.atan2(dy, dx); self.attack_combo = 0

    def _heavy(self, dt, game, p, dx, dy, d):
        if d > self.reach * 0.72: self._move(dx / d * self.speed, dy / d * self.speed, dt, game)
        elif self.atk_timer <= 0 and d < self.reach + p.r:
            self.atk_timer = self.atk_cd; self.windup = 0.6
            self.windup_angle = math.atan2(dy, dx); self.attack_combo = 2

    def _shield(self, dt, game, p, dx, dy, d):
        self.shield_facing = self.facing
        if d > self.reach * 0.72: self._move(dx / d * self.speed * 0.7, dy / d * self.speed * 0.7, dt, game)
        elif self.atk_timer <= 0 and d < self.reach + p.r:
            self.atk_timer = self.atk_cd; self.windup = 0.4
            self.windup_angle = math.atan2(dy, dx); self.attack_combo = 0

    def _dive(self, dt, game, p, dx, dy, d):
        if self.atk_timer <= 0 and d < self.reach * 5:
            self.atk_timer = self.atk_cd * 2; self.windup = 0.4
            self.windup_angle = math.atan2(dy, dx); self.attack_combo = 3; return
        perp = self.facing + math.pi / 2 * self.strafe_dir
        mx = dx / d + math.cos(perp) * 0.8; my = dy / d + math.sin(perp) * 0.8
        ml = math.hypot(mx, my) or 1.0
        self._move(mx / ml * self.speed, my / ml * self.speed, dt, game)

    def _bomber(self, dt, game, p, dx, dy, d):
        if d < self.reach and self.atk_timer <= 0: self.explode(game); return
        if d > self.reach * 3 and self.atk_timer <= 0:
            self.atk_timer = self.atk_cd
            tx = p.x + random.uniform(-30, 30); ty = p.y + random.uniform(-30, 30)
            a = math.atan2(ty - self.y, tx - self.x)
            d2 = dist(self.x, self.y, tx, ty); spd = d2 / 0.9
            game.projectiles.append(Projectile(self.x, self.y, math.cos(a) * spd, math.sin(a) * spd,
                                               self.dmg, False, (255, 150, 60), 8, 0.9, True, element="fire"))
            return
        if d > self.r + p.r + 4: self._move(dx / d * self.speed, dy / d * self.speed, dt, game)

    def _ranged(self, dt, game, p, dx, dy, d):
        if d < self.reach * 0.55: self._move(-dx / d * self.speed, -dy / d * self.speed, dt, game)
        elif d > self.reach * 0.85: self._move(dx / d * self.speed, dy / d * self.speed, dt, game)
        else:
            perp = self.facing + math.pi / 2 * self.strafe_dir
            self._move(math.cos(perp) * self.speed * 0.6, math.sin(perp) * self.speed * 0.6, dt, game)
        if d < self.reach and self.atk_timer <= 0:
            self.atk_timer = self.atk_cd
            a = self.facing
            element = "ice" if self.kind == "mage" else None
            if self.pattern == "spread":
                for off in (-0.3, 0, 0.3):
                    aa = a + off
                    col = (180, 140, 255) if self.kind != "archer" else (200, 225, 120)
                    game.projectiles.append(Projectile(
                        self.x + math.cos(aa) * (self.r + 8), self.y + math.sin(aa) * (self.r + 8),
                        math.cos(aa) * 215, math.sin(aa) * 215, self.dmg * 0.8, False, col, 6, 2.2, element=element))
            else:
                spd = 320 if self.kind == "archer" else 240
                col = (200, 225, 120) if self.kind == "archer" else (180, 140, 255)
                game.projectiles.append(Projectile(
                    self.x + math.cos(a) * (self.r + 8), self.y + math.sin(a) * (self.r + 8),
                    math.cos(a) * spd, math.sin(a) * spd, self.dmg, False, col, 6, 2.2))

    def _do_attack(self, game, p):
        if self.attack_combo == 1:
            a = self.windup_angle
            self.lunge_vx = math.cos(a) * 520; self.lunge_vy = math.sin(a) * 520
            self.lunge_timer = 0.25; return
        d = dist(self.x, self.y, p.x, p.y)
        if self.attack_combo == 2:
            if d < self.reach + p.r + 15: p.hurt(self.dmg * self.elements.damage_mult() * 1.4, game, self.x, self.y)
            game.shockwaves.append(Shockwave(p.x, p.y, self.reach + 30, (255, 150, 80), 0.3))
            game.shake = min(15, game.shake + 5)
        elif self.attack_combo == 3:
            a = self.windup_angle
            self.lunge_vx = math.cos(a) * 700; self.lunge_vy = math.sin(a) * 700
            self.lunge_timer = 0.2; return
        else:
            if d < self.reach + p.r + 6:
                atk_dmg = self.dmg * self.elements.damage_mult()
                if self.affix == "berserk" and self.hp < self.max_hp * 0.5: atk_dmg *= 1.5
                p.hurt(atk_dmg, game, self.x, self.y)

    def explode(self, game):
        game.shockwaves.append(Shockwave(self.x, self.y, 110, (255, 180, 60), 0.5))
        game.shake = min(15, game.shake + 6)
        if dist(self.x, self.y, game.player.x, game.player.y) < 110:
            game.player.hurt(self.dmg, game, self.x, self.y)
        game.burst(self.x, self.y, (255, 180, 60), 28)
        self.die(game)

    def hurt(self, dmg, game, sx, sy, knock):
        if self.dead: return
        dmg *= self.elements.damage_mult()
        if self.pattern == "shield":
            ang_to_src = math.atan2(sy - self.y, sx - self.x)
            if abs(ang_diff(ang_to_src, self.shield_facing)) < math.pi / 2.5: dmg *= 0.25
        if self.shield > 0:
            absorbed = min(self.shield, dmg); self.shield -= absorbed; dmg -= absorbed
            if dmg <= 0: self.flash = 0.14; self.hp_bar_timer = 3.0; return
        self.hp -= dmg; self.flash = 0.14; self.hp_bar_timer = 3.0
        a = math.atan2(self.y - sy, self.x - sx)
        self.kx += math.cos(a) * knock; self.ky += math.sin(a) * knock
        game.burst(self.x, self.y, self.color, 8)
        if self.affix == "berserk" and self.hp < self.max_hp * 0.5:
            self.dmg *= 1.5; self.affix = "berserk_done"
        if self.affix == "thorns" and dist(self.x, self.y, sx, sy) < self.reach + 20:
            game.player.hurt(dmg * 0.2, game, self.x, self.y)
        if self.hp <= 0: self.die(game)

    def die(self, game):
        if self.dead: return
        self.dead = True
        game.player.kills += 1
        game.player.gain_xp(self.xp_val, game)
        game.drop_gold(self.x, self.y, self.gold_val)
        game.burst(self.x, self.y, self.color, 20)
        game.shake = min(15, game.shake + 5)
        r = random.random()
        if r < 0.15: game.items.append(Potion(self.x, self.y, "health"))
        elif r < 0.25: game.items.append(Potion(self.x, self.y, "mana"))
        if self.affix == "split":
            for i in range(2):
                a = random.uniform(0, TAU) + i * math.pi
                sx = self.x + math.cos(a) * 25; sy = self.y + math.sin(a) * 25
                kind2 = self.kind if self.kind in ENEMY_STATS else "slime"
                e2 = Enemy(sx, sy, kind2, game.floor)
                e2.r = max(8, int(e2.r * 0.7))
                e2.max_hp = max(6, int(self.max_hp * 0.35)); e2.hp = e2.max_hp
                e2.xp_val = max(2, int(e2.xp_val * 0.5))
                e2.gold_val = max(1, int(e2.gold_val * 0.5))
                game.room.enemies.append(e2)
        if game.player.relics.get("soul_harvest"):
            game.player.hp = min(game.player.max_hp, game.player.hp + int(game.player.max_hp * 0.015))

    def draw(self, surf):
        if self.dead: return
        self.elements.draw_aura(surf, self.x, self.y, self.r + 4)
        if self.windup > 0:
            r = int(self.reach + 20 + (30 if self.attack_combo == 1 else 0))
            tmp = pygame.Surface((r * 2, r * 2), pygame.SRCALPHA)
            pts = [(r, r)]
            for i in range(9):
                a = self.windup_angle - 0.6 + 1.2 * i / 8
                pts.append((r + math.cos(a) * r, r + math.sin(a) * r))
            warn_col = (255, 80, 80, 90)
            if self.attack_combo == 2: warn_col = (255, 140, 50, 120)
            elif self.attack_combo == 3: warn_col = (200, 80, 255, 110)
            pygame.draw.polygon(tmp, warn_col, pts)
            pygame.draw.polygon(tmp, (255, 200, 200, 160), pts, 2)
            surf.blit(tmp, (int(self.x - r), int(self.y - r)))
        bob = math.sin(self.wobble) * 2
        if self.flyer: bob += math.sin(self.wobble * 4) * 3
        px = int(self.x); py = int(self.y + bob)
        shadow_alpha = 0.4 if self.flyer else 1.0
        shadow = pygame.Surface((int(self.r * 2), int(self.r)), pygame.SRCALPHA)
        pygame.draw.ellipse(shadow, (20, 16, 28, int(255 * shadow_alpha)), (0, 0, int(self.r * 2), int(self.r)))
        surf.blit(shadow, (int(self.x - self.r), int(self.y + self.r * 0.55)))
        col = (255, 255, 255) if self.flash > 0 else self.color
        if self.is_elite:
            pulse = 0.5 + 0.5 * math.sin(self.wobble * 4)
            pygame.draw.circle(surf, self.affix_color, (px, py), self.r + 6, max(2, int(3 * pulse)))
        if self.kind in ("bat", "ghost"):
            self._draw_wings(surf, px, py, col)
        pygame.draw.circle(surf, darken(col, 0.45), (px, py), self.r + 4)
        pygame.draw.circle(surf, col, (px, py), self.r)
        pygame.draw.circle(surf, (20, 16, 28), (px, py), self.r, 2)
        ex = math.cos(self.facing) * 3; ey = math.sin(self.facing) * 2.5
        eye_r = max(1, int(self.r * 0.16))
        pygame.draw.circle(surf, (20, 16, 26), (int(px - self.r * 0.3 + ex), int(py - self.r * 0.15 + ey)), eye_r)
        pygame.draw.circle(surf, (20, 16, 26), (int(px + self.r * 0.3 + ex), int(py - self.r * 0.15 + ey)), eye_r)
        if self.max_shield > 0 and self.shield > 0:
            ratio = self.shield / self.max_shield
            pygame.draw.arc(surf, (140, 200, 255), (px - self.r - 4, py - self.r - 4, (self.r + 4) * 2, (self.r + 4) * 2), 0, TAU * ratio, 3)
        if self.hp_bar_timer > 0 or self.hp < self.max_hp:
            bw = max(30, int(self.r * 2.4)); bh = 5
            bx = px - bw // 2; by = py - self.r - 14
            pygame.draw.rect(surf, (0, 0, 0), (bx - 1, by - 1, bw + 2, bh + 2))
            pygame.draw.rect(surf, (70, 30, 40), (bx, by, bw, bh))
            ratio = clamp(self.hp / self.max_hp, 0, 1)
            if self.elements.fire > 0: col2 = (255, 120, 50)
            elif self.elements.ice > 0: col2 = (120, 200, 255)
            elif self.elements.shock > 0: col2 = (200, 180, 255)
            elif self.elements.dark > 0: col2 = (200, 80, 180)
            else: col2 = (220, 70, 80) if ratio > 0.5 else (250, 110, 60)
            pygame.draw.rect(surf, col2, (bx, by, int(bw * ratio), bh))
        if self.is_elite and self.affix:
            nm = dict((k, n) for k, n, c in ELITE_AFFIXES).get(self.affix, self.affix)
            if self.affix == "berserk_done": nm = "狂暴"
            draw_text(surf, nm, 10, self.affix_color or (255, 255, 255), (px, py - self.r - 26), center=True, bold=True)

    def _draw_wings(self, surf, px, py, col):
        wing = math.sin(self.wobble * 8) * 8
        pygame.draw.polygon(surf, darken(col, 0.6),
            [(px - self.r, py - 2), (px - self.r - 12, py - 12 + wing), (px - 4, py + 2)])
        pygame.draw.polygon(surf, darken(col, 0.6),
            [(px + self.r, py - 2), (px + self.r + 12, py - 12 + wing), (px + 4, py + 2)])

# ===== 镜像 =====
class MirrorEnemy(Enemy):
    def __init__(self, x, y, player, floor):
        super().__init__(x, y, "brute", floor)
        self.kind = "mirror"; self.r = 12
        self.max_hp = player.max_hp; self.hp = player.max_hp
        self.speed = player.speed; self.dmg = player.dmg * 1.2
        self.color = (120, 140, 220); self.reach = 70
        self.pattern = "swing"; self.atk_cd = 0.6
        self.xp_val = int(80 + floor * 40); self.gold_val = int(50 + floor * 30)
    def die(self, game):
        if self.dead: return
        self.dead = True
        game.player.kills += 1
        game.player.gain_xp(self.xp_val, game)
        game.drop_gold(self.x, self.y, self.gold_val)
        game.burst(self.x, self.y, self.color, 30)
        game.shake = min(15, game.shake + 8)
        game.flash_msg("镜像击败！")
        pool = [r for r in RELICS if r not in game.player.relics and (RELICS[r]["rarity"] != "legendary" or game.floor >= 4)]
        if pool:
            rid = random.choice(pool); game.player.relics[rid] = True
        game.room.cleared = True
        game.room.portal = Portal((COLS // 2) * TILE, 2.4 * TILE)

# ===== BOSS =====
class BossBase(Enemy):
    def __init__(self, x, y, floor, kind):
        super().__init__(x, y, "brute", floor)
        self.kind = kind; self.r = 32
        self.max_hp = int((520 + 320 * floor) * 1.3); self.hp = self.max_hp
        self.speed = 84.0; self.dmg = (22 + 5 * floor) * 1.3
        self.xp_val = 240 + 100 * floor; self.gold_val = 180 + 80 * floor
        self.atk_timer = 2.2
        self.action = "idle"; self.action_t = 1.6
        self.cvx = 0.0; self.cvy = 0.0
        self.is_boss = True; self.phase = 1; self.anim_t = 0.0
        self.blood_orb_timer = 12.0; self.gravity_field = None
    def _common_update(self, dt, game):
        if self.dead: return False
        p = game.player
        self.flash = max(0, self.flash - dt)
        self.wobble += dt * 2.2; self.anim_t += dt
        self.action_t -= dt; self.atk_timer = max(0, self.atk_timer - dt)
        self.elements.update(dt, self, game)
        if self.hp <= 0 or self.dead: return False
        if self.phase == 1 and self.hp < self.max_hp * 0.66:
            self.phase = 2; self.speed *= 1.15
            game.flash_msg("BOSS 进入二阶段！"); game.shake = min(15, game.shake + 10)
            game.burst(self.x, self.y, (255, 140, 60), 40)
        elif self.phase == 2 and self.hp < self.max_hp * 0.33:
            self.phase = 3; self.speed *= 1.15
            game.flash_msg("BOSS 进入最终阶段！"); game.shake = min(15, game.shake + 12)
            game.burst(self.x, self.y, (255, 60, 60), 60)
        if self.phase == 2 and self.hp < self.max_hp * 0.4:
            self.blood_orb_timer -= dt
            if self.blood_orb_timer <= 0 and not any(o.alive for o in game.blood_orbs):
                self.blood_orb_timer = 12.0
                a = random.uniform(0, TAU); r = 200
                ox = self.x + math.cos(a) * r; oy = self.y + math.sin(a) * r
                if is_wall(game.room.grid, ox, oy): ox = self.x + math.cos(a) * 80; oy = self.y + math.sin(a) * 80
                game.blood_orbs.append(BloodOrb(ox, oy, self.max_hp * 0.05))
        if self.gravity_field is not None:
            g = self.gravity_field; g["life"] -= dt
            if dist(p.x, p.y, g["x"], g["y"]) < g["r"]: p.speed_penalty = 0.65
            if g["life"] <= 0:
                game.shockwaves.append(Shockwave(g["x"], g["y"], g["r"], (200, 80, 220), 0.5))
                if dist(p.x, p.y, g["x"], g["y"]) < g["r"]: p.hurt(self.dmg * 1.2, game, g["x"], g["y"])
                self.gravity_field = None
        if abs(self.kx) > 3 or abs(self.ky) > 3:
            try_move(self, self.kx * dt, self.ky * dt, game.room.grid)
            self.kx *= 0.88; self.ky *= 0.88
        else: self.kx = self.ky = 0
        if not p.alive: return False
        return True
    def die(self, game):
        if self.dead: return
        self.dead = True
        game.player.kills += 1
        game.player.gain_xp(self.xp_val, game)
        game.drop_gold(self.x, self.y, self.gold_val)
        game.burst(self.x, self.y, self.color, 60)
        game.shake = 15
        game.flash_msg("BOSS 被击败！")
        for _ in range(6):
            game.coins.append(Coin(self.x + random.uniform(-30, 30), self.y + random.uniform(-30, 30), 20))
        for _ in range(3):
            kind = random.choice(list(GEM_CONFIG.keys()))
            game.items.append(Gem(self.x + random.uniform(-50, 50), self.y + random.uniform(-50, 50), kind))
    def _draw_base(self, surf, main_col):
        self.elements.draw_aura(surf, self.x, self.y, self.r + 8)
        bob = math.sin(self.wobble) * 3
        px = int(self.x); py = int(self.y + bob)
        pygame.draw.ellipse(surf, (20, 10, 16), (int(self.x - self.r * 1.05), int(self.y + self.r * 0.6), int(self.r * 2.1), int(self.r * 0.9)))
        base_col = (255, 255, 255) if self.flash > 0 else main_col
        if self.phase == 1: col = base_col
        elif self.phase == 2: col = lerp_color(base_col, (255, 180, 80), 0.35)
        else: col = lerp_color(base_col, (255, 255, 120), 0.5)
        if self.gravity_field:
            g = self.gravity_field
            ov = pygame.Surface((g["r"] * 2, g["r"] * 2), pygame.SRCALPHA)
            pygame.draw.circle(ov, (200, 80, 220, 80), (g["r"], g["r"]), g["r"])
            surf.blit(ov, (int(g["x"] - g["r"]), int(g["y"] - g["r"])))
        if self.phase >= 2:
            pulse = 0.5 + 0.5 * math.sin(self.wobble * 4)
            ring_col = (255, 180, 80) if self.phase == 2 else (255, 100, 80)
            pygame.draw.circle(surf, ring_col, (px, py), self.r + 14, max(2, int(5 * pulse)))
        return px, py, col

class BossGuardian(BossBase):
    def __init__(self, x, y, floor):
        super().__init__(x, y, floor, "guardian")
        self.color = (236, 70, 92)
    def update(self, dt, game):
        if not self._common_update(dt, game): return
        p = game.player
        dx = p.x - self.x; dy = p.y - self.y
        d = math.hypot(dx, dy) or 0.001
        if self.action == "idle":
            self.facing = math.atan2(dy, dx)
            if d > 95: try_move(self, dx / d * self.speed * dt, dy / d * self.speed * dt, game.room.grid)
            if self.action_t <= 0: self._choose()
        elif self.action == "charge":
            try_move(self, self.cvx * dt, self.cvy * dt, game.room.grid)
            if dist(self.x, self.y, p.x, p.y) < self.r + p.r + 8: p.hurt(self.dmg * 0.85, game, self.x, self.y)
            if self.action_t <= 0: self.action = "idle"; self.action_t = 1.0 if self.phase >= 2 else 1.2
        elif self.action == "cast":
            if self.action_t <= 0:
                n = 18 if self.phase >= 2 else 16
                off = random.uniform(0, TAU); spd = 240 if self.phase >= 2 else 215
                for i in range(n):
                    a = off + i * TAU / n
                    game.projectiles.append(Projectile(self.x + math.cos(a) * (self.r + 8), self.y + math.sin(a) * (self.r + 8),
                        math.cos(a) * spd, math.sin(a) * spd, self.dmg * 0.6, False, (255, 90, 120), 8, 2.6, True, element="dark"))
                self.action = "idle"; self.action_t = 1.4 if self.phase >= 2 else 1.7
        elif self.action == "windup":
            self.facing = math.atan2(dy, dx)
            if self.action_t <= 0:
                a = math.atan2(dy, dx)
                self.cvx = math.cos(a) * 640; self.cvy = math.sin(a) * 640
                self.action = "charge"; self.action_t = 0.55
        elif self.action == "summon":
            if self.action_t <= 0:
                n = 3 if self.phase >= 2 else 2
                pool = ["slime", "goblin", "bat"]
                if self.phase >= 2: pool.append("archer")
                for _ in range(n):
                    a = random.uniform(0, TAU); r = random.uniform(60, 110)
                    sx = self.x + math.cos(a) * r; sy = self.y + math.sin(a) * r
                    if is_wall(game.room.grid, sx, sy): sx = self.x; sy = self.y + 50
                    game.room.enemies.append(Enemy(sx, sy, random.choice(pool), max(1, game.floor)))
                self.action = "idle"; self.action_t = 1.6
        elif self.action == "gravity":
            if self.action_t <= 0:
                self.gravity_field = {"x": p.x, "y": p.y, "r": 150, "life": 3.0}
                self.action = "idle"; self.action_t = 1.6
        elif self.action == "spiral":
            if self.action_t <= 0:
                a0 = random.uniform(0, TAU)
                for i in range(12):
                    a = a0 + i * TAU / 6
                    game.projectiles.append(Projectile(self.x + math.cos(a) * (self.r + 8), self.y + math.sin(a) * (self.r + 8),
                        math.cos(a) * 260, math.sin(a) * 260, self.dmg * 0.5, False, (255, 80, 180), 7, 2.5, True, element="dark"))
                self.action = "idle"; self.action_t = 1.8
    def _choose(self):
        r = random.random()
        if self.phase == 1:
            if r < 0.32: self.action = "windup"; self.action_t = 0.62
            elif r < 0.62: self.action = "cast"; self.action_t = 0.72
            elif r < 0.82: self.action = "summon"; self.action_t = 0.55
            else: self.action = "cast"; self.action_t = 0.5
        elif self.phase == 2:
            if r < 0.25: self.action = "windup"; self.action_t = 0.45
            elif r < 0.45: self.action = "cast"; self.action_t = 0.55
            elif r < 0.60: self.action = "summon"; self.action_t = 0.42
            elif r < 0.75: self.action = "gravity"; self.action_t = 0.55
            else: self.action = "spiral"; self.action_t = 0.5
        else:
            if r < 0.20: self.action = "windup"; self.action_t = 0.35
            elif r < 0.35: self.action = "cast"; self.action_t = 0.45
            elif r < 0.50: self.action = "summon"; self.action_t = 0.35
            elif r < 0.70: self.action = "gravity"; self.action_t = 0.5
            else: self.action = "spiral"; self.action_t = 0.4
    def draw(self, surf):
        if self.dead: return
        px, py, col = self._draw_base(surf, self.color)
        pygame.draw.circle(surf, darken(col, 0.4), (px, py), self.r + 8)
        for i in range(8):
            a = self.wobble * 0.8 + i * math.pi / 4
            ex = px + math.cos(a) * (self.r + 22); ey = py + math.sin(a) * (self.r + 22)
            pygame.draw.line(surf, darken(col, 0.5), (px, py), (int(ex), int(ey)), 5)
        pygame.draw.circle(surf, col, (px, py), self.r)
        pygame.draw.circle(surf, (20, 10, 16), (px, py), self.r, 4)
        pygame.draw.circle(surf, (80, 20, 40), (px, py), int(self.r * 0.65))
        core_pulse = 0.6 + 0.4 * math.sin(self.wobble * 6)
        pygame.draw.circle(surf, (255, 220, 60), (px, py), int(self.r * 0.3 * core_pulse + 3))
        ex = math.cos(self.facing) * 5; ey = math.sin(self.facing) * 4
        eye_col = (255, 220, 64) if self.phase == 1 else ((255, 180, 80) if self.phase == 2 else (255, 80, 80))
        pygame.draw.circle(surf, eye_col, (int(px - self.r * 0.32 + ex), int(py - self.r * 0.18 + ey)), 5)
        pygame.draw.circle(surf, eye_col, (int(px + self.r * 0.32 + ex), int(py - self.r * 0.18 + ey)), 5)

class BossDragon(BossBase):
    def __init__(self, x, y, floor):
        super().__init__(x, y, floor, "dragon")
        self.color = (200, 80, 40); self.r = 38
        self.max_hp = int(self.max_hp * 0.95); self.hp = self.max_hp
        self.speed = 95; self.flyer = True
        self.flame_duration = 0.0; self.flame_dir = 0.0; self.flame_tick = 0.0
        self.dive_timer = 0.0; self.dive_vx = 0.0; self.dive_vy = 0.0
    def update(self, dt, game):
        if not self._common_update(dt, game): return
        p = game.player
        dx = p.x - self.x; dy = p.y - self.y
        d = math.hypot(dx, dy) or 0.001
        if self.flame_duration > 0:
            self.flame_duration -= dt; self.flame_tick -= dt
            if self.flame_tick <= 0:
                self.flame_tick = 0.12
                for off in (-0.35, -0.15, 0, 0.15, 0.35):
                    a = self.flame_dir + off
                    game.projectiles.append(Projectile(self.x + math.cos(a) * (self.r + 8), self.y + math.sin(a) * (self.r + 8),
                        math.cos(a) * 320, math.sin(a) * 320, self.dmg * 0.6, False, (255, 120, 40), 7, 1.5, True, element="fire"))
            return
        if self.action == "idle":
            self.facing = math.atan2(dy, dx)
            perp = math.atan2(dy, dx) + math.pi / 2
            try_move(self, math.cos(perp) * self.speed * 0.5 * dt, math.sin(perp) * self.speed * 0.5 * dt, game.room.grid)
            if self.action_t <= 0: self._choose()
        elif self.action == "flame":
            self.facing = math.atan2(dy, dx)
            if self.action_t <= 0:
                self.flame_duration = 1.5; self.flame_dir = math.atan2(dy, dx); self.flame_tick = 0
                game.flash_msg("龙息！")
                self.action = "flame_active"; self.action_t = 1.5
        elif self.action == "flame_active":
            if self.action_t <= 0: self.action = "idle"; self.action_t = 1.2
        elif self.action == "dive_prep":
            self.facing = math.atan2(dy, dx)
            if self.action_t <= 0:
                a = math.atan2(dy, dx)
                self.dive_vx = math.cos(a) * 800; self.dive_vy = math.sin(a) * 800
                self.dive_timer = 0.6; self.action = "diving"; self.action_t = 0.6
        elif self.action == "diving":
            self.dive_timer -= dt
            self.x += self.dive_vx * dt; self.y += self.dive_vy * dt
            self.x = clamp(self.x, TILE * 1.5, W - TILE * 1.5); self.y = clamp(self.y, TILE * 1.5, H - TILE * 1.5)
            if dist(self.x, self.y, p.x, p.y) < self.r + p.r + 8: p.hurt(self.dmg * 1.5, game, self.x, self.y)
            if self.dive_timer <= 0: self.action = "idle"; self.action_t = 1.0
        elif self.action == "tail_sweep":
            if self.action_t <= 0:
                game.shockwaves.append(Shockwave(self.x, self.y, 180, (255, 150, 60), 0.4))
                if dist(self.x, self.y, p.x, p.y) < 180:
                    p.hurt(self.dmg * 1.2, game, self.x, self.y)
                    a = math.atan2(p.y - self.y, p.x - self.x)
                    p.x += math.cos(a) * 100; p.y += math.sin(a) * 100
                self.action = "idle"; self.action_t = 1.3
    def _choose(self):
        r = random.random()
        if self.phase == 1:
            if r < 0.5: self.action = "flame"; self.action_t = 0.7
            elif r < 0.8: self.action = "dive_prep"; self.action_t = 0.5
            else: self.action = "tail_sweep"; self.action_t = 0.6
        else:
            if r < 0.45: self.action = "flame"; self.action_t = 0.5
            elif r < 0.7: self.action = "dive_prep"; self.action_t = 0.4
            else: self.action = "tail_sweep"; self.action_t = 0.5
    def draw(self, surf):
        if self.dead: return
        px, py, col = self._draw_base(surf, self.color)
        wing_flap = math.sin(self.wobble * 6) * 15
        pygame.draw.polygon(surf, darken(col, 0.5), [(px - self.r * 0.6, py - 5), (px - self.r - 30, py - 20 + wing_flap), (px - self.r - 35, py + 10 + wing_flap * 0.5), (px - self.r * 0.4, py + 15)])
        pygame.draw.polygon(surf, darken(col, 0.5), [(px + self.r * 0.6, py - 5), (px + self.r + 30, py - 20 + wing_flap), (px + self.r + 35, py + 10 + wing_flap * 0.5), (px + self.r * 0.4, py + 15)])
        pygame.draw.ellipse(surf, darken(col, 0.4), (px - self.r, py - self.r + 4, self.r * 2, self.r * 1.7))
        pygame.draw.ellipse(surf, col, (px - self.r + 2, py - self.r + 6, self.r * 2 - 4, self.r * 1.5))
        head_x = px + math.cos(self.facing) * self.r * 0.7
        head_y = py + math.sin(self.facing) * self.r * 0.7
        pygame.draw.circle(surf, darken(col, 0.3), (int(head_x), int(head_y)), int(self.r * 0.65))
        pygame.draw.circle(surf, col, (int(head_x), int(head_y)), int(self.r * 0.6))
        ex = math.cos(self.facing + 0.3) * 5; ey = math.sin(self.facing + 0.3) * 4
        eye_col = (255, 240, 100) if self.phase == 1 else ((255, 150, 80) if self.phase == 2 else (255, 50, 50))
        pygame.draw.circle(surf, eye_col, (int(head_x - 5 + ex), int(head_y - 3 + ey)), 4)

def make_boss(x, y, floor):
    return random.choice([BossGuardian, BossDragon])(x, y, floor)

# ===== 帮手 =====
class Companion:
    def __init__(self, x, y, kind, floor):
        self.kind = kind; self.x = x; self.y = y; self.r = 11
        self.facing = 0.0; self.wobble = random.uniform(0, TAU)
        if kind == "mercenary":
            self.name = "佣兵"; self.max_hp = 80 + floor * 20; self.speed = 180
            self.dmg = 6 + floor * 2; self.reach = 45; self.ranged = False
            self.color = (180, 150, 100); self.atk_cd = 1.0; self.block_chance = 0.35
        elif kind == "apprentice":
            self.name = "法师学徒"; self.max_hp = 50 + floor * 10; self.speed = 160
            self.dmg = 8 + floor * 3; self.reach = 260; self.ranged = True
            self.color = (120, 160, 240); self.atk_cd = 1.8; self.block_chance = 0.0
        else:
            self.name = "猎手"; self.max_hp = 60 + floor * 12; self.speed = 210
            self.dmg = 7 + floor * 2; self.reach = 300; self.ranged = True
            self.color = (150, 220, 120); self.atk_cd = 1.4; self.block_chance = 0.0
        self.hp = self.max_hp; self.dead = False; self.flash = 0.0
        self.atk_timer = 0.0; self.blocking = False
    def update(self, dt, game):
        if self.dead: return
        self.wobble += dt * 3; self.flash = max(0, self.flash - dt)
        self.atk_timer = max(0, self.atk_timer - dt)
        p = game.player
        if not p.alive: return
        nearest = None; nd = 1e9
        for e in game.room.enemies:
            if e.dead: continue
            d = dist(self.x, self.y, e.x, e.y)
            if d < nd: nd = d; nearest = e
        if nearest is None: return
        dx = nearest.x - self.x; dy = nearest.y - self.y
        d = math.hypot(dx, dy) or 0.001
        self.facing = math.atan2(dy, dx)
        if self.ranged:
            if d < self.reach * 0.6: try_move(self, -dx / d * self.speed * dt, -dy / d * self.speed * dt, game.room.grid)
            elif d > self.reach * 0.9: try_move(self, dx / d * self.speed * dt, dy / d * self.speed * dt, game.room.grid)
        else:
            if d > self.reach * 0.7: try_move(self, dx / d * self.speed * dt, dy / d * self.speed * dt, game.room.grid)
        if self.atk_timer <= 0:
            if self.ranged and d < self.reach:
                self.atk_timer = self.atk_cd
                a = self.facing
                col = (120, 160, 240) if self.kind == "apprentice" else (200, 220, 120)
                element = "ice" if self.kind == "apprentice" else None
                game.projectiles.append(Projectile(self.x + math.cos(a) * (self.r + 6), self.y + math.sin(a) * (self.r + 6),
                    math.cos(a) * 400, math.sin(a) * 400, self.dmg, True, col, 5, 1.5, element=element))
            elif not self.ranged and d < self.reach:
                self.atk_timer = self.atk_cd
                nearest.hurt(self.dmg, game, self.x, self.y, 80)
    def hurt(self, dmg, game, sx=None, sy=None):
        if self.dead: return
        if self.block_chance > 0 and random.random() < self.block_chance:
            self.blocking = True; return
        self.hp -= dmg; self.flash = 0.15
        if self.hp <= 0:
            self.dead = True; game.flash_msg(self.name + "倒下了")
            game.burst(self.x, self.y, self.color, 20)
    def draw(self, surf):
        if self.dead: return
        bob = math.sin(self.wobble) * 2
        px = int(self.x); py = int(self.y + bob)
        pygame.draw.ellipse(surf, (20, 16, 28), (int(self.x) - 10, int(self.y) + 6, 20, 10))
        col = (255, 255, 255) if self.flash > 0 else self.color
        pygame.draw.circle(surf, darken(col, 0.5), (px, py), self.r + 2)
        pygame.draw.circle(surf, col, (px, py), self.r)
        ex = math.cos(self.facing) * 2; ey = math.sin(self.facing) * 2
        pygame.draw.circle(surf, (20, 16, 26), (int(px - 2 + ex), int(py - 2 + ey)), 2)
        pygame.draw.circle(surf, (20, 16, 26), (int(px + 2 + ex), int(py - 2 + ey)), 2)
        draw_text(surf, self.name, 10, col, (px, py - self.r - 12), center=True, bold=True)
        bw = 30; bh = 4; bx = px - bw // 2; by = py - self.r - 4
        pygame.draw.rect(surf, (50, 30, 30), (bx, by, bw, bh))
        pygame.draw.rect(surf, (100, 220, 120), (bx, by, int(bw * clamp(self.hp / self.max_hp, 0, 1)), bh))

class Merchant:
    def __init__(self, x, y, doubled=False):
        self.x = x; self.y = y; self.r = 18; self.t = 0.0; self.doubled = doubled
    def update(self, dt): self.t += dt
    def draw(self, surf):
        bob = math.sin(self.t * 2) * 2
        px = int(self.x); py = int(self.y + bob)
        pygame.draw.ellipse(surf, (20, 16, 28), (int(self.x) - 16, int(self.y) + 10, 32, 14))
        glow = pygame.Surface((80, 80), pygame.SRCALPHA)
        for i in range(40, 0, -1):
            a = int(70 * (i / 40) ** 2)
            pygame.draw.circle(glow, (255, 215, 90, a), (40, 40), i)
        surf.blit(glow, (px - 40, py - 40))
        robe_col = (120, 90, 180) if not self.doubled else (180, 100, 100)
        robe = [(px - 15, py + 16), (px - 17, py - 8), (px, py - 18), (px + 17, py - 8), (px + 15, py + 16)]
        pygame.draw.polygon(surf, robe_col, robe)
        pygame.draw.circle(surf, (230, 200, 170), (px, py - 20), 9)
        hat = [(px - 11, py - 25), (px + 11, py - 25), (px, py - 42)]
        pygame.draw.polygon(surf, (90, 60, 150) if not self.doubled else (150, 60, 60), hat)
        draw_text(surf, "$", 12, C_GOLD, (px, py + 2), center=True, bold=True)

# ===== 房间 =====
class Room:
    def __init__(self, kind, floor, game):
        self.kind = kind; self.floor = floor; self.game = game
        self.grid = gen_grid()
        self.enemies = []; self.torches = []
        self.variants = [[random.random() for _ in range(COLS)] for _ in range(ROWS)]
        self.cleared = False
        self.portal = None; self.merchant = None
        self.chests = []
        self.traps = []; self.barrels = []
        self.altars = []; self.element_altars = []
        self.gamble = None; self.fate_dice = None
        self.demonic_altar = None
        self.crystals = []; self.pedestal = None
        self.fountains = []; self.arena_core = None
        self.wave_timer = 0.0; self.wave_spawn_timer = 0.0
        self.wave_count = 0; self.wave_total_time = 0.0
        self.no_skills = False; self.curse_timer = 0.0
        self.relic_choices = []
        self.arena_stage = 0; self.arena_total = 3
        self.gen_torches()
        self.spawn_enemies(game)
        self.spawn_traps()
        self.build_background()

    def gen_torches(self):
        target = random.randint(2, 4); tries = 0; used = []
        while len(self.torches) < target and tries < 500:
            tries += 1
            cx = random.randint(1, COLS - 2); cy = random.randint(1, ROWS - 2)
            if self.grid[cy][cx]: continue
            near = ((not self.grid[cy + 1][cx]) or (not self.grid[cy - 1][cx]) or
                    (not self.grid[cy][cx + 1]) or (not self.grid[cy][cx - 1]))
            if not near: continue
            too_close = False
            for (px, py) in used:
                if dist((cx + 0.5) * TILE, (cy + 0.5) * TILE, px, py) < 200: too_close = True; break
            if too_close: continue
            tx = (cx + 0.5) * TILE; ty = (cy + 0.5) * TILE
            self.torches.append([tx, ty, random.uniform(0, TAU)])
            used.append((tx, ty))

    def spawn_enemies(self, game):
        px = (COLS // 2) * TILE; py = (ROWS - 3) * TILE
        if self.kind == "combat":
            count = 3 + self.floor + random.randint(0, 2)
            kinds = FLOOR_UNLOCK.get(min(self.floor, 5), ["slime", "goblin"])
            for _ in range(count):
                sx, sy = find_spawn(self.grid, px, py, 170)
                e = Enemy(sx, sy, random.choice(kinds), self.floor)
                if random.random() < 0.12 + 0.03 * self.floor: e.make_elite(game)
                self.enemies.append(e)
        elif self.kind == "boss":
            self.enemies.append(make_boss((COLS // 2) * TILE, 3.6 * TILE, self.floor))
        elif self.kind == "wave":
            self.wave_total_time = max(20, 32 - self.floor * 2)
            self.wave_timer = self.wave_total_time; self.wave_spawn_timer = 1.0
        elif self.kind == "shop":
            self.merchant = Merchant((COLS // 2) * TILE, (ROWS // 2) * TILE, False)
            self.cleared = True; self.portal = Portal((COLS // 2) * TILE, 2.4 * TILE)
        elif self.kind == "mirror_shop":
            self.merchant = Merchant((COLS // 2) * TILE, (ROWS // 2) * TILE, True)
            self.cleared = True; self.portal = Portal((COLS // 2) * TILE, 2.4 * TILE)
        elif self.kind == "treasure":
            self.chests = [Chest((COLS // 2) * TILE, (ROWS // 2) * TILE)]
        elif self.kind == "vault":
            cx = COLS // 2 * TILE; cy = ROWS // 2 * TILE
            for i in range(6):
                a = i * TAU / 6
                bx = cx + math.cos(a) * 120; by = cy + math.sin(a) * 120
                if not is_wall(self.grid, bx, by): self.chests.append(Chest(bx, by))
            kinds = FLOOR_UNLOCK.get(min(self.floor, 5), ["slime"])
            for _ in range(3 + self.floor // 2):
                sx, sy = find_spawn(self.grid, px, py, 100)
                e = Enemy(sx, sy, random.choice(kinds), self.floor); e.make_elite(game)
                self.enemies.append(e)
        elif self.kind == "element_altar":
            elements_list = ["fire", "ice", "shock", "dark"]
            xs = [COLS // 2 - 6, COLS // 2 - 2, COLS // 2 + 2, COLS // 2 + 6]
            for i, el in enumerate(elements_list):
                self.element_altars.append(ElementAltar(xs[i] * TILE, (ROWS // 2) * TILE, el))
            kinds = FLOOR_UNLOCK.get(min(self.floor, 5), ["slime"])
            for _ in range(3):
                sx, sy = find_spawn(self.grid, px, py, 150)
                self.enemies.append(Enemy(sx, sy, random.choice(kinds), self.floor))
        elif self.kind == "fate_dice":
            self.fate_dice = FateDice((COLS // 2) * TILE, (ROWS // 2) * TILE)
        elif self.kind == "demonic_altar":
            self.demonic_altar = DemonicAltar((COLS // 2) * TILE, (ROWS // 2) * TILE)
        elif self.kind == "altar":
            kinds = ["hp", "gold", "curse"]; random.shuffle(kinds)
            xs = [COLS // 2 - 5, COLS // 2, COLS // 2 + 5]
            for i, k in enumerate(kinds):
                self.altars.append(Altar(xs[i] * TILE, (ROWS // 2) * TILE, k))
        elif self.kind == "gamble":
            self.gamble = GambleTable((COLS // 2) * TILE, (ROWS // 2) * TILE, 3)
        elif self.kind == "rest":
            self.crystals.append(RestCrystal((COLS // 2) * TILE, (ROWS // 2) * TILE))
        elif self.kind == "fountain":
            self.fountains.append(Fountain((COLS // 2) * TILE, (ROWS // 2) * TILE))
            self.cleared = True; self.portal = Portal((COLS // 2) * TILE, 2.4 * TILE)
        elif self.kind == "trial":
            self.no_skills = True
            count = 3 + self.floor
            kinds = FLOOR_UNLOCK.get(min(self.floor, 5), ["slime"])
            for _ in range(count):
                sx, sy = find_spawn(self.grid, px, py, 170)
                e = Enemy(sx, sy, random.choice(kinds), self.floor); e.make_elite(game)
                self.enemies.append(e)
        elif self.kind == "mirror":
            self.pedestal = MirrorPedestal((COLS // 2) * TILE, (ROWS // 2) * TILE)
        elif self.kind == "relic_choice":
            pool = [r for r in RELICS if r not in game.player.relics and (RELICS[r]["rarity"] != "legendary" or self.floor >= 3)]
            random.shuffle(pool); self.relic_choices = pool[:4]
        elif self.kind == "curse_trial":
            self.curse_timer = 30.0
            count = 4 + self.floor
            kinds = FLOOR_UNLOCK.get(min(self.floor, 5), ["slime"])
            for _ in range(count):
                sx, sy = find_spawn(self.grid, px, py, 150)
                e = Enemy(sx, sy, random.choice(kinds), self.floor)
                if random.random() < 0.3: e.make_elite(game)
                self.enemies.append(e)
        elif self.kind == "arena":
            self.arena_core = ArenaCore((COLS // 2) * TILE, 3.6 * TILE)
            self.spawn_arena_wave(game)

    def spawn_arena_wave(self, game):
        px = (COLS // 2) * TILE; py = (ROWS - 3) * TILE
        kinds = FLOOR_UNLOCK.get(min(self.floor, 5), ["slime"])
        count = 2 + self.arena_stage
        for _ in range(count):
            sx, sy = find_spawn(self.grid, px, py, 150)
            e = Enemy(sx, sy, random.choice(kinds), self.floor)
            if random.random() < 0.2: e.make_elite(game)
            self.enemies.append(e)
        game.flash_msg("竞技场 第 %d/%d 波" % (self.arena_stage + 1, self.arena_total))

    def spawn_traps(self):
        if self.kind in ("shop", "boss", "altar", "gamble", "rest", "relic_choice",
                         "mirror_shop", "fountain", "arena", "vault", "element_altar",
                         "fate_dice", "demonic_altar"):
            return
        for _ in range(random.randint(2, 5)):
            cx = random.randint(2, COLS - 3); cy = random.randint(2, ROWS - 3)
            if self.grid[cy][cx]: continue
            if abs(cx - COLS // 2) < 3 and abs(cy - ROWS + 3) < 3: continue
            self.traps.append(SpikeTrap((cx + 0.5) * TILE, (cy + 0.5) * TILE))
        for _ in range(random.randint(2, 4)):
            cx = random.randint(2, COLS - 3); cy = random.randint(2, ROWS - 3)
            if self.grid[cy][cx]: continue
            self.barrels.append(Barrel((cx + 0.5) * TILE, (cy + 0.5) * TILE))

    def build_background(self):
        bg = pygame.Surface((W, H)); bg.fill(C_BG)
        for cy in range(ROWS):
            for cx in range(COLS):
                x = cx * TILE; y = cy * TILE
                if self.grid[cy][cx]:
                    pygame.draw.rect(bg, C_WALL, (x, y, TILE, TILE))
                    pygame.draw.rect(bg, C_WALL_LO, (x, y + TILE - 6, TILE, 6))
                    pygame.draw.rect(bg, C_WALL_HI, (x, y, TILE, 4))
                    v = self.variants[cy][cx]
                    if v > 0.7: pygame.draw.circle(bg, (50, 70, 45), (x + random.randint(8, 32), y + random.randint(8, 32)), 3)
                else:
                    v = self.variants[cy][cx]
                    c = lerp_color(C_FLOOR_A, C_FLOOR_B, v)
                    pygame.draw.rect(bg, c, (x, y, TILE, TILE))
                    pygame.draw.rect(bg, (24, 20, 36), (x, y, TILE, TILE), 1)
        self.bg = bg

    def update(self, dt, game):
        for e in self.enemies: e.update(dt, game)
        if self.merchant: self.merchant.update(dt)
        for c in self.chests: c.update(dt)
        if self.portal: self.portal.update(dt)
        if self.gamble: self.gamble.update(dt)
        if self.fate_dice: self.fate_dice.update(dt)
        if self.demonic_altar: self.demonic_altar.update(dt)
        for a in self.altars: a.update(dt)
        for a in self.element_altars: a.update(dt)
        for c in self.crystals: c.update(dt)
        for f in self.fountains: f.update(dt)
        if self.pedestal: self.pedestal.update(dt)
        if self.arena_core: self.arena_core.update(dt)
        for trap in self.traps: trap.update(dt, game)
        for b in self.barrels: b.update(dt)
        self.barrels = [b for b in self.barrels if not b.dead]
        if self.kind == "wave" and not self.cleared: self.update_wave(dt, game)
        if self.kind == "curse_trial" and not self.cleared:
            self.curse_timer -= dt
            game.player.hurt(4 * dt, game)
            if self.curse_timer <= 0:
                self.cleared = True
                self.portal = Portal((COLS // 2) * TILE, 2.4 * TILE)
                for e in self.enemies: e.dead = True
        if self.kind == "arena" and not self.cleared:
            if all(e.dead for e in self.enemies):
                if self.arena_stage + 1 >= self.arena_total:
                    self.cleared = True; self.portal = Portal((COLS // 2) * TILE, 2.4 * TILE)
                    game.player.gold += 100 + self.floor * 50
                    game.player.gain_xp(50 + self.floor * 25, game)
                else:
                    self.arena_stage += 1; self.spawn_arena_wave(game)

    def update_wave(self, dt, game):
        self.wave_timer -= dt; self.wave_spawn_timer -= dt
        if self.wave_spawn_timer <= 0 and self.wave_timer > 0:
            self.wave_spawn_timer = 3.5
            self.wave_count += 1
            kinds = FLOOR_UNLOCK.get(min(self.floor, 5), ["slime"])
            n = 2 + min(3, self.wave_count // 2)
            for _ in range(n):
                sx, sy = find_spawn(self.grid, game.player.x, game.player.y, 150)
                e = Enemy(sx, sy, random.choice(kinds), self.floor)
                if random.random() < 0.12 + 0.02 * self.floor: e.make_elite(game)
                self.enemies.append(e)
            game.flash_msg("第 %d 波！" % self.wave_count)
        if self.wave_timer <= 0:
            self.cleared = True; self.portal = Portal((COLS // 2) * TILE, 2.4 * TILE)
            game.player.gold += 30 + self.floor * 20
            game.player.gain_xp(20 + self.floor * 10, game)

    def draw_floor(self, surf):
        surf.blit(self.bg, (0, 0))

    def draw_props(self, surf, now):
        for (tx, ty, ph) in self.torches:
            pygame.draw.polygon(surf, (70, 52, 40), [(tx - 5, ty + 8), (tx + 5, ty + 8), (tx + 3, ty - 2), (tx - 3, ty - 2)])
            f = math.sin(now * 11 + ph) * 0.5 + 0.5; fh = 12 + f * 8
            tmp = pygame.Surface((60, 60), pygame.SRCALPHA)
            for i in range(28, 0, -1):
                a = int(180 * (i / 28) ** 1.6)
                pygame.draw.circle(tmp, (255, 170, 60, a), (30, 30), i)
            surf.blit(tmp, (int(tx) - 30, int(ty) - 30 - 8))
            pygame.draw.ellipse(surf, (255, 240, 170), (int(tx - 5), int(ty - 8 - fh), 10, int(fh + 6)))
        for trap in self.traps: trap.draw(surf)
        for b in self.barrels: b.draw(surf)
        for a in self.altars: a.draw(surf)
        for a in self.element_altars: a.draw(surf)
        for c in self.crystals: c.draw(surf)
        for f in self.fountains: f.draw(surf)
        if self.pedestal: self.pedestal.draw(surf)
        if self.arena_core: self.arena_core.draw(surf)
        if self.gamble: self.gamble.draw(surf)
        if self.fate_dice: self.fate_dice.draw(surf)
        if self.demonic_altar: self.demonic_altar.draw(surf)
        for c in self.chests: c.draw(surf)
        if self.merchant: self.merchant.draw(surf)
        if self.portal: self.portal.draw(surf)
        if self.kind == "relic_choice" and not self.cleared:
            for i, rid in enumerate(self.relic_choices):
                rel = RELICS[rid]
                x = (COLS // 2 - 6 + i * 3) * TILE; y = (ROWS // 2 - 2) * TILE
                col = rel["color"]
                glow = pygame.Surface((60, 60), pygame.SRCALPHA)
                pulse = 0.6 + 0.4 * math.sin(now * 3 + i)
                for j in range(30, 0, -1):
                    a = int(70 * (j / 30) ** 2 * pulse)
                    pygame.draw.circle(glow, (col[0], col[1], col[2], a), (30, 30), j)
                surf.blit(glow, (x - 30, y - 30))
                pygame.draw.circle(surf, col, (x, y), 15)
                pygame.draw.circle(surf, RARITY_COLOR[rel["rarity"]], (x, y), 15, 2)
                draw_text(surf, rel["name"], 10, col, (x, y - 28), center=True, bold=True)

game_time = 0.0

# ===== Game =====
class Game:
    PARTICLE_CAP = 500
    def __init__(self, difficulty="normal"):
        global game_time
        game_time = 0.0
        self.audio = Audio()
        self.keys = set()
        self.mouse_x = W // 2; self.mouse_y = H // 2
        self.difficulty = difficulty
        self.floor = 1
        self.plan = self.make_plan(1)
        self.room_index = 0
        self.player = Player((COLS // 2) * TILE, (ROWS - 3) * TILE)
        self.room = None
        self.projectiles = []; self.particles = []; self.texts = []
        self.slashes = []; self.shockwaves = []; self.coins = []
        self.fire_areas = []; self.blood_orbs = []
        self.lightnings = []; self.items = []
        self.ambient_particles = []
        self.shake = 0.0; self.t = 0.0
        self.state = "play"
        self.shop_open = False
        self.msg = ""; self.msg_t = 0.0
        self.portal_cd = 0.0
        self.flash_screen = 0.0
        self.world = pygame.Surface((W, H))
        self.light_mask = pygame.Surface((W, H), pygame.SRCALPHA)
        self.vignette = pygame.Surface((W, H), pygame.SRCALPHA)
        self._build_vignette()
        self.pending_upgrades = 0
        self.upgrade_choices = []; self.upgrade_rects = []
        self.shop_rects = []
        self.demonic_rects = []
        self.show_demonic_menu = False
        self.combat_log = []
        self.show_stats = False
        self.show_settings = False
        self.enemy_hp_mult = 1.0
        self.tutorial_timer = 22.0
        self.hover_relic = None
        self.apply_difficulty()
        self.load_room()

    def _build_vignette(self):
        self.vignette.fill((0, 0, 0, 0))
        for i in range(60):
            a = int(80 * (1 - i / 60) ** 2)
            pygame.draw.rect(self.vignette, (0, 0, 0, a), (i, i, W - i * 2, H - i * 2), 1)

    def apply_difficulty(self):
        if self.difficulty == "easy": self.enemy_hp_mult = 0.7; self.enemy_dmg_mul = 0.7
        elif self.difficulty == "hard": self.enemy_hp_mult = 1.2; self.enemy_dmg_mul = 1.2
        else: self.enemy_hp_mult = 1.0; self.enemy_dmg_mul = 1.0

    def log(self, text, color=(220, 220, 240)):
        self.combat_log.append([text, color, 4.0])
        if len(self.combat_log) > 8: self.combat_log.pop(0)

    def make_plan(self, floor):
        """第1层：8间房无BOSS（宝库收尾）；第2层起：房间数递增+BOSS"""
        pool = ["combat", "combat", "wave", "treasure", "shop", "gamble", "altar",
                "trial", "mirror", "rest", "relic_choice", "curse_trial", "mirror_shop",
                "fountain", "arena", "vault", "element_altar", "fate_dice", "demonic_altar"]
        if floor == 1:
            # 第1层：7间房 + 宝库收尾 = 8间，充分发育
            n = 7
            plan = ["combat"]
            last = "combat"
            for _ in range(n - 1):
                choices = [p for p in pool if p != last] or pool
                pick = random.choice(choices)
                plan.append(pick); last = pick
            plan.append("treasure")  # 第1层用宝库收尾，不放BOSS
            return plan
        else:
            # 第2层起：房间数 6~11 间 + BOSS
            n = 5 + min(floor - 1, 5)
            plan = ["combat"]
            last = "combat"
            for _ in range(n - 1):
                choices = [p for p in pool if p != last] or pool
                pick = random.choice(choices)
                plan.append(pick); last = pick
            plan.append("boss")
            return plan

    def load_room(self):
        kind = self.plan[self.room_index]
        self.room = Room(kind, self.floor, self)
        for e in self.room.enemies:
            e.max_hp = int(e.max_hp * self.enemy_hp_mult)
            e.hp = e.max_hp; e.dmg *= self.enemy_dmg_mul
        self.player.x = (COLS // 2) * TILE; self.player.y = (ROWS - 3) * TILE
        self.projectiles = []; self.particles = []; self.texts = []
        self.slashes = []; self.shockwaves = []; self.coins = []
        self.fire_areas = []; self.blood_orbs = []; self.lightnings = []
        self.items = []; self.ambient_particles = []
        self.shop_open = False; self.show_demonic_menu = False
        self.portal_cd = 0.8; self.flash_screen = 0.35
        msgs = {"boss": "BOSS 战！", "shop": "商店 · 可买武器",
                "mirror_shop": "镜像商店 · 翻倍", "treasure": "宝藏房",
                "vault": "金库房", "element_altar": "元素祭坛",
                "fate_dice": "命运之骰 · 按 F 掷骰", "demonic_altar": "恶魔祭坛 · 按 F 交易",
                "wave": "波次生存", "altar": "祭坛", "gamble": "赌场", "rest": "避难所",
                "fountain": "仙灵泉", "trial": "试炼房 · 禁用技能",
                "mirror": "镜像房", "relic_choice": "抉择房",
                "curse_trial": "诅咒试炼", "arena": "竞技场"}
        if kind in msgs:
            self.flash_msg(msgs[kind])
            if kind == "boss":
                self.audio.play("boss")
                if self.player.companion:
                    self.flash_msg("帮手无法进入 BOSS 房"); self.player.companion = None

    def next_room(self):
        self.room_index += 1
        if self.room_index >= len(self.plan):
            self.floor += 1; self.room_index = 0
            self.plan = self.make_plan(self.floor)
            self.flash_msg("进入第 %d 层" % self.floor)
            self.audio.play("portal")
            self.player.hp = min(self.player.max_hp, self.player.hp + 25)
            self.player.mp = self.player.max_mp
            if self.player.companion: self.player.companion.hp = self.player.companion.max_hp
        self.load_room()

    def flash_msg(self, text):
        self.msg = text; self.msg_t = 2.5

    def add_damage_text(self, x, y, value, crit, color=None, size=None):
        if color is None: color = (255, 220, 90) if crit else (255, 255, 255)
        if size is None: size = 22 if crit else 16
        for t in self.texts[-6:]:
            if t.life > t.max_life - 0.15 and abs(t.x - x) < 25 and abs(t.y - y) < 25:
                try:
                    old = int(t.text.replace("+", "").replace("(", "").split()[0])
                    t.text = str(old + int(value))
                except: pass
                t.life = t.max_life; return
        if len(self.texts) < 80:
            self.texts.append(FloatText(x + random.uniform(-8, 8), y + random.uniform(-4, 4), str(value), color, size))

    def burst(self, x, y, color, n):
        for _ in range(n):
            if len(self.particles) >= self.PARTICLE_CAP: break
            a = random.uniform(0, TAU); sp = random.uniform(40, 220)
            self.particles.append(Particle(x, y, math.cos(a) * sp, math.sin(a) * sp,
                                           random.uniform(0.25, 0.6), color, random.uniform(1.5, 4.0), 60.0))

    def spawn_trail(self, x, y, color):
        if len(self.particles) >= self.PARTICLE_CAP: return
        self.particles.append(Particle(x + random.uniform(-6, 6), y + random.uniform(-6, 6),
                                       random.uniform(-25, 25), random.uniform(-25, 25),
                                       random.uniform(0.2, 0.45), color, random.uniform(2, 4)))

    def drop_gold(self, x, y, amount):
        n = min(8, max(2, int(round(amount / 8.0))))
        each = max(1, int(round(amount / n)))
        for _ in range(n):
            self.coins.append(Coin(x + random.uniform(-12, 12), y + random.uniform(-12, 12), each))

    def on_room_cleared(self):
        self.room.cleared = True
        self.room.portal = Portal((COLS // 2) * TILE, 2.4 * TILE)
        self.flash_msg("房间清空！"); self.audio.play("portal")

    def on_player_death(self):
        self.state = "dead"; self.player.alive = False

    def queue_upgrade(self): self.pending_upgrades += 1

    def start_upgrade(self):
        self.state = "upgrade"
        self.upgrade_choices = roll_upgrades(self.player, self.floor, 3)
        self.upgrade_rects = []; self.audio.play("level")

    def choose_upgrade(self, idx):
        if idx < 0 or idx >= len(self.upgrade_choices): return
        apply_upgrade(self.player, self.upgrade_choices[idx], self)
        self.pending_upgrades -= 1
        self.upgrade_choices = []; self.upgrade_rects = []
        self.state = "play"

    def restart(self):
        global game_time
        game_time = 0.0
        self.floor = 1; self.plan = self.make_plan(1); self.room_index = 0
        self.player = Player((COLS // 2) * TILE, (ROWS - 3) * TILE)
        self.state = "play"; self.shake = 0.0
        self.pending_upgrades = 0; self.enemy_hp_mult = 1.0
        self.tutorial_timer = 18.0
        self.apply_difficulty()
        self.load_room()

    def on_key_down(self, key):
        if self.state == "dead":
            if key == pygame.K_r: self.restart()
            return
        if self.state == "upgrade":
            if key in (pygame.K_1, pygame.K_KP1): self.choose_upgrade(0)
            elif key in (pygame.K_2, pygame.K_KP2): self.choose_upgrade(1)
            elif key in (pygame.K_3, pygame.K_KP3): self.choose_upgrade(2)
            return
        if self.show_demonic_menu:
            if key == pygame.K_ESCAPE or key == pygame.K_f:
                self.show_demonic_menu = False
            elif key in (pygame.K_1, pygame.K_KP1): self._demonic_choose(0)
            elif key in (pygame.K_2, pygame.K_KP2): self._demonic_choose(1)
            elif key in (pygame.K_3, pygame.K_KP3): self._demonic_choose(2)
            return
        if self.shop_open:
            if key in (pygame.K_f, pygame.K_ESCAPE): self.shop_open = False
            elif key in (pygame.K_1, pygame.K_KP1): self.buy(0)
            elif key in (pygame.K_2, pygame.K_KP2): self.buy(1)
            elif key in (pygame.K_3, pygame.K_KP3): self.buy(2)
            elif key in (pygame.K_4, pygame.K_KP4): self.buy(3)
            elif key in (pygame.K_5, pygame.K_KP5): self.buy(4)
            elif key in (pygame.K_6, pygame.K_KP6): self.buy(5)
            return
        if key == pygame.K_TAB: self.show_stats = not self.show_stats; return
        if key == pygame.K_ESCAPE: self.show_settings = not self.show_settings; return
        if key == pygame.K_1:
            if self.player.switch_weapon("sword"): self.flash_msg("切换：长剑")
        elif key == pygame.K_2:
            if self.player.switch_weapon("dagger"): self.flash_msg("切换：匕首")
            elif "dagger" not in self.player.owned_weapons: self.flash_msg("未拥有匕首")
        elif key == pygame.K_3:
            if self.player.switch_weapon("staff"): self.flash_msg("切换：法杖")
            elif "staff" not in self.player.owned_weapons: self.flash_msg("未拥有法杖")
        elif key == pygame.K_h: self.player.use_potion("health", self)
        elif key == pygame.K_b: self.player.use_potion("mana", self)
        elif key == pygame.K_q: self.player.cast("fire", self)
        elif key == pygame.K_e: self.player.cast("nova", self)
        elif key == pygame.K_r: self.player.cast("blast", self)
        elif key == pygame.K_g: self.player.ult(self)
        elif key == pygame.K_SPACE: self.player.dash(self)
        elif key == pygame.K_f: self.try_interact()
        elif key == pygame.K_j: self.player.start_attack_hold()
        elif key == pygame.K_k:
            if self.player.companion: self.player.companion = None; self.flash_msg("已遣散帮手")
        elif key == pygame.K_F11: pygame.display.toggle_fullscreen()

    def on_key_up(self, key):
        if key == pygame.K_j: self.player.end_attack_hold(self)

    def on_mouse_down(self, button):
        if self.state == "upgrade":
            for i, rect in enumerate(self.upgrade_rects):
                if rect.collidepoint(self.mouse_x, self.mouse_y): self.choose_upgrade(i); return
            return
        if self.show_demonic_menu:
            for i, rect in enumerate(self.demonic_rects):
                if rect.collidepoint(self.mouse_x, self.mouse_y): self._demonic_choose(i); return
            return
        if self.shop_open:
            for i, rect in enumerate(self.shop_rects):
                if rect.collidepoint(self.mouse_x, self.mouse_y): self.buy(i); return
            return
        if self.state == "play":
            if button == 1: self.player.start_attack_hold()
            elif button == 3: self.player.start_block()

    def on_mouse_up(self, button):
        if button == 1 and self.state == "play" and not self.shop_open: self.player.end_attack_hold(self)
        elif button == 3: self.player.stop_block()

    def try_interact(self):
        p = self.player
        m = self.room.merchant
        if m and dist(p.x, p.y, m.x, m.y) < 70:
            self.shop_open = True; self.audio.play("buy"); return
        for it in self.items:
            if isinstance(it, Potion) and dist(p.x, p.y, it.x, it.y) < 50:
                if it.kind == "health":
                    if p.potions["health"] >= p.potion_max:
                        self.flash_msg("血瓶已满"); self.audio.play("error"); continue
                    p.potions["health"] += 1; self.flash_msg("获得血瓶")
                else:
                    if p.potions["mana"] >= p.potion_max:
                        self.flash_msg("蓝瓶已满"); self.audio.play("error"); continue
                    p.potions["mana"] += 1; self.flash_msg("获得蓝瓶")
                it.picked = True; self.audio.play("pickup"); return
        for c in self.room.chests:
            if not c.opened and dist(p.x, p.y, c.x, c.y) < 60:
                c.opened = True
                if c.is_trap:
                    self.audio.play("explode"); self.flash_msg("陷阱宝箱！")
                    self.shake = min(20, self.shake + 12)
                    self.shockwaves.append(Shockwave(c.x, c.y, 130, (255, 100, 100), 0.5))
                    if dist(p.x, p.y, c.x, c.y) < 130: p.hurt(25, self, c.x, c.y)
                    for e in self.room.enemies:
                        if not e.dead and dist(e.x, e.y, c.x, c.y) < 130: e.hurt(30, self, c.x, c.y, 200.0)
                else:
                    self.audio.play("level"); self.flash_msg("宝藏！")
                    gold_mult = 2 if self.room.kind == "vault" else 1
                    for _ in range(14 * gold_mult):
                        self.coins.append(Coin(c.x + random.uniform(-20, 20), c.y + random.uniform(-20, 20), 18))
                    self.player.gain_xp(50 + self.floor * 25, self)
                if all(cc.opened for cc in self.room.chests):
                    if self.room.kind == "vault":
                        if all(e.dead for e in self.room.enemies):
                            self.room.cleared = True
                            self.room.portal = Portal((COLS // 2) * TILE, 2.4 * TILE)
                    else:
                        self.room.cleared = True
                        self.room.portal = Portal((COLS // 2) * TILE, 2.4 * TILE)
                return
        if self.room.fate_dice and not self.room.fate_dice.used:
            if dist(p.x, p.y, self.room.fate_dice.x, self.room.fate_dice.y) < 70:
                self._roll_fate_dice(); return
        if self.room.demonic_altar and not self.room.demonic_altar.used:
            if dist(p.x, p.y, self.room.demonic_altar.x, self.room.demonic_altar.y) < 70:
                self.show_demonic_menu = True; self.audio.play("demonic"); return
        for alt in self.room.altars:
            if alt.used: continue
            if dist(p.x, p.y, alt.x, alt.y) < 60: self._use_altar(alt); return
        for ea in self.room.element_altars:
            if ea.used: continue
            if dist(p.x, p.y, ea.x, ea.y) < 55: self._use_element_altar(ea); return
        if self.room.gamble and dist(p.x, p.y, self.room.gamble.x, self.room.gamble.y) < 70:
            self._gamble(); return
        for c in self.room.crystals:
            if not c.used and dist(p.x, p.y, c.x, c.y) < 60:
                c.used = True
                p.hp = min(p.max_hp, p.hp + 30); p.mp = min(p.max_mp, p.mp + 30)
                self.flash_msg("休息 +30HP +30MP")
                self.room.cleared = True
                self.room.portal = Portal((COLS // 2) * TILE, 2.4 * TILE); return
        for f in self.room.fountains:
            if not f.used and dist(p.x, p.y, f.x, f.y) < 60:
                f.used = True
                p.hp = p.max_hp; p.mp = p.max_mp
                self.flash_msg("仙灵泉回满！"); return
        if self.room.pedestal and not self.room.pedestal.used:
            if dist(p.x, p.y, self.room.pedestal.x, self.room.pedestal.y) < 70:
                self.room.pedestal.used = True
                mirror = MirrorEnemy(self.room.pedestal.x, self.room.pedestal.y - 60, p, self.floor)
                self.room.enemies.append(mirror)
                self.flash_msg("镜像出现！"); return
        if self.room.kind == "relic_choice" and not self.room.cleared:
            for i, rid in enumerate(self.room.relic_choices):
                x = (COLS // 2 - 6 + i * 3) * TILE; y = (ROWS // 2 - 2) * TILE
                if dist(p.x, p.y, x, y) < 40:
                    p.relics[rid] = True
                    self.flash_msg("获得：" + RELICS[rid]["name"])
                    self.room.cleared = True
                    self.room.portal = Portal((COLS // 2) * TILE, 2.4 * TILE); return

    def _demonic_choose(self, idx):
        """恶魔祭坛 3 选 1"""
        d = self.room.demonic_altar
        if not d or d.used: return
        p = self.player
        if idx == 0:
            # 血之契约：牺牲 30% 最大生命，得传说遗物
            cost = int(p.max_hp * 0.3)
            p.max_hp = max(20, p.max_hp - cost); p.hp = min(p.hp, p.max_hp)
            pool = [r for r in RELICS if RELICS[r]["rarity"] == "legendary" and r not in p.relics]
            if not pool: pool = [r for r in RELICS if r not in p.relics]
            if pool:
                rid = random.choice(pool); p.relics[rid] = True
                self.flash_msg("血之契约：%s" % RELICS[rid]["name"])
            self.log("恶魔契约：牺牲 %d 最大生命" % cost, (255, 100, 100))
        elif idx == 1:
            # 魂之契约：牺牲 20% 攻击力，得传说遗物
            p.bonus_dmg = int(p.bonus_dmg * 0.8)
            if p.base_dmg > 5: p.base_dmg = max(5, int(p.base_dmg * 0.9))
            pool = [r for r in RELICS if RELICS[r]["rarity"] == "legendary" and r not in p.relics]
            if not pool: pool = [r for r in RELICS if r not in p.relics]
            if pool:
                rid = random.choice(pool); p.relics[rid] = True
                self.flash_msg("魂之契约：%s" % RELICS[rid]["name"])
            self.log("恶魔契约：牺牲攻击力", (255, 150, 100))
        else:
            # 魔之契约：牺牲 50% 最大魔法，得 800 金 + 2 稀有遗物
            p.max_mp = max(10, int(p.max_mp * 0.5)); p.mp = min(p.mp, p.max_mp)
            p.gold += 800
            for _ in range(2):
                pool = [r for r in RELICS if RELICS[r]["rarity"] in ("rare", "common") and r not in p.relics]
                if pool:
                    rid = random.choice(pool); p.relics[rid] = True
            self.flash_msg("魔之契约：800金 + 2 遗物")
            self.log("恶魔契约：牺牲魔法", (200, 100, 255))
        d.used = True
        self.show_demonic_menu = False
        self.room.cleared = True
        self.room.portal = Portal((COLS // 2) * TILE, 2.4 * TILE)

    def _use_element_altar(self, ea):
        p = self.player
        ea.used = True
        el = ea.element; cfg = ELEMENTS[el]
        p.element_affinity_type = el
        self.flash_msg(f"★ {cfg['name']}元素亲和！")
        self.audio.play("element")
        for _ in range(50):
            if len(self.particles) >= self.PARTICLE_CAP: break
            a = random.uniform(0, TAU); sp = random.uniform(80, 350)
            self.particles.append(Particle(p.x, p.y, math.cos(a) * sp, math.sin(a) * sp,
                random.uniform(0.5, 1.2), cfg["color"], random.randint(2, 5), -20.0))
        if all(e.dead for e in self.room.enemies):
            self.room.cleared = True
            self.room.portal = Portal((COLS // 2) * TILE, 2.4 * TILE)

    def _use_altar(self, alt):
        p = self.player; alt.used = True
        if alt.kind == "hp":
            cost = int(p.hp * 0.3); p.hp -= cost
            if p.hp < 1: p.hp = 1
            pool = [r for r in RELICS if RELICS[r]["rarity"] == "legendary" and r not in p.relics]
            if not pool: pool = [r for r in RELICS if r not in p.relics]
            rid = random.choice(pool) if pool else None
            if rid: p.relics[rid] = True; self.flash_msg("传说：【%s】" % RELICS[rid]["name"])
        elif alt.kind == "gold":
            cost = min(p.gold, 100); p.gold -= cost
            p.hp = min(p.max_hp, p.hp + 80); p.mp = p.max_mp
            self.flash_msg("回复 80HP，魔满")
        else:
            p.max_hp = max(30, p.max_hp - 15); p.hp = min(p.hp, p.max_hp)
            pool = [r for r in RELICS if RELICS[r]["rarity"] in ("rare", "legendary") and r not in p.relics]
            if not pool: pool = [r for r in RELICS if r not in p.relics]
            rid = random.choice(pool) if pool else None
            if rid: p.relics[rid] = True; self.flash_msg("诅咒：%s" % RELICS[rid]["name"])
        self.room.cleared = True
        self.room.portal = Portal((COLS // 2) * TILE, 2.4 * TILE)

    def _roll_fate_dice(self):
        d = self.room.fate_dice
        d.used = True; d.roll_anim = 0.6
        p = self.player; r = random.random()
        if r < 0.10:
            d.result = "★ 大吉 · 传说遗物"; d.result_color = (255, 100, 100)
            pool = [rid for rid in RELICS if RELICS[rid]["rarity"] == "legendary" and rid not in p.relics]
            if not pool: pool = [rid for rid in RELICS if rid not in p.relics]
            if pool:
                rid = random.choice(pool); p.relics[rid] = True
        elif r < 0.40:
            d.result = "中吉 · 80金+药水"; d.result_color = (255, 220, 100)
            p.gold += 80
            p.potions["health"] = min(p.potion_max, p.potions["health"] + 1)
            p.potions["mana"] = min(p.potion_max, p.potions["mana"] + 1)
        elif r < 0.75:
            d.result = "小吉 · 30金"; d.result_color = (255, 200, 140)
            p.gold += 30
        elif r < 0.92:
            d.result = "凶 · -20HP"; d.result_color = (255, 120, 120)
            p.hurt(20, self)
        else:
            d.result = "大凶 · 强敌！"; d.result_color = (255, 60, 60)
            for _ in range(3):
                sx, sy = find_spawn(self.room.grid, p.x, p.y, 100)
                e = Enemy(sx, sy, random.choice(FLOOR_UNLOCK.get(min(self.floor, 5), ["slime"])), self.floor)
                e.make_elite(self); self.room.enemies.append(e)
        d.result_t = 3.5
        self.audio.play("gem")
        if r < 0.92:
            self.room.cleared = True
            self.room.portal = Portal((COLS // 2) * TILE, 2.4 * TILE)

    def _gamble(self):
        p = self.player; t = self.room.gamble
        if not t.can_bet(): self.flash_msg("赌桌已耗尽"); return
        cost = 50
        if p.gold < cost: self.flash_msg("金币不足"); return
        p.gold -= cost; t.bets_used += 1
        if random.random() < 0.45:
            win = cost * 3; p.gold += win
            t.result = "win"; t.result_t = 1.5
            self.flash_msg("赢 +%d！" % win)
        else:
            t.result = "lose"; t.result_t = 1.5
            self.flash_msg("输了...")
        if t.bets_used >= t.max_bets and not self.room.cleared:
            self.room.cleared = True
            self.room.portal = Portal((COLS // 2) * TILE, 2.4 * TILE)

    def buy(self, idx):
        p = self.player
        mirror = self.room.kind == "mirror_shop"
        mul = 2.0 if mirror else 1.0
        items = [
            ("1", "治疗药水", "恢复 40 生命", int(40 * mul), "hp", False),
            ("2", "魔法药水", "恢复 30 魔法", int(35 * mul), "mp", False),
            ("3", "生命强化", "生命+15", int(110 * mul), "hp_max", False),
            ("4", "购买匕首", "解锁匕首", int(180 * mul), "wpn_dagger", "dagger" in p.owned_weapons),
            ("5", "购买法杖", "解锁法杖", int(320 * mul), "wpn_staff", "staff" in p.owned_weapons),
            ("6", "招募帮手", "佣兵/法师/猎手", int((150 + self.floor * 50) * mul), "companion", bool(p.companion)),
        ]
        if idx < 0 or idx >= len(items): return
        key, name, desc, cost, action, owned = items[idx]
        if owned: self.flash_msg("已拥有"); return
        if p.gold < cost: self.flash_msg("金币不足"); return
        p.gold -= cost
        if action == "hp": p.hp = min(p.max_hp, p.hp + 40)
        elif action == "mp": p.mp = min(p.max_mp, p.mp + 30)
        elif action == "hp_max": p.max_hp += 15; p.hp += 15
        elif action == "wpn_dagger": p.owned_weapons.add("dagger"); self.flash_msg("★ 获得匕首！按 2")
        elif action == "wpn_staff": p.owned_weapons.add("staff"); self.flash_msg("★ 获得法杖！按 3")
        elif action == "companion":
            kind = random.choice(("mercenary", "apprentice", "hunter"))
            p.companion = Companion(p.x + 30, p.y, kind, self.floor)
            self.flash_msg("招募：" + p.companion.name)
        if mirror:
            pool = [r for r in RELICS if RELICS[r]["rarity"] in ("rare", "legendary") and r not in p.relics]
            if pool: rid = random.choice(pool); p.relics[rid] = True
        self.audio.play("buy")

    def update(self, dt):
        global game_time
        game_time += dt; self.t += dt
        self.msg_t = max(0, self.msg_t - dt)
        self.flash_screen = max(0, self.flash_screen - dt)
        self.shake = max(0, self.shake - dt * 26)
        if self.tutorial_timer > 0: self.tutorial_timer = max(0, self.tutorial_timer - dt)
        for i in range(len(self.combat_log)):
            txt, col, life = self.combat_log[i]
            self.combat_log[i] = [txt, col, life - dt]
        self.combat_log = [e for e in self.combat_log if e[2] > 0]
        if len(self.ambient_particles) < 20 and random.random() < 0.3:
            col = ELEMENTS[random.choice(list(ELEMENTS.keys()))]["glow"]
            self.ambient_particles.append([random.uniform(0, W), -10, random.uniform(-5, 5),
                                           random.uniform(20, 50), random.uniform(0.5, 0.9), col])
        self.ambient_particles = [[x + vx * dt, y + vy * dt, vx, vy, life - dt, col]
                                  for x, y, vx, vy, life, col in self.ambient_particles
                                  if life > dt and y < H + 20]
        if self.state in ("dead", "upgrade"):
            self.particles = [p for p in self.particles if p.update(dt)]
            self.lightnings = [l for l in self.lightnings if l.update(dt)]
            return
        if self.shop_open or self.show_settings or self.show_demonic_menu: return
        self.player.speed_penalty = 1.0
        self.player.update(dt, self)
        self.room.update(dt, self)
        if self.player.companion and not self.player.companion.dead:
            self.player.companion.update(dt, self)
        for pr in self.projectiles: pr.update(dt, self)
        self.projectiles = [p for p in self.projectiles if not p.dead]
        self.particles = [p for p in self.particles if p.update(dt)]
        self.slashes = [s for s in self.slashes if s.update(dt)]
        self.shockwaves = [s for s in self.shockwaves if s.update(dt)]
        self.texts = [t for t in self.texts if t.update(dt)]
        self.coins = [c for c in self.coins if c.update(dt, self)]
        self.fire_areas = [f for f in self.fire_areas if f.update(dt, self)]
        self.lightnings = [l for l in self.lightnings if l.update(dt)]
        self.items = [i for i in self.items if i.update(dt, self)]
        self.items = [i for i in self.items if not (isinstance(i, Potion) and i.picked)]
        for orb in self.blood_orbs: orb.update(dt, self)
        self.blood_orbs = [o for o in self.blood_orbs if o.alive]
        for e in self.room.enemies:
            if e.is_boss and not e.dead:
                for orb in self.blood_orbs:
                    if orb.alive and dist(orb.x, orb.y, e.x, e.y) < e.r + 15:
                        e.hp = min(e.max_hp, e.hp + int(e.max_hp * 0.05)); orb.alive = False
        room_kinds_to_clear = ("combat", "boss", "mirror", "trial", "element_altar", "fate_dice")
        if (not self.room.cleared and self.room.kind in room_kinds_to_clear
                and self.room.enemies and all(e.dead for e in self.room.enemies)):
            if self.room.kind != "mirror" or (self.room.pedestal and self.room.pedestal.used):
                if self.room.kind == "element_altar":
                    if any(ea.used for ea in self.room.element_altars): self.on_room_cleared()
                elif self.room.kind == "fate_dice":
                    if self.room.fate_dice and self.room.fate_dice.used: self.on_room_cleared()
                else: self.on_room_cleared()
        if self.room.kind == "vault" and not self.room.cleared:
            if all(e.dead for e in self.room.enemies) and all(c.opened for c in self.room.chests):
                self.on_room_cleared()
        if self.room.kind == "curse_trial" and self.room.enemies and all(e.dead for e in self.room.enemies):
            if not self.room.cleared and self.room.curse_timer > 0:
                self.room.cleared = True
                self.room.portal = Portal((COLS // 2) * TILE, 2.4 * TILE)
                self.player.gold += 100 + self.floor * 50
                self.player.gain_xp(40 + self.floor * 20, self)
        self.portal_cd = max(0, self.portal_cd - dt)
        if self.room.portal and self.portal_cd <= 0:
            po = self.room.portal
            if dist(self.player.x, self.player.y, po.x, po.y) < po.r + 8:
                self.next_room(); return
        if self.pending_upgrades > 0 and self.state == "play":
            self.start_upgrade()

    def apply_lighting(self, surf):
        self.light_mask.fill((0, 0, 0, 225))
        lights = [(self.player.x, self.player.y, 170.0)]
        for tor in self.room.torches:
            flick = 0.85 + 0.15 * math.sin(self.t * 9 + tor[2])
            lights.append((tor[0], tor[1], 135.0 * flick))
        for pr in self.projectiles: lights.append((pr.x, pr.y, 70.0))
        for l in self.lightnings: lights.append((l.x, l.y, 200.0))
        for it in self.items: lights.append((it.x, it.y, 60.0))
        for ea in self.room.element_altars:
            if not ea.used: lights.append((ea.x, ea.y, 100.0))
        if self.room.fate_dice and not self.room.fate_dice.used:
            lights.append((self.room.fate_dice.x, self.room.fate_dice.y, 100.0))
        if self.room.demonic_altar and not self.room.demonic_altar.used:
            lights.append((self.room.demonic_altar.x, self.room.demonic_altar.y, 120.0))
        if self.room.portal: lights.append((self.room.portal.x, self.room.portal.y, 130.0))
        if self.room.arena_core: lights.append((self.room.arena_core.x, self.room.arena_core.y, 130.0))
        for (lx, ly, lr) in lights:
            tex = dark_light(lr); r = tex.get_width() // 2
            self.light_mask.blit(tex, (int(lx - r), int(ly - r)), special_flags=pygame.BLEND_RGBA_MIN)
        surf.blit(self.light_mask, (0, 0))
        for tor in self.room.torches:
            flick = 0.8 + 0.2 * math.sin(self.t * 11 + tor[2])
            wtex = warm_light(110.0 * flick); r = wtex.get_width() // 2
            surf.blit(wtex, (int(tor[0] - r), int(tor[1] - 8 - r)), special_flags=pygame.BLEND_RGB_ADD)

    def draw(self):
        self.world.fill(C_BG)
        for x, y, vx, vy, life, col in self.ambient_particles:
            a = clamp(life, 0, 1); size = int(2 + a * 2)
            pygame.draw.circle(self.world, col, (int(x), int(y)), size)
        self.room.draw_floor(self.world)
        for f in self.fire_areas: f.draw(self.world)
        for p in self.particles: p.draw(self.world)
        self.room.draw_props(self.world, self.t)
        for c in self.coins: c.draw(self.world)
        for it in self.items: it.draw(self.world)
        for orb in self.blood_orbs: orb.draw(self.world)
        for e in self.room.enemies: e.draw(self.world)
        if self.player.companion and not self.player.companion.dead: self.player.companion.draw(self.world)
        if self.player.alive: self.player.draw(self.world)
        for pr in self.projectiles: pr.draw(self.world)
        for s in self.shockwaves: s.draw(self.world)
        for s in self.slashes: s.draw(self.world)
        for l in self.lightnings: l.draw(self.world)
        self.apply_lighting(self.world)
        for t in self.texts: t.draw(self.world)
        self.world.blit(self.vignette, (0, 0))
        game_surface.fill((0, 0, 0))
        ox = oy = 0
        if self.shake > 0.4:
            ox = random.uniform(-self.shake, self.shake)
            oy = random.uniform(-self.shake, self.shake)
        game_surface.blit(self.world, (int(ox), int(oy)))
        self.draw_hud(game_surface)
        self.draw_log(game_surface)
        if self.tutorial_timer > 0: self.draw_tutorial(game_surface)
        if self.shop_open: self.draw_shop(game_surface)
        if self.show_demonic_menu: self.draw_demonic_menu(game_surface)
        if self.show_settings: self.draw_settings(game_surface)
        if self.state == "upgrade": self.draw_upgrade(game_surface)
        if self.msg_t > 0:
            a = clamp(self.msg_t, 0, 1) * 255
            draw_text(game_surface, self.msg, 24, (255, 232, 150), (W // 2, 96), center=True, bold=True, alpha=a)
        if self.state == "dead": self.draw_death(game_surface)
        if self.flash_screen > 0:
            ov = pygame.Surface((W, H)); ov.set_alpha(int(clamp(self.flash_screen, 0, 1) * 150))
            ov.fill((255, 255, 255)); game_surface.blit(ov, (0, 0))
        if self.hover_relic and self.hover_relic in RELICS:
            rel = RELICS[self.hover_relic]
            mx, my = self.mouse_x, self.mouse_y
            px = mx + 15 if mx + 220 < W else mx - 215
            py = my - 10
            ov = pygame.Surface((200, 70), pygame.SRCALPHA); ov.fill((20, 16, 30, 230))
            game_surface.blit(ov, (px, py))
            pygame.draw.rect(game_surface, rel["color"], (px, py, 200, 70), 1)
            draw_text(game_surface, rel["name"], 15, rel["color"], (px + 8, py + 6), bold=True)
            draw_text(game_surface, rel["desc"], 12, (220, 220, 240), (px + 8, py + 30))

    def draw_log(self, surf):
        x = 16; y = H - 200
        for i, (txt, col, life) in enumerate(self.combat_log):
            a = int(255 * clamp(life / 1.0, 0, 1))
            draw_text(surf, txt, 12, col, (x, y + i * 16), alpha=a)

    def draw_tutorial(self, surf):
        a = int(255 * clamp(self.tutorial_timer / 3, 0, 1))
        tips = ["WASD 移动 · 鼠标瞄准", "左键连击 · 长按蓄力", "右键格挡 · 空格闪避",
                "Lv3火球 Lv5冰霜 Lv8震爆 Lv12闪电", "F 拾取/交互 · H 血瓶 · B 蓝瓶",
                "1-3 切换武器 · TAB 属性 · ESC 设置"]
        for i, tip in enumerate(tips):
            draw_text(surf, tip, 13, (220, 220, 240), (W - 480, H - 300 + i * 20), alpha=a)

    def draw_hud(self, surf):
        p = self.player
        bx, by, bw, bh = 16, 16, 250, 18
        # 血/蓝/精力/经验
        bars = [("HP", p.hp / p.max_hp, p.max_hp, math.ceil(p.hp), C_HP, (60, 24, 30)),
                ("MP", p.mp / p.max_mp, p.max_mp, int(p.mp), C_MP, (20, 30, 64)),
                ("ST", p.stamina / p.max_stamina, p.max_stamina, int(p.stamina), (255, 200, 80), (40, 30, 20))]
        cy = by
        for label, ratio, max_v, cur_v, col, bg_col in bars:
            pygame.draw.rect(surf, (0, 0, 0), (bx - 3, cy - 3, bw + 6, bh + 6))
            pygame.draw.rect(surf, bg_col, (bx, cy, bw, bh))
            st_col = col if label != "ST" or ratio > 0.3 else (255, 100, 60)
            pygame.draw.rect(surf, st_col, (bx, cy, int(bw * clamp(ratio, 0, 1)), bh))
            pygame.draw.rect(surf, (255, 255, 255), (bx, cy, bw, bh), 1)
            draw_text(surf, f"{label} {cur_v} / {max_v}", 13, (255, 255, 255), (bx + 8, cy + 2), bold=True)
            cy += bh + 6
        pygame.draw.rect(surf, (0, 0, 0), (bx - 3, cy - 3, bw + 6, 12))
        pygame.draw.rect(surf, (50, 44, 24), (bx, cy, bw, 6))
        pygame.draw.rect(surf, C_XP, (bx, cy, int(bw * clamp(p.xp / p.xp_next, 0, 1)), 6))
        draw_text(surf, "EXP %d/%d" % (int(p.xp), p.xp_next), 10, (255, 255, 220), (bx + 4, cy - 1), bold=True)
        # 武器
        w = p.weapon_data
        w_idx = list(WEAPONS.keys()).index(p.weapon) + 1
        draw_text(surf, "%s [%d]" % (w["name"], w_idx), 14, w["color"], (bx, cy + 16), bold=True)
        # 药水
        pot_y = cy + 36
        pygame.draw.rect(surf, (60, 30, 30), (bx, pot_y, 24, 24), border_radius=4)
        pygame.draw.rect(surf, (200, 80, 80), (bx, pot_y, 24, 24), 2, border_radius=4)
        draw_text(surf, "♥", 14, (255, 160, 160), (bx + 12, pot_y + 12), center=True, bold=True)
        draw_text(surf, "x%d" % p.potions["health"], 12, (255, 200, 200), (bx + 28, pot_y + 4), bold=True)
        draw_text(surf, "[H]", 10, (180, 180, 180), (bx + 28, pot_y + 16))
        bx2 = bx + 70
        pygame.draw.rect(surf, (30, 40, 60), (bx2, pot_y, 24, 24), border_radius=4)
        pygame.draw.rect(surf, (80, 120, 200), (bx2, pot_y, 24, 24), 2, border_radius=4)
        draw_text(surf, "★", 12, (160, 200, 255), (bx2 + 12, pot_y + 12), center=True, bold=True)
        draw_text(surf, "x%d" % p.potions["mana"], 12, (180, 200, 255), (bx2 + 28, pot_y + 4), bold=True)
        draw_text(surf, "[B]", 10, (180, 180, 180), (bx2 + 28, pot_y + 16))
        if p.element_affinity_type:
            el = ELEMENTS[p.element_affinity_type]
            pygame.draw.circle(surf, el["glow"], (bx + 150, pot_y + 12), 10)
            pygame.draw.circle(surf, (255, 255, 255), (bx + 150, pot_y + 12), 10, 1)
            draw_text(surf, el["name"], 10, el["glow"], (bx + 150, pot_y + 28), center=True, bold=True)
        # 右上
        draw_text_right(surf, "$ %d" % p.gold, 22, C_GOLD, W - 16, 16, bold=True)
        draw_text_right(surf, "LV. %d" % p.level, 20, (190, 220, 255), W - 16, 46, bold=True)
        draw_text_right(surf, "第 %d 层" % self.floor, 16, (255, 180, 190), W - 16, 74, bold=True)
        draw_text_right(surf, "房间 %d/%d" % (self.room_index + 1, len(self.plan)), 12, (240, 200, 200), W - 16, 96, bold=True)
        if p.companion and not p.companion.dead:
            draw_text_right(surf, "帮手：%s" % p.companion.name, 13, (180, 220, 180), W - 16, 118, bold=True)
        # 倒计时
        if self.room.kind == "curse_trial" and not self.room.cleared:
            draw_text(surf, "诅咒试炼: %.1f 秒" % max(0, self.room.curse_timer), 20, (255, 120, 120), (W // 2, 30), center=True, bold=True)
        if self.room.kind == "wave" and not self.room.cleared:
            draw_text(surf, "生存: %.1f 秒" % max(0, self.room.wave_timer), 20, (255, 220, 120), (W // 2, 30), center=True, bold=True)
            draw_text(surf, "第 %d 波" % self.room.wave_count, 16, (255, 180, 180), (W // 2, 58), center=True, bold=True)
        if self.room.kind == "arena" and not self.room.cleared:
            draw_text(surf, "竞技场 %d/%d" % (self.room.arena_stage + 1, self.room.arena_total), 20, (255, 180, 120), (W // 2, 30), center=True, bold=True)
        # BOSS 血条
        boss = next((e for e in self.room.enemies if e.is_boss and not e.dead), None)
        if boss:
            w2, h = 620, 22; x = (W - w2) // 2; y = H - 72
            pygame.draw.rect(surf, (0, 0, 0), (x - 4, y - 4, w2 + 8, h + 8))
            pygame.draw.rect(surf, (50, 16, 26), (x, y, w2, h))
            col = (255, 80, 100) if boss.phase == 1 else ((255, 180, 80) if boss.phase == 2 else (255, 60, 60))
            pygame.draw.rect(surf, col, (x, y, int(w2 * clamp(boss.hp / boss.max_hp, 0, 1)), h))
            pygame.draw.rect(surf, (255, 200, 200), (x, y, w2, h), 2)
            phase_text = ["", "一阶段", "二阶段", "最终阶段"][boss.phase]
            name_map = {"guardian": "深渊守卫", "dragon": "飞龙"}
            draw_text(surf, "%s · %s   %d / %d" % (name_map.get(boss.kind, "BOSS"), phase_text, math.ceil(boss.hp), boss.max_hp),
                      15, (255, 255, 255), (W // 2, y + 2), center=True, bold=True)
        # 技能栏
        skills = [("fire", "火球", "Q", 1.4, (255, 140, 50), 15),
                  ("nova", "冰霜", "E", 6.0, (120, 205, 255), 25),
                  ("blast", "震爆", "R", 6.0, (255, 240, 180), 25),
                  ("ult", "闪电", "G", 25.0, (150, 200, 255), 40)]
        sw, sh, sy2 = 60, 60, H - 88
        for i, (skill_key, name, key, cd_max, color, cost) in enumerate(skills):
            sx = 20 + i * (sw + 10)
            if skill_key not in p.unlocked_skills:
                pygame.draw.rect(surf, (30, 28, 40), (sx - 2, sy2 - 2, sw + 4, sh + 4))
                pygame.draw.rect(surf, (50, 45, 60), (sx, sy2, sw, sh))
                pygame.draw.rect(surf, (90, 85, 110), (sx, sy2, sw, sh), 1)
                draw_text(surf, "🔒", 22, (150, 150, 170), (sx + sw // 2, sy2 + sh // 2 - 6), center=True)
                draw_text(surf, "Lv%d" % SKILL_UNLOCK[skill_key], 11, (150, 150, 180), (sx + sw // 2, sy2 + sh - 14), center=True, bold=True)
                continue
            pygame.draw.rect(surf, (0, 0, 0), (sx - 2, sy2 - 2, sw + 4, sh + 4))
            pygame.draw.rect(surf, darken(color, 0.22), (sx, sy2, sw, sh))
            pygame.draw.rect(surf, color, (sx, sy2, sw, sh), 2)
            if name == "闪电" and p.ult_cd <= 0:
                pulse = 0.5 + 0.5 * math.sin(game_time * 4)
                pygame.draw.rect(surf, (150, 200, 255), (sx, sy2, sw, sh), int(2 + pulse * 3))
            cd = p.ult_cd if skill_key == "ult" else p.cd[skill_key]
            if cd > 0:
                ratio = clamp(cd / cd_max, 0, 1)
                ov = pygame.Surface((sw, int(sh * ratio)), pygame.SRCALPHA); ov.fill((0, 0, 0, 190)); surf.blit(ov, (sx, sy2))
                draw_text(surf, "%.1f" % cd, 14, (255, 255, 255), (sx + sw // 2, sy2 + sh // 2), center=True, bold=True)
            draw_text(surf, name, 13, color, (sx + sw // 2, sy2 + sh // 2 - 6), center=True, bold=True)
            draw_text(surf, key, 11, (255, 255, 255), (sx + sw // 2, sy2 + sh - 14), center=True, bold=True)
            if cost > 0: draw_text(surf, "%dMP" % cost, 10, (140, 190, 255), (sx + sw // 2, sy2 + 2), center=True)
        # 冲刺和格挡
        dash_x = 20 + 4 * (sw + 10)
        pygame.draw.rect(surf, darken((180, 220, 255), 0.22), (dash_x, sy2, sw, sh))
        pygame.draw.rect(surf, (180, 220, 255), (dash_x, sy2, sw, sh), 2)
        if p.dash_cd > 0:
            ov = pygame.Surface((sw, int(sh * clamp(p.dash_cd / 1.7, 0, 1))), pygame.SRCALPHA); ov.fill((0, 0, 0, 190)); surf.blit(ov, (dash_x, sy2))
            draw_text(surf, "%.1f" % p.dash_cd, 14, (255, 255, 255), (dash_x + sw // 2, sy2 + sh // 2), center=True, bold=True)
        draw_text(surf, "冲刺", 13, (180, 220, 255), (dash_x + sw // 2, sy2 + sh // 2 - 6), center=True, bold=True)
        draw_text(surf, "空格", 11, (255, 255, 255), (dash_x + sw // 2, sy2 + sh - 14), center=True, bold=True)
        block_x = dash_x + sw + 10
        pygame.draw.rect(surf, darken((200, 220, 255), 0.22), (block_x, sy2, sw, sh))
        pygame.draw.rect(surf, (200, 220, 255), (block_x, sy2, sw, sh), 2)
        draw_text(surf, "格挡", 13, (200, 220, 255), (block_x + sw // 2, sy2 + sh // 2 - 6), center=True, bold=True)
        draw_text(surf, "右键", 11, (255, 255, 255), (block_x + sw // 2, sy2 + sh - 14), center=True, bold=True)
        # 连击
        if p.combo_timer > 0 and p.combo > 0:
            draw_text(surf, "连击 x%d" % p.combo, 20, (255, 150, 90) if p.combo == 3 else (255, 255, 255),
                      (p.x, p.y - 52), center=True, bold=True)
        # 交互提示
        hints = []
        if self.room.merchant and not self.shop_open and dist(p.x, p.y, self.room.merchant.x, self.room.merchant.y) < 70:
            label = "按 F 镜像商店" if self.room.kind == "mirror_shop" else "按 F 商店（含武器）"
            hints.append((label, (255, 230, 140), (self.room.merchant.x, self.room.merchant.y - 64), 16))
        for it in self.items:
            if isinstance(it, Potion) and dist(p.x, p.y, it.x, it.y) < 50:
                label = "按 F 拾取 " + ("血瓶" if it.kind == "health" else "蓝瓶")
                col = (255, 120, 120) if it.kind == "health" else (120, 170, 255)
                hints.append((label, col, (it.x, it.y - 32), 14))
        for c in self.room.chests:
            if not c.opened and dist(p.x, p.y, c.x, c.y) < 60:
                label = "按 F 开箱 ⚠" if c.is_trap else "按 F 开箱"
                hints.append((label, (255, 100, 100) if c.is_trap else (255, 230, 140), (c.x, c.y - 52), 16))
        if self.room.fate_dice and not self.room.fate_dice.used and dist(p.x, p.y, self.room.fate_dice.x, self.room.fate_dice.y) < 70:
            hints.append(("按 F 掷骰", (255, 220, 100), (self.room.fate_dice.x, self.room.fate_dice.y - 60), 16))
        if self.room.demonic_altar and not self.room.demonic_altar.used and dist(p.x, p.y, self.room.demonic_altar.x, self.room.demonic_altar.y) < 70:
            hints.append(("按 F 恶魔交易", (255, 120, 120), (self.room.demonic_altar.x, self.room.demonic_altar.y - 60), 16))
        for ea in self.room.element_altars:
            if ea.used: continue
            if dist(p.x, p.y, ea.x, ea.y) < 55:
                cfg = ELEMENTS[ea.element]
                hints.append((f"按 F 选择{cfg['name']}元素", cfg["glow"], (ea.x, ea.y - 60), 14))
        for alt in self.room.altars:
            if alt.used: continue
            if dist(p.x, p.y, alt.x, alt.y) < 60:
                names = {"hp": "30%生命换传说", "gold": "100金换治疗", "curse": "-15HP换稀有"}
                hints.append(("按 F " + names.get(alt.kind, ""), (255, 230, 140), (alt.x, alt.y - 60), 14))
        if self.room.gamble and dist(p.x, p.y, self.room.gamble.x, self.room.gamble.y) < 70:
            if self.room.gamble.can_bet():
                hints.append(("按 F 下注（剩 %d）" % (self.room.gamble.max_bets - self.room.gamble.bets_used),
                             (255, 230, 140), (self.room.gamble.x, self.room.gamble.y - 60), 14))
        for c in self.room.crystals:
            if not c.used and dist(p.x, p.y, c.x, c.y) < 60:
                hints.append(("按 F 休息", (180, 255, 200), (c.x, c.y - 55), 14))
        for f in self.room.fountains:
            if not f.used and dist(p.x, p.y, f.x, f.y) < 60:
                hints.append(("按 F 饮泉", (120, 220, 255), (f.x, f.y - 55), 14))
        if self.room.pedestal and not self.room.pedestal.used and dist(p.x, p.y, self.room.pedestal.x, self.room.pedestal.y) < 70:
            hints.append(("按 F 召唤镜像", (220, 180, 255), (self.room.pedestal.x, self.room.pedestal.y - 55), 14))
        if self.room.kind == "relic_choice" and not self.room.cleared:
            for i, rid in enumerate(self.room.relic_choices):
                x = (COLS // 2 - 6 + i * 3) * TILE; y = (ROWS // 2 - 2) * TILE
                if dist(p.x, p.y, x, y) < 50:
                    hints.append(("按 F 拾取", (255, 220, 140), (x, y - 40), 14))
        for text, col, pos, size in hints:
            draw_text(surf, text, size, col, pos, center=True, bold=True)
        draw_text(surf, "[TAB]属性 [ESC]设置 [F11]全屏 [1-3]武器 [F]交互 [H]血瓶 [B]蓝瓶", 11,
                  (180, 180, 210), (W - 560, H - 24))
        self.hover_relic = None
        if p.relics:
            rx, ry = W - 16, 150
            for rid in list(p.relics.keys())[:8]:
                rel = RELICS.get(rid)
                if not rel: continue
                r = rel.get("rarity", "common")
                cx, cy = rx - 10, ry + 10
                pygame.draw.circle(surf, rel["color"], (cx, cy), 8)
                pygame.draw.circle(surf, RARITY_COLOR[r], (cx, cy), 8, 2)
                draw_text_right(surf, rel["name"], 10, rel["color"], rx - 22, ry + 3)
                if cx - 8 < self.mouse_x < cx + 8 and cy - 8 < self.mouse_y < cy + 8:
                    self.hover_relic = rid
                ry += 20
        if self.show_stats: self.draw_stats(surf)

    def draw_stats(self, surf):
        p = self.player
        pw, ph = 460, 620; px = (W - pw) // 2; py = (H - ph) // 2
        ov = pygame.Surface((W, H)); ov.set_alpha(170); ov.fill((0, 0, 0))
        surf.blit(ov, (0, 0))
        pygame.draw.rect(surf, (24, 20, 40), (px, py, pw, ph))
        pygame.draw.rect(surf, (200, 180, 120), (px, py, pw, ph), 2)
        draw_text(surf, "角色面板", 24, (255, 230, 150), (W // 2, py + 24), center=True, bold=True)
        lines = [("攻击力", p.dmg), ("武器", p.weapon_data["name"]),
                 ("元素亲和", ELEMENTS[p.element_affinity_type]["name"] if p.element_affinity_type else "无"),
                 ("暴击率", "%.0f%%" % ((p.crit_bonus + p.weapon_data["crit_bonus"] + 0.08) * 100)),
                 ("吸血", "%.0f%%" % (p.lifesteal * 100)), ("受伤减免", "%.0f%%" % (p.armor * 100)),
                 ("生命上限", p.max_hp), ("魔法上限", p.max_mp),
                 ("宝石数量", p.gems_collected), ("血瓶", p.potions["health"]), ("蓝瓶", p.potions["mana"])]
        y = py + 60
        for name, val in lines:
            draw_text(surf, name, 14, (200, 200, 220), (px + 24, y))
            draw_text_right(surf, str(val), 14, (255, 230, 150), px + pw - 24, y)
            y += 20
        y += 5
        draw_text(surf, "技能解锁", 15, (255, 220, 140), (px + 24, y), bold=True); y += 22
        for skill, lv in SKILL_UNLOCK.items():
            info = SKILL_INFO[skill]; unlocked = skill in p.unlocked_skills
            col = (150, 255, 150) if unlocked else (150, 150, 150)
            draw_text(surf, f"[{info['key']}] {info['name']}", 13, col, (px + 24, y))
            draw_text_right(surf, "✓" if unlocked else f"Lv{lv}", 13, col, px + pw - 24, y); y += 18
        y += 5
        draw_text(surf, "武器拥有", 15, (255, 220, 140), (px + 24, y), bold=True); y += 22
        for i, (wid, w) in enumerate(WEAPONS.items()):
            owned = wid in p.owned_weapons
            col = w["color"] if owned else (100, 100, 100)
            draw_text(surf, f"[{i+1}] {w['name']}", 13, col, (px + 24, y))
            draw_text_right(surf, "✓" if owned else "未拥有", 13, col, px + pw - 24, y); y += 18
        y += 5
        draw_text(surf, "战斗统计", 15, (255, 220, 140), (px + 24, y), bold=True); y += 22
        for lbl, val, col in [("总输出", p.total_damage, (200, 220, 255)),
                              ("治疗量", p.total_heal, (130, 255, 160)),
                              ("格挡", p.total_blocks, (180, 220, 255)),
                              ("击杀", p.kills, (255, 180, 180))]:
            draw_text(surf, f"{lbl}：{val}", 13, col, (px + 24, y)); y += 18
        y += 5
        draw_text(surf, "遗物（%d）" % len(p.relics), 15, (255, 220, 140), (px + 24, y), bold=True); y += 26
        for rid in list(p.relics.keys())[:6]:
            rel = RELICS.get(rid)
            if not rel: continue
            r = rel.get("rarity", "common")
            draw_text(surf, "· " + rel["name"], 12, rel["color"], (px + 24, y))
            draw_text(surf, RARITY_NAME[r], 9, RARITY_COLOR[r], (px + 130, y + 2)); y += 16

    def draw_settings(self, surf):
        ov = pygame.Surface((W, H)); ov.set_alpha(220); ov.fill((5, 5, 10))
        surf.blit(ov, (0, 0))
        pw, ph = 480, 320; px = (W - pw) // 2; py = (H - ph) // 2
        pygame.draw.rect(surf, (24, 20, 40), (px, py, pw, ph))
        pygame.draw.rect(surf, (200, 180, 120), (px, py, pw, ph), 2)
        draw_text(surf, "设置", 24, (255, 230, 150), (W // 2, py + 25), center=True, bold=True)
        presets = [(960, 640), (1280, 720), (1600, 900), (1920, 1080)]
        draw_text(surf, "窗口尺寸（按 1-4）", 16, (220, 220, 240), (px + 30, py + 70), bold=True)
        for i, (w_, h_) in enumerate(presets):
            cur = (window.get_size() == (w_, h_))
            col = (255, 220, 100) if cur else (180, 180, 220)
            draw_text(surf, "[%d] %d×%d" % (i + 1, w_, h_), 14, col, (px + 40, py + 100 + i * 24), bold=cur)
        draw_text(surf, "F11 切换全屏", 13, (180, 200, 240), (px + 30, py + 210))
        draw_text(surf, "ESC 关闭", 14, (255, 200, 140), (W // 2, py + ph - 40), center=True, bold=True)

    def _draw_upgrade_card(self, surf, x, y, w, h, choice, idx):
        kind, data = choice
        if kind == "relic":
            _, rel, _ = data
            name, desc, col = "遗物 · " + rel["name"], rel["desc"], rel["color"]
            rarity = rel.get("rarity", "common")
            badge, border = "遗物·" + RARITY_NAME[rarity], RARITY_COLOR[rarity]
        else:
            name, desc, key = data[0], data[1], data[2]
            col = {"dmg": (255,120,90), "hp": (230,80,90), "mp": (90,160,255), "spd": (150,240,150),
                   "crit": (255,200,90), "leech": (200,80,120), "cdr": (160,200,255), "mpregen": (130,180,255),
                   "gold": (255,215,90), "armor": (200,180,140), "block_eff": (200,220,255),
                   "block_window": (180,200,255), "ult_cdr": (150,200,255), "blast_up": (255,240,180),
                   "element_affinity": (180,200,255)}.get(key, (150,200,255))
            if key.startswith("mech"): badge = "机制"
            elif key.startswith("trade"): badge = "取舍"
            elif key == "element_affinity": badge = "元素"
            else: badge = "属性"
            border = col
        rect = pygame.Rect(x, y, w, h)
        hover = rect.collidepoint(self.mouse_x, self.mouse_y)
        pygame.draw.rect(surf, (38, 32, 58) if hover else (26, 22, 42), rect)
        pygame.draw.rect(surf, border, rect, 3 if hover else 2)
        pygame.draw.circle(surf, col, (x + w // 2, y + 80), 42)
        pygame.draw.circle(surf, (255, 255, 255), (x + w // 2, y + 80), 42, 2)
        draw_text(surf, badge, 12, border, (x + w // 2, y + 132), center=True, bold=True)
        draw_text(surf, name, 20, (255, 240, 180), (x + w // 2, y + 160), center=True, bold=True)
        if len(desc) > 14:
            draw_text(surf, desc[:14], 13, (210, 210, 230), (x + w // 2, y + 195), center=True)
            draw_text(surf, desc[14:], 13, (210, 210, 230), (x + w // 2, y + 213), center=True)
        else:
            draw_text(surf, desc, 13, (210, 210, 230), (x + w // 2, y + 205), center=True)
        pygame.draw.rect(surf, (255, 200, 100), (x + w // 2 - 20, y + h - 50, 40, 32), 2)
        draw_text(surf, str(idx + 1), 22, (255, 220, 120), (x + w // 2, y + h - 34), center=True, bold=True)

    def draw_upgrade(self, surf):
        ov = pygame.Surface((W, H)); ov.set_alpha(215); ov.fill((4, 6, 14))
        surf.blit(ov, (0, 0))
        draw_text(surf, "等级提升", 40, (255, 232, 120), (W // 2, 100), center=True, bold=True)
        draw_text(surf, "选择一项强化", 18, (200, 210, 240), (W // 2, 148), center=True)
        card_w, card_h, gap = 240, 300, 24
        total = len(self.upgrade_choices) * card_w + (len(self.upgrade_choices) - 1) * gap
        start_x = (W - total) // 2
        self.upgrade_rects = []
        for i, choice in enumerate(self.upgrade_choices):
            x = start_x + i * (card_w + gap)
            y = 190 + int(math.sin(self.t * 3 + i) * 4)
            self.upgrade_rects.append(pygame.Rect(x, y, card_w, card_h))
            self._draw_upgrade_card(surf, x, y, card_w, card_h, choice, i)

    def draw_demonic_menu(self, surf):
        """恶魔祭坛菜单"""
        ov = pygame.Surface((W, H)); ov.set_alpha(220); ov.fill((10, 0, 5))
        surf.blit(ov, (0, 0))
        draw_text(surf, "恶魔祭坛", 40, (255, 100, 100), (W // 2, 80), center=True, bold=True)
        draw_text(surf, "选择你的契约...", 18, (255, 180, 180), (W // 2, 128), center=True)
        p = self.player
        options = [
            ("1", "血之契约", "牺牲30%最大生命", "获得传说遗物", (255, 100, 100)),
            ("2", "魂之契约", "牺牲20%攻击力", "获得传说遗物", (255, 150, 100)),
            ("3", "魔之契约", "牺牲50%最大魔法", "800金 + 2 稀有遗物", (200, 100, 255)),
        ]
        card_w, card_h, gap = 260, 320, 20
        total = 3 * card_w + 2 * gap
        start_x = (W - total) // 2
        self.demonic_rects = []
        for i, (key, name, cost, reward, col) in enumerate(options):
            x = start_x + i * (card_w + gap)
            y = 180 + int(math.sin(self.t * 2 + i) * 3)
            rect = pygame.Rect(x, y, card_w, card_h)
            self.demonic_rects.append(rect)
            hover = rect.collidepoint(self.mouse_x, self.mouse_y)
            pygame.draw.rect(surf, (40, 20, 30) if hover else (25, 15, 25), rect)
            pygame.draw.rect(surf, col, rect, 3 if hover else 2)
            pygame.draw.circle(surf, col, (x + card_w // 2, y + 80), 45)
            pygame.draw.circle(surf, (10, 0, 10), (x + card_w // 2, y + 80), 40)
            # 恶魔符号
            pygame.draw.circle(surf, col, (x + card_w // 2, y + 80), 20, 2)
            pygame.draw.polygon(surf, col, [(x + card_w // 2 - 20, y + 80),
                (x + card_w // 2 - 30, y + 68), (x + card_w // 2 - 14, y + 75)])
            pygame.draw.polygon(surf, col, [(x + card_w // 2 + 20, y + 80),
                (x + card_w // 2 + 30, y + 68), (x + card_w // 2 + 14, y + 75)])
            draw_text(surf, f"[{key}]", 14, col, (x + card_w // 2, y + 135), center=True, bold=True)
            draw_text(surf, name, 22, (255, 240, 180), (x + card_w // 2, y + 165), center=True, bold=True)
            draw_text(surf, "代价：", 12, (200, 150, 150), (x + card_w // 2, y + 200), center=True)
            draw_text(surf, cost, 14, (255, 120, 120), (x + card_w // 2, y + 220), center=True, bold=True)
            draw_text(surf, "获得：", 12, (150, 200, 255), (x + card_w // 2, y + 250), center=True)
            draw_text(surf, reward, 14, col, (x + card_w // 2, y + 270), center=True, bold=True)
        draw_text(surf, "按 1/2/3 选择 · ESC 取消", 13, (200, 180, 180), (W // 2, H - 60), center=True)

    def draw_shop(self, surf):
        ov = pygame.Surface((W, H)); ov.set_alpha(200); ov.fill((0, 0, 0))
        surf.blit(ov, (0, 0))
        p = self.player
        mirror = self.room.kind == "mirror_shop"
        mul = 2.0 if mirror else 1.0
        pw, ph = 540, 560; px, py = (W - pw) // 2, (H - ph) // 2
        bg = (30, 24, 46) if not mirror else (40, 24, 40)
        border = (160, 130, 220) if not mirror else (220, 120, 120)
        pygame.draw.rect(surf, bg, (px, py, pw, ph))
        pygame.draw.rect(surf, border, (px + 2, py + 2, pw - 4, ph - 4), 3)
        draw_text(surf, "镜像商店（价格x2）" if mirror else "神秘商人", 22, (255, 220, 130), (W // 2, py + 30), center=True, bold=True)
        draw_text(surf, "你的金币：%d" % p.gold, 16, C_GOLD, (W // 2, py + 60), center=True, bold=True)
        items = [("1", "治疗药水", "恢复 40 生命", int(40 * mul), "hp", False),
                 ("2", "魔法药水", "恢复 30 魔法", int(35 * mul), "mp", False),
                 ("3", "生命强化", "生命+15", int(110 * mul), "hp_max", False),
                 ("4", "购买匕首", "解锁匕首", int(180 * mul), "wpn_dagger", "dagger" in p.owned_weapons),
                 ("5", "购买法杖", "解锁法杖", int(320 * mul), "wpn_staff", "staff" in p.owned_weapons),
                 ("6", "招募帮手", "佣兵/法师/猎手", int((150 + self.floor * 50) * mul), "companion", bool(p.companion))]
        self.shop_rects = []
        for i, (key, name, desc, cost, action, owned) in enumerate(items):
            y = py + 95 + i * 62
            rect = pygame.Rect(px + 40, y, pw - 80, 55)
            self.shop_rects.append(rect)
            afford = p.gold >= cost
            hover = rect.collidepoint(self.mouse_x, self.mouse_y) and afford and not owned
            if owned: bg_c, bd_c = (30, 40, 30), (80, 140, 80)
            elif hover: bg_c, bd_c = (70, 62, 96), (255, 215, 120)
            elif afford: bg_c, bd_c = (60, 52, 86), (255, 215, 120)
            else: bg_c, bd_c = (46, 42, 58), (120, 110, 140)
            pygame.draw.rect(surf, bg_c, rect)
            pygame.draw.rect(surf, bd_c, rect, 1)
            name_c = (100, 200, 100) if owned else ((240, 240, 255) if afford else (130, 126, 150))
            draw_text(surf, f"[{key}]  {name}", 16, name_c, (px + 60, y + 8), bold=True)
            draw_text(surf, desc, 12, (180, 180, 210) if afford else (110, 106, 130), (px + 60, y + 32))
            if owned: draw_text_right(surf, "已拥有", 14, (100, 200, 100), px + pw - 50, y + 20, bold=True)
            else: draw_text_right(surf, f"{cost} 金", 16, C_GOLD if afford else (120, 110, 80), px + pw - 50, y + 20, bold=True)
        draw_text(surf, "按 F/ESC 关闭", 12, (180, 180, 210), (W // 2, py + ph - 30), center=True)

    def draw_death(self, surf):
        ov = pygame.Surface((W, H)); ov.set_alpha(200); ov.fill((10, 0, 6))
        surf.blit(ov, (0, 0))
        draw_text(surf, "你 倒 下 了", 64, (255, 70, 80), (W // 2, H // 2 - 60), center=True, bold=True)
        draw_text(surf, "抵达第 %d 层 · 等级 %d · 击杀 %d" % (self.floor, self.player.level, self.player.kills),
                  20, (230, 230, 250), (W // 2, H // 2), center=True)
        draw_text(surf, "总输出 %d · 治疗 %d · 格挡 %d" % (self.player.total_damage, self.player.total_heal, self.player.total_blocks),
                  16, (200, 200, 220), (W // 2, H // 2 + 30), center=True)
        if self.player.element_affinity_type:
            el = ELEMENTS[self.player.element_affinity_type]
            draw_text(surf, "元素亲和：" + el["name"], 14, el["glow"], (W // 2, H // 2 + 60), center=True, bold=True)
        pulse = 0.6 + 0.4 * math.sin(self.t * 4)
        draw_text(surf, "按 R 重新开始", 28, (255, 220, 140), (W // 2, H // 2 + 110), center=True, bold=True, alpha=int(255 * pulse))

# ===== 主循环 =====
def screen_to_logical(mx, my):
    win_w, win_h = window.get_size()
    scale = min(win_w / LOGICAL_W, win_h / LOGICAL_H)
    new_w = int(LOGICAL_W * scale); new_h = int(LOGICAL_H * scale)
    ox = (win_w - new_w) // 2; oy = (win_h - new_h) // 2
    return (mx - ox) / scale, (my - oy) / scale

def present():
    win_w, win_h = window.get_size()
    scale = min(win_w / LOGICAL_W, win_h / LOGICAL_H)
    new_w = int(LOGICAL_W * scale); new_h = int(LOGICAL_H * scale)
    ox = (win_w - new_w) // 2; oy = (win_h - new_h) // 2
    window.fill((0, 0, 0))
    if new_w <= 0 or new_h <= 0: return
    scaled = pygame.transform.smoothscale(game_surface, (new_w, new_h))
    window.blit(scaled, (ox, oy))

def difficulty_select():
    while True:
        game_surface.fill((14, 10, 20))
        draw_text(game_surface, "地牢回响 v13", 48, (255, 220, 120), (W // 2, 100), center=True, bold=True)
        draw_text(game_surface, "精工版 · 恶魔祭坛 · 平衡调整", 20, (200, 200, 240), (W // 2, 150), center=True)
        draw_text(game_surface, "选择难度", 24, (200, 210, 240), (W // 2, 200), center=True)
        options = [("1", "简单", "敌人 -30%", (150, 255, 150)),
                   ("2", "普通", "标准", (255, 230, 120)),
                   ("3", "史诗", "敌人 +20%", (255, 120, 120))]
        for i, (key, name, desc, col) in enumerate(options):
            y = 250 + i * 70
            pygame.draw.rect(game_surface, (40, 30, 60), (W // 2 - 200, y, 400, 50))
            pygame.draw.rect(game_surface, col, (W // 2 - 200, y, 400, 50), 2)
            draw_text(game_surface, f"[{key}]", 24, col, (W // 2 - 160, y + 25), center=True, bold=True)
            draw_text(game_surface, name, 22, (240, 240, 255), (W // 2 - 50, y + 15), center=True, bold=True)
            draw_text(game_surface, desc, 13, (200, 200, 220), (W // 2 + 80, y + 35), center=True)
        draw_text(game_surface, "★ 第1层 8 间房无 BOSS（宝库收尾），充分发育后再战", 13, (255, 220, 120), (W // 2, 480), center=True)
        draw_text(game_surface, "★ 技能：Lv3火球 Lv5冰霜 Lv8震爆 Lv12闪电", 13, (180, 220, 255), (W // 2, 505), center=True)
        draw_text(game_surface, "★ 药水：F 拾取 · H 血瓶 · B 蓝瓶 · 武器商店购买", 13, (255, 180, 200), (W // 2, 530), center=True)
        draw_text(game_surface, "TAB 属性 · ESC 设置 · F11 全屏", 12, (160, 160, 180), (W // 2, 580), center=True)
        present(); pygame.display.flip()
        for event in pygame.event.get():
            if event.type == pygame.QUIT: return None
            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_1: return "easy"
                elif event.key == pygame.K_2: return "normal"
                elif event.key == pygame.K_3: return "hard"
                elif event.key == pygame.K_ESCAPE: return None
        clock.tick(FPS)

def main():
    diff = difficulty_select()
    if diff is None: pygame.quit(); sys.exit(0)
    game = Game(diff)
    running = True
    while running:
        dt = clock.tick(FPS) / 1000.0
        if dt > 0.05: dt = 0.05
        for event in pygame.event.get():
            if event.type == pygame.QUIT: running = False
            elif event.type == pygame.KEYDOWN:
                game.keys.add(event.key)
                if game.show_settings:
                    if event.key == pygame.K_1: window = pygame.display.set_mode((960, 640), pygame.RESIZABLE)
                    elif event.key == pygame.K_2: window = pygame.display.set_mode((1280, 720), pygame.RESIZABLE)
                    elif event.key == pygame.K_3: window = pygame.display.set_mode((1600, 900), pygame.RESIZABLE)
                    elif event.key == pygame.K_4: window = pygame.display.set_mode((1920, 1080), pygame.RESIZABLE)
                    elif event.key == pygame.K_ESCAPE: game.show_settings = False
                    continue
                game.on_key_down(event.key)
            elif event.type == pygame.KEYUP:
                game.keys.discard(event.key); game.on_key_up(event.key)
            elif event.type == pygame.MOUSEMOTION:
                lx, ly = screen_to_logical(*event.pos)
                game.mouse_x = lx; game.mouse_y = ly
            elif event.type == pygame.MOUSEBUTTONDOWN:
                game.on_mouse_down(event.button)
            elif event.type == pygame.MOUSEBUTTONUP:
                game.on_mouse_up(event.button)
        game.update(dt)
        game.draw()
        present()
        pygame.display.flip()
    pygame.quit()
    sys.exit(0)

if __name__ == "__main__":
    main()