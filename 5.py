# -*- coding: utf-8 -*-
"""
地牢回响 v21 · 骷髅熔岩（深度重构 + 全部补丁版）
================================================================
修改内容：
1. 商店移除血量购买选项
2. 反向跑酷：所有传送门同色，仅一个为真；假门消失无惩罚
3. 默认困难模式（移除难度选择）
4. 每关怪物强化，数量更密集
5. 颜色猎杀：轮到该颜色时怪物主动远离玩家
6. 新增技能强化页面（每次升级 2000 金币，按 K 打开）
7. 新增沉默法师 / 治疗者 / 噬法者三种敌人
8. Boss 每隔 10 秒生成 6 个红色回血球，20 秒未击破则每个球恢复 5% 血
9. 存档系统（F5 保存 / F9 读取 / F6 自动存档）
================================================================
"""
import sys, math, random, array, os, json, base64, zlib
import pygame

pygame.mixer.pre_init(22050, -16, 1, 512)
pygame.init()

W, H = 960, 640
TILE = 40
COLS, ROWS = W // TILE, H // TILE
FPS = 60
TAU = math.pi * 2.0
SR = 22050
SAVE_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "echo_save.dat")

window = pygame.display.set_mode((W, H), pygame.RESIZABLE)
pygame.display.set_caption("地牢回响 v21 · 骷髅熔岩")
clock = pygame.time.Clock()
game_surface = pygame.Surface((W, H))

# ============================================================
# 1. 常量与数据表
# ============================================================

C_BG = (12, 8, 10)
C_FLOOR_A = (48, 32, 28)
C_FLOOR_B = (32, 20, 20)
C_WALL = (88, 72, 66)
C_WALL_HI = (128, 108, 100)
C_WALL_LO = (46, 34, 32)
C_HP = (224, 64, 74)
C_MP = (72, 132, 232)
C_XP = (242, 200, 72)
C_GOLD = (255, 205, 60)
C_LAVA = (255, 100, 30)

ELEMENTS = {
    "fire":  {"name": "火", "color": (255, 120, 50),  "glow": (255, 180, 80)},
    "ice":   {"name": "冰", "color": (120, 200, 255), "glow": (180, 230, 255)},
    "shock": {"name": "雷", "color": (200, 180, 255), "glow": (255, 220, 100)},
    "dark":  {"name": "暗", "color": (200, 80, 180),  "glow": (255, 120, 200)},
    "holy":  {"name": "圣", "color": (255, 240, 160), "glow": (255, 255, 220)},
}

SKILL_UNLOCK = {"fire": 3, "nova": 5, "blast": 8, "ult": 12}
SKILL_INFO = {
    "fire":  {"name": "火球",  "key": "Q", "mp": 15},
    "nova":  {"name": "冰霜",  "key": "E", "mp": 25},
    "blast": {"name": "震爆",  "key": "R", "mp": 25},
    "ult":   {"name": "闪电",  "key": "G", "mp": 40},
}

# 技能强化：每次升级消耗 2000 金币，每级 +12% 技能伤害（最多 10 级）
SKILL_ENHANCE_COST = 2000
SKILL_ENHANCE_MAX = 10
SKILL_ENHANCE_BONUS = 0.12

WEAPONS = {
    "sword": dict(
        name="长剑", dmg_mul=1.0, spd_mul=1.0, reach_mul=1.0,
        crit_bonus=0.0, charge="arc", color=(200, 206, 226),
        desc="均衡之刃", element=None, price=0,
    ),
    "staff": dict(
        name="法杖", dmg_mul=0.85, spd_mul=0.90, reach_mul=2.5,
        crit_bonus=0.05, charge="magic", color=(180, 140, 255),
        desc="远程魔法 · 元素法术", element="fire", price=3000,
    ),
}

EQUIPMENT = {
    "cloak": dict(
        name="虚空披风", slot="cloak", key=pygame.K_v,
        skill="beam", cd=28.0, color=(170, 90, 255), trail=(200, 140, 255),
        desc="脱体秒杀5敌", price=2000, level_req=8,
    ),
}

MOUNTS = {
    "fire_mount": dict(
        name="烈焰战马", speed_bonus=1.35, hp_bonus=40,
        skill_name="烈焰冲锋", cd=6.0, color=(240, 100, 40),
        desc="向目标方向冲锋 · 路径燃烧", element="fire",
    ),
    "ice_mount": dict(
        name="寒冰巨兽", speed_bonus=1.30, hp_bonus=60,
        skill_name="寒冰冲锋", cd=6.0, color=(120, 200, 255),
        desc="向目标方向冲锋 · 路径冰冻", element="ice",
    ),
}

TALISMAN_PRICE = 500
TALISMAN_MAX = 3
TALISMAN_BONUS = 0.05
CURSE_SCROLL_PRICE = 300

CURSE_POOL = [
    ("max_hp",    "血之诅咒", "最大生命 -10%",   (200, 80, 80)),
    ("max_mp",    "法之诅咒", "最大法力 -5%",    (100, 120, 200)),
    ("weakness",  "虚弱诅咒", "受到伤害永久 +5%",(150, 80, 200)),
]

GEM_CONFIG = {
    "red":    {"name": "红宝石", "color": (255, 80, 80),  "desc": "HP+8",    "apply": "hp"},
    "blue":   {"name": "蓝宝石", "color": (80, 150, 255), "desc": "MP+5",    "apply": "mp"},
    "green":  {"name": "绿宝石", "color": (100, 255, 120),"desc": "攻击+1",  "apply": "dmg"},
    "purple": {"name": "紫宝石", "color": (200, 100, 255),"desc": "暴击+2%", "apply": "crit"},
}

RELICS = {
    "magnet":      dict(name="聚宝磁石",   desc="金币吸附翻倍",        color=(200, 180, 255), rarity="common"),
    "gambler":     dict(name="赌徒之骰",   desc="金币+75%",            color=(255, 215, 90),  rarity="common"),
    "swift":       dict(name="疾风之靴",   desc="闪避CD-25%",          color=(150, 240, 150), rarity="common"),
    "iron_will":   dict(name="钢铁意志",   desc="受伤减免+8%",         color=(160, 160, 180), rarity="common"),
    "frostbite":   dict(name="霜咬",       desc="攻击20%冻结",         color=(140, 200, 255), rarity="common"),
    "thorns":      dict(name="荆棘甲",     desc="反弹40%伤害",         color=(180, 140, 90),  rarity="common"),
    "echo":        dict(name="战斗回响",   desc="三段连击冲波",        color=(255, 220, 120), rarity="rare"),
    "chain":       dict(name="连锁闪电",   desc="命中20%弹射",         color=(180, 200, 255), rarity="rare"),
    "flame_aura":  dict(name="烈焰之环",   desc="每秒灼烧",            color=(255, 140, 60),  rarity="rare"),
    "soul_harvest":dict(name="灵魂收割",   desc="击杀回血1.5%",        color=(180, 80, 120),  rarity="rare"),
    "shadow_step": dict(name="暗影步",     desc="闪避后+30%伤害",      color=(120, 100, 200), rarity="rare"),
    "mana_well":   dict(name="魔力之泉",   desc="回蓝+30%",            color=(120, 160, 255), rarity="rare"),
    "thunder_lord":dict(name="雷霆之主",   desc="大招CD-25%",          color=(160, 200, 255), rarity="rare"),
    "bloodthirst": dict(name="血渴",       desc="攻击15%暴击",         color=(200, 60, 80),   rarity="legendary"),
    "arcanist":    dict(name="奥术精通",   desc="火球+20%伤害",        color=(200, 120, 255), rarity="legendary"),
    "phoenix":     dict(name="不死鸟",     desc="死亡复活",            color=(255, 100, 60),  rarity="legendary"),
    "titan":       dict(name="泰坦之心",   desc="HP+40+回复",          color=(255, 80, 80),   rarity="legendary"),
    "execute":     dict(name="处决者",     desc="低血伤害翻倍",        color=(255, 60, 60),   rarity="legendary"),
    "vampire_teeth":dict(name="吸血鬼獠牙",desc="暴击吸血3%",          color=(200, 60, 100),  rarity="rare"),
    "wind_runner": dict(name="风行者",     desc="移速+15%",            color=(150, 255, 180), rarity="common"),
}
RARITY_COLOR = {"common": (180, 180, 200), "rare": (100, 180, 255), "legendary": (255, 180, 60)}
RARITY_NAME = {"common": "普通", "rare": "稀有", "legendary": "传说"}

ELITE_AFFIXES = [
    ("shield",  "护盾", (140, 200, 255)),
    ("berserk", "狂暴", (255, 80, 80)),
    ("split",   "分裂", (140, 240, 140)),
    ("thorns",  "反伤", (200, 140, 80)),
    ("summoner","召唤", (160, 130, 240)),
    ("giant",   "巨化", (255, 160, 80)),
    ("regen",   "自愈", (140, 255, 180)),
    ("fire_aura","炎爆",(255, 160, 60)),
    ("frost",   "冰封", (160, 220, 255)),
]

# 每层加入新怪：silencer / healer / leech
FLOOR_UNLOCK = {
    1: ["slime", "goblin", "bat", "skeleton"],
    2: ["slime", "goblin", "bat", "archer", "skeleton", "skeleton_archer"],
    3: ["slime", "goblin", "bat", "archer", "mage", "ghost", "skeleton_archer", "imp", "healer"],
    4: ["slime", "goblin", "bat", "archer", "mage", "bomber", "shield", "ghost", "skeleton",
        "necromancer", "imp", "silencer", "healer", "leech"],
    5: ["goblin", "bat", "archer", "mage", "bomber", "brute", "shield", "demonling",
        "necromancer", "skeleton_archer", "silencer", "healer", "leech"],
}

SKILL_TREES = {
    "fire": {
        "name": "火焰 · 火球术", "color": (255, 120, 50),
        "tiers": [
            {"lv": 1, "name": "多重火球", "desc": "同时发射 2 个火球",       "effect": "fire_count"},
            {"lv": 2, "name": "范围扩张", "desc": "爆炸半径 +50%",           "effect": "fire_aoe"},
            {"lv": 3, "name": "灼烧地带", "desc": "命中留下持续火区",         "effect": "fire_leave"},
            {"lv": 4, "name": "碎片飞溅", "desc": "命中分裂小弹",             "effect": "fire_shrapnel"},
            {"lv": 5, "name": "陨星天降", "desc": "召唤巨型陨星，大范围毁灭", "effect": "fire_meteor"},
        ],
    },
    "nova": {
        "name": "冰霜 · 寒冰新星", "color": (120, 200, 255),
        "tiers": [
            {"lv": 1, "name": "寒潮扩张", "desc": "施法范围 +40%",            "effect": "nova_range"},
            {"lv": 2, "name": "深度冻结", "desc": "冰冻时长翻倍",             "effect": "nova_duration"},
            {"lv": 3, "name": "冰刺碎裂", "desc": "破冰时造成伤害",           "effect": "nova_shatter"},
            {"lv": 4, "name": "霜盾护体", "desc": "施放时获得护盾",           "effect": "nova_shield"},
            {"lv": 5, "name": "冰川世纪", "desc": "超大范围长时间冻结",       "effect": "nova_global"},
        ],
    },
    "blast": {
        "name": "震爆 · 冲击新星", "color": (255, 240, 180),
        "tiers": [
            {"lv": 1, "name": "冲击波",   "desc": "震爆范围 +40%",           "effect": "blast_range"},
            {"lv": 2, "name": "重击",     "desc": "击退距离大幅提升",        "effect": "blast_knock"},
            {"lv": 3, "name": "震慑",     "desc": "恐惧敌人，降低50%伤害",   "effect": "blast_fear"},
            {"lv": 4, "name": "裂地",     "desc": "留下持续伤害裂缝",        "effect": "blast_crack"},
            {"lv": 5, "name": "大地震",   "desc": "全屏震爆，无差别打击",    "effect": "blast_global"},
        ],
    },
    "ult": {
        "name": "闪电 · 雷霆风暴", "color": (150, 200, 255),
        "tiers": [
            {"lv": 1, "name": "雷暴",     "desc": "闪电数量 +50%",           "effect": "ult_count"},
            {"lv": 2, "name": "麻痹",     "desc": "命中后短暂麻痹",          "effect": "ult_stun"},
            {"lv": 3, "name": "连锁",     "desc": "闪电在敌人间跳跃",        "effect": "ult_chain"},
            {"lv": 4, "name": "风暴眼",   "desc": "范围与持续 +",            "effect": "ult_range"},
            {"lv": 5, "name": "雷神降临", "desc": "全屏随机闪电持续 5 秒",   "effect": "ult_global"},
        ],
    },
}

TALENT_TREES = {
    "strength": {
        "name": "力量", "color": (255, 100, 80),
        "nodes": [
            {"lv": 1,  "name": "钢铁之躯",  "desc": "HP+15",            "effect": "max_hp",     "val": 15},
            {"lv": 2,  "name": "重击",      "desc": "攻击+2",           "effect": "base_dmg",   "val": 2},
            {"lv": 3,  "name": "狂暴",      "desc": "暴击+3%",          "effect": "crit",       "val": 0.03},
            {"lv": 4,  "name": "巨力",      "desc": "攻击+3",           "effect": "base_dmg",   "val": 3},
            {"lv": 5,  "name": "震击",      "desc": "重击概率提升",     "effect": "heavy",      "val": 0.1},
            {"lv": 6,  "name": "血怒",      "desc": "低血时攻击+20%",   "effect": "low_hp_dmg", "val": 0.2},
            {"lv": 7,  "name": "巨兽",      "desc": "HP+30",            "effect": "max_hp",     "val": 30},
            {"lv": 8,  "name": "破甲",      "desc": "无视10%护甲",      "effect": "armor_pen",  "val": 0.1},
            {"lv": 9,  "name": "凶猛",      "desc": "暴击伤害+50%",     "effect": "crit_dmg",   "val": 0.5},
            {"lv": 10, "name": "战神",      "desc": "全伤害+20%",       "effect": "dmg_all",    "val": 0.2},
        ],
    },
    "agility": {
        "name": "敏捷", "color": (100, 255, 150),
        "nodes": [
            {"lv": 1,  "name": "疾风",      "desc": "移速+10",          "effect": "speed",      "val": 10},
            {"lv": 2,  "name": "身法",      "desc": "闪避CD-15%",       "effect": "dash_cdr",   "val": 0.15},
            {"lv": 3,  "name": "灵巧",      "desc": "攻速+10%",         "effect": "atk_speed",  "val": 0.1},
            {"lv": 4,  "name": "迅捷",      "desc": "移速+10",          "effect": "speed",      "val": 10},
            {"lv": 5,  "name": "幻影",      "desc": "闪避产生分身",     "effect": "afterimage", "val": 1},
            {"lv": 6,  "name": "精准",      "desc": "暴击+5%",          "effect": "crit",       "val": 0.05},
            {"lv": 7,  "name": "疾行",      "desc": "闪避距离+30%",     "effect": "dash_range", "val": 0.3},
            {"lv": 8,  "name": "致命",      "desc": "暴击+8%",          "effect": "crit",       "val": 0.08},
            {"lv": 9,  "name": "风行",      "desc": "移速+15%",         "effect": "speed_mul",  "val": 0.15},
            {"lv": 10, "name": "鬼魅",      "desc": "完美闪避回蓝+8",   "effect": "dodge_mp",   "val": 8},
        ],
    },
    "wisdom": {
        "name": "智慧", "color": (100, 180, 255),
        "nodes": [
            {"lv": 1,  "name": "灵智",      "desc": "MP+10",            "effect": "max_mp",     "val": 10},
            {"lv": 2,  "name": "冥想",      "desc": "回蓝+1/s",         "effect": "mp_regen",   "val": 1.0},
            {"lv": 3,  "name": "秘法",      "desc": "技能伤害+10%",     "effect": "skill_dmg",  "val": 0.1},
            {"lv": 4,  "name": "法力涌动",  "desc": "技能CD-8%",        "effect": "cdr",        "val": 0.08},
            {"lv": 5,  "name": "元素共鸣",  "desc": "元素亲和+10%",     "effect": "affinity",   "val": 0.1},
            {"lv": 6,  "name": "奥术",      "desc": "技能伤害+15%",     "effect": "skill_dmg",  "val": 0.15},
            {"lv": 7,  "name": "法力回复",  "desc": "受击回蓝+5",       "effect": "hurt_mp",    "val": 5},
            {"lv": 8,  "name": "秘典",      "desc": "技能CD-15%",       "effect": "cdr",        "val": 0.15},
            {"lv": 9,  "name": "元素支配",  "desc": "元素伤害+20%",     "effect": "elem_dmg",   "val": 0.2},
            {"lv": 10, "name": "大法师",    "desc": "全技能+25%",       "effect": "skill_dmg",  "val": 0.25},
        ],
    },
}

BOSS_DROPS = [
    ("atk_crystal",  "攻击结晶", "攻击力 +5",     (255, 120, 80),   "atk",   5),
    ("hp_crystal",   "生命结晶", "最大生命 +30",  (255, 80, 100),   "hp",    30),
    ("mp_crystal",   "法力结晶", "最大法力 +20",  (100, 160, 255),  "mp",    20),
    ("crit_crystal", "暴击结晶", "暴击率 +5%",    (255, 220, 90),   "crit",  0.05),
    ("leech_crystal","吸血结晶", "吸血 +3%",      (200, 80, 120),   "leech", 0.03),
]

HUNT_COLORS = [
    ("red",    (255, 80, 80),   "红"),
    ("blue",   (80, 150, 255),  "蓝"),
    ("green",  (100, 255, 120), "绿"),
    ("purple", (200, 100, 255), "紫"),
    ("yellow", (255, 220, 90),  "黄"),
    ("cyan",   (80, 230, 230),  "青"),
]

# ============================================================
# 2. 工具函数
# ============================================================
def clamp(v, a, b):
    return a if v < a else (b if v > b else v)

def lerp(a, b, t):
    return a + (b - a) * t

def lerp_color(c1, c2, t):
    return (
        int(lerp(c1[0], c2[0], t)),
        int(lerp(c1[1], c2[1], t)),
        int(lerp(c1[2], c2[2], t)),
    )

def darken(c, f):
    return (int(c[0] * f), int(c[1] * f), int(c[2] * f))

def lighten(c, f):
    return (
        min(255, int(c[0] + (255 - c[0]) * f)),
        min(255, int(c[1] + (255 - c[1]) * f)),
        min(255, int(c[2] + (255 - c[2]) * f)),
    )

def dist(ax, ay, bx, by):
    return math.hypot(ax - bx, ay - by)

def ang_diff(a, b):
    d = (a - b) % TAU
    return d - TAU if d > math.pi else d

_font_cache = {}

def get_font(size, bold=False):
    key = (size, bold)
    if key in _font_cache:
        return _font_cache[key]
    chosen = None
    for name in (
        "microsoftyahei", "msyh", "simhei", "dengxian", "notosanscjksc",
        "notosanscjk", "notosanssc", "wenquanyimicrohei", "pingfangsc",
        "heiti", "arialunicodems", "dejavusans",
    ):
        try:
            path = pygame.font.match_font(name, bold=bold)
        except Exception:
            path = None
        if path:
            try:
                chosen = pygame.font.Font(path, size)
                break
            except Exception:
                chosen = None
    if chosen is None:
        try:
            chosen = pygame.font.SysFont(None, size, bold=bold)
        except Exception:
            chosen = pygame.font.Font(None, size)
    _font_cache[key] = chosen
    return chosen

def draw_text(surf, text, size, color, pos, center=False, bold=False, alpha=255):
    img = get_font(size, bold).render(str(text), True, color)
    if alpha < 255:
        img.set_alpha(int(clamp(alpha, 0, 255)))
    x, y = pos
    if center:
        x -= img.get_width() // 2
        y -= img.get_height() // 2
    surf.blit(img, (int(x), int(y)))
    return img

def draw_text_right(surf, text, size, color, right_x, y, bold=False, alpha=255):
    img = get_font(size, bold).render(str(text), True, color)
    if alpha < 255:
        img.set_alpha(int(clamp(alpha, 0, 255)))
    surf.blit(img, (int(right_x - img.get_width()), int(y)))
    return img

def knockback_entity(entity, angle, distance, grid, steps=12):
    step = distance / max(1, steps)
    for _ in range(steps):
        nx = entity.x + math.cos(angle) * step
        ny = entity.y + math.sin(angle) * step
        moved = False
        if circle_free(grid, nx, entity.y, entity.r):
            entity.x = nx
            moved = True
        if circle_free(grid, entity.x, ny, entity.r):
            entity.y = ny
            moved = True
        if not moved:
            break

def safe_displace(entity, dx, dy, grid, steps=8):
    sx, sy = dx / steps, dy / steps
    for _ in range(steps):
        if circle_free(grid, entity.x + sx, entity.y, entity.r):
            entity.x += sx
        else:
            sx = 0
        if circle_free(grid, entity.x, entity.y + sy, entity.r):
            entity.y += sy
        else:
            sy = 0
        if sx == 0 and sy == 0:
            break

# ============================================================
# 3. 音效系统
# ============================================================
def _adsr(i, n):
    a = max(1, int(SR * 0.006))
    r = max(1, int(SR * 0.035))
    if i < a:
        return i / a
    if i >= n - r:
        return max(0.0, (n - i) / r)
    return 1.0

def synth_tone(freq, dur, wave="sine", vol=0.3, freq_end=None, delay=0.0):
    n = max(1, int(SR * dur))
    off = int(SR * delay)
    buf = array.array("h", [0] * (off + n))
    phase = 0.0
    for i in range(n):
        t = i / (n - 1) if n > 1 else 0.0
        f = freq if freq_end is None else freq * ((freq_end / freq) ** t)
        phase += TAU * f / SR
        if wave == "sine":
            s = math.sin(phase)
        elif wave == "square":
            s = 1.0 if math.sin(phase) >= 0 else -1.0
        elif wave == "saw":
            s = 2.0 * ((phase / TAU) % 1.0) - 1.0
        elif wave == "tri":
            x = (phase / TAU) % 1.0
            s = 4.0 * abs(x - 0.5) - 1.0
        else:
            s = math.sin(phase)
        buf[off + i] = int(max(-32767, min(32767, s * vol * _adsr(i, n) * 32767)))
    return buf

def synth_noise(dur, vol=0.25, f0=2500.0, f1=200.0, delay=0.0):
    n = max(1, int(SR * dur))
    off = int(SR * delay)
    buf = array.array("h", [0] * (off + n))
    y = 0.0
    for i in range(n):
        t = i / (n - 1) if n > 1 else 0.0
        fc = f0 * ((f1 / f0) ** t)
        alpha = min(1.0, TAU * fc / SR)
        x = random.uniform(-1.0, 1.0)
        y += alpha * (x - y)
        buf[off + i] = int(max(-32767, min(32767, y * vol * _adsr(i, n) * 32767)))
    return buf

def mix_bufs(*bufs):
    n = max(len(b) for b in bufs)
    out = array.array("h", [0] * n)
    for b in bufs:
        for i, v in enumerate(b):
            s = out[i] + v
            out[i] = max(-32767, min(32767, s))
    return out

class Audio:
    def __init__(self):
        self.ok = False
        self.sounds = {}
        self.sfx_volume = 0.7
        self.bgm_volume = 0.4
        self.bgm_channel = None
        try:
            if pygame.mixer.get_init() is None:
                pygame.mixer.init(22050, -16, 1, 512)
            if pygame.mixer.get_init() is None:
                return
            self.ok = True
            self._build()
        except Exception:
            self.ok = False

    def _snd(self, buf):
        try:
            return pygame.mixer.Sound(buffer=buf.tobytes())
        except Exception:
            return None

    def _build(self):
        S = {}
        S["swing"]    = self._snd(synth_noise(0.08, 0.22, 3000, 600))
        S["hit"]      = self._snd(mix_bufs(synth_noise(0.07, 0.25, 1200, 250), synth_tone(340, 0.07, "square", 0.12, 130)))
        S["hurt"]     = self._snd(mix_bufs(synth_tone(250, 0.20, "saw", 0.20, 90), synth_noise(0.10, 0.12, 800, 200)))
        S["fire"]     = self._snd(mix_bufs(synth_noise(0.28, 0.20, 1800, 300), synth_tone(620, 0.26, "sine", 0.10, 200)))
        S["ice"]      = self._snd(mix_bufs(synth_tone(1300, 0.30, "sine", 0.14, 2400), synth_tone(1700, 0.26, "tri", 0.08, 2800, 0.03)))
        S["blast"]    = self._snd(mix_bufs(synth_noise(0.20, 0.30, 2000, 200), synth_tone(220, 0.25, "saw", 0.18, 60)))
        S["lightning"]= self._snd(mix_bufs(synth_noise(0.30, 0.35, 3000, 400), synth_tone(80, 0.35, "saw", 0.20, 40)))
        S["dash"]     = self._snd(synth_noise(0.14, 0.16, 900, 3200))
        S["coin"]     = self._snd(mix_bufs(synth_tone(1180, 0.05, "square", 0.10, 1500), synth_tone(1560, 0.08, "square", 0.09, 1900, 0.05)))
        S["level"]    = self._snd(mix_bufs(
            synth_tone(523, 0.10, "sine", 0.16),
            synth_tone(659, 0.10, "sine", 0.16, None, 0.10),
            synth_tone(784, 0.10, "sine", 0.16, None, 0.20),
            synth_tone(1046, 0.28, "sine", 0.18, None, 0.30),
        ))
        S["unlock"]   = self._snd(mix_bufs(
            synth_tone(440, 0.15, "sine", 0.20),
            synth_tone(660, 0.15, "sine", 0.20, None, 0.12),
            synth_tone(880, 0.30, "sine", 0.22, None, 0.24),
        ))
        S["die"]      = self._snd(mix_bufs(synth_tone(420, 0.45, "saw", 0.20, 70), synth_noise(0.28, 0.14, 900, 200)))
        S["portal"]   = self._snd(mix_bufs(synth_tone(300, 0.34, "sine", 0.14, 900), synth_tone(460, 0.34, "tri", 0.09, 1300, 0.05)))
        S["buy"]      = self._snd(synth_tone(900, 0.08, "square", 0.14, 1300))
        S["error"]    = self._snd(synth_tone(200, 0.12, "square", 0.14, 140))
        S["boss"]     = self._snd(mix_bufs(synth_tone(110, 0.60, "saw", 0.20, 55), synth_tone(165, 0.60, "saw", 0.12, 80, 0.05)))
        S["charge"]   = self._snd(synth_tone(180, 0.5, "saw", 0.10, 480))
        S["explode"]  = self._snd(mix_bufs(synth_noise(0.35, 0.30, 2000, 150), synth_tone(120, 0.30, "saw", 0.18, 40)))
        S["perfect"]  = self._snd(mix_bufs(synth_tone(880, 0.15, "sine", 0.16, 1320), synth_tone(1320, 0.20, "tri", 0.12, 1760, 0.08)))
        S["heal"]     = self._snd(mix_bufs(synth_tone(523, 0.14, "sine", 0.16, 660), synth_tone(784, 0.24, "sine", 0.14, 1046, 0.10)))
        S["item_rare"]= self._snd(mix_bufs(
            synth_tone(660, 0.12, "sine", 0.14),
            synth_tone(990, 0.16, "sine", 0.14, None, 0.08),
            synth_tone(1320, 0.25, "sine", 0.14, None, 0.20),
            synth_tone(1760, 0.20, "tri", 0.12, None, 0.30),
        ))
        S["weapon_swap"] = self._snd(mix_bufs(synth_noise(0.06, 0.12, 1600, 800), synth_tone(600, 0.08, "square", 0.10, 900)))
        S["potion_use"]  = self._snd(mix_bufs(synth_tone(500, 0.12, "sine", 0.12), synth_noise(0.10, 0.08, 900, 400, 0.06)))
        S["spawn"]       = self._snd(mix_bufs(synth_noise(0.25, 0.18, 600, 200), synth_tone(150, 0.20, "saw", 0.12, 90)))
        S["wave_start"]  = self._snd(mix_bufs(
            synth_tone(330, 0.20, "saw", 0.14),
            synth_tone(440, 0.20, "saw", 0.12, None, 0.12),
            synth_tone(660, 0.30, "saw", 0.14, None, 0.24),
        ))
        S["shield_block"]= self._snd(mix_bufs(synth_noise(0.06, 0.20, 1000, 300), synth_tone(180, 0.10, "square", 0.14, 120)))
        S["equip"]       = self._snd(mix_bufs(synth_tone(660, 0.10, "sine", 0.14), synth_tone(880, 0.15, "tri", 0.12, 1320, 0.05)))
        S["mount"]       = self._snd(mix_bufs(synth_noise(0.20, 0.15, 800, 300), synth_tone(240, 0.25, "tri", 0.15, 180)))
        S["clash"]       = self._snd(mix_bufs(synth_noise(0.10, 0.30, 2500, 800), synth_tone(400, 0.15, "square", 0.15, 120)))
        S["chest"]       = self._snd(mix_bufs(synth_tone(740, 0.06, "square", 0.12, 980), synth_tone(1180, 0.10, "sine", 0.10, 1480, 0.06)))
        S["curse"]       = self._snd(mix_bufs(synth_tone(90, 0.5, "saw", 0.25, 40), synth_noise(0.4, 0.2, 400, 80)))
        S["curse_break"] = self._snd(mix_bufs(synth_tone(880, 0.2, "tri", 0.18, 1320), synth_tone(1320, 0.3, "sine", 0.14, 1760, 0.1)))
        S["silence"]     = self._snd(mix_bufs(synth_tone(120, 0.4, "saw", 0.20, 60), synth_noise(0.3, 0.15, 300, 100)))
        S["heal_enemy"]  = self._snd(mix_bufs(synth_tone(400, 0.2, "sine", 0.14, 600), synth_tone(600, 0.2, "sine", 0.10, 800, 0.1)))
        S["leech"]       = self._snd(mix_bufs(synth_tone(300, 0.25, "saw", 0.18, 100), synth_noise(0.2, 0.10, 500, 200)))
        S["orb_break"]   = self._snd(mix_bufs(synth_tone(900, 0.15, "sine", 0.18, 1400), synth_noise(0.15, 0.15, 1200, 300, 0.05)))
        S["save"]        = self._snd(mix_bufs(synth_tone(660, 0.1, "sine", 0.14), synth_tone(990, 0.2, "sine", 0.12, 1320, 0.08)))
        self.sounds = {k: v for k, v in S.items() if v is not None}

    def play(self, name):
        if not self.ok:
            return
        s = self.sounds.get(name)
        if s:
            try:
                s.set_volume(self.sfx_volume)
                s.play()
            except Exception:
                pass

    def set_sfx_volume(self, v):
        self.sfx_volume = clamp(v, 0, 1)

    def set_bgm_volume(self, v):
        self.bgm_volume = clamp(v, 0, 1)
        if self.bgm_channel:
            try:
                self.bgm_channel.set_volume(self.bgm_volume)
            except Exception:
                pass

# ============================================================
# 4. 光照与缓存
# ============================================================
_dark_cache = {}
_warm_cache = {}

def _make_dark(radius):
    size = radius * 2
    surf = pygame.Surface((size, size), pygame.SRCALPHA)
    surf.fill((0, 0, 0, 255))
    for i in range(radius, 0, -1):
        t = i / radius
        a = int(255 * (t ** 1.5))
        pygame.draw.circle(surf, (0, 0, 0, a), (radius, radius), i)
    return surf

def _make_warm(radius):
    size = radius * 2
    surf = pygame.Surface((size, size))
    surf.fill((0, 0, 0))
    for i in range(radius, 0, -1):
        t = i / radius
        k = (1.0 - t) ** 2
        pygame.draw.circle(surf, (int(110 * k), int(50 * k), int(12 * k)), (radius, radius), i)
    return surf

def dark_light(radius):
    r = max(40, (int(radius) // 40) * 40)
    if r not in _dark_cache:
        if len(_dark_cache) > 16:
            _dark_cache.clear()
        _dark_cache[r] = _make_dark(r)
    return _dark_cache[r]

def warm_light(radius):
    r = max(40, (int(radius) // 40) * 40)
    if r not in _warm_cache:
        if len(_warm_cache) > 16:
            _warm_cache.clear()
        _warm_cache[r] = _make_warm(r)
    return _warm_cache[r]

_circle_cache = {}
_aura_cache = {}
_glow_cache = {}

def get_circle_img(color, radius):
    radius = max(1, int(radius))
    key = (color, radius)
    if key not in _circle_cache:
        if len(_circle_cache) > 400:
            _circle_cache.clear()
        img = pygame.Surface((radius * 2, radius * 2), pygame.SRCALPHA)
        pygame.draw.circle(img, (color[0], color[1], color[2], 255), (radius, radius), radius)
        _circle_cache[key] = img
    return _circle_cache[key]

def get_aura_img(color, radius):
    radius = max(1, int(radius))
    key = (color, radius)
    if key not in _aura_cache:
        if len(_aura_cache) > 80:
            _aura_cache.clear()
        img = pygame.Surface((radius * 2, radius * 2), pygame.SRCALPHA)
        for i in range(radius, 0, -1):
            a = int(50 * (i / radius) ** 2)
            pygame.draw.circle(img, (color[0], color[1], color[2], a), (radius, radius), i)
        _aura_cache[key] = img
    return _aura_cache[key]

def get_glow_img(color, radius):
    radius = max(1, int(radius))
    key = (color, radius)
    if key not in _glow_cache:
        if len(_glow_cache) > 120:
            _glow_cache.clear()
        img = pygame.Surface((radius * 2, radius * 2), pygame.SRCALPHA)
        for i in range(radius, 0, -1):
            a = int(200 * (i / radius) ** 2)
            pygame.draw.circle(img, (color[0], color[1], color[2], a), (radius, radius), i)
        _glow_cache[key] = img
    return _glow_cache[key]

# ============================================================
# 5. 地图
# ============================================================
def gen_grid():
    g = [[0] * COLS for _ in range(ROWS)]
    for x in range(COLS):
        g[0][x] = 1
        g[ROWS - 1][x] = 1
    for y in range(ROWS):
        g[y][0] = 1
        g[y][COLS - 1] = 1
    for _ in range(random.randint(4, 9)):
        cx = random.randint(2, COLS - 4)
        cy = random.randint(2, ROWS - 4)
        w = random.choice((1, 2))
        h = random.choice((1, 2))
        for dy in range(h):
            for dx in range(w):
                nx = cx + dx
                ny = cy + dy
                if 0 < nx < COLS - 1 and 0 < ny < ROWS - 1:
                    g[ny][nx] = 1
    for y in range(ROWS - 6, ROWS - 1):
        for x in range(COLS // 2 - 3, COLS // 2 + 4):
            if 0 < x < COLS - 1:
                g[y][x] = 0
    for y in range(1, 5):
        for x in range(COLS // 2 - 3, COLS // 2 + 4):
            if 0 < x < COLS - 1:
                g[y][x] = 0
    return g

def is_wall(grid, px, py):
    cx = int(px // TILE)
    cy = int(py // TILE)
    if cx < 0 or cy < 0 or cx >= COLS or cy >= ROWS:
        return True
    return grid[cy][cx] == 1

def circle_free(grid, x, y, r):
    if is_wall(grid, x, y):
        return False
    for i in range(8):
        a = i * math.pi / 4
        if is_wall(grid, x + math.cos(a) * r, y + math.sin(a) * r):
            return False
    return True

def try_move(obj, dx, dy, grid):
    if circle_free(grid, obj.x + dx, obj.y, obj.r):
        obj.x += dx
    if circle_free(grid, obj.x, obj.y + dy, obj.r):
        obj.y += dy

def find_spawn(grid, ax, ay, min_d):
    for _ in range(400):
        cx = random.randint(2, COLS - 3)
        cy = random.randint(2, ROWS - 3)
        if grid[cy][cx]:
            continue
        px = (cx + 0.5) * TILE
        py = (cy + 0.5) * TILE
        if dist(px, py, ax, ay) < min_d:
            continue
        if not circle_free(grid, px, py, 16):
            continue
        return px, py
    return (COLS // 2) * TILE, (ROWS // 2) * TILE

# ============================================================
# 6. 敌人表
# ============================================================
ENEMY_STATS = {
    "slime":           dict(hp=42,  speed=58,  dmg=9,  r=15, color=(110, 220, 140), atk_cd=1.2, reach=38,  ranged=False, xp=12, gold=4,  pattern="swing"),
    "goblin":          dict(hp=54,  speed=128, dmg=12, r=14, color=(205, 120, 90),  atk_cd=1.0, reach=44,  ranged=False, xp=15, gold=6,  pattern="lunge"),
    "archer":          dict(hp=45,  speed=88,  dmg=10, r=14, color=(182, 200, 110), atk_cd=1.6, reach=340, ranged=True,  xp=18, gold=8,  pattern="single"),
    "mage":            dict(hp=52,  speed=76,  dmg=15, r=15, color=(160, 130, 240), atk_cd=2.0, reach=310, ranged=True,  xp=22, gold=9,  pattern="spread"),
    "brute":           dict(hp=145, speed=68,  dmg=20, r=21, color=(222, 92, 92),   atk_cd=1.5, reach=56,  ranged=False, xp=32, gold=13, pattern="heavy"),
    "bat":             dict(hp=28,  speed=165, dmg=7,  r=12, color=(180, 140, 200), atk_cd=0.8, reach=34,  ranged=False, xp=10, gold=3,  flyer=True, pattern="dive"),
    "bomber":          dict(hp=52,  speed=92,  dmg=24, r=16, color=(255, 170, 70),  atk_cd=2.8, reach=95,  ranged=False, xp=18, gold=8,  pattern="bomber"),
    "shield":          dict(hp=90,  speed=70,  dmg=14, r=18, color=(180, 180, 200), atk_cd=1.4, reach=50,  ranged=False, xp=28, gold=11, pattern="shield"),
    "ghost":           dict(hp=38,  speed=100, dmg=11, r=14, color=(150, 220, 220), atk_cd=1.1, reach=36,  ranged=False, xp=20, gold=8,  flyer=True, pattern="swing"),
    "demonling":       dict(hp=75,  speed=110, dmg=16, r=16, color=(200, 60, 100),  atk_cd=1.4, reach=46,  ranged=False, xp=30, gold=12, pattern="swing"),
    "skeleton":        dict(hp=60,  speed=95,  dmg=13, r=15, color=(220, 210, 190), atk_cd=1.1, reach=46,  ranged=False, xp=18, gold=7,  pattern="swing"),
    "skeleton_archer": dict(hp=48,  speed=80,  dmg=11, r=14, color=(200, 190, 170), atk_cd=1.5, reach=330, ranged=True,  xp=22, gold=10, pattern="single"),
    "necromancer":     dict(hp=80,  speed=60,  dmg=16, r=16, color=(150, 80, 200),  atk_cd=2.5, reach=300, ranged=True,  xp=35, gold=15, pattern="spread"),
    "imp":             dict(hp=40,  speed=140, dmg=10, r=13, color=(255, 100, 100), atk_cd=1.0, reach=40,  ranged=False, xp=16, gold=6,  flyer=True, pattern="dive"),
    # 新增三种
    "silencer":        dict(hp=72,  speed=82,  dmg=12, r=15, color=(120, 100, 200), atk_cd=2.2, reach=300, ranged=True,  xp=32, gold=13, pattern="silence"),
    "healer":          dict(hp=66,  speed=92,  dmg=6,  r=14, color=(150, 255, 150), atk_cd=2.8, reach=280, ranged=True,  xp=28, gold=11, pattern="heal"),
    "leech":           dict(hp=62,  speed=108, dmg=10, r=14, color=(210, 90, 150), atk_cd=1.4, reach=300, ranged=True,  xp=26, gold=10, pattern="leech"),
}

# ============================================================
# 7. 元素状态系统
# ============================================================
class ElementState:
    def __init__(self):
        self.fire = 0.0
        self.ice = 0.0
        self.shock = 0.0
        self.dark = 0.0
        self.holy = 0.0
        self.tick_fire = 0.0
        self.tick_shock = 0.0
        self.shock_stun = 0.0

    def add(self, el, d):
        if el in ("fire", "ice", "shock", "dark", "holy"):
            setattr(self, el, max(getattr(self, el), d))

    def update(self, dt, target, game):
        stun = False
        if self.fire > 0:
            self.fire -= dt
            self.tick_fire -= dt
            if self.tick_fire <= 0:
                self.tick_fire = 0.5
                if hasattr(target, "hurt"):
                    target.hurt(3, game, target.x, target.y, bypass_iframe=True, dot=True)
                if hasattr(target, "hp_bar_timer"):
                    target.hp_bar_timer = 3.0
                if hasattr(target, "hp") and target.hp > 0:
                    game.add_damage_text(target.x, target.y - 20, "-3", False, (255, 120, 50), 14)
        if self.ice > 0:
            self.ice -= dt
        if self.shock > 0:
            self.shock -= dt
            self.tick_shock -= dt
            if self.tick_shock <= 0:
                self.tick_shock = 0.6
                self.shock_stun = 0.15
        if self.shock_stun > 0:
            self.shock_stun -= dt
            stun = True
        if self.dark > 0:
            self.dark -= dt
        if self.holy > 0:
            self.holy -= dt
            is_player = isinstance(target, Player)
            is_ally = getattr(target, "friendly_to_player", False)
            if (is_player or is_ally) and hasattr(target, "hp") and hasattr(target, "max_hp"):
                target.hp = min(target.max_hp, target.hp + 2 * dt)
        return stun

    def speed_mult(self):
        return 0.6 if self.ice > 0 else 1.0

    def damage_mult(self):
        return 1.15 if self.dark > 0 else 1.0

    def outgoing_mult(self):
        return 1.15 if self.dark > 0 else 1.0

    def active(self):
        return [el for el in ("fire", "ice", "shock", "dark", "holy") if getattr(self, el) > 0]

    def draw_aura(self, surf, x, y, r):
        t = pygame.time.get_ticks() / 1000.0
        for el in self.active():
            col = ELEMENTS[el]["color"]
            pulse = 0.5 + 0.5 * math.sin(t * 6 + (hash(el) % 10))
            radius = r * 2
            img = get_aura_img(col, radius)
            img.set_alpha(int(255 * pulse))
            surf.blit(img, (int(x - radius), int(y - radius)))

# ============================================================
# 8. 特效类
# ============================================================
class Particle:
    __slots__ = ("x", "y", "vx", "vy", "life", "max_life", "color", "size", "grav", "fade", "shrink")

    def __init__(self, x, y, vx, vy, life, color, size, grav=0.0, fade=True, shrink=True):
        self.x = x
        self.y = y
        self.vx = vx
        self.vy = vy
        self.life = life
        self.max_life = life
        self.color = color
        self.size = size
        self.grav = grav
        self.fade = fade
        self.shrink = shrink

    def update(self, dt):
        self.x += self.vx * dt
        self.y += self.vy * dt
        self.vy += self.grav * dt
        self.vx *= 0.97
        self.vy *= 0.97
        self.life -= dt
        return self.life > 0

    def draw(self, surf):
        a = clamp(self.life / self.max_life, 0, 1)
        r = max(1, int(self.size * (0.4 + 0.6 * a) if self.shrink else self.size))
        if self.fade and a < 0.99:
            img = get_circle_img(self.color, r)
            img.set_alpha(int(255 * a))
            surf.blit(img, (int(self.x - r), int(self.y - r)))
        else:
            pygame.draw.circle(surf, self.color, (int(self.x), int(self.y)), r)

class FloatText:
    __slots__ = ("x", "y", "text", "color", "size", "life", "max_life", "vy")

    def __init__(self, x, y, text, color, size=16, vy=-52.0):
        self.x = x
        self.y = y
        self.text = str(text)
        self.color = color
        self.size = size
        self.life = 0.9
        self.max_life = 0.9
        self.vy = vy

    def update(self, dt):
        self.y += self.vy * dt
        self.vy *= 0.94
        self.life -= dt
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
        self.x = x
        self.y = y
        self.ang = ang
        self.reach = reach
        self.arc = arc
        self.combo = combo
        self.element = element
        self.life = 0.20 if combo < 4 else 0.35
        self.max_life = self.life

    def update(self, dt):
        self.life -= dt
        return self.life > 0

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
        if self.element:
            base = ELEMENTS[self.element]["color"]
        elif self.combo >= 4:
            base = (255, 100, 100)
        else:
            base = (255, 200, 90) if self.combo >= 3 else ((255, 150, 90) if self.combo == 2 else (255, 236, 160))
        pygame.draw.polygon(tmp, (base[0], base[1], base[2], int(140 * a)), pts)
        pygame.draw.polygon(tmp, (255, 255, 255, int(200 * a)), pts, 2)
        surf.blit(tmp, (int(self.x - rr), int(self.y - rr)))

class Shockwave:
    __slots__ = ("x", "y", "r", "max_r", "color", "life", "max_life")

    def __init__(self, x, y, max_r, color, life=0.5):
        self.x = x
        self.y = y
        self.r = 10.0
        self.max_r = max_r
        self.color = color
        self.life = life
        self.max_life = life

    def update(self, dt):
        self.life -= dt
        t = 1.0 - self.life / self.max_life
        self.r = self.max_r * (1.0 - (1.0 - t) ** 2)
        return self.life > 0

    def draw(self, surf):
        a = clamp(self.life / self.max_life, 0, 1)
        R = int(self.r)
        if R < 2:
            return
        tmp = pygame.Surface((R * 2 + 8, R * 2 + 8), pygame.SRCALPHA)
        pygame.draw.circle(tmp, (self.color[0], self.color[1], self.color[2], int(180 * a)), (R + 4, R + 4), R, max(1, int(6 * a) + 1))
        pygame.draw.circle(tmp, (255, 255, 255, int(90 * a)), (R + 4, R + 4), max(1, int(R * 0.72)), max(1, int(3 * a) + 1))
        surf.blit(tmp, (int(self.x - R - 4), int(self.y - R - 4)))

class LightningBolt:
    def __init__(self, x, y):
        self.x = x
        self.y = y
        self.life = 0.5
        self.max_life = 0.5
        self.segments = [(random.uniform(-8, 8), random.uniform(-200, 100)) for _ in range(8)]

    def update(self, dt):
        self.life -= dt
        return self.life > 0

    def draw(self, surf):
        a = clamp(self.life / self.max_life, 0, 1)
        if a < 0.2:
            return
        cx = int(self.x)
        cy = int(self.y)
        top_y = cy - 400
        pts = [(cx + random.uniform(-5, 5), top_y)]
        for i, (ox, oy) in enumerate(self.segments):
            pts.append((cx + ox, top_y + 400 * (i + 1) / 9))
        pts.append((cx, cy))
        pygame.draw.lines(surf, (200, 220, 255), False, pts, 6)
        pygame.draw.lines(surf, (255, 255, 255), False, pts, 3)

class ElementArea:
    def __init__(self, x, y, r, life, dmg, element="fire"):
        self.x = x
        self.y = y
        self.r = r
        self.life = life
        self.max_life = life
        self.dmg = dmg
        self.element = element
        self.tick = 0.0

    def update(self, dt, game):
        self.life -= dt
        self.tick -= dt
        if self.tick <= 0:
            self.tick = 0.4
            for e in game.room.enemies:
                if not e.dead and dist(e.x, e.y, self.x, self.y) < self.r:
                    e.hurt(self.dmg, game, self.x, self.y, 0)
                    e.elements.add(self.element, 1.5)
        return self.life > 0

    def draw(self, surf):
        a = clamp(self.life / self.max_life, 0, 1)
        col = ELEMENTS[self.element]["color"]
        tmp = pygame.Surface((int(self.r * 2), int(self.r * 2)), pygame.SRCALPHA)
        pygame.draw.circle(tmp, (col[0], col[1], col[2], int(100 * a)), (int(self.r), int(self.r)), int(self.r))
        surf.blit(tmp, (int(self.x - self.r), int(self.y - self.r)))

class CloakAttack:
    def __init__(self, x, y, game, trail_col, main_col):
        self.x = x
        self.y = y
        self.color = trail_col
        self.main_color = main_col
        cand = [e for e in game.room.enemies if not e.dead and not e.is_boss]
        cand.sort(key=lambda e: dist(x, y, e.x, e.y))
        self.targets = cand[:5]
        self.current = 0
        self.speed = 1300.0
        self.done = False
        self.phase = "hunt"
        self.trail_positions = []
        self.angle = 0.0
        self.age = 0.0

    def update(self, dt, game):
        if self.done:
            return False
        self.age += dt
        self.trail_positions.append((self.x, self.y, 0.4))
        self.trail_positions = [(px, py, l - dt) for px, py, l in self.trail_positions if l > dt]
        if self.phase == "hunt":
            if self.current >= len(self.targets):
                self.phase = "return"
                return True
            t = self.targets[self.current]
            if t.dead:
                self.current += 1
                return True
            dx = t.x - self.x
            dy = t.y - self.y
            d = math.hypot(dx, dy) or 0.001
            self.angle = math.atan2(dy, dx)
            move = self.speed * dt
            if d <= move + 18:
                self.x = t.x
                self.y = t.y
                t.hp = 0
                t.die(game)
                game.burst(t.x, t.y, self.color, 26)
                game.shockwaves.append(Shockwave(t.x, t.y, 50, self.main_color, 0.3))
                game.shake = min(15, game.shake + 4)
                self.current += 1
            else:
                self.x += dx / d * move
                self.y += dy / d * move
        else:
            p = game.player
            dx = p.x - self.x
            dy = p.y - self.y
            d = math.hypot(dx, dy) or 0.001
            move = self.speed * 1.6 * dt
            if d <= move + 12:
                self.done = True
                game.player.cloak_flying = False
                game.player.cloak_invuln = 0.0
                return False
            self.x += dx / d * move
            self.y += dy / d * move
        return True

    def draw(self, surf):
        for px, py, life in self.trail_positions:
            a = clamp(life / 0.4, 0, 1)
            r = int(14 * a) + 2
            img = get_circle_img(self.color, r)
            img.set_alpha(int(180 * a))
            surf.blit(img, (int(px - r), int(py - r)))
        px = int(self.x)
        py = int(self.y)
        glow = get_glow_img(self.main_color, 40)
        glow.set_alpha(120)
        surf.blit(glow, (px - 40, py - 40))
        pygame.draw.circle(surf, self.main_color, (px, py), 12)
        pygame.draw.circle(surf, (255, 255, 255), (px, py), 12, 2)

# ============================================================
# 9. 投射物
# ============================================================
class Projectile:
    __slots__ = (
        "x", "y", "vx", "vy", "dmg", "friendly", "color", "r", "life",
        "trail", "dead", "age", "pierce", "bounces", "aoe_bonus",
        "leave_fire", "shrapnel", "element", "homing", "homing_target", "hit_set",
        "silence_effect", "leech_effect", "heal_effect",
    )

    def __init__(self, x, y, vx, vy, dmg, friendly, color, r, life, trail=False, element=None):
        self.x = x
        self.y = y
        self.vx = vx
        self.vy = vy
        self.dmg = dmg
        self.friendly = friendly
        self.color = color
        self.r = r
        self.life = life
        self.trail = trail
        self.dead = False
        self.age = 0.0
        self.pierce = 0
        self.bounces = 0
        self.aoe_bonus = 1.0
        self.leave_fire = False
        self.shrapnel = False
        self.element = element
        self.homing = False
        self.homing_target = None
        self.hit_set = set()
        self.silence_effect = 0.0
        self.leech_effect = 0.0
        self.heal_effect = 0.0

    def update(self, dt, game):
        self.age += dt
        self.life -= dt
        if self.homing and self.homing_target and not self.homing_target.dead:
            t = self.homing_target
            dx = t.x - self.x
            dy = t.y - self.y
            d = math.hypot(dx, dy) or 0.001
            spd = math.hypot(self.vx, self.vy) or 1.0
            self.vx = lerp(self.vx, dx / d * spd, 0.25)
            self.vy = lerp(self.vy, dy / d * spd, 0.25)
        self.x += self.vx * dt
        self.y += self.vy * dt
        if self.trail and random.random() < 0.4:
            game.spawn_trail(self.x, self.y, self.color)
        if self.life <= 0:
            self.dead = True
            return
        for b in game.room.barrels:
            if not b.dead and dist(self.x, self.y, b.x, b.y) < self.r + b.r:
                b.hurt(self.dmg, game)
                self.dead = True
                return
        if is_wall(game.room.grid, self.x, self.y):
            if self.bounces > 0:
                self.bounces -= 1
                if is_wall(game.room.grid, self.x - self.vx * dt, self.y):
                    self.vx = -self.vx
                if is_wall(game.room.grid, self.x, self.y - self.vy * dt):
                    self.vy = -self.vy
                self.x += self.vx * dt * 2
                self.y += self.vy * dt * 2
                game.burst(self.x, self.y, self.color, 4)
                return
            self.dead = True
            game.burst(self.x, self.y, self.color, 7)
            return
        if self.friendly:
            for e in game.room.enemies:
                if e.dead or id(e) in self.hit_set:
                    continue
                if dist(self.x, self.y, e.x, e.y) < self.r + e.r:
                    e.hurt(self.dmg, game, self.x, self.y, 150.0)
                    self.hit_set.add(id(e))
                    if self.element:
                        e.elements.add(self.element, 2.5)
                    game.add_damage_text(e.x, e.y - e.r - 10, int(self.dmg), False, (255, 170, 80))
                    game.burst(self.x, self.y, self.color, 10)
                    if self.leave_fire:
                        game.fire_areas.append(ElementArea(self.x, self.y, 55, 3.0, self.dmg * 0.3, "fire"))
                    if self.shrapnel:
                        for i in range(6):
                            a = i * TAU / 6 + random.uniform(-0.2, 0.2)
                            game.projectiles.append(Projectile(
                                self.x, self.y, math.cos(a) * 280, math.sin(a) * 280,
                                self.dmg * 0.4, True, (255, 140, 50), 5, 1.2, element="fire",
                            ))
                    if self.aoe_bonus > 1.0:
                        r_aoe = 55 * self.aoe_bonus
                        game.shockwaves.append(Shockwave(self.x, self.y, r_aoe, (255, 180, 80), 0.22))
                        for o in game.room.enemies:
                            if o.dead or o is e:
                                continue
                            if dist(o.x, o.y, self.x, self.y) < r_aoe:
                                o.hurt(self.dmg * 0.4, game, self.x, self.y, r_aoe)
                    if self.pierce > 0:
                        self.pierce -= 1
                        continue
                    self.dead = True
                    return
            for orb in game.boss_orbs:
                if orb.dead or id(orb) in self.hit_set:
                    continue
                if dist(self.x, self.y, orb.x, orb.y) < self.r + orb.r:
                    orb.hurt(self.dmg, game)
                    self.hit_set.add(id(orb))
                    game.add_damage_text(orb.x, orb.y - 20, int(self.dmg), False, (255, 100, 100))
                    self.dead = True
                    return
        else:
            p = game.player
            if p.alive and dist(self.x, self.y, p.x, p.y) < self.r + p.r:
                p.hurt(self.dmg, game, self.x - self.vx * 0.1, self.y - self.vy * 0.1)
                if self.element:
                    p.elements.add(self.element, 2.0)
                if self.silence_effect > 0:
                    p.silence_timer = max(p.silence_timer, self.silence_effect)
                    game.add_damage_text(p.x, p.y - 40, "沉默!", False, (180, 140, 255), 16)
                    game.flash_msg("被沉默！%.1fs 内无法施法" % self.silence_effect)
                if self.leech_effect > 0:
                    steal = min(p.mp, self.leech_effect)
                    p.mp -= steal
                    game.add_damage_text(p.x, p.y - 54, "-%.0f MP" % steal, False, (100, 150, 255), 16)
                self.dead = True

    def draw(self, surf):
        R = int(self.r * 2.6)
        if R < 2:
            return
        pygame.draw.circle(surf, darken(self.color, 0.35), (int(self.x), int(self.y)), R)
        pygame.draw.circle(surf, self.color, (int(self.x), int(self.y)), max(1, int(R * 0.72)))
        pygame.draw.circle(surf, (255, 255, 255), (int(self.x), int(self.y)), max(1, int(R * 0.36)))

# ============================================================
# 10. 拾取物
# ============================================================
class Coin:
    __slots__ = ("x", "y", "value", "vx", "vy", "life", "spin", "vz", "z", "grounded")

    def __init__(self, x, y, value):
        self.x = x
        self.y = y
        self.value = value
        self.vx = random.uniform(-110, 110)
        self.vy = random.uniform(-180, -60)
        self.life = 1.3
        self.spin = random.uniform(0, TAU)
        self.vz = random.uniform(80, 160)
        self.z = 8.0
        self.grounded = False

    def update(self, dt, game):
        self.life -= dt
        self.spin += dt * 10
        p = game.player
        mr = 220 if p.relics.get("magnet") else 100
        if dist(self.x, self.y, p.x, p.y) < mr:
            dx = p.x - self.x
            dy = p.y - self.y
            d = math.hypot(dx, dy) or 1.0
            self.vx += dx / d * 1400 * dt
            self.vy += dy / d * 1400 * dt
        if not self.grounded:
            self.vz -= 380 * dt
            self.z += self.vz * dt
            if self.z <= 0:
                self.z = 0
                if abs(self.vz) < 60:
                    self.grounded = True
                    self.vz = 0
                else:
                    self.vz = -self.vz * 0.45
        nx = self.x + self.vx * dt
        ny = self.y + self.vy * dt
        if not is_wall(game.room.grid, nx, self.y):
            self.x = nx
        else:
            self.vx = -self.vx * 0.6
        if not is_wall(game.room.grid, self.x, ny):
            self.y = ny
        else:
            self.vy = -self.vy * 0.6
        self.vx *= 0.93
        self.vy *= 0.93
        if self.life <= 0 or dist(self.x, self.y, p.x, p.y) < 18:
            bonus = 1.75 if p.relics.get("gambler") else 1.0
            p.gold += int(round(self.value * (1.0 + p.gold_bonus) * bonus))
            return False
        return True

    def draw(self, surf):
        s = 5 + abs(math.sin(self.spin)) * 3
        w = int(s)
        h = 7
        y_off = -int(self.z)
        pygame.draw.ellipse(surf, C_GOLD, (int(self.x - w), int(self.y - h + y_off), w * 2, h * 2))
        pygame.draw.ellipse(surf, (255, 255, 200), (int(self.x - w), int(self.y - h + y_off), w * 2, h * 2), 1)

class Potion:
    def __init__(self, x, y, kind):
        self.x = x
        self.y = y
        self.kind = kind
        self.vx = random.uniform(-90, 90)
        self.life = 60.0
        self.phase = random.uniform(0, TAU)
        self.picked = False
        self.z = 20.0
        self.vz = random.uniform(80, 140)
        self.grounded = False
        self.base_y = y

    def update(self, dt, game):
        if self.picked:
            return False
        self.life -= dt
        self.phase += dt * 3
        p = game.player
        if dist(self.x, self.base_y, p.x, p.y) < 40:
            if self.kind == "health":
                if p.potions["health"] < p.potion_max:
                    p.potions["health"] += 1
                    p.picked_text = "+血瓶"
            else:
                if p.potions["mana"] < p.potion_max:
                    p.potions["mana"] += 1
                    p.picked_text = "+蓝瓶"
            self.picked = True
            game.audio.play("potion_use")
            game.burst(self.x, self.base_y, (255, 100, 100) if self.kind == "health" else (100, 150, 255), 8)
            return False
        if not self.grounded:
            self.vz -= 380 * dt
            self.z += self.vz * dt
            self.x += self.vx * dt
            if is_wall(game.room.grid, self.x, self.base_y):
                self.x -= self.vx * dt
                self.vx = -self.vx * 0.5
            if self.z <= 0:
                self.z = 0
                if abs(self.vz) < 60:
                    self.grounded = True
                    self.vz = 0
                else:
                    self.vz = -self.vz * 0.45
        else:
            self.z = 0
        return self.life > 0

    def draw(self, surf):
        x = int(self.x)
        y = int(self.base_y - self.z)
        shadow_a = max(30, 100 - int(self.z * 3))
        shadow_s = max(10, 18 - int(self.z * 0.4))
        shadow = pygame.Surface((shadow_s, shadow_s // 2), pygame.SRCALPHA)
        pygame.draw.ellipse(shadow, (0, 0, 0, shadow_a), (0, 0, shadow_s, shadow_s // 2))
        surf.blit(shadow, (x - shadow_s // 2, int(self.base_y) + 6))
        pulse = 0.7 + 0.3 * math.sin(self.phase)
        if self.kind == "health":
            col, dc, lq = (255, 100, 100), (200, 50, 50), (255, 180, 180)
        else:
            col, dc, lq = (100, 150, 255), (50, 100, 200), (180, 210, 255)
        glow = get_glow_img(col, 24)
        glow.set_alpha(int(60 * pulse))
        surf.blit(glow, (x - 24, y - 24))
        pygame.draw.rect(surf, dc, (x - 7, y - 5, 14, 16), border_radius=3)
        pygame.draw.rect(surf, col, (x - 6, y - 4, 12, 14), border_radius=3)
        pygame.draw.rect(surf, (120, 80, 60), (x - 4, y - 10, 8, 6))
        pygame.draw.ellipse(surf, lq, (x - 5, y - 2, 10, 10))

class Gem:
    def __init__(self, x, y, kind):
        self.x = x
        self.y = y
        self.kind = kind
        self.color = GEM_CONFIG[kind]["color"]
        self.vx = random.uniform(-120, 120)
        self.vy = random.uniform(-220, -120)
        self.life = 60.0
        self.spin = random.uniform(0, TAU)

    def update(self, dt, game):
        self.life -= dt
        self.spin += dt * 3
        self.vy += 200 * dt
        nx = self.x + self.vx * dt
        ny = self.y + self.vy * dt
        if not is_wall(game.room.grid, nx, self.y):
            self.x = nx
        else:
            self.vx = -self.vx * 0.6
        if not is_wall(game.room.grid, self.x, ny):
            self.y = ny
        else:
            self.vy = -self.vy * 0.6
        p = game.player
        if dist(self.x, self.y, p.x, p.y) < 28:
            cfg = GEM_CONFIG[self.kind]
            if cfg["apply"] == "hp":
                p.max_hp += 8
                p.hp += 8
            elif cfg["apply"] == "mp":
                p.max_mp += 5
                p.mp += 5
            elif cfg["apply"] == "dmg":
                p.bonus_dmg += 1
            elif cfg["apply"] == "crit":
                p.crit_bonus = min(0.55, p.crit_bonus + 0.02)
            game.flash_msg("★ %s：%s" % (cfg["name"], cfg["desc"]))
            p.gems_collected += 1
            return False
        return self.life > 0

    def draw(self, surf):
        x = int(self.x)
        y = int(self.y)
        pulse = 0.7 + 0.3 * math.sin(self.spin)
        glow = get_glow_img(self.color, 28)
        glow.set_alpha(int(80 * pulse))
        surf.blit(glow, (x - 28, y - 28))
        pts = [(x, y - 10), (x + 8, y), (x, y + 10), (x - 8, y)]
        pygame.draw.polygon(surf, self.color, pts)
        pygame.draw.polygon(surf, (255, 255, 255), pts, 1)

class BossDrop:
    def __init__(self, x, y, kind, name, desc, color, stat, val):
        self.x = x
        self.y = y
        self.kind = kind
        self.name = name
        self.desc = desc
        self.color = color
        self.stat = stat
        self.val = val
        self.life = 300.0
        self.phase = random.uniform(0, TAU)
        self.picked = False

    def update(self, dt, game):
        if self.picked:
            return False
        self.life -= dt
        self.phase += dt * 3
        p = game.player
        if dist(self.x, self.y, p.x, p.y) < 32:
            if self.stat == "atk":
                p.bonus_dmg += self.val
            elif self.stat == "hp":
                p.max_hp += self.val
                p.hp += self.val
            elif self.stat == "mp":
                p.max_mp += self.val
                p.mp += self.val
            elif self.stat == "crit":
                p.crit_bonus = min(0.55, p.crit_bonus + self.val)
            elif self.stat == "leech":
                p.lifesteal = min(0.15, p.lifesteal + self.val)
            self.picked = True
            game.flash_msg("★ 拾取 %s：%s" % (self.name, self.desc))
            game.audio.play("item_rare")
            game.burst(self.x, self.y, self.color, 20)
            return False
        return self.life > 0

    def draw(self, surf):
        x = int(self.x)
        y = int(self.y)
        pulse = 0.6 + 0.4 * math.sin(self.phase)
        glow = get_glow_img(self.color, 40)
        glow.set_alpha(int(100 * pulse))
        surf.blit(glow, (x - 40, y - 40))
        pts = [(x, y - 15), (x + 12, y), (x, y + 15), (x - 12, y)]
        pygame.draw.polygon(surf, self.color, pts)
        pygame.draw.polygon(surf, (255, 255, 255), pts, 2)
        pygame.draw.circle(surf, lighten(self.color, 0.5), (x - 3, y - 4), 3)

# 修改 2：所有传送门同色（包括真/假）
PORTAL_COLOR_BASE = (140, 200, 255)

class Portal:
    __slots__ = ("x", "y", "r", "t")

    def __init__(self, x, y):
        self.x = x
        self.y = y
        self.r = 26
        self.t = 0.0

    def update(self, dt):
        self.t += dt

    def draw(self, surf):
        puls = 0.85 + 0.15 * math.sin(self.t * 5.0)
        for i in range(4):
            rr = int((self.r - i * 6) * puls)
            if rr <= 2:
                continue
            col = lighten(PORTAL_COLOR_BASE, i * 0.08)
            pygame.draw.circle(surf, col, (int(self.x), int(self.y)), rr, 3)
        pygame.draw.circle(surf, (200, 245, 255), (int(self.x), int(self.y)), max(1, int(self.r * 0.45 * puls)))

# ============================================================
# 11. 物品与环境
# ============================================================
class Chest:
    def __init__(self, x, y, is_trap=None):
        self.x = x
        self.y = y
        self.opened = False
        self.t = 0.0
        self.is_trap = random.random() < 0.25 if is_trap is None else is_trap

    def update(self, dt):
        self.t += dt

    def draw(self, surf):
        px, py = int(self.x), int(self.y)
        bob = math.sin(self.t * 2) * 1.5
        py += int(bob)
        pygame.draw.ellipse(surf, (20, 16, 28), (px - 20, py + 12, 40, 14))
        if not self.opened:
            pulse = 0.6 + 0.4 * math.sin(self.t * 4)
            glow = get_glow_img((255, 215, 100), 45)
            glow.set_alpha(int(60 * pulse))
            surf.blit(glow, (px - 45, py - 45))
        body = (160, 110, 60) if not self.opened else (90, 70, 50)
        lid = (200, 150, 80) if not self.opened else (120, 90, 60)
        pygame.draw.rect(surf, body, (px - 18, py - 8, 36, 26))
        pygame.draw.rect(surf, (80, 50, 30), (px - 18, py - 8, 36, 26), 2)
        pygame.draw.rect(surf, lid, (px - 20, py - 18, 40, 12))
        pygame.draw.rect(surf, (80, 50, 30), (px - 20, py - 18, 40, 12), 2)
        pygame.draw.circle(surf, (255, 215, 100) if not self.opened else (100, 90, 70), (px, py - 8), 4)

class SpikeTrap:
    def __init__(self, x, y):
        self.x = x
        self.y = y
        self.cd = random.uniform(0, 1.2)
        self.active = False
        self.t = 0.0
        self.tick = 0.0

    def update(self, dt, game):
        self.t += dt
        self.tick = max(0, self.tick - dt)
        self.cd -= dt
        if self.cd <= 0:
            self.active = True
            p = game.player
            if p.alive and dist(p.x, p.y, self.x, self.y) < 22:
                p.hurt(18, game, self.x, self.y)
            for e in game.room.enemies:
                if not e.dead and dist(e.x, e.y, self.x, self.y) < 22:
                    e.hurt(20, game, self.x, self.y, 60.0)
            self.cd = 1.2
            self.tick = 0.35

    def draw(self, surf):
        cx, cy = int(self.x), int(self.y)
        base = (60, 60, 70) if not self.active else (200, 60, 60)
        pygame.draw.circle(surf, (20, 18, 26), (cx, cy), 20)
        pygame.draw.circle(surf, base, (cx, cy), 18, 2)
        for i in range(4):
            a = i * (TAU / 4)
            px = cx + math.cos(a) * 10
            py = cy + math.sin(a) * 10
            h = 8 if self.active else 3
            pygame.draw.polygon(surf, (200, 200, 210), [(px - 3, py + 3), (px + 3, py + 3), (px, py - h)])

class SlowTrap:
    def __init__(self, x, y):
        self.x = x
        self.y = y
        self.r = 30
        self.t = random.uniform(0, TAU)

    def update(self, dt, game):
        self.t += dt
        p = game.player
        if dist(p.x, p.y, self.x, self.y) < self.r:
            p.slow_timer = 0.5

    def draw(self, surf):
        pulse = 0.6 + 0.4 * math.sin(self.t * 5)
        cx, cy = int(self.x), int(self.y)
        tmp = pygame.Surface((self.r * 2, self.r * 2), pygame.SRCALPHA)
        pygame.draw.circle(tmp, (120, 220, 255, int(80 * pulse)), (self.r, self.r), self.r)
        surf.blit(tmp, (cx - self.r, cy - self.r))
        pygame.draw.circle(surf, (120, 200, 255), (cx, cy), self.r, 2)
        for i in range(6):
            a = self.t * 2 + i * TAU / 6
            ex = cx + math.cos(a) * (self.r - 6)
            ey = cy + math.sin(a) * (self.r - 6)
            pygame.draw.line(surf, (180, 230, 255), (cx, cy), (int(ex), int(ey)), 1)

class Barrel:
    def __init__(self, x, y):
        self.x = x
        self.y = y
        self.r = 14
        self.hp = 20
        self.dead = False
        self.flash = 0.0

    def hurt(self, dmg, game):
        if self.dead:
            return
        self.hp -= dmg
        self.flash = 0.1
        if self.hp <= 0:
            self.explode(game)

    def explode(self, game):
        self.dead = True
        game.shockwaves.append(Shockwave(self.x, self.y, 100, (255, 180, 80), 0.4))
        game.shake = min(15, game.shake + 5)
        p = game.player
        if p.alive and dist(p.x, p.y, self.x, self.y) < 100:
            p.hurt(22, game, self.x, self.y)
        for e in game.room.enemies:
            if not e.dead and dist(e.x, e.y, self.x, self.y) < 100:
                e.hurt(40, game, self.x, self.y, 200.0)
                e.elements.add("fire", 3.0)
        game.burst(self.x, self.y, (255, 180, 80), 24)
        game.audio.play("explode")

    def update(self, dt):
        self.flash = max(0, self.flash - dt)

    def draw(self, surf):
        cx, cy = int(self.x), int(self.y)
        pygame.draw.ellipse(surf, (20, 16, 28), (cx - 12, cy + 10, 24, 10))
        col = (255, 255, 255) if self.flash > 0 else (150, 100, 60)
        pygame.draw.rect(surf, col, (cx - 11, cy - 12, 22, 26))
        pygame.draw.rect(surf, (90, 60, 40), (cx - 11, cy - 12, 22, 26), 2)

class LavaPool:
    def __init__(self, x, y, r):
        self.x = x
        self.y = y
        self.r = r
        self.t = random.uniform(0, TAU)
        self.player_tick = 0.0
        self.enemy_tick = 0.0

    def update(self, dt, game):
        self.t += dt
        p = game.player
        if p.alive and dist(p.x, p.y, self.x, self.y) < self.r:
            self.player_tick -= dt
            if self.player_tick <= 0:
                self.player_tick = 0.5
                p.hurt(7.5, game, self.x, self.y, bypass_iframe=True, dot=True)
                game.add_damage_text(p.x, p.y - 24, "-7.5", False, (255, 120, 50), 13)
        else:
            self.player_tick = 0.0
        self.enemy_tick -= dt
        if self.enemy_tick <= 0:
            self.enemy_tick = 0.5
            for e in game.room.enemies:
                if not e.dead and dist(e.x, e.y, self.x, self.y) < self.r:
                    e.hurt(5, game, self.x, self.y, 0)

    def draw(self, surf):
        pulse = 0.7 + 0.3 * math.sin(self.t * 3)
        for i in range(3, 0, -1):
            r = int(self.r * (i / 3))
            col = (int(255 * pulse), int(80 * pulse), int(20 * pulse))
            tmp = pygame.Surface((r * 2, r * 2), pygame.SRCALPHA)
            pygame.draw.circle(tmp, (col[0], col[1], col[2], int(120 * (i / 3))), (r, r), r)
            surf.blit(tmp, (int(self.x - r), int(self.y - r)))
        pygame.draw.circle(surf, (255, 180, 80), (int(self.x), int(self.y)), 3)

class ElementAltar:
    def __init__(self, x, y, element):
        self.x = x
        self.y = y
        self.element = element
        self.t = random.uniform(0, TAU)
        self.used = False
        self.color = ELEMENTS[element]["color"]
        self.glow = ELEMENTS[element]["glow"]

    def update(self, dt):
        self.t += dt

    def draw(self, surf):
        cx, cy = int(self.x), int(self.y)
        bob = math.sin(self.t * 2) * 3
        if not self.used:
            pulse = 0.5 + 0.5 * math.sin(self.t * 3)
            glow = get_glow_img(self.glow, 60)
            glow.set_alpha(int(80 * pulse))
            surf.blit(glow, (cx - 60, cy - 60 + int(bob)))
        pygame.draw.ellipse(surf, (40, 30, 50), (cx - 30, cy + 15, 60, 16))
        pygame.draw.polygon(surf, (70, 60, 90), [(cx - 25, cy + 15), (cx + 25, cy + 15), (cx + 20, cy - 10), (cx - 20, cy - 10)])
        oy = int(bob)
        pts = [(cx, cy - 45 + oy), (cx + 14, cy - 20 + oy), (cx, cy + 5 + oy), (cx - 14, cy - 20 + oy)]
        pygame.draw.polygon(surf, self.color, pts)
        pygame.draw.polygon(surf, (255, 255, 255), pts, 2)
        draw_text(surf, ELEMENTS[self.element]["name"], 14, self.glow, (cx, cy + 30), center=True, bold=True)

class ArenaCore:
    def __init__(self, x, y):
        self.x = x
        self.y = y
        self.t = 0.0
        self.used = False

    def update(self, dt):
        self.t += dt

    def draw(self, surf):
        cx, cy = int(self.x), int(self.y)
        col = (255, 180, 120) if not self.used else (100, 80, 60)
        pygame.draw.circle(surf, (60, 40, 30), (cx, cy + 8), 24)
        pygame.draw.circle(surf, (100, 70, 50), (cx, cy + 8), 20)
        pulse = 0.6 + 0.4 * math.sin(self.t * 4)
        pygame.draw.circle(surf, col, (cx, cy - 10), int(12 * pulse))

# 假传送门（与真传送门同色，触碰即消失，无惩罚）
class FakePortal:
    def __init__(self, x, y):
        self.x = x
        self.y = y
        self.r = 26
        self.t = random.uniform(0, TAU)
        self.active = True
        self.disappear_t = 0.0

    def update(self, dt):
        self.t += dt
        if not self.active:
            self.disappear_t -= dt

    def draw(self, surf):
        if not self.active and self.disappear_t <= 0:
            return
        alpha = 255 if self.active else int(255 * max(0, self.disappear_t / 0.5))
        puls = 0.85 + 0.15 * math.sin(self.t * 5.0)
        cx, cy = int(self.x), int(self.y)
        tmp = pygame.Surface((self.r * 2, self.r * 2), pygame.SRCALPHA)
        for i in range(4):
            rr = int((self.r - i * 6) * puls)
            if rr <= 2:
                continue
            col = lighten(PORTAL_COLOR_BASE, i * 0.08)
            pygame.draw.circle(tmp, (col[0], col[1], col[2], alpha), (self.r, self.r), rr, 3)
        pygame.draw.circle(tmp, (200, 245, 255, alpha), (self.r, self.r), max(1, int(self.r * 0.45 * puls)))
        surf.blit(tmp, (cx - self.r, cy - self.r))

# ============================================================
# 12. 技能树与天赋
# ============================================================
class SkillTree:
    def __init__(self):
        self.level = {"fire": 0, "nova": 0, "blast": 0, "ult": 0}
        self.points = 0

    def add_points(self, n):
        self.points += n

    def can_upgrade(self, skill):
        if self.points <= 0:
            return False
        return self.level[skill] < 5

    def upgrade(self, skill):
        if not self.can_upgrade(skill):
            return False
        self.level[skill] += 1
        self.points -= 1
        return True

    def has(self, skill, lv):
        return self.level[skill] >= lv

class TalentTree:
    def __init__(self):
        self.talents = {"strength": 0, "agility": 0, "wisdom": 0}
        self.points = 0

    def add_points(self, n):
        self.points += n

    def can_upgrade(self, branch):
        if self.points <= 0:
            return False
        return self.talents[branch] < 10

    def upgrade(self, branch):
        if not self.can_upgrade(branch):
            return False
        self.talents[branch] += 1
        self.points -= 1
        return True

    def active_nodes(self, branch):
        return TALENT_TREES[branch]["nodes"][:self.talents[branch]]

class EquipmentInstance:
    def __init__(self, key):
        self.key = key
        self.enhance = 0

# ============================================================
# 13. 玩家
# ============================================================
class Player:
    def __init__(self, x, y):
        self.x = x
        self.y = y
        self.r = 12
        self.speed = 195.0
        self.max_hp = 100
        self.hp = 100
        self.max_mp = 60
        self.mp = 60.0
        self.mp_regen = 3.0
        self.base_dmg = 8
        self.bonus_dmg = 0
        self.level = 1
        self.xp = 0
        self.xp_next = 80
        self.gold = 25
        self.facing = -math.pi / 2
        self.attack_cd = 0.0
        self.attack_anim = 0.0
        self.attack_anim_max = 0.16
        self.combo = 0
        self.combo_timer = 0.0
        self.iframe = 0.0
        self.flash = 0.0
        self.dash_cd = 0.0
        self.dash_time = 0.0
        self.dash_ang = 0.0
        self.cd = {"fire": 0.0, "nova": 0.0, "blast": 0.0}
        self.ult_cd = 0.0
        self.walk_phase = 0.0
        self.leg_phase = 0.0
        self.alive = True
        self.kills = 0
        self.crit_bonus = 0.0
        self.lifesteal = 0.0
        self.crit_dmg_mult = 0.0
        self.cd_reduction = 0.0
        self.gold_bonus = 0.0
        self.armor = 0.0
        self.perfect_dodge_used = True
        self.attack_held = False
        self.relics = {}
        self.mech_blast = 0
        self.mech_pierce = 0
        self.mech_shock = 0
        self.mech_vamp_kill = 0
        self.mech_frost_retal = 0
        self.mech_armor_growth = 0
        self.mech_thorns_counter = 0
        self.mech_double_cast = 0
        self.mech_last_stand = 0
        self.aura_timer = 0.0
        self.dmg_bonus_timer = 0.0
        self.counter_timer = 0.0
        self.trade_dmg_mul = 1.0
        self.trade_hp_mul = 1.0
        self.skill_dmg_mult = 1.0
        self.max_stamina = 100.0
        self.stamina = 100.0
        self.blocking = False
        self.block_start = 0.0
        self.block_eff = 0.0
        self.block_window = 0.28
        self.block_cd = 0.0
        self.block_stagger = 0.0
        self.block_time = 0.0
        self.block_max_time = 2.5
        self.perfect_used_this_block = False
        self.weapon = "sword"
        self.owned_weapons = {"sword"}
        self.unlocked_skills = set()
        self.weapon_hardlock = 0.0
        self.total_damage = 0
        self.total_heal = 0
        self.total_blocks = 0
        self.speed_penalty = 1.0
        self.slow_timer = 0.0
        self.hit_shake = 0.0
        self.ult_cdr = 0.0
        self.blast_bonus = 0.0
        self.element_affinity = 0.0
        self.gems_collected = 0
        self.elements = ElementState()
        self.element_affinity_type = None
        self.potions = {"health": 0, "mana": 0}
        self.potion_max = 5
        self.afterimages = []
        self.afterimage_timer = 0.0
        self.hurt_shake = 0.0
        self.potion_regen_hp = 0.0
        self.potion_regen_mp = 0.0
        self.potion_hp_rate = 0.0
        self.potion_mp_rate = 0.0
        self.health_potion_cd = 0.0
        self.mana_potion_cd = 0.0
        self.health_potion_cd_max = 8.0
        self.mana_potion_cd_max = 8.0
        self.cloak_flying = False
        self.cloak_invuln = 0.0
        self.hair_sway = 0.0
        self.blink_timer = random.uniform(2.0, 5.0)
        self.blink_state = 0.0
        self.hp_regen_pct = 0.0
        self.armor_growth_dmg = 0

        self.equipment = {}
        self.equip_cd = {}
        self.mount = None
        self.mount_hp_bonus = 0
        self.owned_mounts = set()
        self.mount_cd = 0.0
        self.mount_skill_cd = 0.0
        self.mount_default = None
        self.mount_dash_active = False
        self.mount_dash_timer = 0.0
        self.mount_dash_element = None
        self.picked_text = ""
        self.picked_t = 0.0

        self.curses = []
        self.weakness_mult = 1.0
        self.max_hp_mult = 1.0
        self.max_mp_mult = 1.0
        self.talismans = 0
        self.skill_tree = SkillTree()
        self.talent_tree = TalentTree()
        self.skill_damage_up = 0.0
        self.elem_dmg_bonus = 0.0
        self.attack_speed_mult = 1.0
        self.dash_cd_mult = 1.0
        self.dash_range_mult = 1.0
        self.armor_pen = 0.0
        self.counter_wind = 0.0

        # 修改 6：技能强化等级
        self.skill_enhance = {"fire": 0, "nova": 0, "blast": 0, "ult": 0}
        # 修改 7：沉默计时
        self.silence_timer = 0.0

    @property
    def dmg(self):
        return self.base_dmg + self.bonus_dmg

    @property
    def weapon_data(self):
        return WEAPONS.get(self.weapon, WEAPONS["sword"])

    def _cap_damage(self, raw):
        return min(raw, self.dmg * 3.5 + 25)

    def total_lifesteal(self):
        return self.lifesteal

    def skill_mult(self, skill):
        lv = self.skill_enhance.get(skill, 0)
        return 1.0 + lv * SKILL_ENHANCE_BONUS

    def use_equipment(self, key, game):
        for slot, eq in self.equipment.items():
            if eq and EQUIPMENT[eq.key]["key"] == key:
                self._activate_equip(eq, game)
                return

    def _activate_equip(self, eq, game):
        info = EQUIPMENT[eq.key]
        if self.equip_cd.get(eq.key, 0) > 0:
            game.flash_msg("%s冷却中" % info["name"])
            return
        if info["skill"] in ("beam", "beam_heal"):
            if self.cloak_flying:
                return
            cand = [e for e in game.room.enemies if not e.dead and not e.is_boss]
            if not cand:
                game.flash_msg("无可秒杀目标")
                return
            self.cloak_flying = True
            self.cloak_invuln = 2.5
            game.cloak_attack = CloakAttack(self.x, self.y, game, info["trail"], info["color"])
            self.equip_cd[eq.key] = info["cd"]
            game.audio.play("clash")
            game.shake = min(15, game.shake + 4)

    def summon_mount(self, game):
        if not self.owned_mounts:
            game.flash_msg("未拥有坐骑（商店购买）")
            return
        if self.mount is not None:
            self._dismiss_mount(game)
            return
        if self.mount_cd > 0:
            game.flash_msg("召唤冷却 %.1fs" % self.mount_cd)
            return
        if self.mount_default and self.mount_default in self.owned_mounts:
            mk = self.mount_default
        else:
            mk = random.choice(list(self.owned_mounts))
        self.mount = mk
        self.mount_cd = 3.0
        info = MOUNTS[mk]
        self.mount_hp_bonus = info["hp_bonus"]
        self.max_hp += self.mount_hp_bonus
        self.hp += self.mount_hp_bonus
        game.flash_msg("召唤%s！" % info["name"])
        game.audio.play("mount")
        game.burst(self.x, self.y, info["color"], 25)

    def _dismiss_mount(self, game):
        if self.mount_hp_bonus > 0:
            self.max_hp = max(20, self.max_hp - self.mount_hp_bonus)
            self.hp = min(self.hp, self.max_hp)
            self.mount_hp_bonus = 0
        self.mount = None
        game.flash_msg("已解除坐骑")

    def mount_skill(self, game):
        if self.mount is None:
            return
        if self.mount_skill_cd > 0:
            game.flash_msg("坐骑技能冷却中")
            return
        info = MOUNTS[self.mount]
        ang = math.atan2(game.mouse_y - self.y, game.mouse_x - self.x)
        self.dash_time = 0.45
        self.dash_ang = ang
        self.iframe = max(self.iframe, 0.45)
        self.mount_dash_active = True
        self.mount_dash_timer = 0.45
        self.mount_dash_element = info["element"]
        game.audio.play("dash")
        game.shake = min(15, game.shake + 8)
        self.mount_skill_cd = info["cd"]

    def start_attack_hold(self):
        if not self.alive or self.dash_time > 0:
            return
        if self.weapon_hardlock > 0:
            return
        self.attack_held = True

    def end_attack_hold(self, game):
        self.attack_held = False

    def start_block(self):
        if not self.alive or self.block_stagger > 0 or self.block_cd > 0:
            return
        if self.stamina < 5 or self.dash_time > 0:
            return
        self.blocking = True
        self.block_start = 0.0
        self.block_time = 0.0
        self.perfect_used_this_block = False

    def stop_block(self):
        self.blocking = False
        self.block_start = 0.0
        self.block_time = 0.0

    def _roll_element(self):
        if self.weapon_data["element"]:
            return self.weapon_data["element"]
        if self.element_affinity_type:
            return self.element_affinity_type
        if self.element_affinity > 0 and random.random() < self.element_affinity:
            return random.choice(["fire", "ice", "shock", "dark"])
        return None

    def attack(self, game):
        if self.attack_cd > 0 or self.dash_time > 0 or not self.alive:
            return
        if self.weapon_hardlock > 0:
            return
        w = self.weapon_data
        if self.combo >= 4:
            self.combo = 1
        else:
            self.combo += 1
        self.combo_timer = 0.72
        spd_mult = w["spd_mul"] * self.attack_speed_mult
        if self.combo == 4:
            self.attack_cd = 0.65 / spd_mult
            reach = 110 * w["reach_mul"]
            arc = math.pi * 0.95
            mul = 2.20 * w["dmg_mul"]
        elif self.combo == 3:
            self.attack_cd = 0.48 / spd_mult
            reach = 86 * w["reach_mul"]
            arc = math.pi * 0.72
            mul = 1.30 * w["dmg_mul"]
        elif self.combo == 2:
            self.attack_cd = 0.30 / spd_mult
            reach = 68 * w["reach_mul"]
            arc = math.pi * 0.46
            mul = 0.95 * w["dmg_mul"]
        else:
            self.attack_cd = 0.28 / spd_mult
            reach = 62 * w["reach_mul"]
            arc = math.pi * 0.40
            mul = 0.85 * w["dmg_mul"]
        self.attack_anim = 0.16
        self.attack_anim_max = 0.16
        element = self._roll_element()
        game.slashes.append(Slash(self.x, self.y, self.facing, reach, arc, self.combo, element))
        game.audio.play("swing")

        if w["charge"] == "magic":
            dmg = self.dmg * mul * 1.5
            for i in range(3):
                a = self.facing + (i - 1) * 0.2
                proj = Projectile(
                    self.x + math.cos(a) * 25, self.y + math.sin(a) * 25,
                    math.cos(a) * 600, math.sin(a) * 600,
                    dmg, True, (200, 160, 255), 10, 1.5, True, element="fire",
                )
                proj.aoe_bonus = 1.5
                game.projectiles.append(proj)

        if self.relics.get("echo") and self.combo == 3:
            game.shockwaves.append(Shockwave(
                self.x + math.cos(self.facing) * 30,
                self.y + math.sin(self.facing) * 30,
                reach * 1.2, (255, 220, 120), 0.35,
            ))

        if self.combo == 4:
            game.shockwaves.append(Shockwave(self.x, self.y, reach * 1.1, (255, 100, 100), 0.5))
            game.shake = min(20, game.shake + 12)

        crit_base = self.crit_bonus + w["crit_bonus"]
        if self.combo == 4:
            crit_base += 0.5
        dmg_sum = 0
        last_stand = 1.0
        if self.mech_last_stand > 0 and self.hp < self.max_hp * 0.3:
            last_stand = 1.5
        for e in game.room.enemies:
            if e.dead:
                continue
            d = dist(self.x, self.y, e.x, e.y)
            if d > reach + e.r:
                continue
            a = math.atan2(e.y - self.y, e.x - self.x)
            if abs(ang_diff(a, self.facing)) > arc / 2 + 0.18:
                continue
            dmg = self.dmg * mul * random.uniform(0.92, 1.08) * self.trade_dmg_mul * last_stand
            if self.dmg_bonus_timer > 0:
                dmg *= 1.3
            base_crit = (0.35 if self.combo == 4 else (0.20 if self.combo == 3 else 0.08)) + crit_base
            crit = random.random() < min(0.9, base_crit) or self.counter_timer > 0
            if crit:
                dmg *= (1.5 + self.crit_dmg_mult)
            if self.relics.get("bloodthirst") and random.random() < 0.15:
                dmg *= 1.5
                crit = True
            if self.relics.get("execute") and e.hp < e.max_hp * 0.2:
                dmg *= 2.0
            dmg = self._cap_damage(dmg)
            knock = 350 if self.combo == 4 else (190 if self.combo == 3 else 95)
            e.hurt(dmg, game, self.x, self.y, knock)
            if element:
                e.elements.add(element, 2.5)
            if self.relics.get("frostbite") and random.random() < 0.2:
                e.elements.add("ice", 1.0)
            if self.mech_shock > 0 and random.random() < 0.1:
                e.elements.add("shock", 1.5)
            game.add_damage_text(e.x, e.y - e.r - 10, int(dmg), crit, (255, 220, 90) if crit else (255, 255, 255))
            dmg_sum += dmg
            self.total_damage += dmg
            if crit and self.relics.get("vampire_teeth"):
                heal = int(dmg * 0.03)
                if heal > 0:
                    self.hp = min(self.max_hp, self.hp + heal)
                    self.total_heal += heal
                    game.add_damage_text(self.x, self.y - 40, "+%d" % heal, False, (130, 255, 160), 12)
            if self.relics.get("chain") and random.random() < 0.2:
                others = [o for o in game.room.enemies if not o.dead and o is not e]
                if others:
                    t = random.choice(others)
                    t.hurt(dmg * 0.4, game, e.x, e.y, 60.0)
                    t.elements.add("shock", 1.5)
            if self.mech_blast > 0:
                game.shockwaves.append(Shockwave(e.x, e.y, 45, (255, 160, 60), 0.25))
                for o in game.room.enemies:
                    if o.dead or o is e:
                        continue
                    if dist(o.x, o.y, e.x, e.y) < 45:
                        o.hurt(dmg * 0.3, game, e.x, e.y, 40.0)
                # 攻击 Boss 回血球
        for orb in game.boss_orbs:
            if orb.dead:
                continue
            d = dist(self.x, self.y, orb.x, orb.y)
            if d > reach + orb.r:
                continue
            a = math.atan2(orb.y - self.y, orb.x - self.x)
            if abs(ang_diff(a, self.facing)) > arc / 2 + 0.18:
                continue
            orb.hurt(self.dmg * mul, game)
            game.add_damage_text(orb.x, orb.y - 20, int(self.dmg * mul), False, (255, 100, 100))
        for orb in game.boss_orbs:
            if orb.dead:
                continue
            if dist(self.x, self.y, orb.x, orb.y) > reach + orb.r:
                continue
            a_orb = math.atan2(orb.y - self.y, orb.x - self.x)
            if abs(ang_diff(a_orb, self.facing)) > arc / 2 + 0.18:
                continue
            orb.hurt(self.dmg * mul, game)
            game.add_damage_text(orb.x, orb.y - 20, int(self.dmg * mul), False, (255, 100, 100))    
        if self.total_lifesteal() > 0 and dmg_sum > 0:
            heal = int(dmg_sum * self.total_lifesteal())
            self.hp = min(self.max_hp, self.hp + heal)
            self.total_heal += heal

    def dash(self, game):
        if self.dash_cd > 0 or self.dash_time > 0 or not self.alive:
            return
        base_cd = 1.7 * (0.75 if self.relics.get("swift") else 1.0)
        self.dash_cd = base_cd * self.dash_cd_mult
        self.dash_time = 0.16
        self.perfect_dodge_used = False
        k = game.keys
        mx = my = 0
        if pygame.K_a in k or pygame.K_LEFT in k:
            mx -= 1
        if pygame.K_d in k or pygame.K_RIGHT in k:
            mx += 1
        if pygame.K_w in k or pygame.K_UP in k:
            my -= 1
        if pygame.K_s in k or pygame.K_DOWN in k:
            my += 1
        self.dash_ang = math.atan2(my, mx) if (mx or my) else self.facing
        self.iframe = max(self.iframe, 0.30)
        if self.relics.get("shadow_step"):
            self.dmg_bonus_timer = 0.7
        game.burst(self.x, self.y, (140, 210, 255), 10)
        game.audio.play("dash")

    def _check_silence(self, game):
        if self.silence_timer > 0:
            game.flash_msg("沉默中！无法施法（%.1fs）" % self.silence_timer)
            return True
        return False

    def cast(self, name, game):
        if not self.alive:
            return
        if name not in self.unlocked_skills:
            game.flash_msg("[%s] 需 Lv%d" % (SKILL_INFO[name]["name"], SKILL_UNLOCK[name]))
            return
        if getattr(game.room, "no_skills", False):
            game.flash_msg("试炼房：禁用技能！")
            return
        if self._check_silence(game):
            return
        costs = {"fire": 15, "nova": 25, "blast": 25}
        cds = {"fire": 1.4, "nova": 6.0, "blast": 6.0}
        if self.cd[name] > 0:
            return
        if self.mp < costs[name]:
            game.flash_msg("魔法值不足！")
            return
        self.mp -= costs[name]
        self.cd[name] = cds[name] * (1 - self.cd_reduction)
        sdm = (self.skill_dmg_mult + self.skill_damage_up) * self.skill_mult(name)
        if self.relics.get("void_pact"):
            sdm *= 1.2
        if self.relics.get("arcane_surge") and random.random() < 0.2:
            self.mp = min(self.max_mp, self.mp + costs[name])
        double = (self.mech_double_cast > 0 and random.random() < 0.1)
        repeat = 2 if double else 1

        if name == "fire":
            fire_count = 1
            if self.skill_tree.has("fire", 1):
                fire_count += 1
            if double:
                fire_count += 1
            for r in range(repeat):
                for _ in range(fire_count):
                    a = self.facing + (random.uniform(-0.1, 0.1) if double else 0)
                    base_dmg = (self.dmg * 3.5 + 20) * (1.2 if self.relics.get("arcanist") else 1.0) * sdm
                    dmg = base_dmg * (1.0 + self.level * 0.05)
                    proj = Projectile(
                        self.x + math.cos(a) * 20, self.y + math.sin(a) * 20,
                        math.cos(a) * 520, math.sin(a) * 520,
                        dmg, True, (255, 140, 50), 14, 2.0, True, element="fire",
                    )
                    proj.pierce = self.mech_pierce
                    proj.aoe_bonus = 1.4
                    if self.skill_tree.has("fire", 2):
                        proj.aoe_bonus = 1.9
                    if self.skill_tree.has("fire", 3):
                        proj.leave_fire = True
                    if self.skill_tree.has("fire", 4):
                        proj.shrapnel = True
                    game.projectiles.append(proj)
            game.shake = min(15, game.shake + 4)
            game.audio.play("fire")
            if self.skill_tree.has("fire", 5):
                for i in range(3):
                    a = self.facing + random.uniform(-0.5, 0.5)
                    r = random.uniform(60, 200)
                    tx = self.x + math.cos(a) * r
                    ty = self.y + math.sin(a) * r
                    game.shockwaves.append(Shockwave(tx, ty, 100, (255, 100, 30), 0.5))
                    for e in game.room.enemies:
                        if not e.dead and dist(e.x, e.y, tx, ty) < 100:
                            e.hurt(self.dmg * 4 * sdm, game, tx, ty, 200)
                            e.elements.add("fire", 3.0)

        elif name == "nova":
            r_nova = 320
            if self.skill_tree.has("nova", 1):
                r_nova *= 1.4
            for r in range(repeat):
                game.shockwaves.append(Shockwave(self.x, self.y, r_nova, (120, 205, 255), 0.65))
                game.shake = min(15, game.shake + 5)
                for e in game.room.enemies:
                    if e.dead:
                        continue
                    if dist(self.x, self.y, e.x, e.y) < r_nova:
                        e.hurt(self.dmg * 1.1 * sdm, game, self.x, self.y, 140.0)
                        ice_dur = 1.2
                        if self.skill_tree.has("nova", 2):
                            ice_dur *= 2.0
                        e.elements.add("ice", ice_dur)
                        if self.skill_tree.has("nova", 3) and getattr(e, "hp", 0) <= 0:
                            game.burst(e.x, e.y, (180, 220, 255), 10)
                for orb in game.boss_orbs:
                    if orb.dead:
                        continue
                    if dist(self.x, self.y, orb.x, orb.y) < r_nova:
                        orb.hurt(self.dmg * 1.1 * sdm, game)                
            removed = 0
            for pr in game.projectiles:
                if not pr.friendly and dist(pr.x, pr.y, self.x, self.y) < r_nova:
                    pr.dead = True
                    removed += 1
            if removed > 0:
                game.flash_msg("冰霜消融 %d 个弹幕！" % removed)
            if self.skill_tree.has("nova", 4):
                self.iframe = max(self.iframe, 0.8)
                game.flash_msg("霜盾护体！")
            game.burst(self.x, self.y, (150, 220, 255), 34)
            game.audio.play("ice")

        elif name == "blast":
            r_blast = 340
            if self.skill_tree.has("blast", 1):
                r_blast *= 1.4
            for r in range(repeat):
                game.shake = min(15, game.shake + 6)
                game.shockwaves.append(Shockwave(self.x, self.y, r_blast, (255, 240, 180), 0.55))
                dmg_mul = 1.5 * (1.0 + self.blast_bonus) * sdm
                for e in game.room.enemies:
                    if e.dead:
                        continue
                    if dist(self.x, self.y, e.x, e.y) < r_blast:
                        dmg = self.dmg * dmg_mul
                        e.hurt(dmg, game, self.x, self.y, 400.0)
                        e.fear_timer = max(e.fear_timer, 3.0)
                        e.fear_dmg_mult = 0.5
                        if self.skill_tree.has("blast", 3):
                            e.elements.add("shock", 1.5)
                        self.total_damage += dmg
                        game.add_damage_text(e.x, e.y - e.r - 20, "恐惧!", False, (200, 180, 255), 14)
                for orb in game.boss_orbs:
                    if orb.dead:
                        continue
                    if dist(self.x, self.y, orb.x, orb.y) < r_blast:
                        orb.hurt(self.dmg * dmg_mul, game)        
            if self.skill_tree.has("blast", 2):
                for e in game.room.enemies:
                    if not e.dead and dist(self.x, self.y, e.x, e.y) < r_blast * 1.2:
                        ang = math.atan2(e.y - self.y, e.x - self.x)
                        safe_displace(e, math.cos(ang) * 80, math.sin(ang) * 80, game.room.grid)
            if self.skill_tree.has("blast", 4):
                game.fire_areas.append(ElementArea(self.x, self.y, 130, 4.0, self.dmg * 0.5, "fire"))
            game.audio.play("blast")
            if self.skill_tree.has("blast", 5):
                game.shake = min(20, game.shake + 15)
                for e in game.room.enemies:
                    if not e.dead:
                        e.hurt(self.dmg * 2.0 * sdm, game, self.x, self.y, 500.0)
                        e.elements.add("shock", 2.0)
                        e.fear_timer = max(e.fear_timer, 3.0)
                        e.fear_dmg_mult = 0.5

    def ult(self, game):
        if not self.alive:
            return
        if "ult" not in self.unlocked_skills:
            game.flash_msg("[闪电风暴] 需 Lv%d" % SKILL_UNLOCK["ult"])
            return
        if self._check_silence(game):
            return
        if self.ult_cd > 0:
            game.flash_msg("大招冷却中！")
            return
        if self.mp < 40:
            game.flash_msg("魔法值不足！")
            return
        self.mp -= 40
        ult_cdr = self.ult_cdr
        if self.relics.get("thunder_lord"):
            ult_cdr = min(0.85, ult_cdr + 0.25)
        self.ult_cd = 25.0 * (1 - ult_cdr)
        game.shake = min(20, game.shake + 15)
        game.flash_screen = 0.4
        game.flash_msg("⚡ 闪电风暴！")
        game.audio.play("lightning")
        center_ang = self.facing
        arc = math.pi / 2
        n_bolts = 8
        if self.skill_tree.has("ult", 1):
            n_bolts = int(n_bolts * 1.5)
        sdm = (self.skill_dmg_mult + self.skill_damage_up) * self.skill_mult("ult")
        if self.relics.get("void_pact"):
            sdm *= 1.2
        for i in range(n_bolts):
            a = center_ang - arc / 2 + arc * i / max(1, n_bolts - 1)
            r = random.uniform(80, 320)
            if self.skill_tree.has("ult", 4):
                r *= 1.5
            tx = self.x + math.cos(a) * r
            ty = self.y + math.sin(a) * r
            game.lightnings.append(LightningBolt(tx, ty))
            for e in game.room.enemies:
                if e.dead:
                    continue
                if dist(tx, ty, e.x, e.y) < 60:
                    dmg = self.dmg * 3.0 * sdm
                    e.hurt(dmg, game, tx, ty, 100.0)
                    e.elements.add("shock", 2.5)
                    if self.skill_tree.has("ult", 2):
                        e.elements.add("shock", 3.5)
                    self.total_damage += dmg
                    if self.skill_tree.has("ult", 3):
                        chain_targets = [o for o in game.room.enemies if not o.dead and o is not e and dist(o.x, o.y, e.x, e.y) < 150]
                        for ct in chain_targets[:2]:
                            game.lightnings.append(LightningBolt(ct.x, ct.y))
                            ct.hurt(dmg * 0.5, game, e.x, e.y, 50)
                            ct.elements.add("shock", 2.0)
        game.shockwaves.append(Shockwave(self.x, self.y, 350, (150, 200, 255), 0.6))

    def use_potion(self, kind, game):
        if kind == "health":
            if game.room.kind == "mine" and not game.room.mine_grace:
                game.flash_msg("矿山侵蚀中，无法使用血瓶！")
                return
            if self.health_potion_cd > 0:
                game.flash_msg("血瓶冷却 %.1fs" % self.health_potion_cd)
                return
            if self.potions["health"] <= 0:
                game.flash_msg("没有血瓶")
                return
            if self.potion_regen_hp > 0:
                game.flash_msg("恢复中...")
                return
            if self.hp >= self.max_hp:
                game.flash_msg("生命已满")
                return
            self.potions["health"] -= 1
            self.potion_regen_hp = self.max_hp * 0.35
            self.potion_hp_rate = self.potion_regen_hp / 5.0
            self.health_potion_cd = self.health_potion_cd_max
            game.flash_msg("血瓶 · 5秒恢复35%")
            game.audio.play("potion_use")
        elif kind == "mana":
            if self.mana_potion_cd > 0:
                game.flash_msg("蓝瓶冷却 %.1fs" % self.mana_potion_cd)
                return
            if self.potions["mana"] <= 0:
                game.flash_msg("没有蓝瓶")
                return
            if self.potion_regen_mp > 0:
                game.flash_msg("恢复中...")
                return
            if self.mp >= self.max_mp:
                game.flash_msg("魔法已满")
                return
            self.potions["mana"] -= 1
            self.potion_regen_mp = self.max_mp * 0.4
            self.potion_mp_rate = self.potion_regen_mp / 5.0
            self.mana_potion_cd = self.mana_potion_cd_max
            game.flash_msg("蓝瓶 · 5秒恢复40%")
            game.audio.play("potion_use")

    def hurt(self, dmg, game, src_x=None, src_y=None, bypass_iframe=False, dot=False):
        if not self.alive:
            return
        if self.cloak_flying or self.cloak_invuln > 0:
            return
        if self.dash_time > 0 and not bypass_iframe:
            if not self.perfect_dodge_used:
                self.perfect_dodge_used = True
                self.mp = min(self.max_mp, self.mp + 8)
                game.flash_msg("完美闪避！+8 MP")
                game.burst(self.x, self.y, (150, 220, 255), 15)
            return
        if self.iframe > 0 and not bypass_iframe:
            return
        dmg *= self.elements.damage_mult()
        if self.blocking and src_x is not None and src_y is not None and not bypass_iframe:
            ang_to_src = math.atan2(src_y - self.y, src_x - self.x)
            if abs(ang_diff(ang_to_src, self.facing)) < math.pi / 3:
                if self.block_start <= self.block_window and not self.perfect_used_this_block:
                    self.perfect_used_this_block = True
                    self.total_blocks += 1
                    game.flash_msg("完美格挡！")
                    game.shake = min(15, game.shake + 4)
                    self.stamina = min(self.max_stamina, self.stamina + 10)
                    self.counter_timer = 1.5 + self.counter_wind
                    for e in game.room.enemies:
                        if not e.dead and dist(e.x, e.y, src_x, src_y) < e.r + 20:
                            e.elements.add("shock", 0.5)
                    game.shockwaves.append(Shockwave(self.x, self.y, 100, (200, 220, 255), 0.3))
                    game.audio.play("perfect")
                    return
                else:
                    cost = 15 * (1 - self.block_eff)
                    if self.stamina >= cost:
                        self.stamina -= cost
                        dmg *= 0.3
                        if self.mech_thorns_counter > 0:
                            for e in game.room.enemies:
                                if not e.dead and dist(e.x, e.y, src_x, src_y) < 80:
                                    e.hurt(dmg * 2.0, game, self.x, self.y, 100)
                        game.audio.play("shield_block")
                    else:
                        self.blocking = False
                        self.block_stagger = 1.2
                        dmg *= 1.2
        if self.mech_frost_retal > 0 and src_x is not None and random.random() < 0.2:
            for e in game.room.enemies:
                if not e.dead and dist(e.x, e.y, src_x, src_y) < 80:
                    e.elements.add("ice", 1.5)
        dmg_reduction = 1 - min(0.5, self.armor)
        if self.relics.get("iron_will"):
            dmg_reduction *= 0.92
        if self.talismans > 0:
            dmg_reduction *= (1 - TALISMAN_BONUS * self.talismans)
        dmg_reduction *= self.weakness_mult
        dmg *= dmg_reduction
        if self.relics.get("void_pact"):
            dmg *= 1.1
        dmg *= self.trade_hp_mul
        self.hp -= dmg
        if not dot:
            self.iframe = 0.6
            self.flash = 0.28
            self.hit_shake = 0.3
            self.hurt_shake = 0.3
        game.add_damage_text(self.x, self.y - 28, int(dmg), False, (255, 90, 90), 18)
        game.shake = min(15, game.shake + 8)
        game.burst(self.x, self.y, (255, 90, 90), 12)
        game.audio.play("hurt")
        if self.relics.get("thorns"):
            for e in game.room.enemies:
                if not e.dead and dist(self.x, self.y, e.x, e.y) < 60:
                    e.hurt(dmg * 0.4, game, self.x, self.y, 40.0)
        if self.mech_armor_growth > 0:
            self.armor_growth_dmg += dmg
            while self.armor_growth_dmg >= 50:
                self.armor_growth_dmg -= 50
                self.armor = min(0.5, self.armor + 0.01)
        if self.hp <= 0 and self.relics.get("phoenix"):
            del self.relics["phoenix"]
            self.hp = int(self.max_hp * 0.25)
            self.iframe = 1.5
            game.flash_msg("不死鸟复活！")
            return
        if self.hp <= 0:
            self.hp = 0
            self.alive = False
            game.on_player_death()

    def gain_xp(self, amount, game):
        self.xp += amount * 0.7
        while self.xp >= self.xp_next:
            self.xp -= self.xp_next
            self.level += 1
            self.xp_next = int(self.xp_next * 1.65)
            self.max_hp += 10
            self.hp = min(self.max_hp, self.hp + 25)
            self.max_mp += 5
            self.mp = self.max_mp
            self.base_dmg += 1.5
            game.add_damage_text(self.x, self.y - 46, "LV " + str(self.level), False, (255, 232, 120), 24)
            game.flash_msg("升级！等级 " + str(self.level))
            game.audio.play("level")
            for skill, lv in SKILL_UNLOCK.items():
                if self.level >= lv and skill not in self.unlocked_skills:
                    self.unlocked_skills.add(skill)
                    info = SKILL_INFO[skill]
                    game.flash_msg("★ 解锁 [%s] %s" % (info["key"], info["name"]))
                    game.audio.play("unlock")
            self.skill_tree.add_points(1)
            self.talent_tree.add_points(1)
            game.flash_msg("获得技能点 +1 · 天赋点 +1（按 T 分配）")

    def switch_weapon(self, weapon):
        if weapon not in self.owned_weapons:
            return False
        if weapon == self.weapon:
            return False
        self.weapon = weapon
        self.weapon_hardlock = 0.5
        return True

    def _calc_talent_bonus(self):
        skill_dmg = 0.0
        elem_dmg = 0.0
        atk_spd = 1.0
        dash_cd = 1.0
        dash_range = 1.0
        armor_pen = 0.0
        for node in self.talent_tree.active_nodes("agility"):
            if node["effect"] == "atk_speed":
                atk_spd += node["val"]
            elif node["effect"] == "dash_cdr":
                dash_cd *= (1 - node["val"])
            elif node["effect"] == "dash_range":
                dash_range += node["val"]
        for node in self.talent_tree.active_nodes("wisdom"):
            if node["effect"] == "skill_dmg":
                skill_dmg += node["val"]
            elif node["effect"] == "elem_dmg":
                elem_dmg += node["val"]
        for node in self.talent_tree.active_nodes("strength"):
            if node["effect"] == "armor_pen":
                armor_pen += node["val"]
        return skill_dmg, elem_dmg, atk_spd, dash_cd, dash_range, armor_pen

    def apply_curse(self, curse_type, curse_name, curse_desc, color, game):
        self.curses.append({"name": curse_name, "desc": curse_desc, "color": color, "type": curse_type})
        if curse_type == "max_hp":
            self.max_hp = max(20, int(self.max_hp * 0.9))
            self.hp = min(self.hp, self.max_hp)
        elif curse_type == "max_mp":
            self.max_mp = max(10, int(self.max_mp * 0.95))
            self.mp = min(self.mp, self.max_mp)
        elif curse_type == "weakness":
            self.weakness_mult *= 1.05
        game.flash_msg("⚠ 受到诅咒：%s" % curse_name)
        game.audio.play("curse")

    def remove_curse(self, game):
        if not self.curses:
            game.flash_msg("没有可解除的诅咒")
            return False
        curse = self.curses.pop()
        if curse["type"] == "max_hp":
            self.max_hp = int(self.max_hp / 0.9)
            self.hp = min(self.hp, self.max_hp)
        elif curse["type"] == "max_mp":
            self.max_mp = int(self.max_mp / 0.95)
            self.mp = min(self.mp, self.max_mp)
        elif curse["type"] == "weakness":
            self.weakness_mult /= 1.05
        game.flash_msg("✓ 解除了 [%s]" % curse["name"])
        game.audio.play("curse_break")
        return True

    def update(self, dt, game):
        k = game.keys
        mx = my = 0
        reverse = getattr(game.room, "reverse_controls", False)
        if pygame.K_a in k or pygame.K_LEFT in k:
            mx += 1 if reverse else -1
        if pygame.K_d in k or pygame.K_RIGHT in k:
            mx += -1 if reverse else 1
        if pygame.K_w in k or pygame.K_UP in k:
            my += 1 if reverse else -1
        if pygame.K_s in k or pygame.K_DOWN in k:
            my += -1 if reverse else 1
        if mx or my:
            l = math.hypot(mx, my)
            mx /= l
            my /= l
            self.walk_phase += dt * 10
            self.leg_phase += dt * 14
        else:
            self.walk_phase *= 0.9
            self.leg_phase *= 0.9
        self.hair_sway = math.sin(game.t * 2.5) * 1.5
        self.facing = math.atan2(game.mouse_y - self.y, game.mouse_x - self.x)
        self.weapon_hardlock = max(0, self.weapon_hardlock - dt)
        self.mount_cd = max(0, self.mount_cd - dt)
        self.mount_skill_cd = max(0, self.mount_skill_cd - dt)
        self.silence_timer = max(0, self.silence_timer - dt)
        for ek in list(self.equip_cd.keys()):
            self.equip_cd[ek] = max(0, self.equip_cd[ek] - dt)
        self.blink_timer -= dt
        if self.blink_timer <= 0:
            self.blink_state = 0.15
            self.blink_timer = random.uniform(2.5, 6.0)
        if self.blink_state > 0:
            self.blink_state -= dt
        if self.attack_held:
            self.attack(game)
        if self.blocking:
            self.block_time += dt
            if self.stamina > 0 and self.block_time < self.block_max_time:
                self.block_start += dt
                self.stamina -= 20 * (1 - self.block_eff) * dt
                if self.stamina <= 0:
                    self.stamina = 0
                    self.blocking = False
                    self.block_stagger = 0.8
                    self.block_cd = 1.0
            elif self.block_time >= self.block_max_time:
                self.blocking = False
                self.block_cd = 0.6
        else:
            if self.block_stagger > 0:
                self.block_stagger -= dt
            else:
                self.stamina = min(self.max_stamina, self.stamina + 18 * dt)
        self.block_cd = max(0, self.block_cd - dt)
        skill_dmg_bonus, elem_bonus, atk_spd_bonus, dash_cd_bonus, dash_range_bonus, armor_pen_bonus = self._calc_talent_bonus()
        self.skill_damage_up = skill_dmg_bonus
        self.elem_dmg_bonus = elem_bonus
        self.attack_speed_mult = atk_spd_bonus
        self.dash_cd_mult = dash_cd_bonus
        self.dash_range_mult = dash_range_bonus
        self.armor_pen = armor_pen_bonus
        speed = self.speed * self.speed_penalty * self.elements.speed_mult()
        if self.relics.get("wind_runner"):
            speed *= 1.15
        if self.mount:
            speed *= MOUNTS[self.mount]["speed_bonus"]
        if self.blocking:
            speed *= 0.6
        if self.block_stagger > 0:
            speed *= 0.2
        if self.slow_timer > 0:
            self.slow_timer -= dt
            speed *= 0.4
        stun_check = self.elements.update(dt, self, game)
        if stun_check:
            speed = 0
            mx = my = 0
        if self.dash_time > 0:
            self.dash_time -= dt
            dash_dist = 640 * self.dash_range_mult
            dx = math.cos(self.dash_ang) * dash_dist * dt
            dy = math.sin(self.dash_ang) * dash_dist * dt
            game.spawn_trail(self.x, self.y, (120, 200, 255))
            if self.mount_dash_active:
                self.mount_dash_timer -= dt
                el = self.mount_dash_element or "fire"
                game.fire_areas.append(ElementArea(self.x, self.y, 35, 1.8, self.dmg * 0.3, el))
                for e in game.room.enemies:
                    if not e.dead and dist(self.x, self.y, e.x, e.y) < self.r + e.r + 22:
                        e.hurt(self.dmg * 0.5, game, self.x, self.y, 200)
                        e.elements.add(el, 3.0)
                        game.add_damage_text(e.x, e.y - e.r - 14, "冲撞!", False, (255, 200, 120), 14)
                if self.mount_dash_timer <= 0:
                    self.mount_dash_active = False
            safe_displace(self, dx, dy, game.room.grid, steps=6)
        else:
            dx = mx * speed * dt
            dy = my * speed * dt
            try_move(self, dx, dy, game.room.grid)
        for key in self.cd:
            if self.cd[key] > 0:
                self.cd[key] = max(0, self.cd[key] - dt)
        self.ult_cd = max(0, self.ult_cd - dt)
        self.attack_cd = max(0, self.attack_cd - dt)
        self.attack_anim = max(0, self.attack_anim - dt)
        self.combo_timer = max(0, self.combo_timer - dt)
        if self.combo_timer <= 0:
            self.combo = 0
        self.iframe = max(0, self.iframe - dt)
        self.flash = max(0, self.flash - dt)
        self.hit_shake = max(0, self.hit_shake - dt)
        self.hurt_shake = max(0, self.hurt_shake - dt)
        self.dash_cd = max(0, self.dash_cd - dt)
        self.cloak_invuln = max(0, self.cloak_invuln - dt)
        mp_bonus = 1.3 if self.relics.get("mana_well") else 1.0
        self.mp = min(self.max_mp, self.mp + self.mp_regen * mp_bonus * dt)
        self.dmg_bonus_timer = max(0, self.dmg_bonus_timer - dt)
        self.counter_timer = max(0, self.counter_timer - dt)
        if self.hp_regen_pct > 0:
            self.hp = min(self.max_hp, self.hp + self.max_hp * self.hp_regen_pct * dt)
        if self.potion_regen_hp > 0:
            heal_amt = min(self.potion_hp_rate * dt, self.potion_regen_hp)
            self.hp = min(self.max_hp, self.hp + heal_amt)
            self.total_heal += heal_amt
            self.potion_regen_hp -= heal_amt
            if random.random() < 0.15:
                game.particles.append(Particle(
                    self.x + random.uniform(-10, 10), self.y + random.uniform(-10, 10),
                    random.uniform(-15, 15), random.uniform(-40, -15),
                    0.5, (130, 255, 160), 3,
                ))
        if self.potion_regen_mp > 0:
            mana_amt = min(self.potion_mp_rate * dt, self.potion_regen_mp)
            self.mp = min(self.max_mp, self.mp + mana_amt)
            self.potion_regen_mp -= mana_amt
            if random.random() < 0.15:
                game.particles.append(Particle(
                    self.x + random.uniform(-10, 10), self.y + random.uniform(-10, 10),
                    random.uniform(-15, 15), random.uniform(-40, -15),
                    0.5, (130, 180, 255), 3,
                ))
        self.health_potion_cd = max(0, self.health_potion_cd - dt)
        self.mana_potion_cd = max(0, self.mana_potion_cd - dt)
        if self.relics.get("flame_aura"):
            self.aura_timer -= dt
            if self.aura_timer <= 0:
                self.aura_timer = 1.0
                for e in game.room.enemies:
                    if not e.dead and dist(self.x, self.y, e.x, e.y) < 75:
                        e.hurt(self.dmg * 0.08, game, self.x, self.y, 20.0)
        if self.relics.get("titan"):
            self.hp = min(self.max_hp, self.hp + dt)
        self.afterimage_timer -= dt
        if self.afterimage_timer <= 0 and (mx or my or self.dash_time > 0):
            self.afterimage_timer = 0.06
            self.afterimages.append([self.x, self.y, 0.35, self.facing])
        self.afterimages = [[x, y, life - dt, fa] for x, y, life, fa in self.afterimages if life > dt]
        if self.hp <= 0 and self.alive:
            self.hp = 0
            self.alive = False
            game.on_player_death()

    def draw(self, surf):
        for ax, ay, life, fa in self.afterimages:
            a = clamp(life / 0.35, 0, 1) * 0.3
            ghost = pygame.Surface((30, 40), pygame.SRCALPHA)
            pygame.draw.circle(ghost, (140, 180, 240, int(255 * a)), (15, 20), 12)
            surf.blit(ghost, (int(ax - 15), int(ay - 20)))
        bob = math.sin(self.walk_phase) * 2
        shake_x = random.uniform(-2, 2) if self.hit_shake > 0 else 0
        px = int(self.x + shake_x)
        py = int(self.y + bob)
        self.elements.draw_aura(surf, self.x, self.y, self.r + 8)
        pygame.draw.ellipse(surf, (20, 16, 28), (px - 13, int(self.y) + 8, 26, 12))
        if self.flash > 0:
            gr = get_glow_img((255, 80, 80), 22)
            gr.set_alpha(int(80 * (self.flash / 0.28)))
            surf.blit(gr, (px - 22, py - 22))
        if self.mount:
            mcol = MOUNTS[self.mount]["color"]
            pygame.draw.ellipse(surf, mcol, (px - 22, py + 2, 44, 18))
            pygame.draw.ellipse(surf, darken(mcol, 0.6), (px - 22, py + 2, 44, 18), 2)
            pygame.draw.circle(surf, lighten(mcol, 0.2), (px - 16, py + 4), 4)
            pygame.draw.circle(surf, lighten(mcol, 0.2), (px + 16, py + 4), 4)
        if self.cloak_flying:
            self._draw_knight_transparent(surf, px, py)
        else:
            self._draw_knight(surf, px, py)
        if self.blocking or self.block_stagger > 0:
            self._draw_shield(surf, px, py)
        self._draw_weapon(surf, px, py)
        if self.silence_timer > 0:
            draw_text(surf, "沉默 %.1fs" % self.silence_timer, 12, (180, 140, 255), (px, py - 46), center=True, bold=True)
        if self.potion_regen_hp > 0 or self.potion_regen_mp > 0:
            rect_w = 60
            rect_h = 4
            rx = px - rect_w // 2
            ry = py - 45
            if self.potion_regen_hp > 0:
                pygame.draw.rect(surf, (40, 20, 20), (rx, ry, rect_w, rect_h))
                ratio = self.potion_regen_hp / (self.max_hp * 0.35)
                pygame.draw.rect(surf, (130, 255, 160), (rx, ry, int(rect_w * ratio), rect_h))
            if self.potion_regen_mp > 0:
                pygame.draw.rect(surf, (20, 20, 40), (rx, ry + 6, rect_w, rect_h))
                ratio = self.potion_regen_mp / (self.max_mp * 0.4)
                pygame.draw.rect(surf, (130, 180, 255), (rx, ry + 6, int(rect_w * ratio), rect_h))

    def _draw_knight(self, surf, px, py):
        leg_swing = math.sin(self.leg_phase) * 4
        leg_dark = (60, 65, 80)
        leg_hi = (100, 105, 125)
        pygame.draw.polygon(surf, leg_dark, [(px - 6, py + 6), (px - 2, py + 6), (px - 2 - leg_swing, py + 16), (px - 6 - leg_swing, py + 16)])
        pygame.draw.polygon(surf, leg_hi, [(px - 5, py + 8), (px - 3, py + 8), (px - 3 - leg_swing, py + 15), (px - 5 - leg_swing, py + 15)])
        pygame.draw.polygon(surf, leg_dark, [(px + 2, py + 6), (px + 6, py + 6), (px + 6 + leg_swing, py + 16), (px + 2 + leg_swing, py + 16)])
        pygame.draw.polygon(surf, leg_hi, [(px + 3, py + 8), (px + 5, py + 8), (px + 5 + leg_swing, py + 15), (px + 3 + leg_swing, py + 15)])
        bx = int(px - 4 - leg_swing)
        by = py + 16
        pygame.draw.ellipse(surf, (80, 70, 60), (bx - 4, by, 8, 6))
        pygame.draw.ellipse(surf, (120, 110, 90), (bx - 3, by, 6, 3))
        bx = int(px + 4 + leg_swing)
        by = py + 16
        pygame.draw.ellipse(surf, (80, 70, 60), (bx - 4, by, 8, 6))
        pygame.draw.ellipse(surf, (120, 110, 90), (bx - 3, by, 6, 3))
        cloak_eq = self.equipment.get("cloak")
        if cloak_eq:
            ccol = EQUIPMENT[cloak_eq.key]["color"]
            sway = math.sin(self.walk_phase * 0.8) * 3
            pts = [(px - 15, py + 16), (px - 17 + sway, py - 4), (px - 8 + sway * 0.5, py - 12), (px, py - 14), (px + 8 - sway * 0.5, py - 12), (px + 17 - sway, py - 4), (px + 15, py + 16)]
            pygame.draw.polygon(surf, darken(ccol, 0.5), pts)
            pts2 = [(px - 12, py + 13), (px - 13 + sway, py - 3), (px - 6 + sway * 0.5, py - 10), (px, py - 12), (px + 6 - sway * 0.5, py - 10), (px + 13 - sway, py - 3), (px + 12, py + 13)]
            pygame.draw.polygon(surf, ccol, pts2)
            pygame.draw.line(surf, lighten(ccol, 0.3), (px - 12, py + 13), (px - 13 + sway, py - 3), 1)
        else:
            sway = math.sin(self.walk_phase * 0.8) * 2
            pygame.draw.polygon(surf, (80, 40, 40), [(px - 12, py + 12), (px - 14 + sway, py - 5), (px, py - 10), (px + 14 - sway, py - 5), (px + 12, py + 12)])
        armor_hi = (200, 205, 215)
        armor_mid = (150, 155, 170)
        armor_lo = (90, 95, 110)
        pygame.draw.polygon(surf, armor_lo, [(px - 13, py + 13), (px - 14, py - 6), (px, py - 14), (px + 14, py - 6), (px + 13, py + 13)])
        pygame.draw.polygon(surf, armor_mid, [(px - 11, py + 12), (px - 12, py - 5), (px, py - 12), (px + 12, py - 5), (px + 11, py + 12)])
        pygame.draw.polygon(surf, armor_hi, [(px - 7, py - 8), (px - 2, py - 10), (px - 1, py + 2), (px - 6, py + 1)])
        pygame.draw.circle(surf, armor_lo, (px - 14, py - 8), 7)
        pygame.draw.circle(surf, armor_mid, (px - 14, py - 8), 6)
        pygame.draw.circle(surf, armor_hi, (px - 13, py - 9), 2)
        pygame.draw.circle(surf, armor_lo, (px + 14, py - 8), 7)
        pygame.draw.circle(surf, armor_mid, (px + 14, py - 8), 6)
        pygame.draw.circle(surf, armor_hi, (px + 13, py - 9), 2)
        pygame.draw.line(surf, (140, 100, 50), (px - 10, py + 3), (px + 10, py + 3), 2)
        pygame.draw.line(surf, (90, 60, 30), (px - 10, py + 4), (px + 10, py + 4), 1)
        pygame.draw.circle(surf, (220, 180, 80), (px, py + 3), 3)
        pygame.draw.circle(surf, (255, 240, 160), (px, py + 3), 2)
        helm_hi = (180, 185, 200)
        helm_mid = (130, 135, 150)
        helm_lo = (80, 85, 100)
        pygame.draw.circle(surf, helm_lo, (px, py - 16), 11)
        pygame.draw.circle(surf, helm_mid, (px, py - 16), 10)
        pygame.draw.circle(surf, helm_hi, (px, py - 17), 9)
        visor_open = self.attack_anim > 0
        if visor_open:
            pygame.draw.arc(surf, (30, 30, 40), (px - 8, py - 22, 16, 14), math.pi, TAU, 2)
        else:
            pygame.draw.rect(surf, helm_lo, (px - 8, py - 18, 16, 8), border_radius=3)
            pygame.draw.rect(surf, helm_mid, (px - 7, py - 17, 14, 6), border_radius=3)
        feather_wave = math.sin(pygame.time.get_ticks() / 300.0) * 2
        pygame.draw.line(surf, (200, 40, 40), (px, py - 26), (px + 2 + feather_wave, py - 36), 3)
        pygame.draw.circle(surf, (255, 80, 80), (px + 2 + feather_wave, py - 36), 3)
        pygame.draw.polygon(surf, (220, 180, 80), [(px - 2, py - 26), (px + 2, py - 26), (px, py - 30)])
        if visor_open:
            ex = math.cos(self.facing) * 2
            pygame.draw.circle(surf, (255, 220, 100), (int(px - 3 + ex), int(py - 15)), 1)
            pygame.draw.circle(surf, (255, 220, 100), (int(px + 3 + ex), int(py - 15)), 1)

    def _draw_knight_transparent(self, surf, px, py):
        tmp = pygame.Surface((60, 80), pygame.SRCALPHA)
        pygame.draw.circle(tmp, (150, 155, 170, 100), (30, 40), 12)
        surf.blit(tmp, (px - 30, py - 40))

    def _draw_shield(self, surf, px, py):
        sx = px + math.cos(self.facing) * 15
        sy = py + math.sin(self.facing) * 15
        if self.block_start <= self.block_window:
            glow = get_glow_img((255, 255, 200), 20)
            glow.set_alpha(70)
            surf.blit(glow, (int(sx) - 20, int(sy) - 20))
        shield_col = (215, 235, 255) if self.block_start <= self.block_window else (140, 170, 220)
        pygame.draw.circle(surf, (40, 60, 100), (int(sx), int(sy)), 15)
        pygame.draw.circle(surf, shield_col, (int(sx), int(sy)), 13)
        pygame.draw.line(surf, (40, 60, 100), (int(sx - 7), int(sy)), (int(sx + 7), int(sy)), 2)
        pygame.draw.line(surf, (40, 60, 100), (int(sx), int(sy - 7)), (int(sx), int(sy + 7)), 2)
        pygame.draw.circle(surf, (255, 230, 120), (int(sx), int(sy)), 3)
        ratio = clamp(self.block_time / self.block_max_time, 0, 1)
        if ratio > 0:
            bar_w = 26
            bx = int(sx - bar_w / 2)
            by = int(sy + 20)
            pygame.draw.rect(surf, (0, 0, 0), (bx - 1, by - 1, bar_w + 2, 4))
            pygame.draw.rect(surf, (80, 120, 160), (bx, by, bar_w, 2))
            col = (255, 220, 100) if ratio < 0.8 else (255, 100, 80)
            pygame.draw.rect(surf, col, (bx, by, int(bar_w * ratio), 2))

    def _draw_weapon(self, surf, px, py):
        anim_max = getattr(self, "attack_anim_max", 0.16)
        if self.attack_anim > 0 and anim_max > 0:
            prog = clamp(1.0 - self.attack_anim / anim_max, 0, 1)
            swing = math.sin(prog * math.pi) * 0.9
            offset = -0.8 if self.combo >= 3 else -0.5
            w_ang = self.facing + offset + swing * 1.6
        else:
            w_ang = self.facing + 0.7
        w = self.weapon_data
        col = w["color"]
        if self.weapon == "staff":
            hx = px + math.cos(w_ang) * 18
            hy = py + math.sin(w_ang) * 18
            tx = px + math.cos(w_ang) * 48
            ty = py + math.sin(w_ang) * 48
            pygame.draw.line(surf, (110, 80, 60), (int(hx), int(hy)), (int(tx), int(ty)), 3)
            pygame.draw.circle(surf, (200, 120, 255), (int(tx), int(ty)), 6)
            pygame.draw.circle(surf, (255, 200, 255), (int(tx), int(ty)), 3)
        else:
            hx = px + math.cos(w_ang) * 16
            hy = py + math.sin(w_ang) * 16
            tx = px + math.cos(w_ang) * 42
            ty = py + math.sin(w_ang) * 42
            pygame.draw.line(surf, (100, 110, 140), (int(hx), int(hy)), (int(tx), int(ty)), 6)
            pygame.draw.line(surf, (160, 170, 200), (int(hx), int(hy)), (int(tx), int(ty)), 4)
            pygame.draw.line(surf, col, (int(hx), int(hy)), (int(tx), int(ty)), 2)
            gx1 = hx + math.cos(w_ang + 1.57) * 7
            gy1 = hy + math.sin(w_ang + 1.57) * 7
            gx2 = hx + math.cos(w_ang - 1.57) * 7
            gy2 = hy + math.sin(w_ang - 1.57) * 7
            pygame.draw.line(surf, (170, 140, 90), (int(gx1), int(gy1)), (int(gx2), int(gy2)), 3)
            pygame.draw.circle(surf, (255, 255, 255), (int(tx), int(ty)), 2)

# ============================================================
# 14. 敌人
# ============================================================
class Enemy:
    def __init__(self, x, y, kind, floor):
        st = ENEMY_STATS[kind]
        self.kind = kind
        self.x = x
        self.y = y
        self.r = st["r"]
        scale = (1.0 + 0.5 * (floor - 1)) * 1.4
        # 修改 4：怪物强化
        scale *= 1.25
        self.max_hp = int(st["hp"] * scale)
        self.hp = self.max_hp
        self.speed = st["speed"] * (1.0 + 0.08 * (floor - 1)) * 1.1
        self.dmg = st["dmg"] * (1.0 + 0.40 * (floor - 1)) * 1.3 * 1.15
        self.color = st["color"]
        self.reach = st["reach"]
        self.ranged = st["ranged"]
        self.flyer = st.get("flyer", False)
        self.atk_cd = st["atk_cd"]
        self.atk_timer = random.uniform(0.4, 1.3)
        self.xp_val = st["xp"]
        self.gold_val = st["gold"]
        self.pattern = st["pattern"]
        self.facing = 0.0
        self.flash = 0.0
        self.kx = 0.0
        self.ky = 0.0
        self.wobble = random.uniform(0, TAU)
        self.dead = False
        self.is_boss = False
        self.hp_bar_timer = 0.0
        self.strafe_dir = random.choice((-1, 1))
        self.strafe_timer = 1.5 + random.random() * 1.5
        self.affix = None
        self.affix_color = None
        self.shield = 0
        self.max_shield = 0
        self.summon_timer = 0.0
        self.windup = 0.0
        self.windup_angle = 0.0
        self.is_elite = False
        self.attack_combo = 0
        self.lunge_vx = 0.0
        self.lunge_vy = 0.0
        self.lunge_timer = 0.0
        self.shield_facing = 0.0
        self.regen_timer = 0.0
        self.thorn_cd = 0.0
        self.elements = ElementState()
        self.anim_phase = random.uniform(0, TAU)
        self.fear_timer = 0.0
        self.fear_dmg_mult = 1.0
        self.hunt_color = None
        self.hunt_color_name = ""
        self.percent_dmg = 0.0
        # 新怪专用
        self.heal_cd = random.uniform(1.0, 2.0)
        self.leech_cd = random.uniform(1.0, 2.5)

    def make_elite(self, game):
        if self.is_boss or self.is_elite:
            return
        self.is_elite = True
        key, name, col = random.choice(ELITE_AFFIXES)
        self.affix = key
        self.affix_color = col
        self.max_hp = int(self.max_hp * 1.6)
        self.hp = self.max_hp
        self.xp_val = int(self.xp_val * 2)
        self.gold_val = int(self.gold_val * 2)
        if key == "shield":
            self.max_shield = int(self.max_hp * 0.4)
            self.shield = self.max_shield
        elif key == "giant":
            self.r = int(self.r * 1.35)
            self.max_hp = int(self.max_hp * 1.5)
            self.hp = self.max_hp
        elif key == "summoner":
            self.summon_timer = 4.0
        game.burst(self.x, self.y, col, 20)

    def _move(self, dx, dy, dt, game):
        spd_mult = self.elements.speed_mult()
        if self.flyer:
            self.x += dx * dt * spd_mult
            self.y += dy * dt * spd_mult
            self.x = clamp(self.x, TILE * 1.5, W - TILE * 1.5)
            self.y = clamp(self.y, TILE * 1.5, H - TILE * 1.5)
        else:
            try_move(self, dx * dt * spd_mult, dy * dt * spd_mult, game.room.grid)

    def _sep(self, game):
        for other in game.room.enemies:
            if other is self or other.dead:
                continue
            od = dist(self.x, self.y, other.x, other.y)
            min_sep = self.r + other.r + 2
            if 0.01 < od < min_sep:
                push = (min_sep - od) * 0.5
                nxx = (self.x - other.x) / od
                nyy = (self.y - other.y) / od
                if self.flyer:
                    self.x += nxx * push
                    self.y += nyy * push
                else:
                    if circle_free(game.room.grid, self.x + nxx * push, self.y, self.r):
                        self.x += nxx * push
                    if circle_free(game.room.grid, self.x, self.y + nyy * push, self.r):
                        self.y += nyy * push

    def update(self, dt, game):
        if self.dead:
            return
        p = game.player
        self.flash = max(0, self.flash - dt)
        self.thorn_cd = max(0, self.thorn_cd - dt)
        self.wobble += dt * 3
        self.anim_phase += dt * 4
        self.hp_bar_timer = max(0, self.hp_bar_timer - dt)
        self.strafe_timer -= dt
        self.fear_timer = max(0, self.fear_timer - dt)
        if self.fear_timer <= 0:
            self.fear_dmg_mult = 1.0
        if self.strafe_timer <= 0:
            self.strafe_timer = 1.5 + random.random() * 2
            self.strafe_dir *= -1
        stunned = self.elements.update(dt, self, game)
        if self.hp <= 0 or self.dead:
            return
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
        if self.affix == "fire_aura" and p.alive:
            if dist(self.x, self.y, p.x, p.y) < self.r + 40:
                if random.random() < dt * 2:
                    p.hurt(self.dmg * 0.2, game, self.x, self.y)
        if stunned:
            return
        if abs(self.kx) > 3 or abs(self.ky) > 3:
            if self.flyer:
                self.x += self.kx * dt
                self.y += self.ky * dt
            else:
                try_move(self, self.kx * dt, self.ky * dt, game.room.grid)
            self.kx *= 0.86
            self.ky *= 0.86
        else:
            self.kx = self.ky = 0.0
        if self.lunge_timer > 0:
            self.lunge_timer -= dt
            self._move(self.lunge_vx, self.lunge_vy, dt, game)
            if dist(self.x, self.y, p.x, p.y) < self.r + p.r + 8:
                p.hurt(self.dmg * self.elements.outgoing_mult() * self.fear_dmg_mult * 0.8, game, self.x, self.y)
                self.lunge_timer = 0
            return
        if not p.alive:
            return
        self.atk_timer = max(0, self.atk_timer - dt)
        dx = p.x - self.x
        dy = p.y - self.y
        d = math.hypot(dx, dy) or 0.001
        self.facing = math.atan2(dy, dx)
        self._sep(game)

        # 修改 5：颜色猎杀时，轮到当前颜色的怪物主动远离
        if game.room.kind == "color_hunt" and self.hunt_color is not None:
            if game.room.hunt_index < len(game.room.hunt_sequence):
                target_name = ""
                target_key = game.room.hunt_sequence[game.room.hunt_index]
                for cn, cc, ccn in HUNT_COLORS:
                    if cn == target_key:
                        target_name = ccn
                        break
                if self.hunt_color_name == target_name:
                    # 远离玩家
                    flee_dx = -dx / d * self.speed * 1.15
                    flee_dy = -dy / d * self.speed * 1.15
                    self._move(flee_dx, flee_dy, dt, game)
                    # 仍然允许攻击（但主要是逃跑）
                    if d < self.reach * 0.7 and self.atk_timer <= 0:
                        self.atk_timer = self.atk_cd * 1.5
                    return

        if self.windup > 0:
            self.windup -= dt
            if self.windup <= 0:
                self._do_attack(game, p)
            return
        if self.pattern == "swing":
            self._melee(dt, game, p, dx, dy, d)
        elif self.pattern == "lunge":
            self._lunge(dt, game, p, dx, dy, d)
        elif self.pattern == "heavy":
            self._heavy(dt, game, p, dx, dy, d)
        elif self.pattern == "shield":
            self._shield(dt, game, p, dx, dy, d)
        elif self.pattern == "dive":
            self._dive(dt, game, p, dx, dy, d)
        elif self.pattern == "bomber":
            self._bomber(dt, game, p, dx, dy, d)
        elif self.pattern in ("single", "spread"):
            self._ranged(dt, game, p, dx, dy, d)
        elif self.pattern == "silence":
            self._silence(dt, game, p, dx, dy, d)
        elif self.pattern == "heal":
            self._heal(dt, game, p, dx, dy, d)
        elif self.pattern == "leech":
            self._leech(dt, game, p, dx, dy, d)

    def _silence(self, dt, game, p, dx, dy, d):
        # 远程沉默法师
        if d < 220:
            self._move(-dx / d * self.speed, -dy / d * self.speed, dt, game)
        elif d > 340:
            self._move(dx / d * self.speed, dy / d * self.speed, dt, game)
        else:
            perp = self.facing + math.pi / 2 * self.strafe_dir
            self._move(math.cos(perp) * self.speed * 0.5, math.sin(perp) * self.speed * 0.5, dt, game)
        if d < self.reach and self.atk_timer <= 0:
            self.atk_timer = self.atk_cd
            a = self.facing
            proj = Projectile(
                self.x + math.cos(a) * (self.r + 8), self.y + math.sin(a) * (self.r + 8),
                math.cos(a) * 300, math.sin(a) * 300,
                self.dmg, False, (160, 120, 255), 9, 2.2, element="dark",
            )
            proj.silence_effect = 2.5
            game.projectiles.append(proj)
            game.audio.play("silence")

    def _heal(self, dt, game, p, dx, dy, d):
        # 治疗者：优先治疗附近受伤友军
        self.heal_cd -= dt
        if self.heal_cd <= 0:
            self.heal_cd = 2.2
            best = None
            best_score = 0
            for e in game.room.enemies:
                if e.dead or e is self or e.is_boss:
                    continue
                if e.hp >= e.max_hp:
                    continue
                dd = dist(self.x, self.y, e.x, e.y)
                if dd < 300:
                    score = (1 - e.hp / e.max_hp) * 100 - dd * 0.05
                    if score > best_score:
                        best_score = score
                        best = e
            if best is not None:
                heal = int(best.max_hp * 0.18 + 10)
                best.hp = min(best.max_hp, best.hp + heal)
                game.add_damage_text(best.x, best.y - best.r - 10, "+%d" % heal, False, (140, 255, 140), 14)
                game.burst(best.x, best.y, (140, 255, 140), 8)
                game.audio.play("heal_enemy")
        # 治疗者保持中距离
        if d < 160:
            self._move(-dx / d * self.speed, -dy / d * self.speed, dt, game)
        elif d > 280:
            self._move(dx / d * self.speed, dy / d * self.speed, dt, game)
        else:
            perp = self.facing + math.pi / 2 * self.strafe_dir
            self._move(math.cos(perp) * self.speed * 0.4, math.sin(perp) * self.speed * 0.4, dt, game)

    def _leech(self, dt, game, p, dx, dy, d):
        self.leech_cd -= dt
        if d < 200:
            self._move(-dx / d * self.speed, -dy / d * self.speed, dt, game)
        elif d > 320:
            self._move(dx / d * self.speed, dy / d * self.speed, dt, game)
        else:
            perp = self.facing + math.pi / 2 * self.strafe_dir
            self._move(math.cos(perp) * self.speed * 0.5, math.sin(perp) * self.speed * 0.5, dt, game)
        if d < self.reach and self.leech_cd <= 0:
            self.leech_cd = 2.0
            a = self.facing
            proj = Projectile(
                self.x + math.cos(a) * (self.r + 8), self.y + math.sin(a) * (self.r + 8),
                math.cos(a) * 280, math.sin(a) * 280,
                self.dmg, False, (210, 90, 150), 8, 2.0, element="dark",
            )
            proj.leech_effect = 15.0
            game.projectiles.append(proj)
            game.audio.play("leech")

    def _melee(self, dt, game, p, dx, dy, d):
        if d > self.reach * 0.72:
            self._move(dx / d * self.speed, dy / d * self.speed, dt, game)
        elif self.atk_timer <= 0 and d < self.reach + p.r:
            self.atk_timer = self.atk_cd
            self.windup = 0.35
            self.windup_angle = math.atan2(dy, dx)

    def _lunge(self, dt, game, p, dx, dy, d):
        if d > self.reach * 3 and d < self.reach * 6 and self.atk_timer <= 0:
            self.windup = 0.5
            self.windup_angle = math.atan2(dy, dx)
            self.atk_timer = self.atk_cd * 1.5
            self.attack_combo = 1
            return
        if d > self.reach * 0.72:
            self._move(dx / d * self.speed, dy / d * self.speed, dt, game)
        elif self.atk_timer <= 0 and d < self.reach + p.r:
            self.atk_timer = self.atk_cd
            self.windup = 0.25
            self.windup_angle = math.atan2(dy, dx)
            self.attack_combo = 0

    def _heavy(self, dt, game, p, dx, dy, d):
        if d > self.reach * 0.72:
            self._move(dx / d * self.speed, dy / d * self.speed, dt, game)
        elif self.atk_timer <= 0 and d < self.reach + p.r:
            self.atk_timer = self.atk_cd
            self.windup = 0.6
            self.windup_angle = math.atan2(dy, dx)
            self.attack_combo = 2

    def _shield(self, dt, game, p, dx, dy, d):
        self.shield_facing = self.facing
        if d > self.reach * 0.72:
            self._move(dx / d * self.speed * 0.7, dy / d * self.speed * 0.7, dt, game)
        elif self.atk_timer <= 0 and d < self.reach + p.r:
            self.atk_timer = self.atk_cd
            self.windup = 0.4
            self.windup_angle = math.atan2(dy, dx)
            self.attack_combo = 0

    def _dive(self, dt, game, p, dx, dy, d):
        if self.atk_timer <= 0 and d < self.reach * 5:
            self.atk_timer = self.atk_cd * 2
            self.windup = 0.4
            self.windup_angle = math.atan2(dy, dx)
            self.attack_combo = 3
            return
        perp = self.facing + math.pi / 2 * self.strafe_dir
        mx = dx / d + math.cos(perp) * 0.8
        my = dy / d + math.sin(perp) * 0.8
        ml = math.hypot(mx, my) or 1.0
        self._move(mx / ml * self.speed, my / ml * self.speed, dt, game)

    def _bomber(self, dt, game, p, dx, dy, d):
        if d < self.reach and self.atk_timer <= 0:
            self.explode(game)
            return
        if d > self.reach * 3 and self.atk_timer <= 0:
            self.atk_timer = self.atk_cd
            tx = p.x + random.uniform(-30, 30)
            ty = p.y + random.uniform(-30, 30)
            a = math.atan2(ty - self.y, tx - self.x)
            d2 = dist(self.x, self.y, tx, ty)
            spd = d2 / 0.9
            game.projectiles.append(Projectile(
                self.x, self.y, math.cos(a) * spd, math.sin(a) * spd,
                self.dmg, False, (255, 150, 60), 8, 0.9, True, element="fire",
            ))
            return
        if d > self.r + p.r + 4:
            self._move(dx / d * self.speed, dy / d * self.speed, dt, game)

    def _ranged(self, dt, game, p, dx, dy, d):
        if d < self.reach * 0.55:
            self._move(-dx / d * self.speed, -dy / d * self.speed, dt, game)
        elif d > self.reach * 0.85:
            self._move(dx / d * self.speed, dy / d * self.speed, dt, game)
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
                        math.cos(aa) * 215, math.sin(aa) * 215,
                        self.dmg * 0.8, False, col, 6, 2.2, element=element,
                    ))
            else:
                spd = 320 if self.kind in ("archer", "skeleton_archer") else 240
                col = (200, 225, 120) if self.kind in ("archer", "skeleton_archer") else (180, 140, 255)
                game.projectiles.append(Projectile(
                    self.x + math.cos(a) * (self.r + 8), self.y + math.sin(a) * (self.r + 8),
                    math.cos(a) * spd, math.sin(a) * spd,
                    self.dmg, False, col, 6, 2.2,
                ))

    def _do_attack(self, game, p):
        if self.attack_combo == 1:
            a = self.windup_angle
            self.lunge_vx = math.cos(a) * 520
            self.lunge_vy = math.sin(a) * 520
            self.lunge_timer = 0.25
            return
        d = dist(self.x, self.y, p.x, p.y)
        if self.attack_combo == 2:
            if d < self.reach + p.r + 15:
                dmg = self.dmg * self.elements.outgoing_mult() * self.fear_dmg_mult * 1.4
                self._deal_damage(p, dmg, game)
            game.shockwaves.append(Shockwave(p.x, p.y, self.reach + 30, (255, 150, 80), 0.3))
            game.shake = min(15, game.shake + 5)
        elif self.attack_combo == 3:
            a = self.windup_angle
            self.lunge_vx = math.cos(a) * 700
            self.lunge_vy = math.sin(a) * 700
            self.lunge_timer = 0.2
            return
        else:
            if d < self.reach + p.r + 6:
                atk_dmg = self.dmg * self.elements.outgoing_mult() * self.fear_dmg_mult
                if self.affix == "berserk" and self.hp < self.max_hp * 0.5:
                    atk_dmg *= 1.5
                self._deal_damage(p, atk_dmg, game)
        if self.affix == "frost" and d < self.reach + p.r + 6:
            p.elements.add("ice", 1.5)

    def _deal_damage(self, p, dmg, game):
        if self.percent_dmg > 0:
            p.hurt(p.max_hp * self.percent_dmg, game, self.x, self.y, bypass_iframe=True)
            game.add_damage_text(p.x, p.y - 40, "%% 伤害!", False, (255, 100, 100), 18)
        else:
            p.hurt(dmg, game, self.x, self.y)

    def explode(self, game):
        game.shockwaves.append(Shockwave(self.x, self.y, 110, (255, 180, 60), 0.5))
        game.shake = min(15, game.shake + 6)
        if dist(self.x, self.y, game.player.x, game.player.y) < 110:
            self._deal_damage(game.player, self.dmg, game)
        game.burst(self.x, self.y, (255, 180, 60), 28)
        game.audio.play("explode")
        self.die(game)

    def hurt(self, dmg, game, sx, sy, knock=0, bypass_iframe=False, dot=False):
        if self.dead:
            return
        dmg *= self.elements.damage_mult()
        if self.pattern == "shield":
            ang_to_src = math.atan2(sy - self.y, sx - self.x)
            if abs(ang_diff(ang_to_src, self.shield_facing)) < math.pi / 2.5:
                dmg *= 0.25
        if self.shield > 0:
            absorbed = min(self.shield, dmg)
            self.shield -= absorbed
            dmg -= absorbed
            if dmg <= 0:
                self.flash = 0.14
                self.hp_bar_timer = 3.0
                return
        self.hp -= dmg
        self.flash = 0.14
        self.hp_bar_timer = 3.0
        a = math.atan2(self.y - sy, self.x - sx)
        self.kx += math.cos(a) * knock
        self.ky += math.sin(a) * knock
        if random.random() < 0.6:
            game.burst(self.x, self.y, self.color, 4)
        if self.affix == "berserk" and self.hp < self.max_hp * 0.5:
            self.dmg *= 1.5
            self.affix = "berserk_done"
        if self.affix == "thorns" and self.thorn_cd <= 0 and dist(self.x, self.y, sx, sy) < self.reach + 20:
            game.player.hurt(dmg * 0.2, game, self.x, self.y)
            self.thorn_cd = 0.8
        if self.hp <= 0:
            self.die(game)

    def die(self, game):
        if self.dead:
            return
        if self.hunt_color is not None and hasattr(game.room, "on_color_hunt_kill"):
            if game.room.on_color_hunt_kill(self, game):
                self.dead = False
                self.hp = self.max_hp
                game.burst(self.x, self.y, (255, 255, 255), 20)
                game.flash_msg("✗ 顺序错误，%s怪物复活了！" % self.hunt_color_name)
                return
        self.dead = True
        game.player.kills += 1
        game.player.gain_xp(self.xp_val, game)
        game.drop_gold(self.x, self.y, self.gold_val)
        game.burst(self.x, self.y, self.color, 20)
        game.shake = min(15, game.shake + 5)
        game.audio.play("hit")
        r = random.random()
        if r < 0.15:
            game.items.append(Potion(self.x, self.y, "health"))
        elif r < 0.25:
            game.items.append(Potion(self.x, self.y, "mana"))
        if self.affix == "split":
            for i in range(2):
                a = random.uniform(0, TAU) + i * math.pi
                sx = self.x + math.cos(a) * 25
                sy = self.y + math.sin(a) * 25
                kind2 = self.kind if self.kind in ENEMY_STATS else "slime"
                e2 = Enemy(sx, sy, kind2, game.floor)
                e2.r = max(8, int(e2.r * 0.7))
                e2.max_hp = max(6, int(self.max_hp * 0.35))
                e2.hp = e2.max_hp
                game.room.enemies.append(e2)
        if game.player.relics.get("soul_harvest"):
            game.player.hp = min(game.player.max_hp, game.player.hp + int(game.player.max_hp * 0.015))
        if game.player.mech_vamp_kill > 0:
            game.player.hp = min(game.player.max_hp, game.player.hp + int(game.player.max_hp * 0.03))
        if game.player.relics.get("soul_bolt"):
            cand = [e for e in game.room.enemies if not e.dead and e is not self]
            if cand:
                tgt = min(cand, key=lambda e: dist(self.x, self.y, e.x, e.y))
                ang = math.atan2(tgt.y - self.y, tgt.x - self.x)
                proj = Projectile(
                    self.x, self.y, math.cos(ang) * 400, math.sin(ang) * 400,
                    game.player.dmg * 1.5, True, (180, 220, 255), 8, 2.0, True,
                )
                proj.homing = True
                proj.homing_target = tgt
                game.projectiles.append(proj)

    def draw(self, surf):
        if self.dead:
            return
        self.elements.draw_aura(surf, self.x, self.y, self.r + 4)
        if self.is_elite:
            pulse = 0.5 + 0.5 * math.sin(self.wobble * 4)
            pygame.draw.circle(surf, self.affix_color, (int(self.x), int(self.y)), self.r + 6, max(2, int(3 * pulse)))
        if self.windup > 0:
            r = int(self.reach + 20)
            tmp = pygame.Surface((r * 2, r * 2), pygame.SRCALPHA)
            pts = [(r, r)]
            for i in range(9):
                a = self.windup_angle - 0.6 + 1.2 * i / 8
                pts.append((r + math.cos(a) * r, r + math.sin(a) * r))
            warn_col = (255, 80, 80, 90) if self.attack_combo != 2 else (255, 140, 50, 120)
            pygame.draw.polygon(tmp, warn_col, pts)
            pygame.draw.polygon(tmp, (255, 200, 200, 160), pts, 2)
            surf.blit(tmp, (int(self.x - r), int(self.y - r)))
        bob = math.sin(self.wobble) * 2
        if self.flyer:
            bob += math.sin(self.wobble * 4) * 3
        px = int(self.x)
        py = int(self.y + bob)
        shadow_alpha = 0.4 if self.flyer else 1.0
        shadow = pygame.Surface((int(self.r * 2), int(self.r)), pygame.SRCALPHA)
        pygame.draw.ellipse(shadow, (20, 16, 28, int(255 * shadow_alpha)), (0, 0, int(self.r * 2), int(self.r)))
        surf.blit(shadow, (int(self.x - self.r), int(self.y + self.r * 0.55)))
        col = (255, 255, 255) if self.flash > 0 else self.color
        if self.hunt_color:
            col = self.hunt_color
        if self.kind in ("skeleton", "skeleton_archer"):
            r = self.r
            pygame.draw.circle(surf, col, (px, py - int(r * 0.6)), int(r * 0.6))
            pygame.draw.circle(surf, (20, 16, 28), (px, py - int(r * 0.6)), int(r * 0.6), 2)
            ex = math.cos(self.facing) * 2
            pygame.draw.circle(surf, (20, 16, 28), (px - 3 + int(ex), py - int(r * 0.65)), 2)
            pygame.draw.circle(surf, (20, 16, 28), (px + 3 + int(ex), py - int(r * 0.65)), 2)
            pygame.draw.circle(surf, (255, 50, 50), (px - 3 + int(ex), py - int(r * 0.65)), 1)
            pygame.draw.circle(surf, (255, 50, 50), (px + 3 + int(ex), py - int(r * 0.65)), 1)
            for i in range(3):
                yy = py - int(r * 0.1) + i * 4
                pygame.draw.line(surf, col, (px - r * 0.5, yy), (px + r * 0.5, yy), 2)
            pygame.draw.line(surf, col, (px, py - int(r * 0.2)), (px, py + r * 0.7), 2)
        elif self.kind == "silencer":
            pygame.draw.circle(surf, darken(col, 0.45), (px, py), self.r + 4)
            pygame.draw.circle(surf, col, (px, py), self.r)
            pygame.draw.circle(surf, (20, 16, 28), (px, py), self.r, 2)
            # 兜帽
            pygame.draw.polygon(surf, darken(col, 0.6), [
                (px - self.r, py - 4), (px, py - self.r - 8), (px + self.r, py - 4)
            ])
            pygame.draw.circle(surf, (255, 255, 255), (px, py), 3)
            # 沉默符文
            draw_text(surf, "✖", 14, (220, 180, 255), (px, py - self.r - 12), center=True, bold=True)
        elif self.kind == "healer":
            pygame.draw.circle(surf, darken(col, 0.45), (px, py), self.r + 4)
            pygame.draw.circle(surf, col, (px, py), self.r)
            pygame.draw.circle(surf, (20, 16, 28), (px, py), self.r, 2)
            pygame.draw.rect(surf, (255, 255, 255), (px - 2, py - 7, 4, 14))
            pygame.draw.rect(surf, (255, 255, 255), (px - 7, py - 2, 14, 4))
        elif self.kind == "leech":
            pygame.draw.circle(surf, darken(col, 0.45), (px, py), self.r + 4)
            pygame.draw.circle(surf, col, (px, py), self.r)
            pygame.draw.circle(surf, (20, 16, 28), (px, py), self.r, 2)
            for i in range(3):
                a = self.facing + i * TAU / 3
                pygame.draw.circle(surf, (255, 200, 220), (int(px + math.cos(a) * 5), int(py + math.sin(a) * 5)), 2)
        else:
            pygame.draw.circle(surf, darken(col, 0.45), (px, py), self.r + 4)
            pygame.draw.circle(surf, col, (px, py), self.r)
            pygame.draw.circle(surf, (20, 16, 28), (px, py), self.r, 2)
            ex = math.cos(self.facing) * 3
            ey = math.sin(self.facing) * 2.5
            eye_r = max(1, int(self.r * 0.16))
            pygame.draw.circle(surf, (20, 16, 26), (int(px - self.r * 0.3 + ex), int(py - self.r * 0.15 + ey)), eye_r)
            pygame.draw.circle(surf, (20, 16, 26), (int(px + self.r * 0.3 + ex), int(py - self.r * 0.15 + ey)), eye_r)
        if self.fear_timer > 0:
            pygame.draw.circle(surf, (200, 180, 255), (px, py), self.r + 10, 2)
        if self.hp_bar_timer > 0 or self.hp < self.max_hp:
            bw = max(30, int(self.r * 2.4))
            bh = 5
            bx = px - bw // 2
            by = py - self.r - 14
            pygame.draw.rect(surf, (0, 0, 0), (bx - 1, by - 1, bw + 2, bh + 2))
            pygame.draw.rect(surf, (70, 30, 40), (bx, by, bw, bh))
            ratio = clamp(self.hp / self.max_hp, 0, 1)
            col2 = (220, 70, 80) if ratio > 0.5 else (250, 110, 60)
            pygame.draw.rect(surf, col2, (bx, by, int(bw * ratio), bh))
        if self.max_shield > 0 and self.shield > 0:
            ratio = self.shield / self.max_shield
            pygame.draw.arc(surf, (140, 200, 255), (px - self.r - 4, py - self.r - 4, (self.r + 4) * 2, (self.r + 4) * 2), 0, TAU * ratio, 3)
        if self.is_elite and self.affix:
            nm = dict((k, n) for k, n, c in ELITE_AFFIXES).get(self.affix, self.affix)
            if self.affix == "berserk_done":
                nm = "狂暴"
            draw_text(surf, nm, 10, self.affix_color or (255, 255, 255), (px, py - self.r - 26), center=True, bold=True)

# ============================================================
# 15. Boss
# ============================================================
class BossOrb:
    """Boss 回血球"""
    def __init__(self, x, y, boss_ref):
        self.x = x
        self.y = y
        self.r = 14
        self.life = 20.0
        self.max_life = 20.0
        self.boss = boss_ref
        self.dead = False
        self.t = random.uniform(0, TAU)
        self.hp = 40  # 需要攻击才能击破
        self.max_hp = 40

    def update(self, dt, game):
        self.t += dt
        self.life -= dt
        if self.boss.dead:
            self.dead = True
            return False
        # 球体漂浮
        self.y += math.sin(self.t * 3) * 10 * dt
        if self.life <= 0:
            self.dead = True
            # 时间到，给 Boss 回血
            heal = int(self.boss.max_hp * 0.05)
            self.boss.hp = min(self.boss.max_hp, self.boss.hp + heal)
            game.add_damage_text(self.boss.x, self.boss.y - 50, "+%d" % heal, False, (255, 100, 100), 20)
            game.burst(self.x, self.y, (255, 80, 80), 20)
            game.flash_msg("Boss 通过血球恢复了 %d 生命！" % heal)
            return False
        return True

    def hurt(self, dmg, game):
        if self.dead:
            return
        self.hp -= dmg
        if self.hp <= 0:
            self.dead = True
            game.burst(self.x, self.y, (255, 80, 80), 25)
            game.flash_msg("击破回血球！")
            game.audio.play("orb_break")

    def draw(self, surf):
        if self.dead:
            return
        pulse = 0.6 + 0.4 * math.sin(self.t * 5)
        glow = get_glow_img((255, 60, 60), 30)
        glow.set_alpha(int(120 * pulse))
        surf.blit(glow, (int(self.x) - 30, int(self.y) - 30))
        pygame.draw.circle(surf, (200, 20, 20), (int(self.x), int(self.y)), self.r + 3)
        pygame.draw.circle(surf, (255, 60, 60), (int(self.x), int(self.y)), self.r)
        pygame.draw.circle(surf, (255, 200, 200), (int(self.x - 3), int(self.y - 3)), 4)
        # 倒计时
        draw_text(surf, "%.1f" % max(0, self.life), 10, (255, 220, 220), (int(self.x), int(self.y) - 24), center=True, bold=True)


class BossBase(Enemy):
    def __init__(self, x, y, floor, kind):
        super().__init__(x, y, "brute", floor)
        self.kind = kind
        self.r = 32
        self.max_hp = int((620 + 420 * floor) * 1.4 * 1.5)
        self.hp = self.max_hp
        self.speed = 88.0
        self.dmg = (22 + 5 * floor) * 1.3
        self.xp_val = 240 + 100 * floor
        self.gold_val = 180 + 80 * floor
        self.atk_timer = 2.2
        self.action = "idle"
        self.action_t = 1.6
        self.cvx = 0.0
        self.cvy = 0.0
        self.is_boss = True
        self.phase = 1
        self.anim_t = 0.0
        self.laser_timer = 20.0
        self.laser_warning = None
        self.pull_timer = 10.0
        self.pull_active = False
        self.pull_duration = 0.0
        self.teleport_timer = 8.0
        self.clone_timer = 20.0
        self.clones = []
        self.meteor_timer = 0.0
        self.meteor_warning = None
        self.enrage_timer = 90.0
        self.enraged = False
        # 修改 8：回血球
        self.orb_timer = 10.0
        self.orbs = []

    def scale_to(self, player):
        strength = 1.0 + (player.level - 1) * 0.15 + len(player.relics) * 0.08 + len(player.equipment) * 0.05
        strength += min(0.4, player.total_damage / 1500)
        self.max_hp = int(self.max_hp * strength)
        self.hp = self.max_hp
        self.dmg *= (1 + (strength - 1) * 0.4)

    def _common_update(self, dt, game):
        if self.dead:
            return False
        p = game.player
        self.flash = max(0, self.flash - dt)
        self.wobble += dt * 2.2
        self.anim_t += dt
        self.action_t -= dt
        self.atk_timer = max(0, self.atk_timer - dt)
        self.elements.update(dt, self, game)
        if not self.enraged:
            self.enrage_timer -= dt
            if self.enrage_timer <= 0:
                self.enraged = True
                self.speed *= 1.25
                self.atk_cd = max(0.3, self.atk_cd * 0.7)
                game.flash_msg("BOSS 狂暴！")
                game.audio.play("boss")
        if self.hp <= 0 or self.dead:
            return False
        if self.phase == 1 and self.hp < self.max_hp * 0.66:
            self.phase = 2
            self.speed *= 1.15
            game.flash_msg("BOSS 二阶段！")
            game.shake = min(15, game.shake + 10)
            game.burst(self.x, self.y, (255, 140, 60), 40)
        elif self.phase == 2 and self.hp < self.max_hp * 0.33:
            self.phase = 3
            self.speed *= 1.5
            game.flash_msg("BOSS 最终阶段！移速 +50%")
            game.shake = min(15, game.shake + 12)
            game.burst(self.x, self.y, (255, 60, 60), 60)
            self.meteor_timer = 8.0

        # 修改 8：每 10 秒生成 6 个回血球
        self.orb_timer -= dt
        if self.orb_timer <= 0:
            self.orb_timer = 10.0
            for i in range(6):
                a = i * TAU / 6 + random.uniform(-0.2, 0.2)
                ox = self.x + math.cos(a) * 140
                oy = self.y + math.sin(a) * 140
                if not circle_free(game.room.grid, ox, oy, 14):
                    ox, oy = self.x, self.y
                orb = BossOrb(ox, oy, self)
                self.orbs.append(orb)
                game.boss_orbs.append(orb)
            game.flash_msg("⚠ BOSS 生成 6 个回血球！20 秒内击破！")
            game.audio.play("spawn")
        self.orbs = [o for o in self.orbs if not o.dead]

        self.laser_timer -= dt
        if self.laser_warning is None and self.laser_timer <= 0 and p.alive:
            ang = math.atan2(p.y - self.y, p.x - self.x)
            self.laser_warning = {
                "ang": ang, "x": self.x, "y": self.y, "timer": 3.0,
            }
            game.flash_msg("⚠ BOSS 激光锁定！")
            game.audio.play("charge")
        if self.laser_warning is not None:
            lw = self.laser_warning
            lw["timer"] -= dt
            if lw["timer"] <= 0:
                end_x = lw["x"] + math.cos(lw["ang"]) * 900
                end_y = lw["y"] + math.sin(lw["ang"]) * 900
                if _point_on_segment(p.x, p.y, lw["x"], lw["y"], end_x, end_y, 30):
                    p.hurt(p.max_hp * 0.2, game, lw["x"], lw["y"], bypass_iframe=True)
                    game.flash_msg("被激光击中！")
                game.lightnings.append(LightningBolt(end_x, end_y))
                game.lightnings.append(LightningBolt(lw["x"], lw["y"]))
                game.shake = min(20, game.shake + 12)
                game.audio.play("lightning")
                self.laser_warning = None
                self.laser_timer = 20.0

        self.pull_timer -= dt
        self.teleport_timer -= dt
        if self.pull_timer <= 0 and p.alive and not self.pull_active:
            self.pull_active = True
            self.pull_duration = 1.0
            self.pull_timer = 12.0
            game.flash_msg("⚠ BOSS 吸附！")
            game.audio.play("charge")
        if self.pull_active:
            self.pull_duration -= dt
            if p.alive:
                dx = self.x - p.x
                dy = self.y - p.y
                d = math.hypot(dx, dy) or 0.001
                if d < 400:
                    p.x += dx / d * 200 * dt
                    p.y += dy / d * 200 * dt
            if self.pull_duration <= 0:
                self.pull_active = False
        if self.teleport_timer <= 0 and p.alive:
            self.teleport_timer = 8.0
            ang = p.facing + random.uniform(-0.3, 0.3)
            new_x = p.x + math.cos(ang) * 80
            new_y = p.y + math.sin(ang) * 80
            if circle_free(game.room.grid, new_x, new_y, self.r):
                game.burst(self.x, self.y, (200, 80, 255), 20)
                self.x = new_x
                self.y = new_y
                game.burst(self.x, self.y, (200, 80, 255), 20)
                game.flash_msg("BOSS 闪现至身后！")
                game.audio.play("spawn")

        if self.phase >= 2:
            self.clone_timer -= dt
            if self.clone_timer <= 0:
                self.clone_timer = 20.0
                for i in range(2):
                    a = random.uniform(0, TAU)
                    cx = self.x + math.cos(a) * 100
                    cy = self.y + math.sin(a) * 100
                    if not circle_free(game.room.grid, cx, cy, 26):
                        cx, cy = self.x, self.y
                    clone = BossClone(cx, cy, game.floor, self.kind, self.max_hp * 0.1)
                    self.clones.append(clone)
                    game.room.enemies.append(clone)
                game.flash_msg("BOSS 召唤分身！")
                game.audio.play("spawn")

        if self.phase >= 3:
            self.meteor_timer -= dt
            if self.meteor_warning is None and self.meteor_timer <= 0 and p.alive:
                safe_w = W * 0.45
                safe_h = H * 0.45
                safe_x = random.uniform(0, W - safe_w)
                safe_y = random.uniform(0, H - safe_h)
                meteors = []
                for _ in range(20):
                    for _try in range(20):
                        mx = random.uniform(50, W - 50)
                        my = random.uniform(50, H - 50)
                        if safe_x < mx < safe_x + safe_w and safe_y < my < safe_y + safe_h:
                            continue
                        meteors.append((mx, my))
                        break
                self.meteor_warning = {
                    "safe_rect": (safe_x, safe_y, safe_w, safe_h),
                    "timer": 4.0, "meteors": meteors,
                }
                game.flash_msg("⚠ 全屏陨石降临！寻找安全区！")
                game.audio.play("boss")
            if self.meteor_warning is not None:
                mw = self.meteor_warning
                mw["timer"] -= dt
                if mw["timer"] <= 0:
                    sx, sy, sw, sh = mw["safe_rect"]
                    if not (sx < p.x < sx + sw and sy < p.y < sy + sh):
                        p.hurt(p.max_hp * 0.5, game, p.x, p.y, bypass_iframe=True)
                        game.flash_msg("被陨石击中！")
                    for (mx, my) in mw["meteors"]:
                        game.burst(mx, my, (255, 120, 60), 8)
                        game.shockwaves.append(Shockwave(mx, my, 40, (255, 100, 50), 0.4))
                    game.shake = 20
                    game.audio.play("explode")
                    self.meteor_warning = None
                    self.meteor_timer = 15.0

        if abs(self.kx) > 3 or abs(self.ky) > 3:
            try_move(self, self.kx * dt, self.ky * dt, game.room.grid)
            self.kx *= 0.88
            self.ky *= 0.88
        else:
            self.kx = self.ky = 0
        if not p.alive:
            return False
        return True

    def die(self, game):
        if self.dead:
            return
        self.dead = True
        # 清空球体
        for o in self.orbs:
            o.dead = True
        self.orbs = []
        game.player.kills += 1
        game.player.gain_xp(self.xp_val, game)
        game.drop_gold(self.x, self.y, self.gold_val)
        game.burst(self.x, self.y, self.color, 60)
        game.shake = 15
        game.flash_msg("BOSS 被击败！")
        game.audio.play("boss")
        for _ in range(3):
            drop = random.choice(BOSS_DROPS)
            dx = self.x + random.uniform(-40, 40)
            dy = self.y + random.uniform(-40, 40)
            game.items.append(BossDrop(dx, dy, drop[0], drop[1], drop[2], drop[3], drop[4], drop[5]))
        for _ in range(8):
            game.coins.append(Coin(self.x + random.uniform(-40, 40), self.y + random.uniform(-40, 40), 25))
        pool = [r for r in RELICS if RELICS[r]["rarity"] in ("rare", "legendary") and r not in game.player.relics]
        if pool and random.random() < 0.9:
            game.add_relic(random.choice(pool))
        for _ in range(2):
            kind = random.choice(list(GEM_CONFIG.keys()))
            game.items.append(Gem(self.x + random.uniform(-50, 50), self.y + random.uniform(-50, 50), kind))
        game.room.cleared = True
        game.room.portal = Portal((COLS // 2) * TILE, 2.4 * TILE)

    def _draw_base(self, surf, main_col):
        self.elements.draw_aura(surf, self.x, self.y, self.r + 8)
        bob = math.sin(self.wobble) * 3
        px = int(self.x)
        py = int(self.y + bob)
        pygame.draw.ellipse(surf, (20, 10, 16), (int(self.x - self.r * 1.05), int(self.y + self.r * 0.6), int(self.r * 2.1), int(self.r * 0.9)))
        base_col = (255, 255, 255) if self.flash > 0 else main_col
        if self.phase == 1:
            col = base_col
        elif self.phase == 2:
            col = lerp_color(base_col, (255, 180, 80), 0.35)
        else:
            col = lerp_color(base_col, (255, 255, 120), 0.5)
        if self.laser_warning is not None:
            lw = self.laser_warning
            end_x = lw["x"] + math.cos(lw["ang"]) * 900
            end_y = lw["y"] + math.sin(lw["ang"]) * 900
            alpha = int(100 * (1 - lw["timer"] / 3.0))
            tmp = pygame.Surface((W, H), pygame.SRCALPHA)
            pygame.draw.line(tmp, (255, 60, 60, 120), (lw["x"], lw["y"]), (end_x, end_y), 6)
            pygame.draw.line(tmp, (255, 200, 200, alpha), (lw["x"], lw["y"]), (end_x, end_y), 2)
            surf.blit(tmp, (0, 0))
        if self.meteor_warning is not None:
            mw = self.meteor_warning
            sx, sy, sw, sh = mw["safe_rect"]
            tmp = pygame.Surface((W, H), pygame.SRCALPHA)
            pygame.draw.rect(tmp, (100, 255, 150, 60), (sx, sy, sw, sh))
            pygame.draw.rect(tmp, (100, 255, 150, 180), (sx, sy, sw, sh), 3)
            for (mx, my) in mw["meteors"]:
                a = int(100 * (1 - mw["timer"] / 4.0))
                pygame.draw.circle(tmp, (255, 60, 30, a), (int(mx), int(my)), 30)
                pygame.draw.circle(tmp, (255, 200, 100, a + 50), (int(mx), int(my)), 15)
            surf.blit(tmp, (0, 0))
        if self.phase >= 2:
            pulse = 0.5 + 0.5 * math.sin(self.wobble * 4)
            ring_col = (255, 180, 80) if self.phase == 2 else (255, 100, 80)
            pygame.draw.circle(surf, ring_col, (px, py), self.r + 14, max(2, int(5 * pulse)))
        if self.enraged:
            pygame.draw.circle(surf, (255, 50, 50), (px, py), self.r + 22, 3)
        for o in self.orbs:
            o.draw(surf)
        return px, py, col

def _point_on_segment(px, py, x1, y1, x2, y2, width):
    dx = x2 - x1
    dy = y2 - y1
    L2 = dx * dx + dy * dy
    if L2 == 0:
        return dist(px, py, x1, y1) < width
    t = ((px - x1) * dx + (py - y1) * dy) / L2
    t = max(0, min(1, t))
    nx = x1 + t * dx
    ny = y1 + t * dy
    return dist(px, py, nx, ny) < width

class BossClone(Enemy):
    def __init__(self, x, y, floor, kind, hp_val):
        super().__init__(x, y, "brute", floor)
        self.kind = kind
        self.r = 26
        self.max_hp = int(hp_val)
        self.hp = self.max_hp
        self.speed = 100
        self.dmg = (15 + 3 * floor) * 1.3
        self.color = (180, 100, 200)
        self.is_boss = False
        self.is_clone = True
        self.pattern = "swing"
        self.reach = 50
        self.atk_cd = 1.5
        self.xp_val = 50
        self.gold_val = 20

    def die(self, game):
        if self.dead:
            return
        self.dead = True
        game.player.kills += 1
        game.player.gain_xp(self.xp_val, game)
        game.drop_gold(self.x, self.y, self.gold_val)
        game.burst(self.x, self.y, self.color, 20)
        game.audio.play("hit")

class BossGuardian(BossBase):
    def __init__(self, x, y, floor):
        super().__init__(x, y, floor, "guardian")
        self.color = (236, 70, 92)

    def update(self, dt, game):
        if not self._common_update(dt, game):
            return
        p = game.player
        dx = p.x - self.x
        dy = p.y - self.y
        d = math.hypot(dx, dy) or 0.001
        if self.action == "idle":
            self.facing = math.atan2(dy, dx)
            if d > 95:
                try_move(self, dx / d * self.speed * dt, dy / d * self.speed * dt, game.room.grid)
            if self.action_t <= 0:
                self._choose()
        elif self.action == "charge":
            try_move(self, self.cvx * dt, self.cvy * dt, game.room.grid)
            if dist(self.x, self.y, p.x, p.y) < self.r + p.r + 8:
                p.hurt(self.dmg * 0.85, game, self.x, self.y)
            if self.action_t <= 0:
                self.action = "idle"
                self.action_t = 1.0 if self.phase >= 2 else 1.2
        elif self.action == "cast":
            if self.action_t <= 0:
                n = 18 if self.phase >= 2 else 16
                off = random.uniform(0, TAU)
                spd = 240 if self.phase >= 2 else 215
                for i in range(n):
                    a = off + i * TAU / n
                    game.projectiles.append(Projectile(
                        self.x + math.cos(a) * (self.r + 8), self.y + math.sin(a) * (self.r + 8),
                        math.cos(a) * spd, math.sin(a) * spd,
                        self.dmg * 0.6, False, (255, 90, 120), 8, 2.6, True, element="dark",
                    ))
                self.action = "idle"
                self.action_t = 1.4 if self.phase >= 2 else 1.7
        elif self.action == "windup":
            self.facing = math.atan2(dy, dx)
            if self.action_t <= 0:
                a = math.atan2(dy, dx)
                self.cvx = math.cos(a) * 640
                self.cvy = math.sin(a) * 640
                self.action = "charge"
                self.action_t = 0.55
        elif self.action == "summon":
            if self.action_t <= 0:
                n = 3 if self.phase >= 2 else 2
                pool = ["slime", "goblin", "bat"]
                if self.phase >= 2:
                    pool.append("archer")
                for _ in range(n):
                    a = random.uniform(0, TAU)
                    r = random.uniform(60, 110)
                    sx = self.x + math.cos(a) * r
                    sy = self.y + math.sin(a) * r
                    if is_wall(game.room.grid, sx, sy):
                        sx, sy = find_spawn(game.room.grid, self.x, self.y, 30)
                    game.room.enemies.append(Enemy(sx, sy, random.choice(pool), max(1, game.floor)))
                self.action = "idle"
                self.action_t = 1.6
        elif self.action == "spiral":
            if self.action_t <= 0:
                a0 = random.uniform(0, TAU)
                for i in range(12):
                    a = a0 + i * TAU / 6
                    game.projectiles.append(Projectile(
                        self.x + math.cos(a) * (self.r + 8), self.y + math.sin(a) * (self.r + 8),
                        math.cos(a) * 260, math.sin(a) * 260,
                        self.dmg * 0.5, False, (255, 80, 180), 7, 2.5, True, element="dark",
                    ))
                self.action = "idle"
                self.action_t = 1.8

    def _choose(self):
        r = random.random()
        if self.phase == 1:
            if r < 0.35:
                self.action = "windup"
                self.action_t = 0.62
            elif r < 0.70:
                self.action = "cast"
                self.action_t = 0.72
            else:
                self.action = "summon"
                self.action_t = 0.55
        elif self.phase == 2:
            if r < 0.28:
                self.action = "windup"
                self.action_t = 0.45
            elif r < 0.50:
                self.action = "cast"
                self.action_t = 0.55
            elif r < 0.65:
                self.action = "summon"
                self.action_t = 0.42
            else:
                self.action = "spiral"
                self.action_t = 0.5
        else:
            if r < 0.25:
                self.action = "windup"
                self.action_t = 0.35
            elif r < 0.45:
                self.action = "cast"
                self.action_t = 0.45
            elif r < 0.60:
                self.action = "summon"
                self.action_t = 0.35
            else:
                self.action = "spiral"
                self.action_t = 0.4

    def draw(self, surf):
        if self.dead:
            return
        px, py, col = self._draw_base(surf, self.color)
        pygame.draw.circle(surf, darken(col, 0.4), (px, py), self.r + 8)
        for i in range(8):
            a = self.wobble * 0.8 + i * math.pi / 4
            ex = px + math.cos(a) * (self.r + 22)
            ey = py + math.sin(a) * (self.r + 22)
            pygame.draw.line(surf, darken(col, 0.5), (px, py), (int(ex), int(ey)), 5)
            pygame.draw.circle(surf, darken(col, 0.3), (int(ex), int(ey)), 4)
        pygame.draw.circle(surf, col, (px, py), self.r)
        pygame.draw.circle(surf, (20, 10, 16), (px, py), self.r, 4)
        pygame.draw.circle(surf, (80, 20, 40), (px, py), int(self.r * 0.65))
        core_pulse = 0.6 + 0.4 * math.sin(self.wobble * 6)
        pygame.draw.circle(surf, (255, 220, 60), (px, py), int(self.r * 0.3 * core_pulse + 3))
        pygame.draw.circle(surf, (255, 255, 200), (px, py), int(self.r * 0.15 * core_pulse + 1))
        ex = math.cos(self.facing) * 5
        ey = math.sin(self.facing) * 4
        eye_col = (255, 220, 64) if self.phase == 1 else ((255, 180, 80) if self.phase == 2 else (255, 80, 80))
        pygame.draw.circle(surf, eye_col, (int(px - self.r * 0.32 + ex), int(py - self.r * 0.18 + ey)), 5)
        pygame.draw.circle(surf, eye_col, (int(px + self.r * 0.32 + ex), int(py - self.r * 0.18 + ey)), 5)

class BossDragon(BossBase):
    def __init__(self, x, y, floor):
        super().__init__(x, y, floor, "dragon")
        self.color = (200, 80, 40)
        self.r = 38
        self.max_hp = int(self.max_hp * 0.95)
        self.hp = self.max_hp
        self.speed = 95
        self.flyer = True
        self.flame_duration = 0.0
        self.flame_dir = 0.0
        self.flame_tick = 0.0
        self.dive_timer = 0.0
        self.dive_vx = 0.0
        self.dive_vy = 0.0
        self.dragon_breath_count = 10

    def update(self, dt, game):
        if not self._common_update(dt, game):
            return
        p = game.player
        dx = p.x - self.x
        dy = p.y - self.y
        d = math.hypot(dx, dy) or 0.001
        if self.flame_duration > 0:
            self.flame_duration -= dt
            self.flame_tick -= dt
            if self.flame_tick <= 0:
                self.flame_tick = 0.12
                for i in range(self.dragon_breath_count):
                    off = (i - self.dragon_breath_count / 2) * 0.1
                    a = self.flame_dir + off
                    game.projectiles.append(Projectile(
                        self.x + math.cos(a) * (self.r + 8), self.y + math.sin(a) * (self.r + 8),
                        math.cos(a) * 320, math.sin(a) * 320,
                        self.dmg * 0.55, False, (255, 120, 40), 7, 1.5, True, element="fire",
                    ))
            return
        if self.action == "idle":
            self.facing = math.atan2(dy, dx)
            perp = math.atan2(dy, dx) + math.pi / 2
            nx = self.x + math.cos(perp) * self.speed * 0.5 * dt
            ny = self.y + math.sin(perp) * self.speed * 0.5 * dt
            if not is_wall(game.room.grid, nx, ny):
                self.x = clamp(nx, TILE * 1.5, W - TILE * 1.5)
                self.y = clamp(ny, TILE * 1.5, H - TILE * 1.5)
            if self.action_t <= 0:
                self._choose()
        elif self.action == "flame":
            self.facing = math.atan2(dy, dx)
            if self.action_t <= 0:
                self.flame_duration = 1.5
                self.flame_dir = math.atan2(dy, dx)
                self.flame_tick = 0
                game.flash_msg("龙息！")
                self.action = "flame_active"
                self.action_t = 1.5
        elif self.action == "flame_active":
            if self.action_t <= 0:
                self.action = "idle"
                self.action_t = 1.2
        elif self.action == "dive_prep":
            self.facing = math.atan2(dy, dx)
            if self.action_t <= 0:
                a = math.atan2(dy, dx)
                self.dive_vx = math.cos(a) * 800
                self.dive_vy = math.sin(a) * 800
                self.dive_timer = 0.6
                self.action = "diving"
                self.action_t = 0.6
        elif self.action == "diving":
            self.dive_timer -= dt
            steps = 6
            for _ in range(steps):
                nx = self.x + self.dive_vx * dt / steps
                ny = self.y + self.dive_vy * dt / steps
                if not is_wall(game.room.grid, nx, ny):
                    self.x = clamp(nx, TILE * 1.5, W - TILE * 1.5)
                    self.y = clamp(ny, TILE * 1.5, H - TILE * 1.5)
                else:
                    self.dive_vx = -self.dive_vx * 0.5
                    self.dive_vy = -self.dive_vy * 0.5
            if dist(self.x, self.y, p.x, p.y) < self.r + p.r + 8:
                p.hurt(self.dmg * 1.5, game, self.x, self.y)
            if self.dive_timer <= 0:
                self.action = "idle"
                self.action_t = 1.0
        elif self.action == "tail_sweep":
            if self.action_t <= 0:
                game.shockwaves.append(Shockwave(self.x, self.y, 180, (255, 150, 60), 0.4))
                if dist(self.x, self.y, p.x, p.y) < 180:
                    p.hurt(self.dmg * 1.2, game, self.x, self.y)
                    a = math.atan2(p.y - self.y, p.x - self.x)
                    knockback_entity(p, a, 100, game.room.grid)
                self.action = "idle"
                self.action_t = 1.3

    def _choose(self):
        r = random.random()
        if self.phase == 1:
            if r < 0.5:
                self.action = "flame"
                self.action_t = 0.7
            elif r < 0.8:
                self.action = "dive_prep"
                self.action_t = 0.5
            else:
                self.action = "tail_sweep"
                self.action_t = 0.6
        else:
            if r < 0.45:
                self.action = "flame"
                self.action_t = 0.5
            elif r < 0.7:
                self.action = "dive_prep"
                self.action_t = 0.4
            else:
                self.action = "tail_sweep"
                self.action_t = 0.5

    def draw(self, surf):
        if self.dead:
            return
        px, py, col = self._draw_base(surf, self.color)
        wing_flap = math.sin(self.wobble * 6) * 15
        pygame.draw.polygon(surf, darken(col, 0.5), [
            (px - self.r * 0.6, py - 5), (px - self.r - 30, py - 20 + wing_flap),
            (px - self.r - 35, py + 10 + wing_flap * 0.5), (px - self.r * 0.4, py + 15),
        ])
        pygame.draw.polygon(surf, darken(col, 0.5), [
            (px + self.r * 0.6, py - 5), (px + self.r + 30, py - 20 + wing_flap),
            (px + self.r + 35, py + 10 + wing_flap * 0.5), (px + self.r * 0.4, py + 15),
        ])
        pygame.draw.ellipse(surf, darken(col, 0.4), (px - self.r, py - self.r + 4, self.r * 2, self.r * 1.7))
        pygame.draw.ellipse(surf, col, (px - self.r + 2, py - self.r + 6, self.r * 2 - 4, self.r * 1.5))
        head_x = px + math.cos(self.facing) * self.r * 0.7
        head_y = py + math.sin(self.facing) * self.r * 0.7
        pygame.draw.circle(surf, darken(col, 0.3), (int(head_x), int(head_y)), int(self.r * 0.65))
        pygame.draw.circle(surf, col, (int(head_x), int(head_y)), int(self.r * 0.6))
        ex = math.cos(self.facing + 0.3) * 5
        ey = math.sin(self.facing + 0.3) * 4
        eye_col = (255, 240, 100) if self.phase == 1 else ((255, 150, 80) if self.phase == 2 else (255, 50, 50))
        pygame.draw.circle(surf, eye_col, (int(head_x - 5 + ex), int(head_y - 3 + ey)), 4)
        pygame.draw.circle(surf, eye_col, (int(head_x + 5 + ex), int(head_y - 3 + ey)), 4)
        pygame.draw.circle(surf, (255, 255, 255), (int(head_x - 5 + ex), int(head_y - 3 + ey)), 2)
        pygame.draw.circle(surf, (255, 255, 255), (int(head_x + 5 + ex), int(head_y - 3 + ey)), 2)

def make_boss(x, y, floor, player):
    boss = random.choice([BossGuardian, BossDragon])(x, y, floor)
    boss.scale_to(player)
    return boss

# ============================================================
# 16. Boss 登场动画
# ============================================================
class BossIntro:
    def __init__(self, game, boss):
        self.game = game
        self.boss = boss
        self.t = 0.0
        self.duration = 2.5
        self.revealed = False

    def update(self, dt):
        self.t += dt
        return self.t < self.duration

    def draw(self, surf):
        a = clamp(self.t / self.duration, 0, 1)
        if a < 0.3:
            flash = int(255 * (a / 0.3) * 0.7)
            surf.fill((flash, 0, 0))
        elif a < 0.6:
            dark = int(255 * (1 - (a - 0.3) / 0.3) * 0.95)
            ov = pygame.Surface((W, H))
            ov.fill((0, 0, 0))
            ov.set_alpha(dark)
            surf.blit(ov, (0, 0))
        else:
            dark = int(255 * (1 - (a - 0.6) / 0.4))
            ov = pygame.Surface((W, H))
            ov.fill((0, 0, 0))
            ov.set_alpha(max(80, dark))
            surf.blit(ov, (0, 0))
        alpha = int(255 * min(1.0, a * 3))
        name = {"guardian": "深渊守卫", "dragon": "熔岩飞龙"}.get(self.boss.kind, "BOSS")
        draw_text(surf, name, 64, (255, 80, 100), (W // 2, H // 2 - 40), center=True, bold=True, alpha=alpha)
        draw_text(surf, "出 现 了", 32, (255, 220, 150), (W // 2, H // 2 + 20), center=True, bold=True, alpha=alpha)

# ============================================================
# 17. 房间
# ============================================================
class Room:
    def __init__(self, kind, floor, game):
        self.kind = kind
        self.floor = floor
        self.game = game
        self.grid = gen_grid()
        self.enemies = []
        self.torches = []
        self.variants = [[random.random() for _ in range(COLS)] for _ in range(ROWS)]
        self.cleared = False
        self.portal = None
        self.chests = []
        self.traps = []
        self.barrels = []
        self.lava_pools = []
        self.element_altars = []
        self.arena_core = None
        self.wave_timer = 0.0
        self.wave_spawn_timer = 0.0
        self.wave_count = 0
        self.wave_total_time = 0.0
        self.no_skills = False
        self.curse_timer = 0.0
        self.curse_active = False
        self.relic_choices = []
        self.arena_stage = 0
        self.arena_total = 3
        self.portal_safety_timer = 0.0
        self.cleared_timer = 0.0
        self.reverse_controls = False
        self.parkour_timer = 25.0
        self.fake_portals = []
        self.real_portal = None
        self.parkour_collapsed = False
        self.slow_traps = []
        self.mine_timer = 10.0
        self.mine_grace = True
        self.mine_cooldown = 0.0
        self.mine_x = (COLS // 2) * TILE
        self.mine_y = (ROWS // 2) * TILE
        self.hunt_sequence = []
        self.hunt_index = 0
        self.hunt_killed_count = {}

        self.gen_torches()
        self.spawn_enemies(game)
        self.spawn_traps()
        self.build_background()
        self._ensure_portal_logic()

    def _ensure_portal_logic(self):
        if self.kind in ("element_altar", "treasure"):
            self.portal = Portal((COLS // 2) * TILE, 2.4 * TILE)

    def gen_torches(self):
        target = random.randint(2, 4)
        tries = 0
        used = []
        while len(self.torches) < target and tries < 500:
            tries += 1
            cx = random.randint(1, COLS - 2)
            cy = random.randint(1, ROWS - 2)
            if self.grid[cy][cx]:
                continue
            near = (not self.grid[cy + 1][cx]) or (not self.grid[cy - 1][cx]) or (not self.grid[cy][cx + 1]) or (not self.grid[cy][cx - 1])
            if not near:
                continue
            if any(dist((cx + 0.5) * TILE, (cy + 0.5) * TILE, px, py) < 200 for px, py in used):
                continue
            tx = (cx + 0.5) * TILE
            ty = (cy + 0.5) * TILE
            self.torches.append([tx, ty, random.uniform(0, TAU)])
            used.append((tx, ty))

    def spawn_enemies(self, game):
        px = (COLS // 2) * TILE
        py = (ROWS - 3) * TILE
        if self.kind == "combat":
            # 修改 4：数量更密集
            count = 4 + self.floor * 2 + random.randint(1, 3)
            kinds = FLOOR_UNLOCK.get(min(self.floor, 5), ["slime", "goblin"])
            for _ in range(count):
                sx, sy = find_spawn(self.grid, px, py, 150)
                e = Enemy(sx, sy, random.choice(kinds), self.floor)
                if random.random() < 0.15 + 0.03 * self.floor:
                    e.make_elite(game)
                self.enemies.append(e)
        elif self.kind == "boss":
            boss = make_boss((COLS // 2) * TILE, 3.6 * TILE, self.floor, game.player)
            self.enemies.append(boss)
            game.boss_intro = BossIntro(game, boss)
        elif self.kind == "wave":
            self.wave_total_time = max(20, 32 - self.floor * 2)
            self.wave_timer = self.wave_total_time
            self.wave_spawn_timer = 1.0
        elif self.kind == "vault":
            cx = COLS // 2 * TILE
            cy = ROWS // 2 * TILE
            for i in range(6):
                a = i * TAU / 6
                bx = cx + math.cos(a) * 120
                by = cy + math.sin(a) * 120
                if not is_wall(self.grid, bx, by):
                    self.chests.append(Chest(bx, by))
            kinds = FLOOR_UNLOCK.get(min(self.floor, 5), ["slime"])
            for _ in range(3 + self.floor // 2):
                sx, sy = find_spawn(self.grid, px, py, 100)
                e = Enemy(sx, sy, random.choice(kinds), self.floor)
                e.make_elite(game)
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
        elif self.kind == "trial":
            self.no_skills = True
            count = 3 + self.floor
            kinds = FLOOR_UNLOCK.get(min(self.floor, 5), ["slime"])
            for _ in range(count):
                sx, sy = find_spawn(self.grid, px, py, 170)
                e = Enemy(sx, sy, random.choice(kinds), self.floor)
                e.make_elite(game)
                self.enemies.append(e)
        elif self.kind == "relic_choice":
            pool = [r for r in RELICS if r not in game.player.relics and (RELICS[r]["rarity"] != "legendary" or self.floor >= 3)]
            random.shuffle(pool)
            self.relic_choices = pool[:4]
            self.portal = Portal((COLS // 2) * TILE, 2.4 * TILE)
        elif self.kind == "curse_trial":
            self.curse_timer = 30.0
            self.curse_active = True
            count = 4 + self.floor
            kinds = FLOOR_UNLOCK.get(min(self.floor, 5), ["slime"])
            for _ in range(count):
                sx, sy = find_spawn(self.grid, px, py, 150)
                e = Enemy(sx, sy, random.choice(kinds), self.floor)
                if random.random() < 0.3:
                    e.make_elite(game)
                self.enemies.append(e)
        elif self.kind == "arena":
            self.arena_core = ArenaCore((COLS // 2) * TILE, 3.6 * TILE)
            self.spawn_arena_wave(game)
        elif self.kind == "reverse_parkour":
            self.reverse_controls = True
            self.parkour_timer = 25.0
            corners = [
                (TILE * 2, TILE * 2),
                (W - TILE * 3, TILE * 2),
                (TILE * 2, H - TILE * 3),
                (W - TILE * 3, H - TILE * 3),
                (W // 2, TILE * 2),
            ]
            real_idx = random.randint(0, 4)
            for i, (cx, cy) in enumerate(corners):
                if i == real_idx:
                    self.real_portal = Portal(cx, cy)
                    self.portal = self.real_portal
                else:
                    self.fake_portals.append(FakePortal(cx, cy))
            for _ in range(8):
                cx = random.randint(3, COLS - 4)
                cy = random.randint(3, ROWS - 4)
                if self.grid[cy][cx]:
                    continue
                if abs(cx - COLS // 2) < 3 and abs(cy - (ROWS - 3)) < 3:
                    continue
                self.slow_traps.append(SlowTrap((cx + 0.5) * TILE, (cy + 0.5) * TILE))
            count = 3 + self.floor
            kinds = FLOOR_UNLOCK.get(min(self.floor, 5), ["slime"])
            for _ in range(count):
                sx, sy = find_spawn(self.grid, px, py, 200)
                e = Enemy(sx, sy, random.choice(kinds), self.floor)
                self.enemies.append(e)
        elif self.kind == "mine":
            self.mine_timer = 10.0
            self.mine_grace = True
            self.mine_cooldown = 0.0
            guard_kinds = ["brute", "demonling", "shield", "necromancer", "silencer", "leech"]
            num_guards = 3 + self.floor
            for _ in range(num_guards):
                sx, sy = find_spawn(self.grid, px, py, 180)
                kind = random.choice(guard_kinds)
                e = Enemy(sx, sy, kind, self.floor)
                e.percent_dmg = 0.05
                e.max_hp = int(e.max_hp * 2.5)
                e.hp = e.max_hp
                e.xp_val = int(e.xp_val * 2)
                e.gold_val = int(e.gold_val * 2)
                e.make_elite(game)
                e.percent_dmg = 0.05
                self.enemies.append(e)
            self.portal = Portal((COLS // 2) * TILE, 2.4 * TILE)
        elif self.kind == "color_hunt":
            num_colors = 5
            color_pool = HUNT_COLORS[:num_colors]
            self.hunt_sequence = [c[0] for c in color_pool]
            self.hunt_index = 0
            self.hunt_killed_count = {}
            kinds = FLOOR_UNLOCK.get(min(self.floor, 5), ["slime"])
            for i, (cname, ccol, ccn) in enumerate(color_pool):
                for _ in range(2):
                    sx, sy = find_spawn(self.grid, px, py, 150)
                    e = Enemy(sx, sy, random.choice(kinds), self.floor)
                    e.hunt_color = ccol
                    e.hunt_color_name = ccn
                    e.color = ccol
                    self.enemies.append(e)
        elif self.kind == "treasure":
            for _ in range(random.randint(3, 5)):
                cx = random.randint(3, COLS - 4)
                cy = random.randint(3, ROWS - 4)
                if self.grid[cy][cx]:
                    continue
                self.chests.append(Chest((cx + 0.5) * TILE, (cy + 0.5) * TILE))

    def on_color_hunt_kill(self, enemy, game):
        if not self.hunt_sequence:
            return False
        if self.hunt_index >= len(self.hunt_sequence):
            return False
        target = self.hunt_sequence[self.hunt_index]
        target_name = ""
        for cn, cc, ccn in HUNT_COLORS:
            if cn == target:
                target_name = ccn
                break
        if enemy.hunt_color_name != target_name:
            return True
        if not hasattr(self, "hunt_killed_count"):
            self.hunt_killed_count = {}
        self.hunt_killed_count[target_name] = self.hunt_killed_count.get(target_name, 0) + 1
        game.flash_msg("✓ 击杀 %s 成功 (%d/2)" % (enemy.hunt_color_name, self.hunt_killed_count[target_name]))
        if self.hunt_killed_count[target_name] >= 2:
            self.hunt_index += 1
            if self.hunt_index >= len(self.hunt_sequence):
                self.cleared = True
                self.portal = Portal((COLS // 2) * TILE, 2.4 * TILE)
                game.flash_msg("颜色猎杀完成！")
                game.player.gold += 100 + self.floor * 30
        return False

    def spawn_arena_wave(self, game):
        px = (COLS // 2) * TILE
        py = (ROWS - 3) * TILE
        kinds = FLOOR_UNLOCK.get(min(self.floor, 5), ["slime"])
        count = 2 + self.arena_stage
        for _ in range(count):
            sx, sy = find_spawn(self.grid, px, py, 150)
            e = Enemy(sx, sy, random.choice(kinds), self.floor)
            if random.random() < 0.2:
                e.make_elite(game)
            self.enemies.append(e)
        game.flash_msg("竞技场 第 %d/%d 波" % (self.arena_stage + 1, self.arena_total))

    def spawn_traps(self):
        num_spikes = random.randint(6, 12)
        num_barrels = random.randint(5, 10)
        num_slow = random.randint(4, 8)
        if self.kind == "boss":
            num_spikes = random.randint(2, 5)
            num_barrels = random.randint(2, 5)
            num_slow = random.randint(2, 4)
        for _ in range(num_spikes):
            cx = random.randint(2, COLS - 3)
            cy = random.randint(2, ROWS - 3)
            if self.grid[cy][cx]:
                continue
            if abs(cx - COLS // 2) < 3 and abs(cy - ROWS + 3) < 3:
                continue
            self.traps.append(SpikeTrap((cx + 0.5) * TILE, (cy + 0.5) * TILE))
        for _ in range(num_barrels):
            cx = random.randint(2, COLS - 3)
            cy = random.randint(2, ROWS - 3)
            if self.grid[cy][cx]:
                continue
            self.barrels.append(Barrel((cx + 0.5) * TILE, (cy + 0.5) * TILE))
        for _ in range(num_slow):
            cx = random.randint(2, COLS - 3)
            cy = random.randint(2, ROWS - 3)
            if self.grid[cy][cx]:
                continue
            self.slow_traps.append(SlowTrap((cx + 0.5) * TILE, (cy + 0.5) * TILE))

    def build_background(self):
        bg = pygame.Surface((W, H))
        bg.fill(C_BG)
        for cy in range(ROWS):
            for cx in range(COLS):
                x = cx * TILE
                y = cy * TILE
                if self.grid[cy][cx]:
                    pygame.draw.rect(bg, C_WALL, (x, y, TILE, TILE))
                    pygame.draw.rect(bg, C_WALL_LO, (x, y + TILE - 6, TILE, 6))
                    pygame.draw.rect(bg, C_WALL_HI, (x, y, TILE, 4))
                    v = self.variants[cy][cx]
                    if v > 0.7:
                        pygame.draw.circle(bg, (70, 58, 52), (x + random.randint(10, 30), y + random.randint(10, 30)), 3)
                        pygame.draw.circle(bg, (90, 75, 68), (x + random.randint(10, 30), y + random.randint(10, 30)), 2)
                    elif v > 0.55:
                        pygame.draw.line(bg, C_WALL_LO, (x + 6, y + 10), (x + TILE - 6, y + 10), 1)
                else:
                    v = self.variants[cy][cx]
                    c = lerp_color(C_FLOOR_A, C_FLOOR_B, v)
                    pygame.draw.rect(bg, c, (x, y, TILE, TILE))
                    pygame.draw.rect(bg, (24, 16, 18), (x, y, TILE, TILE), 1)
                    if v > 0.8:
                        pygame.draw.circle(bg, (90, 30, 20), (x + random.randint(10, 30), y + random.randint(10, 30)), random.randint(2, 4))
                    elif v > 0.6:
                        pygame.draw.line(bg, (60, 30, 25), (x + 5, y + TILE - 5), (x + TILE - 5, y + 5), 1)
        self.bg = bg

    def update(self, dt, game):
        for e in self.enemies:
            e.update(dt, game)
        for c in self.chests:
            c.update(dt)
        if self.portal:
            self.portal.update(dt)
        for a in self.element_altars:
            a.update(dt)
        if self.arena_core:
            self.arena_core.update(dt)
        for trap in self.traps:
            trap.update(dt, game)
        for lp in self.lava_pools:
            lp.update(dt, game)
        for b in self.barrels:
            b.update(dt)
        self.barrels = [b for b in self.barrels if not b.dead]
        for st in self.slow_traps:
            st.update(dt, game)
        if self.kind == "wave" and not self.cleared:
            self.update_wave(dt, game)
        if self.kind == "curse_trial" and not self.cleared and self.curse_active:
            self.curse_timer -= dt
            if any(not e.dead for e in self.enemies):
                game.player.hp -= 2 * dt
                if game.player.hp <= 0 and game.player.alive:
                    game.player.hp = 0
                    game.player.alive = False
                    game.on_player_death()
            else:
                self.curse_active = False
                self.cleared = True
                self.portal = Portal((COLS // 2) * TILE, 2.4 * TILE)
                game.player.gold += 100 + self.floor * 50
                game.player.gain_xp(40 + self.floor * 20, game)
                game.flash_msg("诅咒试炼完成！")
            if self.curse_timer <= 0 and self.curse_active:
                self.curse_active = False
                self.cleared = True
                self.portal = Portal((COLS // 2) * TILE, 2.4 * TILE)
                for e in self.enemies:
                    e.dead = True
                game.flash_msg("时间到！试炼失败")
        if self.kind == "arena" and not self.cleared:
            if all(e.dead for e in self.enemies):
                if self.arena_stage + 1 >= self.arena_total:
                    self.cleared = True
                    self.portal = Portal((COLS // 2) * TILE, 2.4 * TILE)
                    game.player.gold += 100 + self.floor * 50
                    game.player.gain_xp(50 + self.floor * 25, game)
                else:
                    self.arena_stage += 1
                    self.spawn_arena_wave(game)
        if self.kind == "reverse_parkour" and not self.cleared:
            for fp in list(self.fake_portals):
                fp.update(dt)
                if fp.active and dist(game.player.x, game.player.y, fp.x, fp.y) < fp.r + 8:
                    fp.active = False
                    fp.disappear_t = 0.5
                    game.flash_msg("假传送门消失了……")
                    # 修改 2：无惩罚
            for st in self.slow_traps:
                pass
            if not self.parkour_collapsed:
                self.parkour_timer -= dt
                if self.parkour_timer <= 0:
                    self.parkour_collapsed = True
                    self.reverse_controls = False
                    self.fake_portals = []
                    self.real_portal = None
                    self.portal = None
                    game.flash_msg("⚠ 时间结束！房间坍塌，强敌来袭！")
                    game.audio.play("boss")
                    for e in self.enemies:
                        e.dead = True
                    self.enemies = []
                    kinds = FLOOR_UNLOCK.get(min(self.floor, 5), ["slime"])
                    for _ in range(6 + self.floor):
                        sx, sy = find_spawn(self.grid, game.player.x, game.player.y, 100)
                        e = Enemy(sx, sy, random.choice(kinds), self.floor)
                        e.make_elite(game)
                        e.max_hp = int(e.max_hp * 2)
                        e.hp = e.max_hp
                        self.enemies.append(e)
            else:
                if self.enemies and all(e.dead for e in self.enemies):
                    self.cleared = True
                    self.portal = Portal((COLS // 2) * TILE, 2.4 * TILE)
                    game.flash_msg("强敌已清理！")
        if self.kind == "mine":
            self.mine_cooldown = max(0, self.mine_cooldown - dt)
            if self.mine_grace:
                self.mine_timer -= dt
                if self.mine_timer <= 0:
                    self.mine_grace = False
                    game.flash_msg("⚠ 矿山开始侵蚀！每秒 5% 伤害")
            else:
                game.player.hp -= game.player.max_hp * 0.05 * dt
                if game.player.hp <= 0 and game.player.alive:
                    game.player.hp = 0
                    game.player.alive = False
                    game.on_player_death()
        self._portal_safety_check(dt, game)

    def _portal_safety_check(self, dt, game):
        if self.portal is not None:
            return
        if self.cleared:
            self.portal_safety_timer += dt
            if self.portal_safety_timer > 0.6:
                self.portal = Portal((COLS // 2) * TILE, 2.4 * TILE)
                self.portal_safety_timer = 0.0
            return
        if not self.cleared and self.enemies and all(e.dead for e in self.enemies):
            if self.kind not in ("vault", "arena", "wave", "reverse_parkour", "mine", "color_hunt"):
                self.cleared_timer += dt
                if self.cleared_timer > 1.5:
                    self.cleared = True
                    self.portal = Portal((COLS // 2) * TILE, 2.4 * TILE)

    def update_wave(self, dt, game):
        self.wave_timer -= dt
        self.wave_spawn_timer -= dt
        if self.wave_spawn_timer <= 0 and self.wave_timer > 0:
            self.wave_spawn_timer = 3.5
            self.wave_count += 1
            kinds = FLOOR_UNLOCK.get(min(self.floor, 5), ["slime"])
            n = 2 + min(3, self.wave_count // 2)
            for _ in range(n):
                sx, sy = find_spawn(self.grid, game.player.x, game.player.y, 150)
                e = Enemy(sx, sy, random.choice(kinds), self.floor)
                if random.random() < 0.12 + 0.02 * self.floor:
                    e.make_elite(game)
                self.enemies.append(e)
            game.flash_msg("第 %d 波！" % self.wave_count)
        if self.wave_timer <= 0:
            self.cleared = True
            self.portal = Portal((COLS // 2) * TILE, 2.4 * TILE)
            game.player.gold += 30 + self.floor * 20
            game.player.gain_xp(20 + self.floor * 10, game)

    def draw_floor(self, surf):
        surf.blit(self.bg, (0, 0))
        for lp in self.lava_pools:
            lp.draw(surf)
        for st in self.slow_traps:
            st.draw(surf)

    def draw_props(self, surf, now):
        for (tx, ty, ph) in self.torches:
            pygame.draw.polygon(surf, (70, 52, 40), [(tx - 5, ty + 8), (tx + 5, ty + 8), (tx + 3, ty - 2), (tx - 3, ty - 2)])
            f = math.sin(now * 11 + ph) * 0.5 + 0.5
            fh = 12 + f * 8
            tmp = pygame.Surface((60, 60), pygame.SRCALPHA)
            for i in range(28, 0, -1):
                a = int(180 * (i / 28) ** 1.6)
                pygame.draw.circle(tmp, (255, 170, 60, a), (30, 30), i)
            surf.blit(tmp, (int(tx) - 30, int(ty) - 30 - 8))
            pygame.draw.ellipse(surf, (255, 240, 170), (int(tx - 5), int(ty - 8 - fh), 10, int(fh + 6)))
        for trap in self.traps:
            trap.draw(surf)
        for b in self.barrels:
            b.draw(surf)
        for a in self.element_altars:
            a.draw(surf)
        if self.arena_core:
            self.arena_core.draw(surf)
        for c in self.chests:
            c.draw(surf)
        if self.portal:
            self.portal.draw(surf)
        for fp in self.fake_portals:
            fp.draw(surf)
        if self.kind == "relic_choice" and not self.cleared:
            for i, rid in enumerate(self.relic_choices):
                rel = RELICS[rid]
                x = (COLS // 2 - 6 + i * 3) * TILE
                y = (ROWS // 2 - 2) * TILE
                col = rel["color"]
                pulse = 0.6 + 0.4 * math.sin(now * 3 + i)
                glow = get_glow_img(col, 30)
                glow.set_alpha(int(70 * pulse))
                surf.blit(glow, (x - 30, y - 30))
                pygame.draw.circle(surf, col, (x, y), 15)
                pygame.draw.circle(surf, RARITY_COLOR[rel["rarity"]], (x, y), 15, 2)
                draw_text(surf, rel["name"], 10, col, (x, y - 28), center=True, bold=True)
        if self.kind == "mine":
            cx, cy = int(self.mine_x), int(self.mine_y)
            pulse = 0.6 + 0.4 * math.sin(now * 4)
            glow = get_glow_img((255, 220, 100), 50)
            glow.set_alpha(int(100 * pulse))
            surf.blit(glow, (cx - 50, cy - 50))
            pygame.draw.circle(surf, (140, 100, 60), (cx, cy), 30)
            pygame.draw.circle(surf, (200, 160, 80), (cx, cy), 28)
            pygame.draw.circle(surf, (255, 220, 120), (cx, cy), 10)
            draw_text(surf, "按 F 挖矿", 12, (255, 220, 100), (cx, cy - 40), center=True, bold=True)
            if self.mine_grace:
                draw_text(surf, "保护期 %.1fs" % self.mine_timer, 14, (150, 255, 150), (cx, cy + 40), center=True, bold=True)
        if self.kind == "color_hunt" and not self.cleared:
            seq_str = ""
            for i, cname in enumerate(self.hunt_sequence):
                ccol = (180, 180, 180)
                ccn = cname
                for cn, cc, ccn2 in HUNT_COLORS:
                    if cn == cname:
                        ccol = cc
                        ccn = ccn2
                        break
                if i < self.hunt_index:
                    seq_str += ccn + " "
                elif i == self.hunt_index:
                    seq_str += "[" + ccn + "] "
                else:
                    seq_str += ccn + " "
            draw_text(surf, "顺序: " + seq_str, 16, (255, 220, 100), (W // 2, 40), center=True, bold=True)

# ============================================================
# 18. 商店/铁匠 UI 状态
# ============================================================
class ShopState:
    def __init__(self):
        self.open = False
        self.page = 0
        self.rects = []
        self.items_cache = []

class BlacksmithState:
    def __init__(self):
        self.open = False
        self.rects = []

def make_buy_items(player):
    p = player
    # 修改 1：移除血量购买
    items = [
        ("mp",      "魔法药水",   "恢复 30 魔法",  35, "mp", False),
        ("talisman","护符",       "受伤减免 +5%（最多3张）", TALISMAN_PRICE, "talisman", p.talismans >= TALISMAN_MAX),
        ("curse",   "解咒符",     "解除一种负面效果", CURSE_SCROLL_PRICE, "curse", len(p.curses) == 0),
        ("wpn_staff","法杖",      "解锁远程法杖武器", 3000, "wpn_staff", "staff" in p.owned_weapons),
        ("cloak",   "虚空披风",   "Lv8 解锁 · 秒杀5敌", 2000, "cloak", ("cloak" in p.equipment) or (p.level < 8)),
        ("mount_fire","烈焰战马", "冲锋 · 路径燃烧", 4000, "mount_fire", "fire_mount" in p.owned_mounts),
        ("mount_ice","寒冰巨兽",  "冲锋 · 路径冰冻", 4000, "mount_ice", "ice_mount" in p.owned_mounts),
        ("atk_up",  "攻击强化",   "攻击 +3", 500, "atk_up", False),
        ("mp_up",   "法力强化",   "最大法力 +15", 200, "mp_up", False),
    ]
    return items

# ============================================================
# 19. Game 主类
# ============================================================
game_time = 0.0

class Game:
    PARTICLE_CAP = 500

    def __init__(self, difficulty="hard"):
        global game_time
        game_time = 0.0
        self.audio = Audio()
        self.keys = set()
        self.mouse_x = W // 2
        self.mouse_y = H // 2
        self.difficulty = difficulty
        self.floor = 1
        self.plan = self.make_plan(1)
        self.room_index = 0
        self.player = Player((COLS // 2) * TILE, (ROWS - 3) * TILE)
        self.room = None
        self.projectiles = []
        self.particles = []
        self.texts = []
        self.slashes = []
        self.shockwaves = []
        self.coins = []
        self.fire_areas = []
        self.lightnings = []
        self.items = []
        self.ambient_particles = []
        self.boss_orbs = []
        self.shake = 0.0
        self.t = 0.0
        self.state = "play"
        self.msg = ""
        self.msg_t = 0.0
        self.portal_cd = 0.0
        self.flash_screen = 0.0
        self.world = pygame.Surface((W, H))
        self.light_mask = pygame.Surface((W, H), pygame.SRCALPHA)
        self.vignette = pygame.Surface((W, H), pygame.SRCALPHA)
        self._build_vignette()
        self.upgrade_choices = []
        self.upgrade_rects = []
        self.demonic_rects = []
        self.wish_rects = []
        self.blacksmith_rects = []
        self.skill_menu_rects = []
        self.talent_rects = []
        self.skill_enhance_rects = []
        self.show_skill_menu = False
        self.show_talent_menu = False
        self.show_skill_enhance = False
        self.shop = ShopState()
        self.blacksmith = BlacksmithState()
        self.combat_log = []
        self.show_stats = False
        self.show_settings = False
        self.enemy_hp_mult = 1.0
        self.enemy_dmg_mul = 1.0
        self.loot_mult = 1.0
        self.tutorial_timer = 22.0
        self.hover_relic = None
        self.cloak_attack = None
        self.boss_intro = None
        self._flash_ov = pygame.Surface((W, H))
        self._flash_ov.fill((255, 255, 255))
        self._relic_tip_bg = pygame.Surface((200, 70), pygame.SRCALPHA)
        self._relic_tip_bg.fill((20, 16, 30, 230))
        self.autosave_timer = 60.0
        self.apply_difficulty()
        self.load_room()

    def _build_vignette(self):
        self.vignette.fill((0, 0, 0, 0))
        for i in range(60):
            a = int(80 * (1 - i / 60) ** 2)
            pygame.draw.rect(self.vignette, (0, 0, 0, a), (i, i, W - i * 2, H - i * 2), 1)

    def apply_difficulty(self):
        # 修改 3：默认困难
        if self.difficulty == "easy":
            self.enemy_hp_mult = 0.7
            self.enemy_dmg_mul = 0.7
            self.loot_mult = 0.85
        elif self.difficulty == "hard":
            self.enemy_hp_mult = 1.25
            self.enemy_dmg_mul = 1.25
            self.loot_mult = 1.25
        else:
            self.enemy_hp_mult = 1.0
            self.enemy_dmg_mul = 1.0
            self.loot_mult = 1.0

    def log(self, text, color=(220, 220, 240)):
        self.combat_log.append([text, color, 4.0])
        if len(self.combat_log) > 8:
            self.combat_log.pop(0)

    def add_relic(self, rid):
        if rid in self.player.relics:
            return
        self.player.relics[rid] = True
        rel = RELICS.get(rid)
        if rel:
            self.flash_msg("获得遗物【%s】" % rel["name"])
            self.audio.play("item_rare")
        if rid == "titan":
            self.player.max_hp += 40
            self.player.hp += 40

    def make_plan(self, floor):
        if floor < 3:
            n = 8 + floor * 2
            plan = ["combat"]
            last = "combat"
            for _ in range(n - 1):
                choices = [p for p in ROOM_KINDS if p != last]
                pick = random.choice(choices)
                plan.append(pick)
                last = pick
            return plan
        else:
            n = 6 + min(floor - 2, 4)
            plan = ["combat"]
            last = "combat"
            for _ in range(n - 1):
                choices = [p for p in ROOM_KINDS if p != last]
                pick = random.choice(choices)
                plan.append(pick)
                last = pick
            plan.append("boss")
            return plan

    def load_room(self):
        kind = self.plan[self.room_index]
        self.room = Room(kind, self.floor, self)
        for e in self.room.enemies:
            e.max_hp = int(e.max_hp * self.enemy_hp_mult)
            e.hp = e.max_hp
            e.dmg *= self.enemy_dmg_mul
        self.player.x = (COLS // 2) * TILE
        self.player.y = (ROWS - 3) * TILE
        self.projectiles = []
        self.particles = []
        self.texts = []
        self.slashes = []
        self.shockwaves = []
        self.coins = []
        self.fire_areas = []
        self.lightnings = []
        self.items = []
        self.ambient_particles = []
        self.boss_orbs = []
        self.show_skill_menu = False
        self.show_talent_menu = False
        self.show_skill_enhance = False
        self.cloak_attack = None
        self.hover_relic = None
        self.player.cloak_flying = False
        self.player.cloak_invuln = 0.0
        self.portal_cd = 0.8
        self.flash_screen = 0.35
        msgs = {
            "boss": "BOSS 战！",
            "vault": "金库房",
            "element_altar": "元素祭坛",
            "wave": "波次生存",
            "trial": "试炼房 · 禁用技能",
            "relic_choice": "抉择房",
            "curse_trial": "诅咒试炼 · 30秒内清怪",
            "arena": "竞技场",
            "reverse_parkour": "反向跑酷迷宫 · 30秒找真门",
            "mine": "矿山 · 挖矿被侵蚀",
            "color_hunt": "颜色猎杀 · 按顺序击杀",
            "treasure": "宝藏房",
        }
        if kind in msgs:
            self.flash_msg(msgs[kind])
            if kind == "boss":
                self.audio.play("boss")

    def next_room(self):
        self.room_index += 1
        if self.room_index >= len(self.plan):
            self.floor += 1
            self.room_index = 0
            self.plan = self.make_plan(self.floor)
            self.flash_msg("进入第 %d 层" % self.floor)
            self.audio.play("portal")
            self.player.hp = min(self.player.max_hp, self.player.hp + 25)
            self.player.mp = self.player.max_mp
        self.load_room()

    def flash_msg(self, text):
        self.msg = text
        self.msg_t = 2.5

    def add_damage_text(self, x, y, value, crit, color=None, size=None):
        if color is None:
            color = (255, 220, 90) if crit else (255, 255, 255)
        if size is None:
            size = 22 if crit else 16
        for t in self.texts[-6:]:
            if t.life > t.max_life - 0.15 and abs(t.x - x) < 25 and abs(t.y - y) < 25:
                try:
                    old = int(t.text.replace("+", "").replace("(", "").split()[0])
                    t.text = str(old + int(value))
                except Exception:
                    pass
                t.life = t.max_life
                return
        if len(self.texts) < 80:
            self.texts.append(FloatText(x + random.uniform(-8, 8), y + random.uniform(-4, 4), str(value), color, size))

    def burst(self, x, y, color, n):
        for _ in range(n):
            if len(self.particles) >= self.PARTICLE_CAP:
                break
            a = random.uniform(0, TAU)
            sp = random.uniform(40, 220)
            self.particles.append(Particle(x, y, math.cos(a) * sp, math.sin(a) * sp, random.uniform(0.25, 0.6), color, random.uniform(1.5, 4.0), 60.0))

    def spawn_trail(self, x, y, color):
        if len(self.particles) >= self.PARTICLE_CAP:
            return
        self.particles.append(Particle(
            x + random.uniform(-6, 6), y + random.uniform(-6, 6),
            random.uniform(-25, 25), random.uniform(-25, 25),
            random.uniform(0.2, 0.45), color, random.uniform(2, 4),
        ))

    def drop_gold(self, x, y, amount):
        amount = int(amount * self.loot_mult)
        n = min(8, max(2, int(round(amount / 8.0))))
        each = max(1, int(round(amount / n)))
        for _ in range(n):
            self.coins.append(Coin(x + random.uniform(-12, 12), y + random.uniform(-12, 12), each))

    def on_room_cleared(self):
        if self.room.cleared:
            return
        self.room.cleared = True
        self.room.portal = Portal((COLS // 2) * TILE, 2.4 * TILE)
        self.flash_msg("房间清空！")

    def on_player_death(self):
        self.state = "dead"
        self.player.alive = False
        self.audio.play("die")

    def restart(self):
        global game_time
        game_time = 0.0
        self.floor = 1
        self.plan = self.make_plan(1)
        self.room_index = 0
        self.player = Player((COLS // 2) * TILE, (ROWS - 3) * TILE)
        self.state = "play"
        self.shake = 0.0
        self.enemy_hp_mult = 1.0
        self.tutorial_timer = 18.0
        self.cloak_attack = None
        self.boss_intro = None
        self.combat_log = []
        self.apply_difficulty()
        self.load_room()

    # ---------- 修改 9：存档系统 ----------
    def _serialize(self):
        p = self.player
        data = {
            "version": 21,
            "floor": self.floor,
            "room_index": self.room_index,
            "plan": self.plan,
            "difficulty": self.difficulty,
            "gold": p.gold,
            "level": p.level,
            "xp": p.xp,
            "xp_next": p.xp_next,
            "hp": p.hp,
            "max_hp": p.max_hp,
            "mp": p.mp,
            "max_mp": p.max_mp,
            "base_dmg": p.base_dmg,
            "bonus_dmg": p.bonus_dmg,
            "kills": p.kills,
            "relics": list(p.relics.keys()),
            "potions": dict(p.potions),
            "talismans": p.talismans,
            "weapon": p.weapon,
            "owned_weapons": list(p.owned_weapons),
            "unlocked_skills": list(p.unlocked_skills),
            "skill_tree": dict(p.skill_tree.level),
            "skill_points": p.skill_tree.points,
            "talent_tree": dict(p.talent_tree.talents),
            "talent_points": p.talent_tree.points,
            "skill_enhance": dict(p.skill_enhance),
            "element_affinity": p.element_affinity_type,
            "equipment": {k: {"key": v.key, "enhance": v.enhance} for k, v in p.equipment.items()},
            "owned_mounts": list(p.owned_mounts),
            "mount_default": p.mount_default,
            "curses": p.curses,
            "gems": p.gems_collected,
            "totals": (p.total_damage, p.total_heal, p.total_blocks),
        }
        return data

    def _deserialize(self, data):
        try:
            p = self.player
            self.floor = data.get("floor", 1)
            self.room_index = data.get("room_index", 0)
            self.plan = data.get("plan") or self.make_plan(self.floor)
            self.difficulty = data.get("difficulty", "hard")
            p.gold = data.get("gold", 25)
            p.level = data.get("level", 1)
            p.xp = data.get("xp", 0)
            p.xp_next = data.get("xp_next", 80)
            p.max_hp = data.get("max_hp", 100)
            p.hp = min(data.get("hp", 100), p.max_hp)
            p.max_mp = data.get("max_mp", 60)
            p.mp = min(data.get("mp", 60), p.max_mp)
            p.base_dmg = data.get("base_dmg", 8)
            p.bonus_dmg = data.get("bonus_dmg", 0)
            p.kills = data.get("kills", 0)
            p.relics = {r: True for r in data.get("relics", [])}
            p.potions = data.get("potions", {"health": 0, "mana": 0})
            p.talismans = data.get("talismans", 0)
            p.weapon = data.get("weapon", "sword")
            p.owned_weapons = set(data.get("owned_weapons", ["sword"]))
            p.unlocked_skills = set(data.get("unlocked_skills", []))
            p.skill_tree.level = data.get("skill_tree", {"fire": 0, "nova": 0, "blast": 0, "ult": 0})
            p.skill_tree.points = data.get("skill_points", 0)
            p.talent_tree.talents = data.get("talent_tree", {"strength": 0, "agility": 0, "wisdom": 0})
            p.talent_tree.points = data.get("talent_points", 0)
            p.skill_enhance = data.get("skill_enhance", {"fire": 0, "nova": 0, "blast": 0, "ult": 0})
            p.element_affinity_type = data.get("element_affinity")
            p.equipment = {}
            for slot, info in data.get("equipment", {}).items():
                eq = EquipmentInstance(info["key"])
                eq.enhance = info.get("enhance", 0)
                p.equipment[slot] = eq
            p.owned_mounts = set(data.get("owned_mounts", []))
            p.mount_default = data.get("mount_default")
            p.curses = data.get("curses", [])
            p.gems_collected = data.get("gems", 0)
            totals = data.get("totals", (0, 0, 0))
            p.total_damage, p.total_heal, p.total_blocks = totals
            self.state = "play"
            self.apply_difficulty()
            self.load_room()
            self.flash_msg("✓ 存档已读取（第 %d 层）" % self.floor)
            self.audio.play("save")
            return True
        except Exception as e:
            print("load failed:", e)
            return False

    def save_game(self, silent=False):
        try:
            raw = json.dumps(self._serialize(), ensure_ascii=False).encode("utf-8")
            comp = zlib.compress(raw, 9)
            enc = base64.b64encode(comp).decode("ascii")
            with open(SAVE_PATH, "w", encoding="utf-8") as f:
                f.write(enc)
            if not silent:
                self.flash_msg("✓ 已保存")
                self.audio.play("save")
            return True
        except Exception as e:
            print("save failed:", e)
            if not silent:
                self.flash_msg("保存失败")
            return False

    def load_game(self):
        if not os.path.exists(SAVE_PATH):
            self.flash_msg("没有找到存档")
            return False
        try:
            with open(SAVE_PATH, "r", encoding="utf-8") as f:
                enc = f.read().strip()
            comp = base64.b64decode(enc.encode("ascii"))
            raw = zlib.decompress(comp).decode("utf-8")
            data = json.loads(raw)
            return self._deserialize(data)
        except Exception as e:
            print("read save failed:", e)
            self.flash_msg("读取存档失败")
            return False

    def on_key_down(self, key):
        if self.state == "dead":
            if key == pygame.K_r:
                self.restart()
            return
        if self.show_skill_enhance:
            if key in (pygame.K_ESCAPE, pygame.K_k):
                self.show_skill_enhance = False
            elif key in (pygame.K_1, pygame.K_KP1):
                self._upgrade_skill_enhance("fire")
            elif key in (pygame.K_2, pygame.K_KP2):
                self._upgrade_skill_enhance("nova")
            elif key in (pygame.K_3, pygame.K_KP3):
                self._upgrade_skill_enhance("blast")
            elif key in (pygame.K_4, pygame.K_KP4):
                self._upgrade_skill_enhance("ult")
            return
        if self.show_skill_menu:
            if key in (pygame.K_ESCAPE, pygame.K_f):
                self.show_skill_menu = False
            elif key in (pygame.K_1, pygame.K_KP1):
                self._upgrade_skill("fire")
            elif key in (pygame.K_2, pygame.K_KP2):
                self._upgrade_skill("nova")
            elif key in (pygame.K_3, pygame.K_KP3):
                self._upgrade_skill("blast")
            elif key in (pygame.K_4, pygame.K_KP4):
                self._upgrade_skill("ult")
            return
        if self.show_talent_menu:
            if key in (pygame.K_ESCAPE, pygame.K_t):
                self.show_talent_menu = False
            elif key in (pygame.K_1, pygame.K_KP1):
                self._upgrade_talent("strength")
            elif key in (pygame.K_2, pygame.K_KP2):
                self._upgrade_talent("agility")
            elif key in (pygame.K_3, pygame.K_KP3):
                self._upgrade_talent("wisdom")
            return
        if self.shop.open:
            if key in (pygame.K_i, pygame.K_ESCAPE):
                self.shop.open = False
            elif key == pygame.K_q:
                self.shop.page = max(0, self.shop.page - 1)
            elif key == pygame.K_e:
                self.shop.page = min(2, self.shop.page + 1)
            elif pygame.K_1 <= key <= pygame.K_9:
                self._buy_global((key - pygame.K_1) + self.shop.page * 10)
            elif key == pygame.K_0:
                self._buy_global(self.shop.page * 10 + 9)
            return
        if self.blacksmith.open:
            if key in (pygame.K_o, pygame.K_ESCAPE):
                self.blacksmith.open = False
            elif pygame.K_1 <= key <= pygame.K_4:
                self._blacksmith_slot(key - pygame.K_1)
            return
        if key == pygame.K_TAB:
            self.show_stats = not self.show_stats
            return
        if key == pygame.K_ESCAPE:
            self.show_settings = not self.show_settings
            return
        if key == pygame.K_t:
            self.show_talent_menu = not self.show_talent_menu
            return
        if key == pygame.K_k:
            self.show_skill_enhance = not self.show_skill_enhance
            return
        if key == pygame.K_i:
            self.shop.open = not self.shop.open
            self.shop.page = 0
            return
        if key == pygame.K_o:
            self.blacksmith.open = not self.blacksmith.open
            return
        if key == pygame.K_F5:
            self.save_game()
            return
        if key == pygame.K_F9:
            self.load_game()
            return
        if key == pygame.K_1:
            if self.player.switch_weapon("sword"):
                self.flash_msg("切换：长剑")
                self.audio.play("weapon_swap")
        elif key == pygame.K_2:
            if self.player.switch_weapon("staff"):
                self.flash_msg("切换：法杖")
                self.audio.play("weapon_swap")
            elif "staff" not in self.player.owned_weapons:
                self.flash_msg("未拥有法杖（商店购买）")
        elif key == pygame.K_h:
            self.player.use_potion("health", self)
        elif key == pygame.K_b:
            self.player.use_potion("mana", self)
        elif key == pygame.K_q:
            self.player.cast("fire", self)
        elif key == pygame.K_e:
            self.player.cast("nova", self)
        elif key == pygame.K_r:
            self.player.cast("blast", self)
        elif key == pygame.K_g:
            self.player.ult(self)
        elif key == pygame.K_v:
            self.player.use_equipment(pygame.K_v, self)
        elif key == pygame.K_c:
            if self.player.mount:
                self.player.mount_skill(self)
        elif key == pygame.K_m:
            self.player.summon_mount(self)
        elif key == pygame.K_n:
            if len(self.player.owned_mounts) > 1:
                mounts = list(self.player.owned_mounts)
                idx = mounts.index(self.player.mount_default) if self.player.mount_default in mounts else -1
                self.player.mount_default = mounts[(idx + 1) % len(mounts)]
                self.flash_msg("默认坐骑：%s" % MOUNTS[self.player.mount_default]["name"])
        elif key == pygame.K_SPACE:
            self.player.dash(self)
        elif key == pygame.K_f:
            self.try_interact()
        elif key == pygame.K_F11:
            pygame.display.toggle_fullscreen()

    def on_key_up(self, key):
        pass

    def on_mouse_down(self, button):
        if self.show_skill_enhance:
            for i, rect in enumerate(self.skill_enhance_rects):
                if rect.collidepoint(self.mouse_x, self.mouse_y):
                    keys = ["fire", "nova", "blast", "ult"]
                    if i < len(keys):
                        self._upgrade_skill_enhance(keys[i])
                    return
            return
        if self.show_talent_menu:
            for i, rect in enumerate(self.talent_rects):
                if rect.collidepoint(self.mouse_x, self.mouse_y):
                    keys = ["strength", "agility", "wisdom"]
                    if i < len(keys):
                        self._upgrade_talent(keys[i])
                    return
            return
        if self.show_skill_menu:
            for i, rect in enumerate(self.skill_menu_rects):
                if rect.collidepoint(self.mouse_x, self.mouse_y):
                    keys = ["fire", "nova", "blast", "ult"]
                    if i < len(keys):
                        self._upgrade_skill(keys[i])
                    return
            return
        if self.shop.open:
            for i, rect in enumerate(self.shop.rects):
                if rect.collidepoint(self.mouse_x, self.mouse_y):
                    self._buy_global(i + self.shop.page * 10)
                    return
            return
        if self.blacksmith.open:
            for i, rect in enumerate(self.blacksmith.rects):
                if rect.collidepoint(self.mouse_x, self.mouse_y):
                    self._blacksmith_slot(i)
                    return
            return
        if self.state == "play" and not self.player.cloak_flying:
            if button == 1:
                self.player.start_attack_hold()
            elif button == 3:
                self.player.start_block()

    def on_mouse_up(self, button):
        if button == 1:
            self.player.end_attack_hold(self)
        elif button == 3:
            self.player.stop_block()

    def try_interact(self):
        p = self.player
        for c in self.room.chests:
            if not c.opened and dist(p.x, p.y, c.x, c.y) < 60:
                c.opened = True
                self.audio.play("chest")
                if c.is_trap:
                    self.flash_msg("陷阱宝箱！诅咒！")
                    self.shake = min(25, self.shake + 15)
                    self.shockwaves.append(Shockwave(c.x, c.y, 180, (255, 100, 100), 0.6))
                    if dist(p.x, p.y, c.x, c.y) < 180:
                        p.hurt(18, self, c.x, c.y)
                    curse = random.choice(CURSE_POOL)
                    p.apply_curse(curse[0], curse[1], curse[2], curse[3], self)
                    self.audio.play("explode")
                else:
                    self.flash_msg("宝藏！")
                    gold_mult = 2 if self.room.kind == "vault" else 1
                    for _ in range(10 * gold_mult):
                        self.coins.append(Coin(c.x + random.uniform(-20, 20), c.y + random.uniform(-20, 20), 12))
                    p.gain_xp(50 + self.floor * 25, self)
                if all(cc.opened for cc in self.room.chests):
                    if self.room.kind == "vault":
                        if all(e.dead for e in self.room.enemies):
                            self.room.cleared = True
                            self.room.portal = Portal((COLS // 2) * TILE, 2.4 * TILE)
                return
        if self.room.kind == "mine" and self.room.mine_cooldown <= 0:
            if dist(p.x, p.y, self.room.mine_x, self.room.mine_y) < 60:
                gold = 100 * self.floor
                p.gold += gold
                self.room.mine_cooldown = 1.0
                self.flash_msg("+%d 金币！" % gold)
                self.audio.play("coin")
                self.burst(self.room.mine_x, self.room.mine_y, (255, 220, 100), 12)
                return
        for ea in self.room.element_altars:
            if ea.used:
                continue
            if dist(p.x, p.y, ea.x, ea.y) < 55:
                self._use_element_altar(ea)
                return
        if self.room.kind == "relic_choice" and not self.room.cleared:
            for i, rid in enumerate(self.room.relic_choices):
                x = (COLS // 2 - 6 + i * 3) * TILE
                y = (ROWS // 2 - 2) * TILE
                if dist(p.x, p.y, x, y) < 40:
                    self.add_relic(rid)
                    self.room.cleared = True
                    self.room.portal = Portal((COLS // 2) * TILE, 2.4 * TILE)
                    return

    def _upgrade_skill(self, skill):
        if self.player.skill_tree.upgrade(skill):
            tier = SKILL_TREES[skill]["tiers"][self.player.skill_tree.level[skill] - 1]
            self.flash_msg("技能升级：%s" % tier["name"])
            self.audio.play("unlock")
        else:
            self.flash_msg("技能点不足或已满级")

    def _upgrade_talent(self, branch):
        if self.player.talent_tree.upgrade(branch):
            self.flash_msg("%s天赋强化！" % TALENT_TREES[branch]["name"])
            self.audio.play("unlock")
        else:
            self.flash_msg("天赋点不足或已满级")

    # 修改 6：技能强化
    def _upgrade_skill_enhance(self, skill):
        p = self.player
        cur = p.skill_enhance.get(skill, 0)
        if cur >= SKILL_ENHANCE_MAX:
            self.flash_msg("该技能强化已满级")
            return
        if p.gold < SKILL_ENHANCE_COST:
            self.flash_msg("金币不足（需要 %d）" % SKILL_ENHANCE_COST)
            self.audio.play("error")
            return
        p.gold -= SKILL_ENHANCE_COST
        p.skill_enhance[skill] = cur + 1
        self.flash_msg("%s 强化至 Lv%d（技能伤害 +%d%%）" % (
            SKILL_INFO[skill]["name"], cur + 1, int((cur + 1) * SKILL_ENHANCE_BONUS * 100)))
        self.audio.play("unlock")

    def _blacksmith_slot(self, idx):
        if idx == 0:
            eq = self.player.equipment.get("cloak")
            if not eq:
                self.flash_msg("未装备披风")
                return
            if eq.enhance >= 10:
                self.flash_msg("已满级")
                return
            cost = 100 + eq.enhance * 80
            if self.player.gold < cost:
                self.flash_msg("金币不足（需 %d）" % cost)
                return
            self.player.gold -= cost
            eq.enhance += 1
            self.flash_msg("强化 +%d！" % eq.enhance)
            self.audio.play("curse_break")
        else:
            self.flash_msg("该槽位暂不可用")

    def _buy_global(self, idx):
        p = self.player
        items = make_buy_items(p)
        if idx < 0 or idx >= len(items):
            return
        key, name, desc, cost, action, owned = items[idx]
        if owned:
            self.flash_msg("不可购买（已拥有/条件不满足）")
            return
        if p.gold < cost:
            self.flash_msg("金币不足")
            self.audio.play("error")
            return
        p.gold -= cost
        self.audio.play("buy")
        if action == "mp":
            p.mp = min(p.max_mp, p.mp + 30)
        elif action == "talisman":
            p.talismans += 1
            self.flash_msg("获得护符！当前 %d 张" % p.talismans)
        elif action == "curse":
            p.remove_curse(self)
        elif action == "wpn_staff":
            p.owned_weapons.add("staff")
            self.flash_msg("★ 获得法杖！按 2 切换")
        elif action == "cloak":
            p.equipment["cloak"] = EquipmentInstance("cloak")
            p.equip_cd["cloak"] = 0.0
            self.flash_msg("★ 获得虚空披风！按 V 使用")
        elif action == "mount_fire":
            p.owned_mounts.add("fire_mount")
            if p.mount_default is None:
                p.mount_default = "fire_mount"
            self.flash_msg("★ 拥有烈焰战马！按 M 召唤")
        elif action == "mount_ice":
            p.owned_mounts.add("ice_mount")
            if p.mount_default is None:
                p.mount_default = "ice_mount"
            self.flash_msg("★ 拥有寒冰巨兽！按 M 召唤")
        elif action == "atk_up":
            p.bonus_dmg += 3
        elif action == "mp_up":
            p.max_mp += 15
            p.mp += 15

    def _use_element_altar(self, ea):
        p = self.player
        ea.used = True
        el = ea.element
        cfg = ELEMENTS[el]
        p.element_affinity_type = el
        self.flash_msg("★ %s元素亲和！" % cfg["name"])
        self.audio.play("unlock")
        for _ in range(50):
            if len(self.particles) >= self.PARTICLE_CAP:
                break
            a = random.uniform(0, TAU)
            sp = random.uniform(80, 350)
            self.particles.append(Particle(p.x, p.y, math.cos(a) * sp, math.sin(a) * sp, random.uniform(0.5, 1.2), cfg["color"], random.randint(2, 5), -20.0))
        if all(e.dead for e in self.room.enemies):
            self.room.cleared = True
            self.room.portal = Portal((COLS // 2) * TILE, 2.4 * TILE)

    def update(self, dt):
        global game_time
        game_time += dt
        self.t += dt
        self.msg_t = max(0, self.msg_t - dt)
        self.flash_screen = max(0, self.flash_screen - dt)
        self.shake = max(0, self.shake - dt * 26)
        if self.tutorial_timer > 0:
            self.tutorial_timer = max(0, self.tutorial_timer - dt)
        self.autosave_timer -= dt
        if self.autosave_timer <= 0:
            self.autosave_timer = 60.0
            self.save_game(silent=True)
        for i in range(len(self.combat_log)):
            txt, col, life = self.combat_log[i]
            self.combat_log[i] = [txt, col, life - dt]
        self.combat_log = [e for e in self.combat_log if e[2] > 0]
        if self.boss_intro is not None:
            if not self.boss_intro.update(dt):
                self.boss_intro = None
            return
        if len(self.ambient_particles) < 20 and random.random() < 0.3:
            col = ELEMENTS[random.choice(list(ELEMENTS.keys()))]["glow"]
            self.ambient_particles.append([random.uniform(0, W), -10, random.uniform(-5, 5), random.uniform(20, 50), random.uniform(0.5, 0.9), col])
        self.ambient_particles = [[x + vx * dt, y + vy * dt, vx, vy, life - dt, col] for x, y, vx, vy, life, col in self.ambient_particles if life > dt and y < H + 20]
        if self.state == "dead":
            self.particles = [p for p in self.particles if p.update(dt)]
            self.lightnings = [l for l in self.lightnings if l.update(dt)]
            return
        if self.show_settings:
            return
        self.player.speed_penalty = 1.0
        self.player.update(dt, self)
        self.room.update(dt, self)
        # 更新 Boss 回血球
        for orb in self.boss_orbs:
            orb.update(dt, self)
        self.boss_orbs = [o for o in self.boss_orbs if not o.dead]
        if self.cloak_attack:
            if not self.cloak_attack.update(dt, self):
                self.cloak_attack = None
        for pr in self.projectiles:
            pr.update(dt, self)
        self.projectiles = [p for p in self.projectiles if not p.dead]
        self.particles = [p for p in self.particles if p.update(dt)]
        self.slashes = [s for s in self.slashes if s.update(dt)]
        self.shockwaves = [s for s in self.shockwaves if s.update(dt)]
        self.texts = [t for t in self.texts if t.update(dt)]
        self.coins = [c for c in self.coins if c.update(dt, self)]
        self.fire_areas = [f for f in self.fire_areas if f.update(dt, self)]
        self.lightnings = [l for l in self.lightnings if l.update(dt)]
        self.items = [i for i in self.items if i.update(dt, self)]
        self.items = [i for i in self.items if not (isinstance(i, (Potion, BossDrop)) and i.picked)]
        room_kinds = ("combat", "boss", "trial", "element_altar", "reverse_parkour")
        if (not self.room.cleared and self.room.kind in room_kinds
                and self.room.enemies and all(e.dead for e in self.room.enemies)):
            if self.room.kind == "element_altar":
                if any(ea.used for ea in self.room.element_altars):
                    self.on_room_cleared()
            else:
                self.on_room_cleared()
        if self.room.kind == "vault" and not self.room.cleared:
            if all(e.dead for e in self.room.enemies) and all(c.opened for c in self.room.chests):
                self.on_room_cleared()

        self.portal_cd = max(0, self.portal_cd - dt)
        if self.room.kind == "reverse_parkour" and self.room.real_portal is not None and not self.room.parkour_collapsed:
            rp = self.room.real_portal
            if dist(self.player.x, self.player.y, rp.x, rp.y) < rp.r + 8:
                self.room.cleared = True
                self.portal = None
                self.flash_msg("✓ 找到真传送门！")
                self.next_room()
                return
        if self.room.portal and self.portal_cd <= 0:
            po = self.room.portal
            if dist(self.player.x, self.player.y, po.x, po.y) < po.r + 8:
                self.next_room()
                return

    def apply_lighting(self, surf):
        self.light_mask.fill((0, 0, 0, 225))
        lights = [(self.player.x, self.player.y, 180.0)]
        for tor in self.room.torches:
            flick = 0.85 + 0.15 * math.sin(self.t * 9 + tor[2])
            lights.append((tor[0], tor[1], 150.0 * flick))
        for pr in self.projectiles:
            lights.append((pr.x, pr.y, 70.0))
        for l in self.lightnings:
            lights.append((l.x, l.y, 200.0))
        for it in self.items:
            lights.append((it.x, it.y, 60.0))
        for ea in self.room.element_altars:
            if not ea.used:
                lights.append((ea.x, ea.y, 100.0))
        if self.room.portal:
            lights.append((self.room.portal.x, self.room.portal.y, 130.0))
        if self.room.real_portal:
            lights.append((self.room.real_portal.x, self.room.real_portal.y, 130.0))
        if self.cloak_attack:
            lights.append((self.cloak_attack.x, self.cloak_attack.y, 100.0))
        if self.room.kind == "mine":
            lights.append((self.room.mine_x, self.room.mine_y, 120.0))
        for orb in self.boss_orbs:
            if not orb.dead:
                lights.append((orb.x, orb.y, 90.0))
        for (lx, ly, lr) in lights:
            tex = dark_light(lr)
            r = tex.get_width() // 2
            self.light_mask.blit(tex, (int(lx - r), int(ly - r)), special_flags=pygame.BLEND_RGBA_MIN)
        surf.blit(self.light_mask, (0, 0))
        for tor in self.room.torches:
            flick = 0.8 + 0.2 * math.sin(self.t * 11 + tor[2])
            wtex = warm_light(110.0 * flick)
            r = wtex.get_width() // 2
            surf.blit(wtex, (int(tor[0] - r), int(tor[1] - 8 - r)), special_flags=pygame.BLEND_RGB_ADD)

    def draw(self):
        self.world.fill(C_BG)
        for x, y, vx, vy, life, col in self.ambient_particles:
            a = clamp(life, 0, 1)
            size = int(2 + a * 2)
            pygame.draw.circle(self.world, col, (int(x), int(y)), size)
        self.room.draw_floor(self.world)
        for f in self.fire_areas:
            f.draw(self.world)
        for p in self.particles:
            p.draw(self.world)
        self.room.draw_props(self.world, self.t)
        for c in self.coins:
            c.draw(self.world)
        for it in self.items:
            it.draw(self.world)
        for e in self.room.enemies:
            e.draw(self.world)
        for orb in self.boss_orbs:
            orb.draw(self.world)
        if self.player.alive:
            self.player.draw(self.world)
        if self.cloak_attack:
            self.cloak_attack.draw(self.world)
        for pr in self.projectiles:
            pr.draw(self.world)
        for s in self.shockwaves:
            s.draw(self.world)
        for s in self.slashes:
            s.draw(self.world)
        for l in self.lightnings:
            l.draw(self.world)
        self.apply_lighting(self.world)
        for t in self.texts:
            t.draw(self.world)
        self.world.blit(self.vignette, (0, 0))
        game_surface.fill((0, 0, 0))
        ox = oy = 0
        if self.shake > 0.4:
            ox = random.uniform(-self.shake, self.shake)
            oy = random.uniform(-self.shake, self.shake)
        game_surface.blit(self.world, (int(ox), int(oy)))
        if self.boss_intro is not None:
            self.boss_intro.draw(game_surface)
            return
        self.draw_hud(game_surface)
        self.draw_log(game_surface)
        if self.tutorial_timer > 0:
            self.draw_tutorial(game_surface)
        if self.shop.open:
            self.draw_shop(game_surface)
        if self.blacksmith.open:
            self.draw_blacksmith(game_surface)
        if self.show_skill_menu:
            self.draw_skill_menu(game_surface)
        if self.show_talent_menu:
            self.draw_talent_menu(game_surface)
        if self.show_skill_enhance:
            self.draw_skill_enhance(game_surface)
        if self.show_settings:
            self.draw_settings(game_surface)
        if self.state == "dead":
            self.draw_death(game_surface)
        if self.msg_t > 0:
            a = clamp(self.msg_t, 0, 1) * 255
            draw_text(game_surface, self.msg, 24, (255, 232, 150), (W // 2, 96), center=True, bold=True, alpha=a)
        if self.flash_screen > 0:
            self._flash_ov.set_alpha(int(clamp(self.flash_screen, 0, 1) * 150))
            game_surface.blit(self._flash_ov, (0, 0))

    def draw_log(self, surf):
        x = 16
        y = H - 200
        for i, (txt, col, life) in enumerate(self.combat_log):
            a = int(255 * clamp(life / 1.0, 0, 1))
            draw_text(surf, txt, 12, col, (x, y + i * 16), alpha=a)

    def draw_tutorial(self, surf):
        a = int(255 * clamp(self.tutorial_timer / 3, 0, 1))
        tips = [
            "WASD 移动 · 鼠标瞄准",
            "左键持续攻击 · 右键格挡",
            "空格闪避 · Q/E/R/G 技能",
            "V 披风 · C 坐骑技能 · M 坐骑",
            "F 交互 · H 血瓶 · B 蓝瓶",
            "1/2 切换武器 · I 商店 · O 铁匠",
            "TAB 属性 · T 天赋 · K 技能强化",
            "F5 保存 · F9 读取（自动存档）",
        ]
        for i, tip in enumerate(tips):
            draw_text(surf, tip, 13, (220, 220, 240), (W - 480, H - 360 + i * 20), alpha=a)

    def draw_hud(self, surf):
        p = self.player
        bx, by, bw, bh = 12, 12, 170, 12
        bars = [
            ("HP", p.hp / p.max_hp, p.max_hp, math.ceil(p.hp), C_HP, (60, 24, 30)),
            ("MP", p.mp / p.max_mp, p.max_mp, int(p.mp), C_MP, (20, 30, 64)),
            ("ST", p.stamina / p.max_stamina, p.max_stamina, int(p.stamina), (255, 200, 80), (40, 30, 20)),
        ]
        cy = by
        for label, ratio, max_v, cur_v, col, bg_col in bars:
            pygame.draw.rect(surf, (0, 0, 0), (bx - 2, cy - 2, bw + 4, bh + 4))
            pygame.draw.rect(surf, bg_col, (bx, cy, bw, bh))
            st_col = col if label != "ST" or ratio > 0.3 else (255, 100, 60)
            pygame.draw.rect(surf, st_col, (bx, cy, int(bw * clamp(ratio, 0, 1)), bh))
            pygame.draw.rect(surf, (255, 255, 255), (bx, cy, bw, bh), 1)
            draw_text(surf, "%s %d/%d" % (label, cur_v, max_v), 10, (255, 255, 255), (bx + 5, cy + 1), bold=True)
            cy += bh + 4
        pygame.draw.rect(surf, (0, 0, 0), (bx - 2, cy - 2, bw + 4, 9))
        pygame.draw.rect(surf, (50, 44, 24), (bx, cy, bw, 4))
        pygame.draw.rect(surf, C_XP, (bx, cy, int(bw * clamp(p.xp / p.xp_next, 0, 1)), 4))
        draw_text(surf, "EXP %d/%d" % (int(p.xp), p.xp_next), 9, (255, 255, 220), (bx + 3, cy - 2), bold=True)
        w = p.weapon_data
        w_idx = {"sword": 1, "staff": 2}.get(p.weapon, 1)
        draw_text(surf, "%s [%d]" % (w["name"], w_idx), 11, w["color"], (bx, cy + 10), bold=True)
        pot_y = cy + 26
        pygame.draw.rect(surf, (60, 30, 30), (bx, pot_y, 18, 18), border_radius=3)
        pygame.draw.rect(surf, (200, 80, 80), (bx, pot_y, 18, 18), 2, border_radius=3)
        draw_text(surf, "♥", 11, (255, 160, 160), (bx + 9, pot_y + 9), center=True, bold=True)
        draw_text(surf, "x%d" % p.potions["health"], 10, (255, 200, 200), (bx + 21, pot_y + 1), bold=True)
        bx2 = bx + 52
        pygame.draw.rect(surf, (30, 40, 60), (bx2, pot_y, 18, 18), border_radius=3)
        pygame.draw.rect(surf, (80, 120, 200), (bx2, pot_y, 18, 18), 2, border_radius=3)
        draw_text(surf, "★", 10, (160, 200, 255), (bx2 + 9, pot_y + 9), center=True, bold=True)
        draw_text(surf, "x%d" % p.potions["mana"], 10, (180, 200, 255), (bx2 + 21, pot_y + 1), bold=True)
        eq_x = bx2 + 70
        eq = p.equipment.get("cloak")
        if eq:
            info = EQUIPMENT[eq.key]
            pygame.draw.rect(surf, darken(info["color"], 0.3), (eq_x, pot_y, 18, 18), border_radius=3)
            pygame.draw.rect(surf, info["color"], (eq_x, pot_y, 18, 18), 2, border_radius=3)
            cd = p.equip_cd.get(eq.key, 0)
            if cd > 0:
                draw_text(surf, "%.0f" % cd, 9, (255, 255, 255), (eq_x + 9, pot_y + 9), center=True, bold=True)
            else:
                draw_text(surf, "V", 9, (255, 255, 255), (eq_x + 9, pot_y + 9), center=True, bold=True)
        else:
            pygame.draw.rect(surf, (40, 40, 50), (eq_x, pot_y, 18, 18), border_radius=3)
            pygame.draw.rect(surf, (80, 80, 90), (eq_x, pot_y, 18, 18), 1, border_radius=3)
        tal_x = eq_x + 22
        draw_text(surf, "护符:%d" % p.talismans, 10, (200, 180, 140), (tal_x, pot_y + 2), bold=True)
        if p.mount:
            mcol = MOUNTS[p.mount]["color"]
            mpx = eq_x + 70
            pygame.draw.circle(surf, mcol, (mpx + 9, pot_y + 9), 9)
            pygame.draw.circle(surf, (255, 255, 255), (mpx + 9, pot_y + 9), 9, 1)
            if p.mount_skill_cd > 0:
                draw_text(surf, "%.0f" % p.mount_skill_cd, 9, (255, 255, 255), (mpx + 9, pot_y + 9), center=True, bold=True)
            else:
                draw_text(surf, "C", 10, (255, 255, 255), (mpx + 9, pot_y + 9), center=True, bold=True)
        elif p.owned_mounts:
            mpx = eq_x + 70
            pygame.draw.circle(surf, (80, 80, 90), (mpx + 9, pot_y + 9), 9)
            draw_text(surf, "M", 10, (200, 200, 200), (mpx + 9, pot_y + 9), center=True, bold=True)
        if p.element_affinity_type:
            el = ELEMENTS[p.element_affinity_type]
            epx = eq_x + 70 + 22
            pygame.draw.circle(surf, el["glow"], (epx + 8, pot_y + 9), 8)
            pygame.draw.circle(surf, (255, 255, 255), (epx + 8, pot_y + 9), 8, 1)
        cur_y = cy + 50
        for i, curse in enumerate(p.curses):
            draw_text(surf, "☠ %s" % curse["name"], 11, curse["color"], (bx, cur_y + i * 16), bold=True)
        draw_text_right(surf, "$ %d" % p.gold, 20, C_GOLD, W - 12, 12, bold=True)
        draw_text_right(surf, "LV. %d" % p.level, 17, (190, 220, 255), W - 12, 38, bold=True)
        draw_text_right(surf, "第 %d 层" % self.floor, 13, (255, 180, 190), W - 12, 60, bold=True)
        draw_text_right(surf, "房间 %d/%d" % (self.room_index + 1, len(self.plan)), 11, (240, 200, 200), W - 12, 78, bold=True)
        draw_text_right(surf, "难度：%s" % self.difficulty.upper(), 11, (255, 200, 100), W - 12, 96, bold=True)
        if p.skill_tree.points > 0:
            draw_text_right(surf, "技能点 +%d" % p.skill_tree.points, 11, (255, 220, 100), W - 12, 114, bold=True)
        if p.talent_tree.points > 0:
            draw_text_right(surf, "天赋点 +%d [T]" % p.talent_tree.points, 11, (200, 220, 100), W - 12, 130, bold=True)
        if self.room.kind == "curse_trial" and not self.room.cleared:
            draw_text(surf, "诅咒试炼：%.1f 秒" % max(0, self.room.curse_timer), 18, (255, 120, 120), (W // 2, 26), center=True, bold=True)
        if self.room.kind == "wave" and not self.room.cleared:
            draw_text(surf, "生存：%.1f 秒" % max(0, self.room.wave_timer), 18, (255, 220, 120), (W // 2, 26), center=True, bold=True)
        if self.room.kind == "arena" and not self.room.cleared:
            draw_text(surf, "竞技场 %d/%d" % (self.room.arena_stage + 1, self.room.arena_total), 18, (255, 180, 120), (W // 2, 26), center=True, bold=True)
        if self.room.kind == "reverse_parkour" and not self.room.cleared:
            if not self.room.parkour_collapsed:
                draw_text(surf, "反向迷宫：%.1f 秒" % max(0, self.room.parkour_timer), 20, (255, 100, 100), (W // 2, 26), center=True, bold=True)
                draw_text(surf, "⚠ 移动方向反转 · 找真传送门（假门无惩罚）", 14, (255, 200, 100), (W // 2, 50), center=True, bold=True)
            else:
                draw_text(surf, "⚠ 坍塌 · 击杀所有强敌！", 20, (255, 60, 60), (W // 2, 26), center=True, bold=True)
        if self.room.kind == "mine":
            if self.room.mine_grace:
                draw_text(surf, "矿山保护期：%.1f 秒" % max(0, self.room.mine_timer), 16, (150, 255, 150), (W // 2, 26), center=True, bold=True)
            else:
                draw_text(surf, "⚠ 矿山侵蚀中（每秒5%伤害）", 16, (255, 100, 100), (W // 2, 26), center=True, bold=True)
        boss = next((e for e in self.room.enemies if e.is_boss and not e.dead), None)
        if boss:
            w2, h = 620, 18
            x = (W - w2) // 2
            y = H - 66
            pygame.draw.rect(surf, (0, 0, 0), (x - 4, y - 4, w2 + 8, h + 8))
            pygame.draw.rect(surf, (50, 16, 26), (x, y, w2, h))
            col = (255, 80, 100) if boss.phase == 1 else ((255, 180, 80) if boss.phase == 2 else (255, 60, 60))
            pygame.draw.rect(surf, col, (x, y, int(w2 * clamp(boss.hp / boss.max_hp, 0, 1)), h))
            pygame.draw.rect(surf, (255, 200, 200), (x, y, w2, h), 2)
            phase_text = ["", "一阶段", "二阶段", "最终阶段"][boss.phase]
            name_map = {"guardian": "深渊守卫", "dragon": "熔岩飞龙"}
            enrage_text = " · 狂暴" if boss.enraged else ""
            draw_text(surf, "%s · %s%s   %d / %d" % (name_map.get(boss.kind, "BOSS"), phase_text, enrage_text, math.ceil(boss.hp), boss.max_hp), 13, (255, 255, 255), (W // 2, y + 1), center=True, bold=True)
            if self.boss_orbs:
                draw_text(surf, "⚠ 回血球 %d 个！20 秒内击破！" % len(self.boss_orbs), 13, (255, 100, 100), (W // 2, y - 22), center=True, bold=True)
        skills = [
            ("fire", "火球", "Q", 1.4, (255, 140, 50)),
            ("nova", "冰霜", "E", 6.0, (120, 205, 255)),
            ("blast", "震爆", "R", 6.0, (255, 240, 180)),
            ("ult", "闪电", "G", 25.0, (150, 200, 255)),
        ]
        sw, sh, sy2 = 42, 42, H - 60
        for i, (skill_key, name, key, cd_max, color) in enumerate(skills):
            sx = 16 + i * (sw + 6)
            if skill_key not in p.unlocked_skills:
                pygame.draw.rect(surf, (30, 28, 40), (sx - 1, sy2 - 1, sw + 2, sh + 2))
                pygame.draw.rect(surf, (50, 45, 60), (sx, sy2, sw, sh))
                pygame.draw.rect(surf, (90, 85, 110), (sx, sy2, sw, sh), 1)
                draw_text(surf, "锁", 16, (150, 150, 170), (sx + sw // 2, sy2 + sh // 2 - 4), center=True, bold=True)
                draw_text(surf, "Lv%d" % SKILL_UNLOCK[skill_key], 9, (150, 150, 180), (sx + sw // 2, sy2 + sh - 10), center=True, bold=True)
                continue
            pygame.draw.rect(surf, (0, 0, 0), (sx - 1, sy2 - 1, sw + 2, sh + 2))
            pygame.draw.rect(surf, darken(color, 0.22), (sx, sy2, sw, sh))
            pygame.draw.rect(surf, color, (sx, sy2, sw, sh), 2)
            cd = p.ult_cd if skill_key == "ult" else p.cd[skill_key]
            if cd > 0:
                ratio = clamp(cd / cd_max, 0, 1)
                ov = pygame.Surface((sw, int(sh * ratio)), pygame.SRCALPHA)
                ov.fill((0, 0, 0, 190))
                surf.blit(ov, (sx, sy2))
                draw_text(surf, "%.1f" % cd, 11, (255, 255, 255), (sx + sw // 2, sy2 + sh // 2), center=True, bold=True)
            draw_text(surf, name, 10, color, (sx + sw // 2, sy2 + sh // 2 - 4), center=True, bold=True)
            enh = p.skill_enhance.get(skill_key, 0)
            if enh > 0:
                draw_text(surf, "+%d" % enh, 8, (255, 255, 160), (sx + sw // 2, sy2 + sh - 18), center=True, bold=True)
            draw_text(surf, key, 9, (255, 255, 255), (sx + sw // 2, sy2 + sh - 10), center=True, bold=True)
        dash_x = 16 + 4 * (sw + 6)
        pygame.draw.rect(surf, darken((180, 220, 255), 0.22), (dash_x, sy2, sw, sh))
        pygame.draw.rect(surf, (180, 220, 255), (dash_x, sy2, sw, sh), 2)
        if p.dash_cd > 0:
            ov = pygame.Surface((sw, int(sh * clamp(p.dash_cd / 1.7, 0, 1))), pygame.SRCALPHA)
            ov.fill((0, 0, 0, 190))
            surf.blit(ov, (dash_x, sy2))
            draw_text(surf, "%.1f" % p.dash_cd, 11, (255, 255, 255), (dash_x + sw // 2, sy2 + sh // 2), center=True, bold=True)
        draw_text(surf, "冲刺", 10, (180, 220, 255), (dash_x + sw // 2, sy2 + sh // 2 - 4), center=True, bold=True)
        draw_text(surf, "空格", 9, (255, 255, 255), (dash_x + sw // 2, sy2 + sh - 10), center=True, bold=True)
        if p.combo_timer > 0 and p.combo > 0:
            combo_colors = {1: (255, 255, 255), 2: (255, 200, 120), 3: (255, 150, 90), 4: (255, 100, 100)}
            col = combo_colors.get(p.combo, (255, 255, 255))
            text = "连击 x%d" % p.combo + (" ★爆发！" if p.combo == 4 else "")
            draw_text(surf, text, 18, col, (p.x, p.y - 50), center=True, bold=True)
        hints = []
        for c in self.room.chests:
            if not c.opened and dist(p.x, p.y, c.x, c.y) < 60:
                hints.append(("按 F 开箱", (255, 230, 140), (c.x, c.y - 52), 16))
        for ea in self.room.element_altars:
            if ea.used:
                continue
            if dist(p.x, p.y, ea.x, ea.y) < 55:
                cfg = ELEMENTS[ea.element]
                hints.append(("按 F 选%s元素" % cfg["name"], cfg["glow"], (ea.x, ea.y - 60), 14))
        if self.room.kind == "relic_choice" and not self.room.cleared:
            for i, rid in enumerate(self.room.relic_choices):
                x = (COLS // 2 - 6 + i * 3) * TILE
                y = (ROWS // 2 - 2) * TILE
                if dist(p.x, p.y, x, y) < 50:
                    hints.append(("按 F 拾取", (255, 220, 140), (x, y - 40), 14))
        if self.room.kind == "mine" and dist(p.x, p.y, self.room.mine_x, self.room.mine_y) < 60:
            if self.room.mine_cooldown <= 0:
                hints.append(("按 F 挖矿", (255, 220, 100), (self.room.mine_x, self.room.mine_y - 60), 16))
            else:
                hints.append(("冷却 %.1fs" % self.room.mine_cooldown, (180, 180, 180), (self.room.mine_x, self.room.mine_y - 60), 14))
        for text, col, pos, size in hints:
            draw_text(surf, text, size, col, pos, center=True, bold=True)
        draw_text(surf, "[TAB]属性 [T]天赋 [K]技能强化 [I]商店 [O]铁匠 [M]坐骑 [F5/F9]存档", 10, (180, 180, 210), (W - 620, H - 20))
        self.hover_relic = None
        if p.relics:
            rx, ry = W - 12, 150
            for rid in list(p.relics.keys())[:8]:
                rel = RELICS.get(rid)
                if not rel:
                    continue
                r = rel.get("rarity", "common")
                cx, cy2 = rx - 8, ry + 8
                pygame.draw.circle(surf, rel["color"], (cx, cy2), 6)
                pygame.draw.circle(surf, RARITY_COLOR[r], (cx, cy2), 6, 1)
                draw_text_right(surf, rel["name"], 9, rel["color"], rx - 18, ry + 2)
                if cx - 6 < self.mouse_x < cx + 6 and cy2 - 6 < self.mouse_y < cy2 + 6:
                    self.hover_relic = rid
                ry += 16
        if self.show_stats:
            self.draw_stats(surf)
        if self.hover_relic and self.hover_relic in RELICS:
            rel = RELICS[self.hover_relic]
            mx, my = self.mouse_x, self.mouse_y
            px = mx + 15 if mx + 220 < W else mx - 215
            py = my - 10
            surf.blit(self._relic_tip_bg, (px, py))
            pygame.draw.rect(surf, rel["color"], (px, py, 200, 70), 1)
            draw_text(surf, rel["name"], 15, rel["color"], (px + 8, py + 6), bold=True)
            draw_text(surf, rel["desc"], 12, (220, 220, 240), (px + 8, py + 30))

    def draw_stats(self, surf):
        p = self.player
        pw, ph = 480, 680
        px = (W - pw) // 2
        py = (H - ph) // 2
        ov = pygame.Surface((W, H))
        ov.set_alpha(170)
        ov.fill((0, 0, 0))
        surf.blit(ov, (0, 0))
        pygame.draw.rect(surf, (24, 20, 40), (px, py, pw, ph))
        pygame.draw.rect(surf, (200, 180, 120), (px, py, pw, ph), 2)
        draw_text(surf, "角色面板", 24, (255, 230, 150), (W // 2, py + 24), center=True, bold=True)
        lines = [
            ("攻击力", p.dmg),
            ("武器", p.weapon_data["name"]),
            ("元素亲和", ELEMENTS[p.element_affinity_type]["name"] if p.element_affinity_type else "无"),
            ("暴击率", "%.0f%%" % ((p.crit_bonus + p.weapon_data["crit_bonus"] + 0.08) * 100)),
            ("暴击伤害", "+%.0f%%" % (p.crit_dmg_mult * 100)),
            ("吸血", "%.1f%%" % (p.total_lifesteal() * 100)),
            ("护甲减免", "%.0f%%" % (p.armor * 100)),
            ("护符减免", "%.0f%%" % (TALISMAN_BONUS * p.talismans * 100)),
            ("虚弱倍率", "%.1f%%" % (p.weakness_mult * 100)),
            ("生命上限", p.max_hp),
            ("魔法上限", p.max_mp),
            ("技能伤害加成", "+%.0f%%" % ((p.skill_dmg_mult + p.skill_damage_up) * 100)),
            ("宝石数量", p.gems_collected),
            ("血瓶", p.potions["health"]),
            ("蓝瓶", p.potions["mana"]),
        ]
        y = py + 60
        for name, val in lines:
            draw_text(surf, name, 14, (200, 200, 220), (px + 24, y))
            draw_text_right(surf, str(val), 14, (255, 230, 150), px + pw - 24, y)
            y += 20
        y += 5
        draw_text(surf, "诅咒列表", 15, (255, 180, 140), (px + 24, y), bold=True)
        y += 22
        if p.curses:
            for curse in p.curses:
                draw_text(surf, "☠ %s - %s" % (curse["name"], curse["desc"]), 13, curse["color"], (px + 30, y))
                y += 18
        else:
            draw_text(surf, "无", 13, (150, 150, 150), (px + 30, y))
            y += 18
        y += 5
        draw_text(surf, "装备", 15, (255, 220, 140), (px + 24, y), bold=True)
        y += 22
        eq = p.equipment.get("cloak")
        if eq:
            info = EQUIPMENT[eq.key]
            draw_text(surf, "[披风] %s +%d" % (info["name"], eq.enhance), 13, info["color"], (px + 24, y))
            y += 18
        else:
            draw_text(surf, "[披风] 无", 13, (150, 150, 150), (px + 24, y))
            y += 18
        if p.mount:
            draw_text(surf, "[坐骑] %s" % MOUNTS[p.mount]["name"], 13, MOUNTS[p.mount]["color"], (px + 24, y))
            y += 18
        y += 5
        draw_text(surf, "技能解锁 / 强化", 15, (255, 220, 140), (px + 24, y), bold=True)
        y += 22
        for skill, lv in SKILL_UNLOCK.items():
            info = SKILL_INFO[skill]
            unlocked = skill in p.unlocked_skills
            col = (150, 255, 150) if unlocked else (150, 150, 150)
            tree_lv = p.skill_tree.level.get(skill, 0)
            enh = p.skill_enhance.get(skill, 0)
            draw_text(surf, "[%s] %s  树Lv%d · 强化Lv%d" % (info["key"], info["name"], tree_lv, enh), 13, col, (px + 24, y))
            draw_text_right(surf, "✓" if unlocked else "Lv%d" % lv, 13, col, px + pw - 24, y)
            y += 18

    def draw_settings(self, surf):
        ov = pygame.Surface((W, H))
        ov.set_alpha(220)
        ov.fill((5, 5, 10))
        surf.blit(ov, (0, 0))
        pw, ph = 520, 400
        px = (W - pw) // 2
        py = (H - ph) // 2
        pygame.draw.rect(surf, (24, 20, 40), (px, py, pw, ph))
        pygame.draw.rect(surf, (200, 180, 120), (px, py, pw, ph), 2)
        draw_text(surf, "设置", 24, (255, 230, 150), (W // 2, py + 25), center=True, bold=True)
        presets = [(960, 640), (1280, 720), (1600, 900), (1920, 1080)]
        draw_text(surf, "窗口尺寸（按 1-4）", 16, (220, 220, 240), (px + 30, py + 70), bold=True)
        for i, (w_, h_) in enumerate(presets):
            cur = (window.get_size() == (w_, h_))
            col = (255, 220, 100) if cur else (180, 180, 220)
            draw_text(surf, "[%d] %d×%d" % (i + 1, w_, h_), 14, col, (px + 40, py + 100 + i * 24), bold=cur)
        draw_text(surf, "音量调节（← → 调整）", 16, (220, 220, 240), (px + 30, py + 220), bold=True)
        sfx_bar = "█" * int(self.audio.sfx_volume * 10) + "░" * (10 - int(self.audio.sfx_volume * 10))
        draw_text(surf, "音效: [%s] %d%%" % (sfx_bar, int(self.audio.sfx_volume * 100)), 14, (180, 220, 255), (px + 40, py + 250), bold=True)
        draw_text(surf, "F5 保存 · F9 读取 · ESC 关闭", 14, (255, 200, 140), (W // 2, py + ph - 40), center=True, bold=True)

    def draw_shop(self, surf):
        p = self.player
        items = make_buy_items(p)
        self.shop.items_cache = items
        per_page = 10
        total_pages = max(1, (len(items) + per_page - 1) // per_page)
        self.shop.page = min(self.shop.page, total_pages - 1)
        start = self.shop.page * per_page
        end = min(start + per_page, len(items))
        page_items = items[start:end]
        pw = 700
        ph = 100 + len(page_items) * 50 + 60
        px = (W - pw) // 2
        py = (H - ph) // 2
        pygame.draw.rect(surf, (30, 24, 46), (px, py, pw, ph))
        pygame.draw.rect(surf, (160, 130, 220), (px + 2, py + 2, pw - 4, ph - 4), 3)
        draw_text(surf, "神秘商人（按 I 关闭 · 游戏不暂停）", 20, (255, 220, 130), (W // 2, py + 18), center=True, bold=True)
        draw_text(surf, "金币：%d  (第 %d/%d 页 Q/E 翻页)" % (p.gold, self.shop.page + 1, total_pages), 16, C_GOLD, (W // 2, py + 45), center=True, bold=True)
        self.shop.rects = []
        for j, (key, name, desc, cost, action, owned) in enumerate(page_items):
            idx = start + j
            y = py + 75 + j * 50
            rect = pygame.Rect(px + 30, y, pw - 60, 46)
            self.shop.rects.append(rect)
            afford = p.gold >= cost
            hover = rect.collidepoint(self.mouse_x, self.mouse_y) and afford and not owned
            if owned:
                bg_c, bd_c = (30, 40, 30), (80, 140, 80)
            elif hover:
                bg_c, bd_c = (70, 62, 96), (255, 215, 120)
            elif afford:
                bg_c, bd_c = (60, 52, 86), (255, 215, 120)
            else:
                bg_c, bd_c = (46, 42, 58), (120, 110, 140)
            pygame.draw.rect(surf, bg_c, rect)
            pygame.draw.rect(surf, bd_c, rect, 1)
            name_c = (100, 200, 100) if owned else ((240, 240, 255) if afford else (130, 126, 150))
            short_key = str(j + 1) if j < 9 else "0"
            draw_text(surf, "[%s]  %s" % (short_key, name), 15, name_c, (px + 50, y + 6), bold=True)
            draw_text(surf, desc, 11, (180, 180, 210) if afford else (110, 106, 130), (px + 50, y + 26))
            if owned:
                draw_text_right(surf, "已拥有", 14, (100, 200, 100), px + pw - 40, y + 16, bold=True)
            else:
                draw_text_right(surf, "%d 金" % cost, 15, C_GOLD if afford else (120, 110, 80), px + pw - 40, y + 16, bold=True)
        draw_text(surf, "按 1-9/0 购买 · Q/E 翻页 · I 关闭（不卖血瓶）", 12, (180, 180, 210), (W // 2, py + ph - 24), center=True)

    def draw_blacksmith(self, surf):
        ov = pygame.Surface((W, H))
        ov.set_alpha(180)
        ov.fill((15, 8, 5))
        surf.blit(ov, (0, 0))
        draw_text(surf, "铁匠（按 O 关闭 · 游戏不暂停）", 30, (255, 180, 80), (W // 2, 40), center=True, bold=True)
        draw_text(surf, "金币：%d" % self.player.gold, 18, C_GOLD, (W // 2, 78), center=True, bold=True)
        self.blacksmith.rects = []
        eq = self.player.equipment.get("cloak")
        rect = pygame.Rect(W // 2 - 300, 130, 600, 60)
        self.blacksmith.rects.append(rect)
        hover = rect.collidepoint(self.mouse_x, self.mouse_y)
        pygame.draw.rect(surf, (40, 30, 25) if hover else (28, 20, 18), rect)
        pygame.draw.rect(surf, (255, 180, 80) if hover else (120, 90, 50), rect, 2)
        draw_text(surf, "[1] 披风强化", 18, (255, 220, 140), (rect.x + 14, 136), bold=True)
        if eq:
            cost = 100 + eq.enhance * 80
            draw_text(surf, "%s +%d" % (EQUIPMENT[eq.key]["name"], eq.enhance), 15, EQUIPMENT[eq.key]["color"], (rect.x + 14, 160))
            if eq.enhance < 10:
                draw_text_right(surf, "强化 %d 金" % cost, 15, C_GOLD, rect.right - 14, 145, bold=True)
            else:
                draw_text_right(surf, "已满级", 15, (100, 255, 100), rect.right - 14, 145, bold=True)
        else:
            draw_text(surf, "未装备", 14, (150, 150, 150), (rect.x + 14, 160))
        draw_text(surf, "按 1 强化 · O 关闭", 14, (200, 200, 220), (W // 2, H - 50), center=True)

    def draw_skill_menu(self, surf):
        ov = pygame.Surface((W, H))
        ov.set_alpha(220)
        ov.fill((5, 10, 20))
        surf.blit(ov, (0, 0))
        draw_text(surf, "技能神殿", 36, (150, 200, 255), (W // 2, 40), center=True, bold=True)
        p = self.player
        draw_text(surf, "技能点：%d（升级获取）" % p.skill_tree.points, 18, (255, 220, 100), (W // 2, 80), center=True, bold=True)
        skills = ["fire", "nova", "blast", "ult"]
        self.skill_menu_rects = []
        y = 130
        for i, sk in enumerate(skills):
            tree = SKILL_TREES[sk]
            lvl = p.skill_tree.level[sk]
            rect = pygame.Rect(W // 2 - 320, y, 640, 100)
            self.skill_menu_rects.append(rect)
            hover = rect.collidepoint(self.mouse_x, self.mouse_y)
            pygame.draw.rect(surf, (30, 40, 60) if hover else (20, 28, 44), rect)
            pygame.draw.rect(surf, tree["color"] if hover else darken(tree["color"], 0.6), rect, 3)
            draw_text(surf, "[%d] %s" % (i + 1, tree["name"]), 20, tree["color"], (rect.x + 16, y + 6), bold=True)
            draw_text(surf, "Lv%d / 5" % lvl, 16, (255, 220, 100), (rect.x + 16, y + 34))
            if lvl < 5:
                next_tier = tree["tiers"][lvl]
                draw_text(surf, "下一级：%s - %s" % (next_tier["name"], next_tier["desc"]), 14, (220, 220, 240), (rect.x + 16, y + 58))
            else:
                draw_text(surf, "已满级", 14, (100, 255, 100), (rect.x + 16, y + 58))
            y += 108
        draw_text(surf, "按 1-4 升级 · ESC 关闭（K 打开技能强化）", 14, (200, 200, 220), (W // 2, H - 50), center=True)

    # 修改 6：技能强化页面
    def draw_skill_enhance(self, surf):
        ov = pygame.Surface((W, H))
        ov.set_alpha(220)
        ov.fill((10, 5, 20))
        surf.blit(ov, (0, 0))
        draw_text(surf, "技能强化", 36, (255, 200, 120), (W // 2, 34), center=True, bold=True)
        p = self.player
        draw_text(surf, "金币：%d   每次升级消耗 %d 金 · 每级 +%d%% 技能伤害 · 最多 %d 级" % (
            p.gold, SKILL_ENHANCE_COST, int(SKILL_ENHANCE_BONUS * 100), SKILL_ENHANCE_MAX),
            14, C_GOLD, (W // 2, 74), center=True, bold=True)
        self.skill_enhance_rects = []
        y = 110
        for i, sk in enumerate(["fire", "nova", "blast", "ult"]):
            info = SKILL_INFO[sk]
            lvl = p.skill_enhance.get(sk, 0)
            tree = SKILL_TREES[sk]
            rect = pygame.Rect(W // 2 - 320, y, 640, 88)
            self.skill_enhance_rects.append(rect)
            hover = rect.collidepoint(self.mouse_x, self.mouse_y)
            can = lvl < SKILL_ENHANCE_MAX and p.gold >= SKILL_ENHANCE_COST
            base_bg = (50, 36, 24) if can else (28, 24, 24)
            if hover and can:
                base_bg = (80, 58, 38)
            pygame.draw.rect(surf, base_bg, rect)
            pygame.draw.rect(surf, tree["color"] if can else (110, 100, 90), rect, 3)
            draw_text(surf, "[%d] %s" % (i + 1, info["name"]), 20, tree["color"], (rect.x + 16, y + 6), bold=True)
            # 进度条
            bar_x = rect.x + 16
            bar_y = y + 38
            bar_w = 300
            pygame.draw.rect(surf, (20, 16, 14), (bar_x, bar_y, bar_w, 14))
            seg_w = bar_w / SKILL_ENHANCE_MAX
            for k in range(SKILL_ENHANCE_MAX):
                filled = k < lvl
                col = tree["color"] if filled else (70, 60, 55)
                pygame.draw.rect(surf, col, (bar_x + k * seg_w + 1, bar_y + 1, seg_w - 2, 12))
            pygame.draw.rect(surf, (200, 180, 140), (bar_x, bar_y, bar_w, 14), 1)
            draw_text(surf, "Lv%d / %d" % (lvl, SKILL_ENHANCE_MAX), 13, (255, 230, 150), (rect.x + 340, y + 38), bold=True)
            if lvl >= SKILL_ENHANCE_MAX:
                draw_text_right(surf, "已满级", 18, (100, 255, 100), rect.right - 20, y + 28, bold=True)
            else:
                draw_text_right(surf, "%d 金" % SKILL_ENHANCE_COST, 18, C_GOLD if p.gold >= SKILL_ENHANCE_COST else (140, 110, 80), rect.right - 20, y + 28, bold=True)
            draw_text(surf, "当前加成 +%d%% 技能伤害" % int(lvl * SKILL_ENHANCE_BONUS * 100), 13, (220, 220, 240), (rect.x + 16, y + 62))
            y += 96
        draw_text(surf, "按 1-4 升级 · K/ESC 关闭（点击卡片也可升级）", 14, (200, 200, 220), (W // 2, H - 40), center=True)

    def draw_talent_menu(self, surf):
        ov = pygame.Surface((W, H))
        ov.set_alpha(220)
        ov.fill((5, 15, 10))
        surf.blit(ov, (0, 0))
        draw_text(surf, "天赋", 36, (150, 255, 180), (W // 2, 40), center=True, bold=True)
        p = self.player
        draw_text(surf, "天赋点：%d" % p.talent_tree.points, 18, (255, 220, 100), (W // 2, 80), center=True, bold=True)
        branches = ["strength", "agility", "wisdom"]
        self.talent_rects = []
        col_w = 320
        total_w = 3 * col_w + 20 * 2
        start_x = (W - total_w) // 2
        for i, br in enumerate(branches):
            tree = TALENT_TREES[br]
            lvl = p.talent_tree.talents[br]
            x = start_x + i * (col_w + 20)
            rect = pygame.Rect(x, 110, col_w, 480)
            self.talent_rects.append(rect)
            hover = rect.collidepoint(self.mouse_x, self.mouse_y)
            pygame.draw.rect(surf, (20, 30, 22) if hover else (15, 22, 16), rect)
            pygame.draw.rect(surf, tree["color"] if hover else darken(tree["color"], 0.6), rect, 3)
            draw_text(surf, tree["name"], 20, tree["color"], (x + col_w // 2, 120), center=True, bold=True)
            draw_text(surf, "Lv%d / 10" % lvl, 14, (255, 220, 100), (x + col_w // 2, 145), center=True, bold=True)
            node_y = 170
            for j, node in enumerate(tree["nodes"]):
                is_active = j < lvl
                node_col = tree["color"] if is_active else (80, 80, 80)
                pygame.draw.circle(surf, node_col, (x + 15, node_y + 6), 5)
                draw_text(surf, "Lv%d %s" % (node["lv"], node["name"]), 12, node_col if is_active else (120, 120, 120), (x + 25, node_y))
                draw_text(surf, node["desc"], 10, (200, 200, 200) if is_active else (100, 100, 100), (x + 25, node_y + 14))
                node_y += 28
            if lvl < 10:
                draw_text(surf, "按 [%d] 升级" % (i + 1), 14, (255, 220, 140), (x + col_w // 2, 560), center=True, bold=True)
            else:
                draw_text(surf, "已满级", 14, (100, 255, 100), (x + col_w // 2, 560), center=True, bold=True)
        draw_text(surf, "按 1-3 升级 · ESC/T 关闭", 14, (200, 200, 220), (W // 2, H - 30), center=True)

    def draw_death(self, surf):
        ov = pygame.Surface((W, H))
        ov.set_alpha(200)
        ov.fill((10, 0, 6))
        surf.blit(ov, (0, 0))
        draw_text(surf, "你 倒 下 了", 64, (255, 70, 80), (W // 2, H // 2 - 60), center=True, bold=True)
        draw_text(surf, "抵达第 %d 层 · 等级 %d · 击杀 %d" % (self.floor, self.player.level, self.player.kills), 20, (230, 230, 250), (W // 2, H // 2), center=True)
        draw_text(surf, "总输出 %d · 治疗 %d · 格挡 %d" % (self.player.total_damage, self.player.total_heal, self.player.total_blocks), 16, (200, 200, 220), (W // 2, H // 2 + 30), center=True)
        pulse = 0.6 + 0.4 * math.sin(self.t * 4)
        draw_text(surf, "按 R 重新开始", 28, (255, 220, 140), (W // 2, H // 2 + 80), center=True, bold=True, alpha=int(255 * pulse))

ROOM_KINDS = [
    "combat", "combat", "wave", "reverse_parkour", "trial", "vault",
    "element_altar", "arena", "curse_trial", "relic_choice", "treasure",
    "mine", "color_hunt",
]

# ============================================================
# 22. 主循环
# ============================================================
def screen_to_logical(mx, my):
    win_w, win_h = window.get_size()
    scale = min(win_w / W, win_h / H)
    new_w = int(W * scale)
    new_h = int(H * scale)
    ox = (win_w - new_w) // 2
    oy = (win_h - new_h) // 2
    return (mx - ox) / scale, (my - oy) / scale

def present():
    win_w, win_h = window.get_size()
    scale = min(win_w / W, win_h / H)
    new_w = int(W * scale)
    new_h = int(H * scale)
    ox = (win_w - new_w) // 2
    oy = (win_h - new_h) // 2
    window.fill((0, 0, 0))
    if new_w <= 0 or new_h <= 0:
        return
    scaled = pygame.transform.scale(game_surface, (new_w, new_h))
    window.blit(scaled, (ox, oy))

def main():
    global window
    # 修改 3：直接进入困难模式
    game = Game("hard")
    running = True
    while running:
        dt = clock.tick(FPS) / 1000.0
        if dt > 0.05:
            dt = 0.05
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN:
                game.keys.add(event.key)
                if game.show_settings:
                    game.keys.discard(event.key)
                    if event.key == pygame.K_1:
                        window = pygame.display.set_mode((960, 640), pygame.RESIZABLE)
                    elif event.key == pygame.K_2:
                        window = pygame.display.set_mode((1280, 720), pygame.RESIZABLE)
                    elif event.key == pygame.K_3:
                        window = pygame.display.set_mode((1600, 900), pygame.RESIZABLE)
                    elif event.key == pygame.K_4:
                        window = pygame.display.set_mode((1920, 1080), pygame.RESIZABLE)
                    elif event.key == pygame.K_LEFT:
                        game.audio.set_sfx_volume(max(0, game.audio.sfx_volume - 0.1))
                    elif event.key == pygame.K_RIGHT:
                        game.audio.set_sfx_volume(min(1, game.audio.sfx_volume + 0.1))
                    elif event.key == pygame.K_ESCAPE:
                        game.show_settings = False
                    continue
                game.on_key_down(event.key)
            elif event.type == pygame.KEYUP:
                game.keys.discard(event.key)
                game.on_key_up(event.key)
            elif event.type == pygame.MOUSEMOTION:
                lx, ly = screen_to_logical(*event.pos)
                game.mouse_x = lx
                game.mouse_y = ly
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