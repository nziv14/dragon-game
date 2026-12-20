"""דרקון הכפל - משחק לתרגול לוח הכפל לכיתה ד'.

Everything is in this one file: open it in PyCharm and click Run.
Needs Python 3.10+ (on a Mac, not the system Python 3.9, whose old Tk freezes).
Progress is saved in save_data.json next to this file.
"""
import datetime
import json
import math
import os
import random
import time
import tkinter as tk
import tkinter.font as tkfont
from tkinter import messagebox


# ======================================================================
# GAME LOGIC (no UI)
# ======================================================================

MIN_N, MAX_N = 1, 10
MAX_BOX = 4
MASTERED_BOX = 3
ROUND_SIZE = 10
TIME_ATTACK_SECONDS = 60
TIME_ATTACK_PENALTY = 3
FAST_ANSWER_SECONDS = 8  # moving and aiming takes a few seconds
RETRY_AFTER = 2
REVIEW_REPEATS = 2  # how many times each mistake comes up in a review round

MODE_LEVEL = "level"
MODE_TIME = "time"
MODE_REVIEW = "review"

ALL_TABLES = list(range(MIN_N, MAX_N + 1))

TOPIC_MUL = "mul"
TOPIC_DIV = "div"
TOPIC_FRAC = "frac"
TOPIC_MIX = "mix"
TOPICS = [(TOPIC_MUL, "כפל"), (TOPIC_DIV, "חילוק"), (TOPIC_FRAC, "שברים"), (TOPIC_MIX, "מעורב")]
TOPIC_NAMES = dict(TOPICS)
PART_SHARE = 0.6  # in fraction practice: "3/4 of 20" questions; the rest are equivalent fractions

MISSION_FEAST = "feast"
MISSION_INVADERS = "invaders"
MISSION_PIZZA = "pizza"
MISSIONS = {
    MISSION_FEAST: "המשתה של הדרקון",
    MISSION_INVADERS: "פלישת התרנגולות",
    MISSION_PIZZA: "הפיצרייה של הדרקון",
}

# Pizza kitchen: every ingredient is bought as "quantity x price per unit" with the player's real coins.
# id -> (name on the order, name of the units being bought)
PIZZA_INGREDIENTS = {
    "tomato_sauce": ("רוטב עגבניות", "כפות רוטב עגבניות"),
    "cream_sauce": ("רוטב שמנת", "כפות רוטב שמנת"),
    "cheese": ("גבינה", "חופני גבינה"),
    "olives": ("זיתים", "זיתים"),
    "mushrooms": ("פטריות", "פטריות"),
    "corn": ("תירס", "כפות תירס"),
    "pepper": ("פלפל", "פרוסות פלפל"),
    "onion": ("בצל", "טבעות בצל"),
    "pineapple": ("אננס", "חתיכות אננס"),
    "basil": ("בזיליקום", "עלי בזיליקום"),
}
PIZZA_SAUCES = ["tomato_sauce", "cream_sauce", None]
PIZZA_TOPPINGS = ["olives", "mushrooms", "corn", "pepper", "onion", "pineapple", "basil"]
PIZZA_TIP_BASE = 10

LEVELS = [
    {"title": "התחלה קלה", "tables": [1, 2, 10]},
    {"title": "כפולות של 5", "tables": [5]},
    {"title": "לוח של 3", "tables": [3]},
    {"title": "לוח של 4", "tables": [4]},
    {"title": "הקסם של 9", "tables": [9]},
    {"title": "לוח של 6", "tables": [6]},
    {"title": "לוח של 7", "tables": [7]},
    {"title": "לוח של 8", "tables": [8]},
    {"title": "האתגר הגדול", "tables": ALL_TABLES},
]

# The first steps come fast (the egg hatches in the first round); the last ones take weeks of playing.
RANKS = [
    (0, "ביצת דרקון"),
    (200, "דרקון תינוק"),
    (1000, "דרקון צעיר"),
    (3000, "דרקון מעופף"),
    (7000, "דרקון אש"),
    (15000, "מלך הדרקונים"),
]
OLD_RANK_THRESHOLDS = [0, 200, 600, 1500, 3000, 6000]  # before the steps grew; saved dragons never shrink

CORRECT_MESSAGES = [
    "מעולה!", "בול!", "יש!", "כל הכבוד!", "מושלם!", "אש!",
    "בדיוק ככה!", "גאון של מספרים!", "המוח עובד מהר!", "וואו, מדויק!",
]
STREAK_MESSAGES = {
    3: "שלוש ברצף! ממשיכים!",
    5: "חמש ברצף! זה בוער!",
    10: "עשר ברצף! בלתי ניתן לעצירה!",
    15: "חמש עשרה ברצף! הדרקון גאה!",
    20: "עשרים ברצף! אגדה!",
}
WRONG_MESSAGES = [
    "כמעט! התרגיל יחזור עוד מעט",
    "לא נורא, ככה לומדים",
    "טעות היא חלק מהאימון",
    "הדרקון לא מוותר, גם לא אנחנו!",
]

ACHIEVEMENTS = [
    ("first_round", "צעד ראשון", "לסיים סיבוב ראשון"),
    ("perfect_round", "סיבוב מושלם", "10 מתוך 10 בשלב"),
    ("streak_10", "רצף לוהט", "10 תשובות נכונות ברצף"),
    ("streak_25", "בלתי ניתן לעצירה", "25 תשובות נכונות ברצף"),
    ("correct_100", "מאה!", "100 תשובות נכונות בסך הכל"),
    ("correct_500", "חמש מאות!", "500 תשובות נכונות בסך הכל"),
    ("time_15", "זריזות", "15 נכונות בנגד השעון"),
    ("time_30", "מהיר כמו ברק", "30 נכונות בנגד השעון"),
    ("review_hero", "לומדים מטעויות", "לסיים סיבוב חזרה על טעויות"),
    ("days_3", "חוזרים לשחק", "לשחק 3 ימים ברצף"),
    ("days_7", "שבוע של אלופים", "לשחק 7 ימים ברצף"),
    ("master_half", "חצי לוח", "לשלוט ב-28 תרגילים"),
    ("master_all", "אלוף לוח הכפל", "לשלוט בכל 55 התרגילים"),
    ("all_levels", "המסע הושלם", "לעבור את כל השלבים"),
    ("all_stars", "אספן כוכבים", "3 כוכבים בכל השלבים"),
]
ACHIEVEMENT_BY_ID = {a[0]: a for a in ACHIEVEMENTS}

ALL_FACT_KEYS = ["%dx%d" % (a, b) for a in ALL_TABLES for b in ALL_TABLES if a <= b]
ALL_FACT_KEY_SET = set(ALL_FACT_KEYS)

COIN_DIVISOR = 10

SHOP_CATEGORIES = [
    ("color", "צבע"),
    ("eyes", "עיניים"),
    ("pattern", "דוגמה"),
    ("hat", "כובעים"),
    ("face", "משקפיים"),
    ("neck", "צוואר וגב"),
]


def _item(item_id, category, title, value, price=0, min_stage=0):
    return {"id": item_id, "category": category, "title": title, "value": value,
            "price": price, "min_stage": min_stage}


# Color value: (body, belly, wings). Eyes value: iris color. Others: drawing kind.
SHOP_ITEMS = [
    _item("color_green", "color", "ירוק", ("#00B894", "#B8F2D8", "#6C5CE7")),
    _item("color_blue", "color", "כחול", ("#0984E3", "#A8D8FF", "#FDCB6E")),
    _item("color_red", "color", "אדום", ("#D63031", "#FFB8B8", "#2D3436")),
    _item("color_purple", "color", "סגול", ("#6C5CE7", "#D6D0FF", "#00CEC9")),
    _item("color_orange", "color", "כתום", ("#E67E22", "#FFE0B2", "#D63031")),
    _item("color_pink", "color", "ורוד", ("#FD79A8", "#FFE3EE", "#A29BFE")),
    _item("color_ice", "color", "דרקון קרח", ("#74B9FF", "#FFFFFF", "#DFE6E9"), 180, 2),
    _item("color_night", "color", "דרקון לילה", ("#2D3436", "#636E72", "#D63031"), 220, 2),
    _item("color_gold", "color", "דרקון זהב", ("#F1C40F", "#FFF3B0", "#E67E22"), 350, 3),
    _item("eyes_dark", "eyes", "שחורות", "#2D3436"),
    _item("eyes_blue", "eyes", "כחולות", "#0984E3", 20),
    _item("eyes_green", "eyes", "ירוקות", "#00B894", 20),
    _item("eyes_brown", "eyes", "חומות", "#8D5524", 20),
    _item("eyes_red", "eyes", "אדומות", "#D63031", 40, 1),
    _item("eyes_purple", "eyes", "סגולות", "#8E44AD", 40, 1),
    _item("eyes_gold", "eyes", "זהב", "#F1C40F", 90, 3),
    _item("pattern_none", "pattern", "חלק", "none"),
    _item("pattern_spots", "pattern", "נקודות", "spots", 30),
    _item("pattern_stripes", "pattern", "פסים", "stripes", 50),
    _item("pattern_stars", "pattern", "כוכבים", "stars", 80, 1),
    _item("pattern_hearts", "pattern", "לבבות", "hearts", 80, 1),
    _item("pattern_scales", "pattern", "קשקשים", "scales", 130, 2),
    _item("hat_none", "hat", "בלי כובע", "none"),
    _item("hat_party", "hat", "כובע מסיבה", "party", 40),
    _item("hat_cap", "hat", "כובע מצחייה", "cap", 60),
    _item("hat_wizard", "hat", "כובע קוסם", "wizard", 120, 2),
    _item("hat_top", "hat", "מגבעת", "top", 150, 2),
    _item("hat_crown", "hat", "כתר", "crown", 300, 4),
    _item("face_none", "face", "בלי", "none"),
    _item("face_glasses", "face", "משקפיים", "glasses", 50),
    _item("face_sun", "face", "משקפי שמש", "sun", 90, 1),
    _item("face_mask", "face", "מסכת גיבור", "mask", 160, 3),
    _item("neck_none", "neck", "בלי", "none"),
    _item("neck_bow", "neck", "פפיון", "bow", 40),
    _item("neck_scarf", "neck", "צעיף", "scarf", 70),
    _item("neck_medal", "neck", "מדליה", "medal", 110, 2),
    _item("neck_cape", "neck", "גלימת גיבור", "cape", 200, 3),
]
ITEM_BY_ID = {item["id"]: item for item in SHOP_ITEMS}
STARTER_COLORS = [i["id"] for i in SHOP_ITEMS if i["category"] == "color" and i["price"] == 0]

LEADERBOARD_SORTS = {
    "score": lambda p: p["total_score"],
    "time": lambda p: p["best_time_attack"],
    "mastery": lambda p: mastered_count(p),
}


def default_look():
    return {cat: next(i["id"] for i in SHOP_ITEMS if i["category"] == cat and i["price"] == 0)
            for cat, _title in SHOP_CATEGORIES}


def fact_key(a, b):
    """Multiplication facts are commutative: 3x7 and 7x3 share the same stats."""
    return "%dx%d" % (min(a, b), max(a, b))


class Question:
    """One exercise. kind and numbers:
    'mul'   a x b = ?
    'div'   a : b = ?
    'part'  num/den of whole = ?          (fraction of a quantity)
    'equiv' num/den = ?/den2              (equivalent fractions, the answer is the new numerator)"""

    def __init__(self, kind, *numbers):
        self.kind = kind
        self.numbers = numbers

    def __eq__(self, other):
        return isinstance(other, Question) and (self.kind, self.numbers) == (other.kind, other.numbers)

    def __hash__(self):
        return hash((self.kind, self.numbers))

    def __repr__(self):
        return "Question%r" % ((self.kind,) + self.numbers,)

    @property
    def answer(self):
        n = self.numbers
        if self.kind == "mul":
            return n[0] * n[1]
        if self.kind == "div":
            return n[0] // n[1]
        if self.kind == "part":
            return n[2] // n[1] * n[0]
        return n[0] * n[2] // n[1]

    @property
    def topic(self):
        return TOPIC_FRAC if self.kind in ("part", "equiv") else self.kind

    @property
    def key(self):
        """Stats are kept per key. a x b and b x a share one key."""
        n = self.numbers
        if self.kind == "mul":
            return fact_key(*n)
        if self.kind == "div":
            return "%d:%d" % n
        if self.kind == "part":
            return "%d/%d*%d" % n
        return "%d/%d=?/%d" % n

    @staticmethod
    def from_key(key):
        if "=" in key:
            num, rest = key.split("/", 1)
            den, den2 = rest.split("=?/")
            return Question("equiv", int(num), int(den), int(den2))
        if "*" in key:
            frac, whole = key.split("*")
            num, den = frac.split("/")
            return Question("part", int(num), int(den), int(whole))
        if ":" in key:
            a, b = key.split(":")
            return Question("div", int(a), int(b))
        a, b = key.split("x")
        return Question("mul", int(a), int(b))

    @property
    def tables(self):
        """Which multiplication tables this exercise practices (for the "table" challenge)."""
        n = self.numbers
        if self.kind == "mul":
            return {n[0], n[1]}
        if self.kind == "div":
            return {n[1], self.answer}
        return {n[1]}

    def retry(self):
        """The question to ask again after a mistake: the same fact from the other side when there is one."""
        n = self.numbers
        if self.kind == "mul":
            return Question("mul", n[1], n[0])
        if self.kind == "div":
            return Question("div", n[0], self.answer)
        return self

    def text(self, answer="?"):
        n = self.numbers
        if self.kind == "mul":
            return "%d \u00D7 %d = %s" % (n[0], n[1], answer)
        if self.kind == "div":
            return "%d : %d = %s" % (n[0], n[1], answer)
        if self.kind == "part":
            return "%d/%d של %d = %s" % (n[0], n[1], n[2], answer)
        return "%d/%d = %s/%d" % (n[0], n[1], answer, n[2])


def mul(a, b):
    return Question("mul", a, b)


def topic_candidates(topic, tables, rng):
    """All the exercises of a topic that practice the given multiplication tables."""
    if topic == TOPIC_MIX:
        topic = rng.choice((TOPIC_MUL, TOPIC_DIV, TOPIC_FRAC))
    if topic == TOPIC_MUL:
        return [mul(t, n) for t in tables for n in ALL_TABLES]
    if topic == TOPIC_DIV:
        found = {}
        for t in tables:
            for n in ALL_TABLES:
                for q in (Question("div", t * n, t), Question("div", t * n, n)):
                    found[q.key] = q
        return list(found.values())
    dens = [t for t in tables if t >= 2] or [2]
    if rng.random() < PART_SHARE:
        return [Question("part", num, d, d * n) for d in dens for num in range(1, d) for n in ALL_TABLES]
    return [Question("equiv", num, d, d * k) for d in dens for num in range(1, d) for k in range(2, 6)
            if d * k <= 40]


def new_profile(name):
    return {
        "name": name,
        "total_score": 0,
        "total_correct": 0,
        "total_answered": 0,
        "best_streak": 0,
        "best_time_attack": 0,
        "best_round_score": 0,
        "rounds_played": 0,
        "level_stars": {},
        "facts": {},
        "achievements": [],
        "last_play_date": None,
        "day_streak": 0,
        "coins": 0,
        "owned_items": [],
        "dragon": default_look(),
        "vitals": {key: 100 for key, _name, _need in VITALS},
        "vitals_time": None,
        "last_wake_date": None,
        "home": default_home(),
        "owned_furniture": [],
        "arranged_date": None,
        "wheel_date": None,
        "wheel_prize": None,
        "pets": [],
        "pet": None,
        "topic": TOPIC_MUL,
        "stage_floor": 0,
        "best_day_streak": 0,
        "challenges": {},
    }


def items_in(category):
    return [i for i in SHOP_ITEMS if i["category"] == category]


def owns(profile, item_id):
    return ITEM_BY_ID[item_id]["price"] == 0 or item_id in profile["owned_items"]


def buy_status(profile, item_id):
    """One of: 'owned', 'locked' (rank too low), 'poor' (not enough coins), 'ok'."""
    item = ITEM_BY_ID[item_id]
    if owns(profile, item_id):
        return "owned"
    if rank_stage(profile) < item["min_stage"]:
        return "locked"
    if profile["coins"] < item["price"]:
        return "poor"
    return "ok"


def buy(profile, item_id):
    if buy_status(profile, item_id) != "ok":
        return False
    profile["coins"] -= ITEM_BY_ID[item_id]["price"]
    profile["owned_items"].append(item_id)
    equip(profile, item_id)
    return True


def equip(profile, item_id):
    if not owns(profile, item_id):
        return False
    profile["dragon"][ITEM_BY_ID[item_id]["category"]] = item_id
    return True


def total_stars(profile):
    return sum(level_stars(profile, i) for i in range(len(LEVELS)))


def leaderboard(players, sort="score"):
    key = LEADERBOARD_SORTS[sort]
    return sorted(players.values(), key=lambda p: (key(p), p["total_score"]), reverse=True)


def get_fact(profile, key):
    return profile["facts"].setdefault(key, {"box": 0, "right": 0, "wrong": 0})


def fact_box(profile, key):
    """Return the fact's Leitner box, or None if never answered."""
    fact = profile["facts"].get(key)
    if not fact or fact["right"] + fact["wrong"] == 0:
        return None
    return fact["box"]


def fact_weight(profile, key):
    fact = profile["facts"].get(key)
    if not fact:
        return 2 ** MAX_BOX
    weight = 2 ** (MAX_BOX - fact["box"])
    if fact["box"] < MASTERED_BOX:
        weight += 3 * min(fact["wrong"], 3)
    return weight


def mastered_count(profile):
    """Mastered multiplication facts (out of ALL_FACT_KEYS)."""
    return sum(1 for key, f in profile["facts"].items() if f["box"] >= MASTERED_BOX and key in ALL_FACT_KEY_SET)


def weak_facts(profile):
    return [k for k, f in profile["facts"].items() if f["wrong"] > 0 and f["box"] < MASTERED_BOX]


def _stage_by(thresholds, score):
    return max(i for i, threshold in enumerate(thresholds) if score >= threshold)


def rank_stage(profile):
    """Index into RANKS; also the dragon's growth stage. Never below a stage it already reached."""
    return max(_stage_by([t for t, _title in RANKS], profile["total_score"]), profile["stage_floor"])


def rank_for(profile):
    """Return (title, start of the progress bar, next_threshold or None)."""
    idx = rank_stage(profile)
    nxt = RANKS[idx + 1][0] if idx + 1 < len(RANKS) else None
    return RANKS[idx][1], min(RANKS[idx][0], profile["total_score"]), nxt


def answer_choices(question, count, rng):
    """The correct answer plus believable wrong ones (the typical mistakes first), shuffled."""
    correct = question.answer
    n = question.numbers
    if question.kind == "mul":
        a, b = n
        near = [(a + 1) * b, (a - 1) * b, a * (b + 1), a * (b - 1)]
        other = [correct + 1, correct - 1, correct + 2, correct - 2, correct + 10, correct - 10]
        if correct >= 10:
            other.append(int(str(correct)[::-1]))
    elif question.kind == "div":
        near = [correct + 1, correct - 1, n[1]]
        other = [correct + 2, correct - 2, correct + 3, n[0] - n[1]]
    elif question.kind == "part":
        num, den, whole = n
        unit = whole // den
        near = [unit, whole - correct, correct + unit, correct - unit]
        other = [correct + 1, correct - 1, whole // num if whole % num == 0 else correct + 2, correct + 2]
    else:
        num, den, den2 = n
        near = [num + den2 - den, num * (den2 // den + 1), num, correct + 1, correct - 1]
        other = [correct + 2, correct - 2, den2 - correct]
    rng.shuffle(near)
    rng.shuffle(other)
    wrong = []
    for value in near + other:
        if value > 0 and value != correct and value not in wrong:
            wrong.append(value)
    top = max(20, correct * 2)
    while len(wrong) < count - 1:
        value = rng.randint(1, top)
        if value != correct and value not in wrong:
            wrong.append(value)
    choices = wrong[:count - 1] + [correct]
    rng.shuffle(choices)
    return choices


def level_stars(profile, index):
    return profile["level_stars"].get(str(index), 0)


def is_level_unlocked(profile, index):
    return index == 0 or level_stars(profile, index - 1) > 0


def stars_for(correct, total):
    if total == 0:
        return 0
    ratio = correct / total
    if ratio >= 1:
        return 3
    if ratio >= 0.8:
        return 2
    if ratio >= 0.7:
        return 1
    return 0


def pizza_cost(question):
    """What one ingredient costs. mul: quantity x price each; div: the given total price;
    part: the whole bag (num/den of it goes on the pizza); equiv: one coin per slice."""
    n = question.numbers
    if question.kind == "mul":
        return question.answer
    if question.kind in ("div", "part"):
        return n[0] if question.kind == "div" else n[2]
    return question.answer


def pizza_units(question):
    """How many pieces of the ingredient end up on the pizza."""
    if question.kind == "mul":
        return question.numbers[0]
    if question.kind == "div":
        return question.numbers[1]
    return question.answer


class PizzaKitchen:
    """Pizza orders. The customer pays up front, the dragon buys every ingredient from that money,
    and whatever is left in the cash box when the pizza is ready is the player's profit."""

    def __init__(self, profile, rng=None):
        self.profile = profile
        self.rng = rng or random.Random()
        self.delivered = 0
        self.profit = 0
        self.order_number = 0
        self.steps = []
        self.bought = []

    def new_order(self, draw_question, max_steps=None):
        """Start an order. draw_question() supplies one Question per ingredient (see pizza_cost).
        At most max_steps ingredients (so it fits in the round)."""
        rng = self.rng
        for _ in range(100):
            sauce = rng.choice(PIZZA_SAUCES)
            cheese = rng.random() < 0.7
            toppings = rng.sample(PIZZA_TOPPINGS, rng.choice((1, 2)))
            steps = [s for s in (sauce, "cheese" if cheese else None) if s] + toppings
            if max_steps is None or len(steps) <= max_steps:
                break
        else:
            sauce, cheese, toppings = None, False, [rng.choice(PIZZA_TOPPINGS)]
            steps = list(toppings)
        self.order_number += 1
        self.sauce, self.cheese, self.toppings, self.steps = sauce, cheese, toppings, steps
        self.questions = [draw_question() for _ in steps]
        cost = sum(pizza_cost(q) for q in self.questions)
        self.price = cost + PIZZA_TIP_BASE + cost // 4
        self.cash = self.price
        self.bought = []  # (ingredient, quantity)

    def has_order(self):
        return bool(self.steps) and not self.is_ready()

    def next_ingredient(self):
        return self.steps[len(self.bought)]

    def question(self):
        return self.questions[len(self.bought)]

    def is_ready(self):
        return len(self.bought) == len(self.steps)

    def buy(self):
        question = self.question()
        cost = pizza_cost(question)
        self.cash -= cost
        self.bought.append((self.next_ingredient(), pizza_units(question)))
        return cost

    def missed(self):
        """After a wrong answer the same purchase is asked again from the other side (same price)."""
        self.questions[len(self.bought)] = self.question().retry()

    def deliver(self):
        profit = self.cash
        self.profile["coins"] += profit
        self.profit += profit
        self.delivered += 1
        self.steps = []
        return profit


class Round:
    def __init__(self, profile, mode, level_index=0, rng=None, mission=MISSION_FEAST, topic=TOPIC_MUL):
        self.profile = profile
        self.mode = mode
        self.topic = topic
        self.level_index = level_index
        self.rng = rng or random.Random()
        self.size = None if mode == MODE_TIME else ROUND_SIZE
        self.asked = 0
        self.correct = 0
        self.score = 0
        self.streak = 0
        self.best_streak = 0
        self.current = None
        self.mistakes = []
        self.correct_facts = []
        self.mission = mission
        self._retry_queue = []
        self._recent = []

        if mode == MODE_LEVEL:
            self.focus_tables = LEVELS[level_index]["tables"]
            earlier = set()
            for lvl in LEVELS[:level_index]:
                earlier.update(lvl["tables"])
            self.review_tables = sorted(earlier - set(self.focus_tables))
        else:
            self.focus_tables = ALL_TABLES
            self.review_tables = []
        self._weak_keys = weak_facts(profile) if mode == MODE_REVIEW else None
        self._review_slots = set()
        self._reviewed = set()
        if self._weak_keys:
            # Each mistake comes up about twice, spread over the round; other exercises fill the gaps.
            slots = min(ROUND_SIZE, REVIEW_REPEATS * len(self._weak_keys))
            self._review_slots = {round(i * ROUND_SIZE / slots) for i in range(slots)}

    def ask(self, question):
        """Ask a specific question (games that plan their questions ahead, like the pizzeria)."""
        self.current = question
        self._recent = (self._recent + [question.key])[-2:]

    def remaining(self):
        return None if self.size is None else self.size - self.asked

    def has_questions(self):
        return self.mode != MODE_REVIEW or bool(self._weak_keys)

    def is_over(self):
        return self.size is not None and self.asked >= self.size

    def _candidates(self):
        if self.mode == MODE_REVIEW:
            if self.asked in self._review_slots:
                weak = [k for k in self._weak_keys if k not in self._recent]
                weak = [k for k in weak if k not in self._reviewed] or weak or self._weak_keys
                return [Question.from_key(key) for key in weak]
            return topic_candidates(self.topic, ALL_TABLES, self.rng)
        tables = self.focus_tables
        if self.review_tables and self.rng.random() < 0.3:
            tables = self.review_tables
        return topic_candidates(self.topic, tables, self.rng)

    def _pick(self):
        candidates = self._candidates()
        fresh = [c for c in candidates if c.key not in self._recent]
        pool = fresh or candidates
        weights = [fact_weight(self.profile, q.key) for q in pool]
        question = self.rng.choices(pool, weights=weights, k=1)[0]
        return question.retry() if question.kind == "mul" and self.rng.random() < 0.5 else question

    def next_question(self):
        for item in self._retry_queue:
            item[0] -= 1
        due = [item for item in self._retry_queue if item[0] <= 0]
        if due:
            self._retry_queue.remove(due[0])
            question = due[0][1]
        else:
            question = self._pick()
        self.current = question
        self._recent = (self._recent + [question.key])[-2:]
        self._reviewed.add(question.key)
        return question

    def answer(self, value, elapsed):
        question = self.current
        correct_answer = question.answer
        is_correct = value == correct_answer
        fact = get_fact(self.profile, question.key)
        self.asked += 1
        self.profile["total_answered"] += 1
        points = 0
        fast = False

        if is_correct:
            self.correct += 1
            self.correct_facts.append(question)
            self.streak += 1
            self.best_streak = max(self.best_streak, self.streak)
            fact["right"] += 1
            fact["box"] = min(MAX_BOX, fact["box"] + 1)
            fast = elapsed < FAST_ANSWER_SECONDS
            points = 10 + 2 * min(self.streak - 1, 10) + (5 if fast else 0)
            self.score += points
            self.profile["total_correct"] += 1
            message = STREAK_MESSAGES.get(self.streak) or self.rng.choice(CORRECT_MESSAGES)
        else:
            self.streak = 0
            fact["wrong"] += 1
            fact["box"] = 0
            self.mistakes.append((question, value))
            # Ask the same fact again (from the other side) a couple of questions later.
            self._retry_queue.append([RETRY_AFTER + 1, question.retry()])
            message = self.rng.choice(WRONG_MESSAGES)

        return {
            "correct": is_correct,
            "correct_answer": correct_answer,
            "points": points,
            "fast": fast,
            "streak": self.streak,
            "message": message,
        }

    def finish(self, today=None, pizzas=0, now=None):
        p = self.profile
        today = today or datetime.date.today()
        records = []
        rewards = []

        p["rounds_played"] += 1
        p["total_score"] += self.score
        update_vitals(p, now, today)
        neglected = low_vitals(p)
        coins = self.score // COIN_DIVISOR
        if neglected:
            coins //= 2
        p["coins"] += coins
        change_vitals(p, ROUND_VITALS)
        if self.best_streak > p["best_streak"]:
            if p["best_streak"] > 0:
                records.append("שיא רצף חדש: %d" % self.best_streak)
            p["best_streak"] = self.best_streak
        if self.score > p["best_round_score"]:
            if p["best_round_score"] > 0:
                records.append("שיא ניקוד בסיבוב: %d" % self.score)
            p["best_round_score"] = self.score

        stars = 0
        if self.mode == MODE_LEVEL:
            stars = stars_for(self.correct, self.asked)
            key = str(self.level_index)
            p["level_stars"][key] = max(p["level_stars"].get(key, 0), stars)
        if self.mode == MODE_TIME and self.correct > p["best_time_attack"]:
            if p["best_time_attack"] > 0:
                records.append("שיא חדש בנגד השעון: %d" % self.correct)
            p["best_time_attack"] = self.correct

        today_s = today.isoformat()
        if p["last_play_date"] != today_s:
            yesterday = (today - datetime.timedelta(days=1)).isoformat()
            p["day_streak"] = p["day_streak"] + 1 if p["last_play_date"] == yesterday else 1
            p["last_play_date"] = today_s
            p["best_day_streak"] = max(p["best_day_streak"], p["day_streak"])
            bonus = day_streak_reward(p["day_streak"])
            p["coins"] += bonus
            rewards.append(("יום %d ברצף! פרס על למידה רציפה" % p["day_streak"], bonus))

        by_table = {}
        by_topic = {}
        for question in self.correct_facts:
            for t in question.tables:
                by_table[t] = by_table.get(t, 0) + 1
            # answers in a mixed round count for "mixed" (review rounds count for each exercise's own topic)
            topic = TOPIC_MIX if self.topic == TOPIC_MIX and self.mode != MODE_REVIEW else question.topic
            by_topic[topic] = by_topic.get(topic, 0) + 1
        stats = {
            "correct": self.correct, "by_table": by_table, "by_topic": by_topic, "best_streak": self.best_streak, "pizzas": pizzas,
            "perfect": self.asked >= ROUND_SIZE and self.correct == self.asked,
            "review": self.correct if self.mode == MODE_REVIEW else 0,
        }
        rewards += update_challenges(p, stats, today)

        return {
            "mode": self.mode,
            "correct": self.correct,
            "asked": self.asked,
            "score": self.score,
            "coins": coins,
            "best_streak": self.best_streak,
            "stars": stars,
            "mistakes": list(self.mistakes),
            "records": records,
            "rewards": rewards,
            "neglected": neglected,
            "new_achievements": self._unlock_achievements(stars),
        }

    def _unlock_achievements(self, stars):
        p = self.profile
        mastered = mastered_count(p)
        all_stars = [level_stars(p, i) for i in range(len(LEVELS))]
        checks = {
            "first_round": True,
            "perfect_round": self.mode == MODE_LEVEL and stars == 3,
            "streak_10": self.best_streak >= 10,
            "streak_25": self.best_streak >= 25,
            "correct_100": p["total_correct"] >= 100,
            "correct_500": p["total_correct"] >= 500,
            "time_15": self.mode == MODE_TIME and self.correct >= 15,
            "time_30": self.mode == MODE_TIME and self.correct >= 30,
            "review_hero": self.mode == MODE_REVIEW and self.asked >= ROUND_SIZE,
            "days_3": p["day_streak"] >= 3,
            "days_7": p["day_streak"] >= 7,
            "master_half": mastered >= 28,
            "master_all": mastered >= len(ALL_FACT_KEYS),
            "all_levels": all(s > 0 for s in all_stars),
            "all_stars": all(s == 3 for s in all_stars),
        }
        unlocked = []
        for ach_id, _title, _desc in ACHIEVEMENTS:
            if checks[ach_id] and ach_id not in p["achievements"]:
                p["achievements"].append(ach_id)
                unlocked.append(ACHIEVEMENT_BY_ID[ach_id])
        return unlocked


# ---------------------------------------------------------------- the dragon's home
# Vital signs are 0-100. Food, drink and mood drop with real time (even when the game is closed);
# every round uses food, drink and energy but cheers the dragon up. Energy comes back by sleeping
# (the first time the game is opened on a new day), fully only if the dragon has a bed.
VITALS = [("food", "שובע", "רעב"), ("drink", "שתייה", "צמא"), ("energy", "אנרגיה", "עייף"),
          ("fun", "מצב רוח", "משועמם")]
VITAL_DECAY_PER_HOUR = {"food": 5, "drink": 7, "energy": 0, "fun": 3}
ROUND_VITALS = {"food": -4, "drink": -5, "energy": -7, "fun": 15}
LOW_VITAL = 25
SLEEP_ENERGY_IN_BED = 100
SLEEP_ENERGY_NO_BED = 60
NEW_FURNITURE_FUN = 20
CHALLENGE_FUN = 30
ARRANGE_FUN = 10


def change_vitals(profile, effects):
    v = profile["vitals"]
    for key, amount in effects.items():
        v[key] = max(0, min(100, v[key] + amount))


def low_vitals(profile):
    """What the dragon is missing, e.g. ['רעב', 'צמא'] (empty when it is well cared for)."""
    return [need for key, _name, need in VITALS if profile["vitals"][key] < LOW_VITAL]


def update_vitals(profile, now=None, today=None):
    """Apply the time that passed. Returns True if the dragon just slept through the night."""
    now = time.time() if now is None else now
    if profile["vitals_time"] is not None:
        hours = max(0.0, (now - profile["vitals_time"]) / 3600)
        rates = dict(VITAL_DECAY_PER_HOUR)
        if profile["pets"]:
            rates["fun"] *= PET_FUN_DECAY_FACTOR
        change_vitals(profile, {k: -rate * hours for k, rate in rates.items()})
    profile["vitals_time"] = now
    day = (today or datetime.date.today()).isoformat()
    slept = profile["last_wake_date"] not in (None, day)
    if slept:
        rested = SLEEP_ENERGY_IN_BED if profile["home"]["bed"] else SLEEP_ENERGY_NO_BED
        profile["vitals"]["energy"] = max(profile["vitals"]["energy"], rested)
    profile["last_wake_date"] = day
    return slept


# Market: things the dragon eats or drinks right away. art = what to draw.
MARKET_CATEGORIES = [("fruit", "פירות וירקות"), ("food", "מאכלים"), ("drink", "שתייה"), ("potion", "שיקויים"),
                     ("furniture", "רהיטים"), ("pet", "חיות מחמד")]


def _market(item_id, category, title, price, **effects):
    return {"id": item_id, "category": category, "title": title, "price": price, "effects": effects}


MARKET_ITEMS = [
    _market("apple", "fruit", "תפוח", 6, food=15),
    _market("banana", "fruit", "בננה", 8, food=20),
    _market("orange", "fruit", "תפוז", 8, food=15, drink=10),
    _market("pear", "fruit", "אגס", 7, food=18),
    _market("grapes", "fruit", "ענבים", 8, food=15, drink=5),
    _market("strawberry", "fruit", "תות", 6, food=10, fun=5),
    _market("cherries", "fruit", "דובדבנים", 7, food=10, fun=5),
    _market("watermelon", "fruit", "אבטיח", 12, food=25, drink=10),
    _market("carrot", "fruit", "גזר", 6, food=15, energy=5),
    _market("cucumber", "fruit", "מלפפון", 5, food=10, drink=10),
    _market("tomato", "fruit", "עגבנייה", 5, food=12, drink=5),
    _market("pepper", "fruit", "פלפל", 7, food=15, energy=5),
    _market("corn", "fruit", "תירס", 9, food=25),
    _market("broccoli", "fruit", "ברוקולי", 8, food=20, energy=10),
    _market("pizza", "food", "פיצה", 20, food=50),
    _market("hamburger", "food", "המבורגר", 24, food=55, fun=5),
    _market("hotdog", "food", "נקניקייה בלחמנייה", 16, food=40, fun=5),
    _market("cake", "food", "עוגה", 18, food=35, fun=10),
    _market("cupcake", "food", "קאפקייק", 12, food=20, fun=15),
    _market("donut", "food", "דונאט", 12, food=20, fun=15),
    _market("cookie", "food", "עוגייה", 8, food=12, fun=10),
    _market("icecream", "food", "גלידה", 14, food=15, fun=15),
    _market("water", "drink", "מים", 4, drink=25),
    _market("juice", "drink", "מיץ תפוזים", 9, drink=40),
    _market("grape_juice", "drink", "מיץ ענבים", 10, drink=40, food=5),
    _market("lemonade", "drink", "לימונדה", 9, drink=35, fun=5),
    _market("soda", "drink", "סודה", 8, drink=30, fun=10),
    _market("milkshake", "drink", "מילקשייק תות", 16, drink=45, food=10, fun=10),
    _market("milkshake_choc", "drink", "מילקשייק שוקולד", 16, drink=45, food=10, fun=10),
    _market("milkshake_vanilla", "drink", "מילקשייק וניל", 16, drink=45, food=10, fun=10),
    _market("potion_energy", "potion", "שיקוי כוח", 30, energy=60),
    _market("potion_super", "potion", "שיקוי על", 80, energy=100, food=40, drink=40, fun=40),
]
MARKET_BY_ID = {i["id"]: i for i in MARKET_ITEMS}


def market_status(profile, item_id):
    """'ok' if the item can be bought now, 'poor' or 'full' (the dragon doesn't need it now)."""
    item = MARKET_BY_ID[item_id]
    if all(profile["vitals"][k] >= 98 for k in item["effects"]):
        return "full"
    return "poor" if profile["coins"] < item["price"] else "ok"


def buy_market_item(profile, item_id):
    """Buy and use at once. Returns market_status: 'ok' when it was bought."""
    item = MARKET_BY_ID[item_id]
    status = market_status(profile, item_id)
    if status != "ok":
        return status
    profile["coins"] -= item["price"]
    change_vitals(profile, item["effects"])
    return "ok"


def effects_text(effects):
    names = {key: name for key, name, _need in VITALS}
    return "  ".join("+%d %s" % (amount, names[key]) for key, amount in effects.items())


# Apartment: every slot holds one item of its kind. (slot, kind, x, y) - x, y in room pixels.
FURNITURE_KINDS = [("bed", "מיטה"), ("fridge", "מקרר"), ("sofa", "ספה"), ("table", "שולחן"), ("lamp", "מנורה"),
                   ("rug", "שטיח"), ("plant", "עציצים"), ("picture", "תמונות"), ("wall", "צבע קיר")]
HOME_SLOTS = [
    ("picture_a", "picture", 110, 105), ("picture_b", "picture", 330, 105),
    ("lamp", "lamp", 285, 290), ("plant_a", "plant", 390, 290), ("sofa", "sofa", 630, 290),
    ("fridge", "fridge", 800, 300), ("rug", "rug", 470, 372), ("bed", "bed", 140, 400),
    ("table", "table", 315, 415), ("plant_b", "plant", 720, 415),
]
SLOT_KIND = dict((slot, kind) for slot, kind, _x, _y in HOME_SLOTS)
SLOT_KIND["wall"] = "wall"


def _furniture(item_id, kind, title, value, price):
    return {"id": item_id, "kind": kind, "title": title, "value": value, "price": price}


GOLD = "#F1C40F"
FURNITURE = [
    _furniture("wall_cream", "wall", "שמנת", "#FFF1D6", 0),
    _furniture("wall_sky", "wall", "תכלת", "#D6EAF8", 20),
    _furniture("wall_pink", "wall", "ורוד", "#FADBD8", 20),
    _furniture("wall_mint", "wall", "מנטה", "#D5F5E3", 20),
    _furniture("wall_lilac", "wall", "לילך", "#E8DAEF", 30),
    _furniture("bed_blue", "bed", "מיטה כחולה", ("plain", "#74B9FF", "#A0522D"), 40),
    _furniture("bed_pink", "bed", "מיטה ורודה", ("plain", "#FD79A8", "#F5F5F5"), 40),
    _furniture("bed_green", "bed", "מיטה ירוקה", ("plain", "#55EFC4", "#A0522D"), 40),
    _furniture("bed_yellow", "bed", "מיטה צהובה", ("plain", "#FDCB6E", "#F5F5F5"), 40),
    _furniture("bed_purple", "bed", "מיטה סגולה", ("plain", "#A29BFE", "#636E72"), 40),
    _furniture("bed_red", "bed", "מיטה אדומה", ("plain", "#FF7675", "#2D3436"), 40),
    _furniture("bed_prince", "bed", "מיטת נסיך", ("prince", "#0984E3", "#DFE6E9"), 100),
    _furniture("bed_princess", "bed", "מיטת נסיכה", ("princess", "#FD79A8", "#FFFFFF"), 100),
    _furniture("bed_royal", "bed", "מיטת מלך", ("king", "#C0392B", GOLD), 150),
    _furniture("bed_queen", "bed", "מיטת מלכה", ("queen", "#8E44AD", GOLD), 150),
    _furniture("fridge_white", "fridge", "מקרר לבן", "#F5F6FA", 60),
    _furniture("fridge_red", "fridge", "מקרר אדום", "#E74C3C", 90),
    _furniture("fridge_mint", "fridge", "מקרר מנטה", "#81ECEC", 90),
    _furniture("fridge_yellow", "fridge", "מקרר צהוב", "#FDCB6E", 90),
    _furniture("fridge_pink", "fridge", "מקרר ורוד", "#FD79A8", 90),
    _furniture("fridge_blue", "fridge", "מקרר כחול", "#0984E3", 90),
    _furniture("fridge_purple", "fridge", "מקרר סגול", "#8E44AD", 90),
    _furniture("fridge_black", "fridge", "מקרר שחור", "#2D3436", 100),
    _furniture("sofa_green", "sofa", "ספה ירוקה", ("classic", "#00B894"), 70),
    _furniture("sofa_orange", "sofa", "ספה כתומה", ("classic", "#E17055"), 70),
    _furniture("sofa_blue", "sofa", "ספה כחולה", ("classic", "#0984E3"), 70),
    _furniture("sofa_pink", "sofa", "ספה עגולה ורודה", ("round", "#FD79A8"), 90),
    _furniture("sofa_yellow", "sofa", "ספה עגולה צהובה", ("round", "#FDCB6E"), 90),
    _furniture("sofa_purple", "sofa", "ספת קטיפה", ("chester", "#8E44AD"), 120),
    _furniture("sofa_red", "sofa", "ספת קטיפה אדומה", ("chester", "#C0392B"), 120),
    _furniture("table_wood", "table", "שולחן עץ", ("round", "#B9770E"), 30),
    _furniture("table_white", "table", "שולחן לבן", ("round", "#ECF0F1"), 35),
    _furniture("table_red", "table", "שולחן מרובע אדום", ("square", "#E74C3C"), 40),
    _furniture("table_blue", "table", "שולחן מרובע כחול", ("square", "#0984E3"), 40),
    _furniture("table_picnic", "table", "שולחן עם מפה", ("cloth", "#E74C3C"), 50),
    _furniture("table_cloth_blue", "table", "מפה כחולה", ("cloth", "#0984E3"), 50),
    _furniture("lamp_basic", "lamp", "מנורה צהובה", ("floor", "#FDCB6E"), 25),
    _furniture("lamp_pink", "lamp", "מנורה ורודה", ("floor", "#FD79A8"), 25),
    _furniture("lamp_blue", "lamp", "מנורה כחולה", ("floor", "#74B9FF"), 25),
    _furniture("lamp_star", "lamp", "מנורת כוכב", ("star", "#A29BFE"), 45),
    _furniture("lamp_mushroom", "lamp", "מנורת פטרייה", ("mushroom", "#E74C3C"), 50),
    _furniture("lamp_lava", "lamp", "מנורת לבה", ("lava", "#E84393"), 60),
    _furniture("lamp_lava_green", "lamp", "מנורת לבה ירוקה", ("lava", "#00B894"), 60),
    _furniture("rug_red", "rug", "שטיח אדום", ("oval", ["#E17055", "#FAB1A0"]), 25),
    _furniture("rug_blue", "rug", "שטיח כחול", ("oval", ["#0984E3", "#74B9FF"]), 25),
    _furniture("rug_rainbow", "rug", "שטיח קשת", ("oval", ["#6C5CE7", "#00B894", "#D63031", "#E17055", "#0984E3"]), 60),
    _furniture("rug_stripes", "rug", "שטיח פסים", ("rect", ["#FFEAA7", "#E17055", "#00B894"]), 40),
    _furniture("rug_purple", "rug", "שטיח סגול", ("rect", ["#A29BFE", "#6C5CE7"]), 40),
    _furniture("rug_flower", "rug", "שטיח פרח", ("flower", ["#FD79A8", "#FDCB6E"]), 50),
    _furniture("rug_leaf", "rug", "שטיח עלה", ("flower", ["#55EFC4", "#00B894"]), 50),
    _furniture("plant_cactus", "plant", "קקטוס", "cactus", 15),
    _furniture("plant_flower", "plant", "פרחים", "flower", 20),
    _furniture("plant_tree", "plant", "עץ קטן", "tree", 35),
    _furniture("pic_sun", "picture", "שמש", ("sun", "#A0522D", "rect"), 20),
    _furniture("pic_mountain", "picture", "הרים", ("mountain", "#2D3436", "rect"), 25),
    _furniture("pic_night", "picture", "לילה", ("night", GOLD, "rect"), 30),
    _furniture("pic_sea", "picture", "ים ודג", ("sea", "#FFFFFF", "rect"), 30),
    _furniture("pic_rainbow", "picture", "קשת בענן", ("rainbow", "#FD79A8", "rect"), 30),
    _furniture("pic_flowers", "picture", "זר פרחים", ("flowers", "#FFFFFF", "oval"), 30),
    _furniture("pic_heart", "picture", "לב", ("heart", "#FD79A8", "oval"), 25),
    _furniture("pic_cat", "picture", "חתול", ("cat", "#A0522D", "oval"), 35),
    _furniture("pic_dragon", "picture", "דיוקן דרקון", ("dragon", GOLD, "rect"), 50),
]
FURNITURE_BY_ID = {i["id"]: i for i in FURNITURE}


def default_home():
    home = {slot: None for slot, _kind, _x, _y in HOME_SLOTS}
    home["wall"] = "wall_cream"
    return home


def furniture_of(kind):
    return [i for i in FURNITURE if i["kind"] == kind]


def slots_of(kind):
    return [slot for slot, k in SLOT_KIND.items() if k == kind]


def owns_furniture(profile, item_id):
    return FURNITURE_BY_ID[item_id]["price"] == 0 or item_id in profile["owned_furniture"]


def place_furniture(profile, slot, item_id):
    """Put an owned item (or None = empty) in a slot of its kind."""
    if item_id is not None and (SLOT_KIND[slot] != FURNITURE_BY_ID[item_id]["kind"]
                                or not owns_furniture(profile, item_id)):
        return False
    if item_id is None and slot == "wall":
        return False
    for other, current in profile["home"].items():
        if current == item_id and item_id is not None:
            profile["home"][other] = None
    profile["home"][slot] = item_id
    return True


def arrange_furniture(profile, slot, item_id, today=None):
    """Move owned furniture around. The first change of the day cheers the dragon up."""
    if not place_furniture(profile, slot, item_id):
        return False
    day = (today or datetime.date.today()).isoformat()
    if profile.get("arranged_date") != day:
        profile["arranged_date"] = day
        change_vitals(profile, {"fun": ARRANGE_FUN})
    return True


def buy_furniture(profile, item_id, slot=None):
    """Buy an item and put it in the home (in `slot`, or the first free slot of its kind)."""
    item = FURNITURE_BY_ID[item_id]
    if owns_furniture(profile, item_id) or profile["coins"] < item["price"]:
        return False
    profile["coins"] -= item["price"]
    profile["owned_furniture"].append(item_id)
    if slot is None:
        slots = slots_of(item["kind"])
        slot = next((s for s in slots if profile["home"][s] is None), slots[0])
    place_furniture(profile, slot, item_id)
    change_vitals(profile, {"fun": NEW_FURNITURE_FUN})
    return slot


# Challenges: a new daily one every day and a weekly one every week; completing one pays coins.
# The weekly "topics" challenge asks for correct answers in every topic, so kids practice all of them.
DAILY_CHALLENGES = [("correct", 20), ("table", 10), ("rounds", 3), ("streak", 8), ("review", 5), ("pizza", 2),
                    ("topic", 15), ("topic", 15)]
WEEKLY_CHALLENGES = [("days", 5), ("correct", 150), ("pizza", 8), ("perfect", 3), ("rounds", 15)]
TOPICS_PER_TOPIC = 20
CHALLENGE_REWARD = {"daily": 40, "weekly": 200, "topics": 150}
CHALLENGE_TITLES = {"daily": "האתגר היומי", "weekly": "האתגר השבועי", "topics": "אתגר הנושאים"}


def day_streak_reward(day_streak):
    """Coins for playing on another day in a row (bigger for longer streaks)."""
    bonus = {7: 50, 14: 100, 30: 200}.get(day_streak, 0)
    return 10 * min(day_streak, 7) + bonus


def challenge_text(ch):
    kind, n = ch["kind"], ch["target"]
    return {
        "correct": "לענות נכון על %d תרגילים" % n,
        "table": "לענות נכון על %d תרגילים של לוח ה-%s" % (n, ch.get("table")),
        "rounds": "לסיים %d סיבובים" % n,
        "streak": "להגיע לרצף של %d תשובות נכונות" % n,
        "review": "לתקן %d טעויות ב'חזרה על טעויות'" % n,
        "pizza": "להכין %d פיצות בפיצרייה" % n,
        "days": "לשחק ב-%d ימים שונים השבוע" % n,
        "perfect": "%d סיבובים בלי אף טעות" % n,
        "topic": "לענות נכון על %d תרגילים ב%s" % (n, TOPIC_NAMES.get(ch.get("topic"), "")),
        "topics": "השבוע: לענות נכון על %d תרגילים בכל נושא - כפל, חילוק, שברים ומעורב" % TOPICS_PER_TOPIC,
    }[kind]


def ensure_challenges(profile, today=None):
    today = today or datetime.date.today()
    periods = {"daily": today.isoformat(), "weekly": "%d-W%02d" % today.isocalendar()[:2]}
    for which, options in (("daily", DAILY_CHALLENGES), ("weekly", WEEKLY_CHALLENGES)):
        current = profile["challenges"].get(which)
        if current and current["period"] == periods[which]:
            continue
        rng = random.Random(periods[which] + profile["name"])
        if not weak_facts(profile):
            options = [o for o in options if o[0] != "review"]
        kind, target = rng.choice(options)
        profile["challenges"][which] = {
            "period": periods[which], "kind": kind, "target": target, "progress": 0, "done": False,
            "table": rng.randint(2, 9) if kind == "table" else None, "days": [],
            "topic": rng.choice([t for t, _name in TOPICS]) if kind == "topic" else None,
        }
    current = profile["challenges"].get("topics")
    if not current or current["period"] != periods["weekly"]:
        profile["challenges"]["topics"] = {
            "period": periods["weekly"], "kind": "topics", "target": TOPICS_PER_TOPIC * len(TOPICS), "progress": 0,
            "done": False, "by_topic": {t: 0 for t, _name in TOPICS},
        }
    return profile["challenges"]


def update_challenges(profile, stats, today=None):
    """Count a finished round toward the challenges. Returns [(text, coins)] for challenges just completed."""
    today = today or datetime.date.today()
    done = []
    for which, ch in ensure_challenges(profile, today).items():
        if ch["done"]:
            continue
        kind = ch["kind"]
        if kind == "topics":
            for topic, count in stats["by_topic"].items():
                ch["by_topic"][topic] = min(TOPICS_PER_TOPIC, ch["by_topic"].get(topic, 0) + count)
            ch["progress"] = sum(ch["by_topic"].values())
        elif kind == "days":
            if today.isoformat() not in ch["days"]:
                ch["days"].append(today.isoformat())
            ch["progress"] = len(ch["days"])
        elif kind == "streak":
            ch["progress"] = max(ch["progress"], stats["best_streak"])
        else:
            ch["progress"] += {
                "correct": stats["correct"], "table": stats["by_table"].get(ch["table"], 0), "rounds": 1,
                "review": stats["review"], "pizza": stats["pizzas"], "perfect": 1 if stats["perfect"] else 0,
                "topic": stats["by_topic"].get(ch.get("topic"), 0),
            }[kind]
        if ch["progress"] >= ch["target"]:
            ch["progress"] = ch["target"]
            ch["done"] = True
            reward = CHALLENGE_REWARD[which]
            profile["coins"] += reward
            change_vitals(profile, {"fun": CHALLENGE_FUN})
            done.append(("%s הושלם!" % CHALLENGE_TITLES[which], reward))
    return done


# Daily wheel of fortune: one free spin a day.
WHEEL_PRIZES = [
    {"title": "10 מטבעות", "coins": 10, "weight": 20, "color": "#FDCB6E"},
    {"title": "ארוחה", "effects": {"food": 40}, "weight": 12, "color": "#00B894"},
    {"title": "20 מטבעות", "coins": 20, "weight": 16, "color": "#E17055"},
    {"title": "שתייה", "effects": {"drink": 40}, "weight": 12, "color": "#0984E3"},
    {"title": "50 מטבעות", "coins": 50, "weight": 8, "color": "#6C5CE7"},
    {"title": "אנרגיה", "effects": {"energy": 50}, "weight": 10, "color": "#FD79A8"},
    {"title": "100 מטבעות!", "coins": 100, "weight": 3, "color": "#D63031"},
    {"title": "פינוק מלא", "effects": {"food": 25, "drink": 25, "energy": 25, "fun": 25}, "weight": 6,
     "color": "#00CEC9"},
]


def can_spin(profile, today=None):
    return profile["wheel_date"] != (today or datetime.date.today()).isoformat()


def spin_wheel(profile, today=None, rng=random):
    """Spin today's wheel and give the prize. Returns the prize index, or None if already spun today."""
    if not can_spin(profile, today):
        return None
    index = rng.choices(range(len(WHEEL_PRIZES)), [prize["weight"] for prize in WHEEL_PRIZES])[0]
    prize = WHEEL_PRIZES[index]
    profile["coins"] += prize.get("coins", 0)
    change_vitals(profile, prize.get("effects", {}))
    profile["wheel_date"] = (today or datetime.date.today()).isoformat()
    profile["wheel_prize"] = index
    return index


def prize_text(index):
    prize = WHEEL_PRIZES[index]
    if "coins" in prize:
        return "זכיתם ב-%d מטבעות!" % prize["coins"]
    return "זכיתם ב%s: %s" % (prize["title"], effects_text(prize["effects"]))


# Pets: open after playing several days in a row (best streak ever), and cost a lot. A pet keeps the dragon happy.
PETS = [
    {"id": "cat", "title": "חתול", "price": 300, "days": 3, "sound": "מיאו! החתול מתחכך בדרקון"},
    {"id": "dog", "title": "כלב", "price": 400, "days": 5, "sound": "הב הב! הכלב מכשכש בזנב"},
    {"id": "rabbit", "title": "ארנב", "price": 500, "days": 7, "sound": "הארנב מקפץ משמחה!"},
    {"id": "bird", "title": "ציפור", "price": 600, "days": 10, "sound": "ציוץ ציוץ! הציפור שרה לדרקון"},
]
PET_BY_ID = {pet["id"]: pet for pet in PETS}
PET_FUN_DECAY_FACTOR = 0.5
NEW_PET_FUN = 40


def pet_status(profile, pet_id):
    """'owned', 'locked' (not enough days in a row yet), 'poor' or 'ok'."""
    pet = PET_BY_ID[pet_id]
    if pet_id in profile["pets"]:
        return "owned"
    if profile["best_day_streak"] < pet["days"]:
        return "locked"
    return "ok" if profile["coins"] >= pet["price"] else "poor"


def buy_pet(profile, pet_id):
    if pet_status(profile, pet_id) != "ok":
        return False
    profile["coins"] -= PET_BY_ID[pet_id]["price"]
    profile["pets"].append(pet_id)
    profile["pet"] = pet_id
    change_vitals(profile, {"fun": NEW_PET_FUN})
    return True


class Storage:
    def __init__(self, path):
        self.path = path

    def load(self):
        data = {"players": {}, "last_player": None}
        if os.path.exists(self.path):
            try:
                with open(self.path, encoding="utf-8") as f:
                    data.update(json.load(f))
            except (ValueError, OSError):
                os.replace(self.path, self.path + ".broken")
        for name, profile in data["players"].items():
            merged = new_profile(name)
            merged.update(profile)
            if "coins" not in profile:
                # Players from before the shop existed get coins for points already earned.
                merged["coins"] = merged["total_score"] // COIN_DIVISOR
            look = default_look()
            for cat, item_id in profile.get("dragon", {}).items():
                if cat in look and item_id in ITEM_BY_ID and owns(merged, item_id):
                    look[cat] = item_id
            merged["dragon"] = look
            home = default_home()
            for slot, item_id in profile.get("home", {}).items():
                if slot in home and (item_id is None or (item_id in FURNITURE_BY_ID
                                                         and FURNITURE_BY_ID[item_id]["kind"] == SLOT_KIND[slot])):
                    home[slot] = item_id
            merged["home"] = home
            merged["best_day_streak"] = max(merged["best_day_streak"], merged["day_streak"])
            merged["pets"] = [pet for pet in merged["pets"] if pet in PET_BY_ID]
            if merged["pet"] not in merged["pets"]:
                merged["pet"] = merged["pets"][0] if merged["pets"] else None
            if "stage_floor" not in profile:
                merged["stage_floor"] = _stage_by(OLD_RANK_THRESHOLDS, merged["total_score"])
            if merged["topic"] not in TOPIC_NAMES:
                merged["topic"] = TOPIC_MUL
            merged["vitals"] = dict(new_profile(name)["vitals"], **profile.get("vitals", {}))
            data["players"][name] = merged
        return data

    def save(self, data):
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        os.replace(tmp, self.path)


# ======================================================================
# DRAWINGS
# ======================================================================

BG = "#FFF6E0"
WHITE = "#FFFFFF"
DARK = "#2D3436"
PURPLE = "#6C5CE7"
GREEN = "#00B894"
RED = "#E17055"
ORANGE = "#F39C12"
BLUE = "#0984E3"
PINK = "#E84393"
GRAY = "#95A5A6"
LIGHT_GRAY = "#DFE6E9"
YELLOW = "#FDCB6E"
DIM = "#C9BFEF"  # behind a pop-up question
FONT = "Arial"
CONFETTI_COLORS = [PURPLE, GREEN, RED, ORANGE, BLUE, PINK, YELLOW]


def font(size, bold=True):
    return (FONT, size, "bold" if bold else "normal")


def _mix(color, target, amount):
    rgb = (int(color[i:i + 2], 16) for i in (1, 3, 5))
    return "#%02x%02x%02x" % tuple(int(c + (target - c) * amount) for c in rgb)


def lighten(color, amount=0.2):
    return _mix(color, 255, amount)


def darken(color, amount=0.2):
    return _mix(color, 0, amount)


def _question_tokens(question, answer):
    """Left-to-right pieces: text, or ("frac", numerator, denominator) drawn stacked."""
    n = question.numbers
    if question.kind == "mul":
        return [str(n[0]), "\u00D7", str(n[1]), "=", str(answer)]
    if question.kind == "div":
        return [str(n[0]), ":", str(n[1]), "=", str(answer)]
    if question.kind == "part":
        # read in Hebrew from the right: "3/4 of 20 = ?"
        return [str(answer), "=", str(n[2]), "של", ("frac", n[0], n[1])]
    return [("frac", n[0], n[1]), "=", ("frac", answer, n[2])]


def draw_question(canvas, question, cx, cy, size, answer="?", color=DARK, tags=()):
    """Draw an exercise centered on (cx, cy). Fractions are stacked like in the school notebook."""
    big = tkfont.Font(family=FONT, size=size, weight="bold")
    small = tkfont.Font(family=FONT, size=max(8, round(size * 0.62)), weight="bold")
    gap = size * 0.35
    # Digits and signs next to each other become one text, so a phone that draws the digits a bit
    # wider than they were measured can't push them into each other.
    tokens = []
    for token in _question_tokens(question, answer):
        plain = isinstance(token, str) and not any("\u0590" <= ch <= "\u05FF" for ch in token)
        if plain and tokens and tokens[-1][1]:
            tokens[-1] = (tokens[-1][0] + " " + token, True)
        else:
            tokens.append((token, plain))
    pieces = []
    for token, _plain in tokens:
        if isinstance(token, tuple):
            top, bottom = str(token[1]), str(token[2])
            pieces.append((token, max(small.measure(top), small.measure(bottom)) + size * 0.3))
        else:
            pieces.append((token, big.measure(token)))
    x = cx - (sum(w for _t, w in pieces) + gap * (len(pieces) - 1)) / 2
    for token, width in pieces:
        mid = x + width / 2
        if isinstance(token, tuple):
            half = size * 0.55
            canvas.create_text(mid, cy - half, text=str(token[1]), font=small, fill=color, tags=tags)
            canvas.create_line(x, cy, x + width, cy, fill=color, width=max(2, size // 12), tags=tags)
            canvas.create_text(mid, cy + half, text=str(token[2]), font=small, fill=color, tags=tags)
        else:
            canvas.create_text(mid, cy, text=token, font=big, fill=color, tags=tags)
        x += width + gap


def draw_star(canvas, cx, cy, r, fill, width=3, tags=()):
    points = []
    for i in range(10):
        radius = r if i % 2 == 0 else r * 0.45
        angle = math.pi / 2 + i * math.pi / 5
        points += [cx + radius * math.cos(angle), cy - radius * math.sin(angle)]
    return canvas.create_polygon(points, fill=fill, outline=DARK, width=width, tags=tags)


class Pen:
    """Draws in local units around an origin; facing=-1 mirrors the drawing horizontally.
    angle (radians) turns the drawing; in a turned pen ovals become polygons and arcs aren't supported."""

    def __init__(self, canvas, x, y, unit, facing=1, tags=(), angle=0.0):
        self.c, self.x, self.y, self.u, self.facing, self.tags = canvas, x, y, unit, facing, tags
        self.angle = angle

    def pt(self, x, y):
        if self.angle:
            cos, sin = math.cos(self.angle), math.sin(self.angle)
            x, y = x * cos - y * sin, x * sin + y * cos
        return self.x + self.facing * x * self.u, self.y + y * self.u

    def _flat(self, coords):
        out = []
        for i in range(0, len(coords), 2):
            out += self.pt(coords[i], coords[i + 1])
        return out

    def _bbox(self, x1, y1, x2, y2):
        (ax, ay), (bx, by) = self.pt(x1, y1), self.pt(x2, y2)
        return min(ax, bx), min(ay, by), max(ax, bx), max(ay, by)

    def w(self, n=1.0):
        return max(1, round(n * self.u / 12))

    def poly(self, coords, **kw):
        return self.c.create_polygon(self._flat(coords), tags=self.tags, **kw)

    def rect(self, x1, y1, x2, y2, **kw):
        return self.poly([x1, y1, x2, y1, x2, y2, x1, y2], **kw)

    def line(self, coords, **kw):
        return self.c.create_line(self._flat(coords), tags=self.tags, **kw)

    def oval(self, x1, y1, x2, y2, **kw):
        if self.angle and abs(abs(x2 - x1) - abs(y2 - y1)) > 1e-6:
            cx, cy, rx, ry = (x1 + x2) / 2, (y1 + y2) / 2, abs(x2 - x1) / 2, abs(y2 - y1) / 2
            coords = []
            for i in range(16):
                a = i * math.pi / 8
                coords += [cx + rx * math.cos(a), cy + ry * math.sin(a)]
            return self.poly(coords, smooth=True, **kw)
        if self.angle:
            (cx, cy), r = self.pt((x1 + x2) / 2, (y1 + y2) / 2), abs(x2 - x1) / 2 * self.u
            return self.c.create_oval(cx - r, cy - r, cx + r, cy + r, tags=self.tags, **kw)
        return self.c.create_oval(*self._bbox(x1, y1, x2, y2), tags=self.tags, **kw)

    def circle(self, x, y, r, **kw):
        return self.oval(x - r, y - r, x + r, y + r, **kw)

    def arc(self, x1, y1, x2, y2, start, extent, **kw):
        if self.facing < 0:
            start = 180 - start - extent
        return self.c.create_arc(*self._bbox(x1, y1, x2, y2), start=start, extent=extent, tags=self.tags, **kw)

    def star(self, x, y, r, fill, width=1):
        return draw_star(self.c, *self.pt(x, y), r * self.u, fill, width, self.tags)

    def heart(self, x, y, r, fill):
        return self.poly([x, y + r, x - r, y - 0.1 * r, x - 0.55 * r, y - 0.85 * r, x, y - 0.35 * r,
                          x + 0.55 * r, y - 0.85 * r, x + r, y - 0.1 * r], fill=fill, outline="", smooth=True)

    def sub(self, x, y, unit_factor, angle=0.0):
        return Pen(self.c, *self.pt(x, y), self.u * unit_factor, self.facing, self.tags, self.angle + angle)


# ---------------------------------------------------------------- dragon

def dragon_unit(stage):
    """Size of the dragon's body unit (in pixels at scale 1); the dragon grows with its stage."""
    return 22 + 4 * stage


def _draw_hat(p, kind):
    """Hat whose base center is p's origin; p's unit is the head size."""
    w = p.w(0.8)
    if kind == "party":
        p.poly([-0.38, 0.1, 0.38, 0.1, 0, -0.85], fill=PINK, outline=DARK, width=w)
        for y in (-0.15, -0.45):
            p.circle(0, y, 0.06, fill=YELLOW, outline="")
        p.circle(0, -0.85, 0.12, fill=YELLOW, outline=DARK)
    elif kind == "cap":
        p.arc(-0.5, -0.4, 0.5, 0.4, 0, 180, style="chord", fill=BLUE, outline=DARK, width=w)
        p.oval(0.2, -0.08, 0.85, 0.1, fill=BLUE, outline=DARK, width=w)
    elif kind == "wizard":
        p.poly([-0.45, 0.05, 0.45, 0.05, 0.15, -1.05], fill=PURPLE, outline=DARK, width=w)
        p.oval(-0.65, -0.05, 0.65, 0.15, fill=PURPLE, outline=DARK, width=w)
        p.star(0, -0.4, 0.15, YELLOW)
    elif kind == "top":
        p.rect(-0.32, -0.75, 0.32, 0.05, fill=DARK, outline=DARK)
        p.rect(-0.32, -0.2, 0.32, -0.06, fill=RED, outline="")
        p.rect(-0.55, 0, 0.55, 0.12, fill=DARK, outline=DARK)
    elif kind == "chef":
        p.rect(-0.38, -0.45, 0.38, 0.1, fill=WHITE, outline=DARK, width=w)
        for x, y, r in ((-0.3, -0.6, 0.3), (0.3, -0.6, 0.3), (0, -0.78, 0.36)):
            p.circle(x, y, r, fill=WHITE, outline=DARK, width=w)
        p.rect(-0.36, -0.5, 0.36, -0.3, fill=WHITE, outline="")
    elif kind == "crown":
        cw, ch = 0.45, 0.55
        p.poly([-cw, 0.1, -cw, -ch, -cw / 2, -ch / 2, 0, -ch * 1.2, cw / 2, -ch / 2, cw, -ch, cw, 0.1],
               fill=YELLOW, outline=DARK, width=w)


BODY_SPOTS = [(-0.72, -0.25), (-0.45, -0.5), (-0.82, 0.2), (-0.5, 0.0), (-0.6, 0.48), (-0.25, 0.6)]
BODY_OVAL = (-1.0, -0.7, 0.9, 0.95)  # the round plush body


def _body_top(x):
    """y of the top edge of the body oval at x."""
    x1, y1, x2, y2 = BODY_OVAL
    cx, cy, rx, ry = (x1 + x2) / 2, (y1 + y2) / 2, (x2 - x1) / 2, (y2 - y1) / 2
    return cy - ry * math.sqrt(max(0.0, 1 - ((x - cx) / rx) ** 2))


def _draw_pattern(p, kind, body):
    shade = lighten(body, 0.5)
    if kind == "stripes":
        for x in (-0.8, -0.55, -0.3):
            top = _body_top(x)
            p.line([x, top + 0.08, x - 0.08, top + 0.45], fill=shade, width=p.w(1.4), capstyle="round")
        return
    for x, y in BODY_SPOTS:
        if kind == "spots":
            p.circle(x, y, 0.11, fill=shade, outline="")
        elif kind == "stars":
            p.star(x, y, 0.12, YELLOW)
        elif kind == "hearts":
            p.heart(x, y, 0.11, RED if body == "#FD79A8" else "#FF6B9D")
        elif kind == "scales":
            p.arc(x - 0.1, y - 0.1, x + 0.1, y + 0.1, 180, 180, style="arc", outline=shade, width=p.w(0.6))


def _draw_egg(p, body, hat):
    p.oval(-0.9, -1.16, 0.9, 1.1, fill="#FFF3D6", outline=DARK, width=p.w(0.7))
    for x, y, r in ((-0.36, -0.52, 0.2), (0.3, -0.12, 0.26), (-0.2, 0.52, 0.18), (0.45, 0.58, 0.15)):
        p.circle(x, y, r, fill=body, outline="")
    p.line([-0.58, -0.12, -0.3, 0.12, -0.08, -0.16, 0.18, 0.08], fill=DARK, width=p.w(0.45))
    _draw_hat(p.sub(0, -1.0, 0.8), hat)


def draw_dragon(canvas, stage, cx, cy, look=None, scale=1.0, facing=1, tags=(), hat=None):
    """The one dragon renderer used everywhere.

    (cx, cy) is the center of the drawing. The dragon grows with its rank stage (0 = egg)
    and wears every item in `look`. facing=1 looks right, -1 looks left.
    `hat` temporarily replaces the hat from the look (e.g. "chef" in the pizzeria).
    """
    look = look or default_look()
    body, belly, wing = ITEM_BY_ID[look["color"]]["value"]
    kind = {cat: ITEM_BY_ID[look[cat]]["value"] for cat in ("pattern", "hat", "face", "neck")}
    if hat:
        kind["hat"] = hat

    if stage == 0:
        _draw_egg(Pen(canvas, cx, cy, 50 * scale, facing, tags), body, kind["hat"])
        return

    u = dragon_unit(stage) * scale
    p = Pen(canvas, cx + 0.15 * u * facing, cy + 0.515 * u, u, facing, tags)
    lw, thin = p.w(1), p.w(0.6)
    line = darken(body, 0.45)  # soft colored outlines, like the seams of a plush toy
    shade = darken(body, 0.15)
    out = dict(outline=line, width=lw)

    if kind["neck"] == "cape":
        p.poly([0.15, -0.55, 0.65, -0.45, -0.2, 0.7, -1.45, 0.85, -1.15, 0.0, -0.4, -0.55],
               fill=RED, outline=darken(RED, 0.4), width=thin, smooth=True)
    # Curly tail with a heart-shaped tip.
    p.line([-0.8, 0.55, -1.35, 0.6, -1.7, 0.3, -1.55, -0.05], fill=line, width=p.w(4.6), smooth=True,
           capstyle="round")
    p.line([-0.8, 0.55, -1.35, 0.6, -1.7, 0.3, -1.55, -0.05], fill=body, width=p.w(3.4), smooth=True,
           capstyle="round")
    p.heart(-1.58, -0.2, 0.26, line)
    p.heart(-1.58, -0.2, 0.2, wing)
    # Wing grows with the stage.
    f = 0.5 if stage == 1 else 0.7 + 0.1 * stage
    sx, sy = -0.45, -0.4

    def wp(*coords):
        pts = []
        for k in range(0, len(coords), 2):
            pts += [sx + (coords[k] - sx) * f, sy + (coords[k + 1] - sy) * f]
        return pts

    p.poly(wp(-0.3, -0.45, -0.55, -1.4, -0.95, -1.15, -1.3, -1.25, -1.4, -0.85, -1.7, -0.8, -0.8, -0.2),
           fill=wing, outline=darken(wing, 0.4), width=thin, smooth=True)
    p.line(wp(-0.45, -0.5, -0.95, -1.1), fill=darken(wing, 0.25), width=thin, capstyle="round")
    p.line(wp(-0.45, -0.5, -1.35, -0.85), fill=darken(wing, 0.25), width=thin, capstyle="round")
    # Soft round bumps along the back.
    for x in (-0.85, -0.55):
        p.circle(x, _body_top(x) + 0.02, 0.14, fill=wing, outline=darken(wing, 0.4), width=thin)
    # Far foot, body, belly with stitches, near foot and a little arm.
    p.oval(-0.9, 0.72, -0.2, 1.08, fill=shade, **out)
    p.oval(*BODY_OVAL, fill=body, **out)
    _draw_pattern(p, kind["pattern"], body)
    p.oval(-0.38, -0.32, 0.78, 0.9, fill=belly, outline=darken(belly, 0.2), width=thin)
    for y in (0.05, 0.35, 0.62):
        half = 0.5 * math.sqrt(max(0.0, 1 - ((y - 0.29) / 0.62) ** 2))
        p.arc(0.2 - half, y - 0.12, 0.2 + half, y + 0.12, 200, 140, style="arc", outline=darken(belly, 0.18),
              width=thin)
    p.oval(-0.05, 0.72, 0.75, 1.08, fill=body, **out)
    for x in (0.18, 0.35, 0.52):
        p.line([x, 0.98, x, 1.05], fill=line, width=thin)
    p.oval(0.45, -0.12, 0.9, 0.42, fill=body, **out)

    if kind["neck"] == "bow":
        p.poly([0.55, -0.42, 0.3, -0.6, 0.3, -0.22], fill=RED, outline=DARK, width=thin)
        p.poly([0.55, -0.42, 0.8, -0.6, 0.8, -0.22], fill=RED, outline=DARK, width=thin)
        p.circle(0.55, -0.42, 0.08, fill=RED, outline=DARK, width=thin)
    elif kind["neck"] == "scarf":
        p.line([-0.15, -0.5, 0.5, -0.35, 1.05, -0.55], fill=BLUE, width=p.w(3), smooth=True, capstyle="round")
        p.poly([0.0, -0.5, 0.18, -0.48, 0.1, 0.05, -0.08, 0.02], fill=BLUE, outline="")
    elif kind["neck"] == "medal":
        p.line([0.15, -0.5, 0.5, -0.05, 0.85, -0.5], fill=RED, width=p.w(0.9))
        p.circle(0.5, 0.02, 0.15, fill=YELLOW, outline=DARK, width=thin)
        p.star(0.5, 0.02, 0.09, ORANGE)

    # The big round head: little horns and ear fins behind it, a round snout, cheeks and big shiny eyes.
    for hx, tip in ((0.3, -2.15), (0.95, -2.2)):
        p.poly([hx - 0.17, -1.7, hx - 0.17, -1.7, hx + 0.02, tip, hx + 0.19, -1.72, hx + 0.19, -1.72],
               fill=YELLOW, outline=darken(YELLOW, 0.4), width=thin, smooth=True)
    p.poly([0.0, -1.35, -0.42, -1.55, -0.2, -1.05], fill=wing, outline=darken(wing, 0.4), width=thin, smooth=True)
    p.oval(-0.12, -1.88, 1.6, -0.42, fill=body, **out)
    p.oval(0.95, -1.12, 2.0, -0.48, fill=belly, **out)
    p.circle(1.72, -0.92, 0.05, fill=line, outline="")
    p.circle(1.88, -0.88, 0.04, fill=line, outline="")
    p.arc(1.25, -0.95, 1.85, -0.6, 200, 120, style="arc", outline=line, width=lw)
    p.circle(0.55, -0.82, 0.14, fill="#FF9EB5", outline="")
    if kind["face"] == "mask":
        p.oval(0.35, -1.62, 1.5, -1.08, fill=RED, outline=DARK, width=thin)
    iris = ITEM_BY_ID[look["eyes"]]["value"]
    for ex, er in ((0.68, 0.2), (1.18, 0.25)):
        p.circle(ex, -1.33, er, fill=WHITE, outline=line, width=thin)
        p.circle(ex + 0.04, -1.3, er * 0.72, fill=iris, outline="")
        p.circle(ex + 0.05, -1.29, er * 0.42, fill=DARK, outline="")
        p.circle(ex - 0.03, -1.4, er * 0.24, fill=WHITE, outline="")
        p.circle(ex + 0.12, -1.22, er * 0.1, fill=WHITE, outline="")
    if kind["face"] in ("glasses", "sun"):
        lens = DARK if kind["face"] == "sun" else ""
        p.circle(0.68, -1.33, 0.26, outline=DARK, width=lw, fill=lens)
        p.circle(1.18, -1.33, 0.31, outline=DARK, width=lw, fill=lens)
        p.line([0.94, -1.36, 0.87, -1.36], fill=DARK, width=lw)

    hat = kind["hat"] if kind["hat"] != "none" else "crown" if stage >= 5 else None
    if hat:
        _draw_hat(p.sub(0.75, -1.8, 0.6), hat)


def dragon_mouth(stage, cx, cy, scale=1.0, facing=1):
    """Canvas position of the mouth of a dragon drawn by draw_dragon with the same arguments."""
    u = dragon_unit(stage) * scale
    return cx + facing * 2.1 * u, cy - 0.25 * u


# ---------------------------------------------------------------- foods & chickens

def _shade(p, x, y, rx, ry, color, edge=None, lw=0.5, shine=True):
    """A round fruit body: darker on the lower right, a soft highlight and a shiny spot on the upper left."""
    p.oval(x - rx, y - ry, x + rx, y + ry, fill=darken(color, 0.22), outline=edge or darken(color, 0.45),
           width=p.w(lw))
    p.oval(x - rx * 0.95, y - ry * 0.95, x + rx * 0.78, y + ry * 0.8, fill=color, outline="")
    p.oval(x - rx * 0.7, y - ry * 0.72, x - rx * 0.05, y - ry * 0.15, fill=lighten(color, 0.18), outline="")
    if shine:
        p.oval(x - rx * 0.55, y - ry * 0.6, x - rx * 0.28, y - ry * 0.38, fill=lighten(color, 0.7), outline="")


def _scaled(coords, factor, dx=0.0, dy=0.0):
    """coords shrunk around their center and moved by (dx, dy)."""
    xs, ys = coords[0::2], coords[1::2]
    cx, cy = sum(xs) / len(xs), sum(ys) / len(ys)
    out = []
    for x, y in zip(xs, ys):
        out += [cx + (x - cx) * factor + dx, cy + (y - cy) * factor + dy]
    return out


def _shade_poly(p, coords, color, lw=0.5, smooth=True):
    """Like _shade, for a polygon outline."""
    p.poly(coords, fill=darken(color, 0.22), outline=darken(color, 0.45), width=p.w(lw), smooth=smooth)
    p.poly(_scaled(coords, 0.86, -0.06, -0.06), fill=color, outline="", smooth=smooth)


def _leaf(p, x1, y1, x2, y2, color="#4E9F3D", width=0.32):
    """A pointed leaf from (x1, y1) to (x2, y2) with a vein."""
    dx, dy = x2 - x1, y2 - y1
    nx, ny = -dy * width, dx * width
    mx, my = (x1 + x2) / 2, (y1 + y2) / 2
    p.poly([x1, y1, mx + nx, my + ny, x2, y2, mx - nx, my - ny], fill=color, outline=darken(color, 0.3),
           width=p.w(0.3), smooth=True)
    p.poly([x1, y1, mx + nx * 0.8, my + ny * 0.8, x2, y2, mx, my], fill=lighten(color, 0.15), outline="",
           smooth=True)
    p.line([x1, y1, mx + nx * 0.1, my + ny * 0.1, x2, y2], fill=darken(color, 0.35), width=p.w(0.3), smooth=True)


def _stem(p, coords, color="#7A5230", width=1.0):
    p.line(coords, fill=color, width=p.w(width), capstyle="round", smooth=True)


def _food_apple(p):
    body = [0, -0.58, 0.38, -0.8, 0.82, -0.58, 0.95, 0.0, 0.72, 0.68, 0.32, 0.93, 0, 0.82, -0.32, 0.93,
            -0.72, 0.68, -0.95, 0.0, -0.82, -0.58, -0.38, -0.8]
    _shade_poly(p, body, "#D7262B")
    p.poly([-0.75, -0.35, -0.45, -0.65, -0.2, -0.5, -0.45, 0.1, -0.78, 0.15], fill="#E5533A", outline="",
           smooth=True)
    for x in (-0.35, 0.1, 0.45):
        p.line([x, -0.45, x + 0.05, 0.1, x - 0.02, 0.6], fill="#C01F25", width=p.w(0.4), smooth=True)
    p.oval(-0.62, -0.5, -0.35, -0.22, fill="#F6A08A", outline="")
    p.oval(-0.55, -0.45, -0.42, -0.32, fill=WHITE, outline="")
    p.oval(-0.12, -0.66, 0.12, -0.52, fill="#8E1B1E", outline="")
    _stem(p, [0, -0.6, 0.04, -0.85, 0.14, -1.02], width=1.3)
    _leaf(p, 0.12, -0.82, 0.68, -1.0)


def _food_cake(p):
    """A slice of a layer cake with pink icing and a strawberry."""
    lw = p.w(0.4)
    p.poly([-0.95, 0.85, 0.6, 0.85, 0.6, -0.15, -0.95, -0.15], fill="#F2CF8E", outline="#B9894B", width=lw)
    for y in (0.15, 0.5):
        p.rect(-0.95, y, 0.6, y + 0.12, fill="#FFF3E0", outline="")
        p.rect(-0.95, y + 0.12, 0.6, y + 0.17, fill="#E57373", outline="")
    for x, y in ((-0.7, 0.0), (-0.2, 0.34), (0.3, 0.05), (-0.5, 0.7), (0.15, 0.68)):
        p.oval(x - 0.04, y - 0.025, x + 0.04, y + 0.025, fill="#D9AD66", outline="")
    p.poly([0.6, 0.85, 0.95, 0.55, 0.95, -0.42, 0.6, -0.15], fill="#E6BE7C", outline="#B9894B", width=lw)
    p.poly([-0.95, -0.15, 0.6, -0.15, 0.95, -0.42, -0.6, -0.42], fill="#F8BBD0", outline="#D9839E", width=lw)
    p.poly([-0.95, -0.17, 0.6, -0.17, 0.6, -0.02, 0.4, 0.06, 0.15, -0.03, -0.15, 0.1, -0.45, -0.02, -0.7, 0.06,
            -0.95, -0.03], fill="#F48FB1", outline="", smooth=True)
    p.oval(-0.55, -0.4, 0.05, -0.2, fill="#FFE4EC", outline="")
    for x in (-0.55, -0.1, 0.35):
        p.oval(x - 0.15, -0.48, x + 0.15, -0.28, fill=WHITE, outline="#F3D4DE", width=lw)
    _food_strawberry(p.sub(0.0, -0.66, 0.32))


def _food_watermelon(p):
    p.arc(-1.0, -0.85, 1.0, 1.15, 180, 180, style="chord", fill="#2E7D32", outline="#1B5E20", width=p.w(0.5))
    for i in range(5):
        a = math.pi * (0.15 + 0.175 * i)
        p.line([0.92 * math.cos(a), 0.15 + 0.92 * math.sin(a), 0.99 * math.cos(a), 0.15 + 0.99 * math.sin(a)],
               fill="#1B5E20", width=p.w(1.4))
    p.arc(-0.9, -0.75, 0.9, 1.05, 180, 180, style="chord", fill="#C5E1A5", outline="")
    p.arc(-0.84, -0.69, 0.84, 0.99, 180, 180, style="chord", fill="#EF3E55", outline="")
    p.arc(-0.6, -0.45, 0.6, 0.75, 200, 140, style="chord", fill="#F7697B", outline="")
    for x, y in ((-0.5, 0.35), (-0.2, 0.55), (0.15, 0.6), (0.45, 0.38), (-0.25, 0.3), (0.15, 0.32), (0.0, 0.45)):
        p.poly([x, y - 0.09, x + 0.045, y + 0.03, x, y + 0.08, x - 0.045, y + 0.03], fill="#2B1D16",
               outline="", smooth=True)
    p.line([-0.75, 0.2, 0.75, 0.2], fill="#F7697B", width=p.w(0.4))


def _food_donut(p):
    """A pink glazed donut seen from a little above, with sprinkles."""
    p.oval(-0.95, -0.55, 0.95, 0.75, fill="#B97A3C", outline="#8A5426", width=p.w(0.5))
    p.oval(-0.93, -0.65, 0.93, 0.6, fill="#D9A15F", outline="")
    glaze = []
    for i in range(14):
        a = i * 2 * math.pi / 14
        r = 0.84 if i % 2 else 0.74
        glaze += [r * math.cos(a), -0.03 + 0.62 * r / 0.84 * math.sin(a)]
    p.poly(glaze, fill="#F06292", outline="#C2185B", width=p.w(0.3), smooth=True)
    p.oval(-0.6, -0.45, 0.2, -0.15, fill="#F8A5C2", outline="")
    p.oval(-0.3, -0.2, 0.3, 0.15, fill="#8A5426", outline="")
    p.oval(-0.3, -0.12, 0.3, 0.18, fill="#B97A3C", outline="")
    rng = random.Random(7)
    for color in ("#FFF176", "#81D4FA", WHITE, "#AED581", "#CE93D8", "#FFB74D") * 3:
        for _ in range(20):
            a, d = rng.uniform(0, 2 * math.pi), rng.uniform(0.42, 0.72)
            x, y = d * math.cos(a), -0.03 + 0.62 * d / 0.84 * math.sin(a)
            if not (abs(x) < 0.45 and abs(y) < 0.28):
                break
        t = rng.uniform(0, math.pi)
        p.line([x - 0.07 * math.cos(t), y - 0.07 * math.sin(t), x + 0.07 * math.cos(t), y + 0.07 * math.sin(t)],
               fill=color, width=p.w(0.7), capstyle="round")


def _food_cupcake(p):
    lw = p.w(0.4)
    p.poly([-0.62, 0.15, 0.62, 0.15, 0.45, 0.95, -0.45, 0.95], fill="#EF9A9A", outline="#C26565", width=lw)
    for i in range(7):
        x = -0.6 + i * 0.2
        p.line([x, 0.15, x * 0.75, 0.95], fill="#D97878", width=lw)
    p.poly([0.2, 0.15, 0.62, 0.15, 0.45, 0.95, 0.15, 0.95], fill="#D98282", outline="")
    p.oval(-0.66, -0.05, 0.66, 0.3, fill="#A86A3A", outline="#7A4A25", width=lw)
    for x1, y1, x2, y2 in ((-0.72, -0.25, 0.72, 0.2), (-0.58, -0.55, 0.58, -0.12), (-0.4, -0.8, 0.4, -0.42)):
        p.oval(x1, y1, x2, y2, fill="#F8BBD0", outline="#E091AE", width=lw)
        p.arc(x1 + 0.08, y1 + 0.04, x2 - 0.2, y2 - 0.08, 100, 80, style="arc", outline=WHITE, width=p.w(0.6))
    p.poly([-0.12, -0.75, 0, -0.98, 0.12, -0.75], fill="#F8BBD0", outline="#E091AE", width=lw, smooth=True)
    _shade(p, 0.18, -0.85, 0.16, 0.16, "#C62828", lw=0.3)
    _stem(p, [0.2, -0.98, 0.28, -1.12, 0.4, -1.18], color="#5D8A3A", width=0.5)


def _food_strawberry(p):
    body = [-0.8, -0.45, -0.35, -0.6, 0, -0.52, 0.35, -0.6, 0.8, -0.45, 0.75, 0.1, 0.45, 0.6, 0, 0.98,
            -0.45, 0.6, -0.75, 0.1]
    _shade_poly(p, body, "#D7263D")
    p.oval(-0.6, -0.4, -0.3, 0.05, fill="#EE5266", outline="")
    for x, y in ((-0.5, -0.2), (-0.15, -0.25), (0.2, -0.25), (0.5, -0.15), (-0.35, 0.15), (0.0, 0.1),
                 (0.35, 0.15), (-0.15, 0.45), (0.18, 0.45), (0.0, 0.72), (-0.55, 0.05), (0.55, 0.12)):
        p.oval(x - 0.06, y - 0.07, x + 0.06, y + 0.07, fill="#A8172B", outline="")
        p.oval(x - 0.03, y - 0.05, x + 0.03, y + 0.03, fill="#F7D774", outline="")
    for x, y in ((-0.72, -0.35), (-0.42, -0.72), (0.42, -0.72), (0.72, -0.35), (0.05, -0.22)):
        _leaf(p, 0, -0.55, x, y, "#3C9A3C", 0.26)
    _stem(p, [0, -0.6, 0.05, -0.88], color="#4C7A2E", width=0.9)


def _food_icecream(p):
    lw = p.w(0.4)
    p.poly([-0.55, -0.05, 0.55, -0.05, 0.02, 1.05, -0.02, 1.05], fill="#D9A35B", outline="#A8732E", width=lw)
    for i in range(1, 5):
        t = i / 5
        p.line([-0.55 + 0.53 * t, -0.05 + 1.1 * t, -0.55 + 1.1 * t, -0.05], fill="#B8833F", width=lw)
        p.line([0.55 - 0.53 * t, -0.05 + 1.1 * t, 0.55 - 1.1 * t, -0.05], fill="#B8833F", width=lw)
    for cy, color in ((-0.25, "#F8BBD0"), (-0.72, "#FFF3D6")):
        p.oval(-0.55, cy - 0.45, 0.55, cy + 0.35, fill=color, outline=darken(color, 0.25), width=lw)
        p.poly([-0.6, cy + 0.05, -0.4, cy + 0.32, -0.25, cy + 0.15, -0.05, cy + 0.38, 0.15, cy + 0.15, 0.35,
                cy + 0.3, 0.6, cy + 0.05, 0, cy - 0.1], fill=color, outline="", smooth=True)
        p.oval(-0.38, cy - 0.35, -0.05, cy - 0.12, fill=lighten(color, 0.6), outline="")
    for x, y in ((-0.2, -0.75), (0.15, -0.6), (0.25, -0.85), (-0.3, -0.55)):
        p.oval(x - 0.06, y - 0.03, x + 0.06, y + 0.03, fill="#5D3A1A", outline="")
    _shade(p, 0.05, -1.12, 0.15, 0.15, "#C62828", lw=0.3)
    _stem(p, [0.08, -1.25, 0.2, -1.4], color="#5D8A3A", width=0.5)


def _food_pizza(p):
    """A slice of pepperoni pizza."""
    p.poly([-0.85, -0.55, 0.85, -0.55, 0.05, 1.0, -0.05, 1.0], fill="#F4C95D", outline="#C99A3A", width=p.w(0.4))
    p.poly([-0.78, -0.5, 0.78, -0.5, 0.55, -0.1, 0.3, 0.05, 0.25, 0.4, 0.05, 0.85, -0.2, 0.35, -0.45, 0.15,
            -0.6, -0.15], fill="#FBE3A0", outline="", smooth=True)
    for x, y in ((0.35, -0.2), (-0.2, 0.0), (0.0, 0.5)):
        p.oval(x - 0.1, y - 0.06, x + 0.1, y + 0.06, fill="#E2A54A", outline="")
    for x, y in ((-0.38, -0.3), (0.3, -0.32), (0.02, 0.15), (-0.05, -0.38)):
        p.circle(x, y, 0.17, fill="#B83227", outline="#8E2219", width=p.w(0.3))
        for dx, dy in ((-0.06, -0.04), (0.05, 0.05), (0.06, -0.06)):
            p.circle(x + dx, y + dy, 0.025, fill="#7E1B14", outline="")
    _leaf(p, -0.2, 0.3, 0.05, 0.42, "#2F8A3A", 0.35)
    p.poly([-0.95, -0.5, -0.8, -0.82, 0, -0.92, 0.8, -0.82, 0.95, -0.5, 0, -0.55], fill="#C98642", outline="#8E5A28",
           width=p.w(0.4), smooth=True)
    p.line([-0.7, -0.72, 0, -0.8, 0.7, -0.72], fill="#E0A869", width=p.w(0.8), smooth=True, capstyle="round")


def _food_banana(p):
    lw = p.w(0.5)
    outer = [-0.95, -0.55, -0.7, 0.2, -0.1, 0.62, 0.55, 0.48, 0.95, -0.15, 0.7, -0.05, 0.25, 0.15, -0.25, 0.1,
             -0.65, -0.25, -0.8, -0.6]
    p.poly(outer, fill="#E0B22A", outline="#9C7A17", width=lw, smooth=True)
    p.poly([-0.88, -0.5, -0.68, 0.05, -0.12, 0.38, 0.5, 0.25, 0.85, -0.12, 0.7, -0.05, 0.25, 0.15, -0.25, 0.1,
            -0.65, -0.25, -0.8, -0.58], fill="#F7D33C", outline="", smooth=True)
    p.line([-0.78, -0.4, -0.55, 0.0, -0.1, 0.25, 0.4, 0.18], fill="#FBE77E", width=p.w(1), smooth=True)
    p.line([-0.75, -0.3, -0.35, 0.3, 0.2, 0.45, 0.7, 0.15], fill="#C99A1E", width=lw, smooth=True)
    for x, y in ((-0.4, 0.1), (0.1, 0.4), (0.35, 0.3), (-0.6, -0.15)):
        p.oval(x - 0.04, y - 0.025, x + 0.04, y + 0.025, fill="#8A6A1A", outline="")
    p.line([0.85, -0.1, 0.98, -0.45], fill="#6D5A2B", width=p.w(1.4), capstyle="round")
    p.circle(-0.9, -0.6, 0.08, fill="#4E3B1F", outline="")


def _food_cherries(p):
    _stem(p, [-0.4, 0.15, -0.25, -0.4, 0.1, -0.85], color="#6B8E23", width=0.7)
    _stem(p, [0.42, 0.2, 0.35, -0.35, 0.1, -0.85], color="#6B8E23", width=0.7)
    _leaf(p, 0.1, -0.85, 0.7, -0.75, "#4E9F3D")
    for x, y in ((-0.42, 0.45), (0.42, 0.5)):
        p.poly([x, y - 0.3, x + 0.25, y - 0.38, x + 0.38, y, x + 0.2, y + 0.36, x - 0.2, y + 0.36, x - 0.38, y,
                x - 0.25, y - 0.38], fill="#7A0F1C", outline="#4A0810", width=p.w(0.4), smooth=True)
        p.poly([x, y - 0.26, x + 0.18, y - 0.33, x + 0.3, y - 0.05, x + 0.1, y + 0.25, x - 0.22, y + 0.25,
                x - 0.33, y - 0.03, x - 0.22, y - 0.33], fill="#B3192C", outline="", smooth=True)
        p.oval(x - 0.22, y - 0.22, x - 0.06, y - 0.06, fill="#F28B95", outline="")


def _food_orange(p):
    _shade(p, 0, 0.08, 0.86, 0.84, "#F7931E")
    rng = random.Random(4)
    for _ in range(14):
        a, d = rng.uniform(0, 2 * math.pi), 0.65 * math.sqrt(rng.random())
        x, y = d * math.cos(a), 0.08 + d * math.sin(a)
        p.circle(x, y, 0.03, fill="#D97706", outline="")
    p.circle(0.05, -0.72, 0.07, fill="#7A8F2E", outline="")
    _leaf(p, 0.05, -0.74, 0.62, -0.98, "#3F8F3A")


def _food_pear(p):
    body = [0, -0.78, 0.28, -0.55, 0.4, -0.15, 0.78, 0.35, 0.55, 0.9, -0.55, 0.9, -0.78, 0.35, -0.4, -0.15,
            -0.28, -0.55]
    _shade_poly(p, body, "#B9D25B")
    p.poly([-0.65, 0.35, -0.4, 0.05, -0.1, 0.35, -0.3, 0.75, -0.6, 0.72], fill="#D7C75A", outline="",
           smooth=True)
    rng = random.Random(5)
    for _ in range(10):
        x, y = rng.uniform(-0.45, 0.45), rng.uniform(-0.2, 0.75)
        p.circle(x, y, 0.025, fill="#8A9A3A", outline="")
    p.oval(-0.5, -0.05, -0.28, 0.25, fill="#E4F0A5", outline="")
    _stem(p, [0, -0.72, 0.05, -0.92, 0.12, -1.05], width=1.1)
    _leaf(p, 0.08, -0.9, 0.55, -1.0, "#4E9F3D")


def _food_grapes(p):
    for x, y in ((-0.45, -0.4), (0, -0.45), (0.45, -0.4), (-0.6, 0.0), (-0.2, -0.05), (0.2, -0.05), (0.6, 0.0),
                 (-0.38, 0.38), (0.0, 0.35), (0.38, 0.38), (-0.18, 0.72), (0.18, 0.72), (0.0, 1.0)):
        p.circle(x, y, 0.27, fill="#3E1F4D", outline="#2A1235", width=p.w(0.3))
        p.circle(x - 0.03, y - 0.03, 0.23, fill="#6C3483", outline="")
        p.circle(x - 0.06, y - 0.06, 0.14, fill="#7E4795", outline="")
        p.circle(x - 0.1, y - 0.11, 0.05, fill="#D7BDE2", outline="")
    _stem(p, [0, -0.65, 0.05, -0.85, 0.15, -1.02], color="#6B5B2E", width=1.1)
    _leaf(p, 0.1, -0.9, 0.75, -0.75, "#4E9F3D", 0.4)


def _food_carrot(p):
    for ex in (-0.5, 0.0, 0.5):  # feathery leaves
        _stem(p, [0, -0.55, ex * 0.5, -0.95, ex, -1.25], color="#4C9A2A", width=0.6)
        for t in (0.35, 0.65, 0.95):
            x, y = ex * t * t, -0.55 - 0.7 * t
            _leaf(p, x, y, x - 0.28, y - 0.12, "#5DAE3A", 0.3)
            _leaf(p, x, y, x + 0.28, y - 0.12, "#5DAE3A", 0.3)
    body = [-0.38, -0.55, 0.38, -0.55, 0.3, -0.05, 0.12, 0.65, 0.02, 1.02, -0.06, 0.65, -0.3, -0.05]
    p.poly(body, fill="#D9661A", outline="#A9480E", width=p.w(0.5), smooth=True)
    p.poly([-0.36, -0.52, 0.12, -0.52, 0.05, 0.2, -0.04, 0.9, -0.1, 0.5, -0.28, -0.05], fill="#F28A2E",
           outline="", smooth=True)
    p.line([-0.25, -0.4, -0.12, 0.3], fill="#F7B27A", width=p.w(0.8), smooth=True)
    for y, w in ((-0.3, 0.28), (0.0, 0.22), (0.3, 0.16), (0.55, 0.1)):
        p.line([-w, y, -w * 0.3, y + 0.04], fill="#B5530F", width=p.w(0.4))
        p.line([w * 0.9, y + 0.08, w * 0.3, y + 0.1], fill="#B5530F", width=p.w(0.4))


def _food_cucumber(p):
    body = [-0.95, 0.65, -0.85, 0.45, 0.6, -0.85, 0.85, -0.95, 0.95, -0.7, -0.55, 0.92, -0.78, 0.92]
    p.poly(body, fill="#1F5E2A", outline="#123D1A", width=p.w(0.5), smooth=True)
    p.poly([-0.9, 0.6, -0.8, 0.42, 0.65, -0.86, 0.82, -0.9, 0.7, -0.68, -0.72, 0.72], fill="#2E7D32",
           outline="", smooth=True)
    p.line([-0.72, 0.5, 0.7, -0.76], fill="#5E9E4A", width=p.w(1.3), capstyle="round")
    p.line([-0.62, 0.72, 0.8, -0.58], fill="#3F8A3F", width=p.w(0.6), capstyle="round")
    rng = random.Random(6)
    for _ in range(9):
        t = rng.uniform(-0.6, 0.6)
        x, y = t + rng.uniform(-0.1, 0.1), -t * 1.05 + rng.uniform(-0.08, 0.12)
        p.circle(x, y, 0.035, fill="#B9D7A0", outline="")
    p.circle(0.86, -0.82, 0.07, fill="#7B6A3A", outline="")


def _food_tomato(p):
    _shade(p, 0, 0.12, 0.9, 0.76, "#E0352B")
    p.line([-0.35, -0.45, -0.5, 0.1, -0.35, 0.6], fill="#C92A22", width=p.w(0.4), smooth=True)
    p.line([0.35, -0.45, 0.5, 0.1, 0.35, 0.6], fill="#C92A22", width=p.w(0.4), smooth=True)
    for x, y in ((-0.6, -0.45), (-0.32, -0.78), (0.32, -0.78), (0.6, -0.45), (0.05, -0.25)):
        _leaf(p, 0, -0.58, x, y, "#3C8D2F", 0.22)
    _stem(p, [0, -0.58, 0.04, -0.82], color="#3C8D2F", width=1.1)


def _food_pepper(p):
    """A red bell pepper with three lobes."""
    body = [-0.72, -0.42, -0.35, -0.62, 0.35, -0.62, 0.72, -0.42, 0.8, 0.25, 0.62, 0.85, 0.3, 0.95, 0, 0.82,
            -0.3, 0.95, -0.62, 0.85, -0.8, 0.25]
    _shade_poly(p, body, "#D7261E")
    p.line([-0.25, -0.5, -0.3, 0.3, -0.18, 0.88], fill="#A81812", width=p.w(0.6), smooth=True)
    p.line([0.25, -0.5, 0.3, 0.3, 0.18, 0.88], fill="#A81812", width=p.w(0.6), smooth=True)
    p.line([-0.55, -0.3, -0.6, 0.3], fill="#F2695F", width=p.w(1.2), capstyle="round")
    p.line([-0.48, -0.32, -0.5, 0.15], fill="#FBC4BE", width=p.w(0.5), capstyle="round")
    p.oval(-0.38, -0.72, 0.38, -0.5, fill="#3D7A2A", outline="#2A5A1C", width=p.w(0.4))
    _stem(p, [0, -0.66, 0.02, -0.85, 0.14, -0.98], color="#4C8A2E", width=1.6)


def _food_corn(p):
    p.oval(-0.42, -0.95, 0.42, 0.88, fill="#E3A81E", outline="#B5800F", width=p.w(0.4))
    for row in range(9):
        y = -0.78 + row * 0.19
        half = 0.38 * math.sqrt(max(0.0, 1 - (y / 0.92) ** 2))
        n = 4
        for i in range(n):
            x = -half + (i + 0.5) * 2 * half / n
            w, h = half / n * 0.95, 0.09
            p.oval(x - w, y - h, x + w, y + h, fill="#F9D44A", outline="#D9A21C", width=p.w(0.2))
            p.oval(x - w * 0.6, y - h * 0.7, x - w * 0.05, y - h * 0.1, fill="#FDEB9A", outline="")
    p.poly([-0.15, 1.0, -0.8, 0.1, -0.7, -0.6, -0.45, -0.1, -0.3, 0.55], fill="#6FAE3A", outline="#3F7A1F",
           width=p.w(0.4), smooth=True)
    p.poly([0.15, 1.0, 0.85, 0.05, 0.75, -0.45, 0.45, 0.0, 0.25, 0.55], fill="#8BC34A", outline="#3F7A1F",
           width=p.w(0.4), smooth=True)
    p.line([-0.55, -0.2, -0.3, 0.6], fill="#A5D46A", width=p.w(0.5), smooth=True)


def _food_broccoli(p):
    p.poly([-0.18, 0.1, 0.18, 0.1, 0.28, 0.98, -0.28, 0.98], fill="#9CCC65", outline="#689F38", width=p.w(0.4))
    p.line([0, 0.2, -0.45, -0.15], fill="#9CCC65", width=p.w(2), capstyle="round")
    p.line([0, 0.2, 0.45, -0.15], fill="#9CCC65", width=p.w(2), capstyle="round")
    p.line([-0.08, 0.3, -0.12, 0.9], fill="#C5E1A5", width=p.w(0.6))
    rng = random.Random(8)
    for x, y, r in ((-0.55, -0.2, 0.32), (0.55, -0.2, 0.32), (-0.3, -0.5, 0.36), (0.3, -0.5, 0.36),
                    (0, -0.72, 0.34), (0, -0.25, 0.34), (-0.25, -0.05, 0.25), (0.25, -0.05, 0.25)):
        p.circle(x, y, r, fill="#1E6B2B", outline="#154D1F", width=p.w(0.3))
        for _ in range(4):
            a, d = rng.uniform(0, 2 * math.pi), rng.uniform(0, r * 0.55)
            p.circle(x + d * math.cos(a) - 0.04, y + d * math.sin(a) - 0.04, r * 0.35,
                     fill=rng.choice(["#2E8B3D", "#388E3C", "#43A047"]), outline="")
    for x, y in ((-0.35, -0.6), (0.1, -0.85), (0.35, -0.55), (-0.6, -0.3)):
        p.circle(x, y, 0.06, fill="#7CC576", outline="")


def _food_hamburger(p):
    lw = p.w(0.4)
    p.arc(-0.9, 0.2, 0.9, 1.0, 180, 180, style="chord", fill="#C8823A", outline="#8E5A24", width=lw)
    p.rect(-0.88, 0.45, 0.88, 0.6, fill="#E2B076", outline="")
    p.poly([-0.95, 0.15, -0.8, 0.45, 0.8, 0.45, 0.95, 0.15, 0.8, 0.0, -0.8, 0.0], fill="#5A3416",
           outline="#3A200C", width=lw, smooth=True)
    for x in (-0.55, -0.15, 0.25, 0.6):
        p.line([x, 0.12, x + 0.15, 0.3], fill="#3A200C", width=lw)
    p.poly([-0.9, 0.02, 0.9, 0.02, 0.75, 0.25, 0.55, 0.05, 0.1, 0.32, -0.2, 0.05, -0.6, 0.28, -0.75, 0.05],
           fill="#F9C531", outline="#D99A0E", width=lw)
    p.rect(-0.8, -0.14, 0.8, 0.0, fill="#D9362B", outline="#A82419", width=lw)
    p.line([-1.0, -0.12, -0.75, -0.02, -0.5, -0.14, -0.25, -0.02, 0, -0.14, 0.25, -0.02, 0.5, -0.14, 0.75, -0.02,
            1.0, -0.12], fill="#6DB33F", width=p.w(1.8), smooth=True)
    p.arc(-0.92, -1.0, 0.92, 0.25, 0, 180, style="chord", fill="#C8823A", outline="#8E5A24", width=lw)
    p.arc(-0.8, -0.92, 0.65, 0.1, 30, 130, style="chord", fill="#DE9B4E", outline="")
    p.oval(-0.55, -0.82, -0.15, -0.6, fill="#ECB678", outline="")
    for x, y in ((-0.5, -0.55), (-0.15, -0.72), (0.2, -0.65), (0.5, -0.45), (-0.1, -0.45), (0.25, -0.38),
                 (-0.6, -0.3)):
        p.oval(x - 0.07, y - 0.035, x + 0.07, y + 0.035, fill="#FFF3D6", outline="#E0CFA8", width=1)


def _food_hotdog(p):
    lw = p.w(0.4)
    p.oval(-0.92, -0.05, 0.92, 0.7, fill="#C8823A", outline="#8E5A24", width=lw)
    p.oval(-0.85, 0.0, 0.85, 0.5, fill="#E2A75E", outline="")
    p.oval(-1.0, -0.3, 1.0, 0.25, fill="#A8432A", outline="#6E2515", width=lw)
    p.oval(-0.9, -0.25, 0.85, 0.05, fill="#C0583A", outline="")
    p.line([-0.7, -0.17, 0.6, -0.17], fill="#E08A6E", width=p.w(0.6), capstyle="round")
    p.line([-0.7, -0.05, -0.5, -0.15, -0.3, -0.03, -0.1, -0.15, 0.1, -0.03, 0.3, -0.15, 0.5, -0.03, 0.7, -0.13],
           fill="#F4C430", width=p.w(1.1), smooth=True, capstyle="round")
    p.oval(-0.88, 0.2, 0.88, 0.75, fill="#C8823A", outline="#8E5A24", width=lw)
    p.oval(-0.7, 0.25, 0.4, 0.45, fill="#DE9B4E", outline="")


def _food_cookie(p):
    rng = random.Random(9)
    edge = []
    for i in range(16):
        a, r = i * math.pi / 8, rng.uniform(0.86, 0.95)
        edge += [r * math.cos(a), r * math.sin(a)]
    p.poly(edge, fill="#B0763A", outline="#7E4E22", width=p.w(0.4), smooth=True)
    p.poly(_scaled(edge, 0.86, -0.04, -0.04), fill="#D6A15E", outline="", smooth=True)
    p.oval(-0.5, -0.55, 0.1, -0.2, fill="#E3B677", outline="")
    for x1, y1, x2, y2 in ((-0.35, 0.05, -0.05, 0.2), (0.2, -0.25, 0.45, -0.05)):
        p.line([x1, y1, (x1 + x2) / 2 + 0.05, (y1 + y2) / 2 - 0.05, x2, y2], fill="#A86E35", width=p.w(0.4))
    for x, y in ((-0.45, -0.2), (0.2, -0.5), (0.5, 0.2), (-0.1, 0.4), (-0.5, 0.4), (0.15, 0.05), (0.45, -0.35)):
        pts = []
        for i in range(5):
            a, r = i * 2 * math.pi / 5 + rng.uniform(0, 0.6), rng.uniform(0.08, 0.13)
            pts += [x + r * math.cos(a), y + r * math.sin(a)]
        p.poly(pts, fill="#3E2312", outline="", smooth=True)
        p.circle(x - 0.03, y - 0.03, 0.03, fill="#7A4A2A", outline="")


FOOD_DRAWERS = {
    "orange": _food_orange, "pear": _food_pear, "grapes": _food_grapes, "carrot": _food_carrot,
    "cucumber": _food_cucumber, "tomato": _food_tomato, "pepper": _food_pepper, "corn": _food_corn,
    "broccoli": _food_broccoli, "hamburger": _food_hamburger, "hotdog": _food_hotdog, "cookie": _food_cookie,
    "apple": _food_apple, "cake": _food_cake, "watermelon": _food_watermelon, "donut": _food_donut,
    "cupcake": _food_cupcake, "strawberry": _food_strawberry, "icecream": _food_icecream,
    "pizza": _food_pizza, "banana": _food_banana, "cherries": _food_cherries,
}
FOOD_KINDS = list(FOOD_DRAWERS)


def draw_food(canvas, kind, x, y, r, tags=()):
    FOOD_DRAWERS[kind](Pen(canvas, x, y, r, tags=tags))


def draw_chicken(canvas, x, y, r, tags=()):
    p = Pen(canvas, x, y, r, tags=tags)
    for fx in (-0.3, 0.3):
        p.line([fx, 0.85, fx, 1.1, fx - 0.15, 1.2], fill=ORANGE, width=p.w(1))
    for cx, cy, cr in ((-0.18, -0.85, 0.14), (0, -0.95, 0.16), (0.18, -0.85, 0.14)):
        p.circle(cx, cy, cr, fill="#D63031", outline="")
    p.oval(-1.05, -0.1, -0.55, 0.6, fill=LIGHT_GRAY, outline=DARK, width=p.w(0.5))
    p.oval(0.55, -0.1, 1.05, 0.6, fill=LIGHT_GRAY, outline=DARK, width=p.w(0.5))
    p.oval(-0.8, -0.8, 0.8, 0.95, fill=WHITE, outline=DARK, width=p.w(0.6))
    for ex in (-0.25, 0.25):
        p.circle(ex, -0.4, 0.09, fill=DARK, outline="")
    p.poly([-0.13, -0.25, 0.13, -0.25, 0, -0.05], fill=ORANGE, outline="")
    p.oval(-0.06, -0.08, 0.06, 0.1, fill="#D63031", outline="")


# ---------------------------------------------------------------- pizza

SAUCE_COLORS = {"tomato_sauce": "#C8341F", "cream_sauce": "#F6EAD0"}
CHEESE = "#FBE3A0"
TOPPING_SIZE = {"olives": 0.085, "mushrooms": 0.115, "corn": 0.085, "pepper": 0.12, "onion": 0.12,
                "pineapple": 0.14, "basil": 0.15}


def _wobbly(rng, r, n=18, jitter=0.04, cx=0.0, cy=0.0):
    """Points of a roughly round, slightly uneven outline."""
    pts = []
    for i in range(n):
        a, d = i * 2 * math.pi / n, r * (1 + rng.uniform(-jitter, jitter))
        pts += [cx + d * math.cos(a), cy + d * math.sin(a)]
    return pts


def _band(r1, r2, a1, a2, n=10):
    """Points of a curved strip between radii r1 < r2 from angle a1 to a2 (degrees)."""
    outer, inner = [], []
    for i in range(n + 1):
        a = math.radians(a1 + (a2 - a1) * i / n)
        outer += [r2 * math.cos(a), r2 * math.sin(a)]
        inner = [r1 * math.cos(a), r1 * math.sin(a)] + inner
    return outer + inner


def _arc_pts(r, a1, a2, n=8):
    pts = []
    for i in range(n + 1):
        a = math.radians(a1 + (a2 - a1) * i / n)
        pts += [r * math.cos(a), r * math.sin(a)]
    return pts


def _topping(p, kind, under=CHEESE):
    """One topping piece around p's origin (unit = piece radius); under = the color showing through holes."""
    if kind == "olives":
        p.circle(0, 0, 1, fill="#2B2A28", outline="#111111", width=p.w(0.6))
        p.circle(0.06, 0.06, 0.42, fill=under, outline="#111111", width=p.w(0.5))
        p.line(_arc_pts(0.72, 195, 265, 4), fill="#7A7A7A", width=p.w(1.2), smooth=True, capstyle="round")
    elif kind == "mushrooms":
        body = [-1, 0.1, -0.92, -0.45, -0.5, -0.85, 0, -0.95, 0.5, -0.85, 0.92, -0.45, 1, 0.1, 0.55, 0.18,
                0.36, 0.22, 0.42, 0.95, -0.42, 0.95, -0.36, 0.22, -0.55, 0.18]
        p.poly(body, fill="#EADBC4", outline="#8B6A4A", width=p.w(0.7), smooth=True)
        p.line([-0.85, 0.0, -0.8, -0.42, -0.45, -0.75, 0, -0.84, 0.45, -0.75, 0.8, -0.42, 0.85, 0.0],
               fill="#A47A55", width=p.w(1.4), smooth=True)
        p.line([-0.5, 0.1, 0.5, 0.1], fill="#C4A887", width=p.w(0.6))
        p.line([-0.15, 0.3, -0.12, 0.8], fill="#F7EEDF", width=p.w(0.7))
    elif kind == "corn":
        for x, y in ((-0.45, 0.3), (0.45, 0.3), (0.0, -0.42)):
            p.oval(x - 0.42, y - 0.48, x + 0.42, y + 0.42, fill="#F5C518", outline="#C99A0E", width=p.w(0.5))
            p.circle(x - 0.12, y - 0.15, 0.14, fill="#FCE68A", outline="")
    elif kind == "pepper":
        p.poly(_band(0.68, 1, 200, 340), fill="#3E9B3A", outline="#25672A", width=p.w(0.5))
        p.line(_arc_pts(0.86, 210, 330), fill="#7CC45E", width=p.w(0.8), smooth=True)
    elif kind == "onion":
        for r1, r2, a1, a2 in ((0.82, 1, 0, 270), (0.5, 0.66, 40, 300)):
            p.poly(_band(r1, r2, a1, a2, 14), fill="#ECD7E9", outline="#8E3B7A", width=p.w(0.6), smooth=True)
    elif kind == "pineapple":
        p.poly(_band(0.45, 1, -35, 35, 4), fill="#F6CF45", outline="#C99A0E", width=p.w(0.5))
        p.line(_arc_pts(0.5, -30, 30, 4), fill="#E7B52F", width=p.w(1.4))
        for a in (-18, 0, 18):
            ra = math.radians(a)
            p.line([0.6 * math.cos(ra), 0.6 * math.sin(ra), 0.92 * math.cos(ra), 0.92 * math.sin(ra)],
                   fill="#E0B030", width=p.w(0.4))
    elif kind == "basil":
        _leaf(p, -1, 0, 1, 0, "#2F8A3A", 0.36)


def draw_ingredient(canvas, kind, x, y, r, tags=()):
    """Icon of a pizza ingredient: a jar of sauce, a wedge of cheese, or a bowl of a topping."""
    p = Pen(canvas, x, y, r, tags=tags)
    lw = p.w(0.5)
    if kind in SAUCE_COLORS:
        color = SAUCE_COLORS[kind]
        p.poly([-0.65, -0.45, 0.65, -0.45, 0.75, 0.0, 0.7, 0.95, -0.7, 0.95, -0.75, 0.0], fill=color,
               outline=darken(color, 0.4), width=lw, smooth=True)
        p.rect(-0.72, 0.05, 0.72, 0.6, fill="#FFF8E1", outline=darken("#FFF8E1", 0.2), width=lw)
        if kind == "tomato_sauce":
            _food_tomato(p.sub(0, 0.33, 0.24))
        else:
            p.poly([0, 0.12, 0.17, 0.4, 0, 0.52, -0.17, 0.4], fill="#E3D3B0", outline="#B9A47A", width=lw,
                   smooth=True)
        p.line([-0.5, -0.3, -0.55, 0.0], fill=lighten(color, 0.5), width=p.w(1), capstyle="round")
        p.rect(-0.7, -0.85, 0.7, -0.45, fill="#B0BEC5", outline="#607D8B", width=lw)
        for lx in (-0.45, -0.15, 0.15, 0.45):
            p.line([lx, -0.8, lx, -0.5], fill="#90A4AE", width=lw)
        p.line([-0.62, -0.76, 0.62, -0.76], fill="#ECEFF1", width=lw)
    elif kind == "cheese":
        p.poly([-0.9, 0.7, 0.9, 0.7, 0.9, -0.05, -0.9, 0.25], fill="#F9D65C", outline="#C99A1E", width=lw)
        p.poly([-0.9, 0.25, 0.9, -0.05, 0.45, -0.65], fill="#FCE38A", outline="#C99A1E", width=lw)
        for hx, hy, hr in ((-0.45, 0.45, 0.13), (0.25, 0.3, 0.1), (0.6, 0.5, 0.08), (0.35, -0.18, 0.07)):
            p.oval(hx - hr, hy - hr * 0.8, hx + hr, hy + hr * 0.8, fill="#E0B23A", outline="#C99A1E", width=1)
    else:
        p.oval(-0.95, -0.1, 0.95, 0.3, fill="#CFD8DC", outline="#90A4AE", width=lw)
        size = 0.42 * TOPPING_SIZE[kind] / 0.115
        for i, (dx, dy) in enumerate(((-0.4, 0.0), (0.4, 0.0), (0.0, -0.25))):
            _topping(p.sub(dx, dy, size, 0.9 * i), kind, "#CFD8DC")
        p.arc(-0.95, -0.65, 0.95, 0.85, 180, 180, style="chord", fill="#FAFAFA", outline="#90A4AE", width=lw)
        p.line([-0.6, 0.45, -0.3, 0.62], fill=WHITE, width=p.w(1), capstyle="round")


def draw_pizza(canvas, x, y, r, layers=(), tags=()):
    """A pizza seen from above. layers: list of (ingredient, quantity) in the order they were added."""
    p = Pen(canvas, x, y, r, tags=tags)
    rng = random.Random(11)
    crust = _wobbly(rng, 1.0, 26, 0.025)
    p.poly(crust, fill="#B8742F", outline="#7E4A1C", width=p.w(0.6), smooth=True)
    p.poly(_scaled(crust, 0.96, -0.012, -0.018), fill="#D9994E", outline="", smooth=True)
    p.line(_arc_pts(0.93, 200, 280), fill="#EEC27F", width=p.w(0.6), smooth=True, capstyle="round")
    for _ in range(12):
        a, d = rng.uniform(0, 2 * math.pi), rng.uniform(0.88, 0.95)
        bx, by = d * math.cos(a), d * math.sin(a)
        p.oval(bx - 0.05, by - 0.035, bx + 0.05, by + 0.035, fill="#9A5A22", outline="")
    p.poly(_wobbly(rng, 0.85, 22, 0.02), fill="#F1D3A0", outline="#CF9A58", width=p.w(0.4), smooth=True)
    top = "#F1D3A0"
    for kind, quantity in layers:
        lr = random.Random(kind)
        if kind in SAUCE_COLORS:
            color = SAUCE_COLORS[kind]
            p.poly(_wobbly(lr, 0.8, 24, 0.035), fill=color, outline=darken(color, 0.12), width=p.w(0.3),
                   smooth=True)
            for _ in range(16):
                a, d = lr.uniform(0, 2 * math.pi), 0.72 * math.sqrt(lr.random())
                p.circle(d * math.cos(a), d * math.sin(a), lr.uniform(0.03, 0.07),
                         fill=lr.choice([darken(color, 0.12), lighten(color, 0.12)]), outline="")
            for _ in range(18):
                a, d = lr.uniform(0, 2 * math.pi), 0.75 * math.sqrt(lr.random())
                fleck = "#4F7A2A" if kind == "tomato_sauce" else "#3A3A3A"
                p.circle(d * math.cos(a), d * math.sin(a), 0.012, fill=fleck, outline="")
            top = color
        elif kind == "cheese":
            big = min(0.5 + 0.05 * quantity, 0.76)
            p.poly(_wobbly(lr, big, 20, 0.08), fill=CHEESE, outline="#EBC873", width=p.w(0.3), smooth=True)
            for _ in range(3 + min(quantity, 8)):
                a = lr.uniform(0, 2 * math.pi)
                d, br = big * lr.uniform(0.75, 0.95), lr.uniform(0.1, 0.17)
                p.poly(_wobbly(lr, br, 10, 0.15, d * math.cos(a), d * math.sin(a)), fill=CHEESE, outline="",
                       smooth=True)
            for _ in range(5):
                a, d = lr.uniform(0, 2 * math.pi), big * 0.6 * math.sqrt(lr.random())
                p.poly(_wobbly(lr, lr.uniform(0.08, 0.14), 8, 0.2, d * math.cos(a), d * math.sin(a)),
                       fill="#FFF3CF", outline="", smooth=True)
            for _ in range(4 + min(quantity, 6)):
                a, d = lr.uniform(0, 2 * math.pi), big * 0.85 * math.sqrt(lr.random())
                bx, by, br = d * math.cos(a), d * math.sin(a), lr.uniform(0.035, 0.06)
                p.circle(bx, by, br, fill="#E2A54A", outline="")
                p.circle(bx + br * 0.2, by + br * 0.2, br * 0.45, fill="#C98A35", outline="")
            top = CHEESE
        else:
            placed = []
            for _ in range(min(quantity, 12)):
                for _try in range(40):
                    a, d = lr.uniform(0, 2 * math.pi), 0.66 * math.sqrt(lr.random())
                    px, py = d * math.cos(a), d * math.sin(a)
                    if all(math.hypot(px - qx, py - qy) > 0.22 for qx, qy in placed):
                        break
                placed.append((px, py))
                _topping(p.sub(px, py, TOPPING_SIZE[kind], lr.uniform(0, 2 * math.pi)), kind, top)


# ---------------------------------------------------------------- the dragon's home

DRINK_COLORS = {"water": "#AEE3FF", "juice": "#FFA502", "grape_juice": "#8E44AD", "lemonade": "#FFF176",
                "soda": "#DFF9FB", "milkshake": "#FFB8D1", "milkshake_choc": "#8D5524", "milkshake_vanilla": "#FFF3D6"}
POTION_COLORS = {"potion_energy": "#A29BFE", "potion_super": "#FD79A8"}


def draw_drink(canvas, kind, x, y, r, tags=()):
    """A glass of a drink, or a potion bottle (r = half the height)."""
    p = Pen(canvas, x, y, r, tags=tags)
    lw = p.w(0.6)
    if kind in POTION_COLORS:
        p.oval(-0.65, -0.35, 0.65, 0.95, fill=POTION_COLORS[kind], outline=DARK, width=lw)
        p.rect(-0.22, -0.8, 0.22, -0.3, fill="#DFF9FB", outline=DARK, width=lw)
        p.rect(-0.28, -1.0, 0.28, -0.78, fill="#A0522D", outline=DARK, width=lw)
        p.circle(-0.25, 0.25, 0.12, fill=WHITE, outline="")
        p.star(0.15, 0.35, 0.22, YELLOW)
        if kind == "potion_super":
            p.star(-0.6, -0.6, 0.18, YELLOW)
            p.star(0.65, -0.5, 0.14, YELLOW)
        return
    p.poly([-0.6, -0.55, 0.6, -0.55, 0.45, 0.95, -0.45, 0.95], fill=DRINK_COLORS[kind], outline="")
    if kind == "soda":
        for bx, by in ((-0.2, 0.6), (0.15, 0.3), (-0.05, -0.05), (0.25, -0.35), (-0.3, 0.1)):
            p.circle(bx, by, 0.08, fill="", outline="#74B9FF", width=p.w(0.4))
    if kind == "grape_juice":
        for gx, gy in ((0.45, -1.0), (0.7, -1.0), (0.58, -0.8)):
            p.circle(gx, gy, 0.13, fill="#8E44AD", outline=DARK, width=p.w(0.3))
    if kind.startswith("milkshake"):
        for cx in (-0.3, 0, 0.3):
            p.circle(cx, -0.7, 0.28, fill=WHITE, outline="")
        if kind == "milkshake_choc":
            p.line([-0.4, -0.75, -0.1, -0.65, 0.2, -0.75, 0.4, -0.65], fill="#4E2A0E", width=p.w(0.6))
        p.circle(0.05, -1.0, 0.13, fill="#D63031", outline="")
    if kind == "lemonade":
        p.circle(0.55, -0.75, 0.3, fill="#FFF176", outline="#F9CA24", width=lw)
    if kind == "juice":
        p.arc(0.25, -1.05, 0.95, -0.45, 180, 180, style="chord", fill="#FFA502", outline=DARK, width=lw)
    p.line([0.2, -0.4, 0.5, -1.25], fill="#E84393", width=p.w(0.9))
    p.poly([-0.75, -0.95, 0.75, -0.95, 0.5, 1.0, -0.5, 1.0], fill="", outline=DARK, width=lw)
    p.line([-0.4, -0.6, -0.3, 0.6], fill=WHITE, width=p.w(0.6))


def market_icon(canvas, item_id, x, y, r, tags=()):
    item = MARKET_BY_ID[item_id]
    if item["category"] in ("fruit", "food"):
        draw_food(canvas, item_id, x, y, r, tags)
    else:
        draw_drink(canvas, item_id, x, y, r, tags)


# Size (w, h) of each kind in room pixels, and whether its (x, y) is the bottom center or the center.
FURNITURE_SIZE = {"bed": (250, 190), "fridge": (95, 225), "sofa": (205, 100), "lamp": (64, 155), "table": (95, 70),
                  "rug": (230, 62), "plant": (74, 112), "picture": (118, 92), "wall": (100, 100)}
CENTERED_KINDS = ("rug", "picture", "wall")


def furniture_box(kind, x, y):
    w, h = FURNITURE_SIZE[kind]
    if kind in CENTERED_KINDS:
        return x - w / 2, y - h / 2, x + w / 2, y + h / 2
    return x - w / 2, y - h, x + w / 2, y


def _crown(p, x, y, w, color=GOLD):
    """A crown standing on (x, y), w wide."""
    h = w * 0.7
    p.poly([x - w / 2, y, x + w / 2, y, x + w / 2, y - h, x + w / 4, y - h / 2, x, y - h, x - w / 4, y - h / 2,
            x - w / 2, y - h], fill=color, outline=DARK, width=p.w(18))
    for gx, gc in ((x - w / 4, RED), (x, BLUE), (x + w / 4, GREEN)):
        p.circle(gx, y - h * 0.22, w * 0.07, fill=gc, outline="")


def _blanket(p, color):
    p.rect(-30, -72, 115, -32, fill=color, outline=DARK, width=p.w(24))
    p.line([-10, -72, -10, -32], fill=lighten(color, 0.35), width=p.w(36))


BED_HEADBOARD_TOP = {"plain": -125, "prince": -140, "princess": -135, "king": -150, "queen": -145}


def _bed(p, value):
    style, blanket, frame = value
    lw = p.w(24)
    if style in ("princess", "queen"):
        curtain = lighten(blanket, 0.5)
        for x in (-112, 112):
            p.line([x, -8, x, -185], fill=frame if style == "princess" else GOLD, width=p.w(60))
        p.poly([-118, -168, -55, -168, -112, -70], fill=curtain, outline=DARK, width=1)
        p.poly([118, -168, 55, -168, 112, -70], fill=curtain, outline=DARK, width=1)
        p.poly([-125, -190, 125, -190, 115, -168, -115, -168], fill=blanket, outline=DARK, width=lw)
        for x in range(-100, 101, 40):
            p.circle(x, -168, 6, fill=blanket, outline=DARK, width=1)
    for x in (-105, 100):
        p.rect(x, -14, x + 8, 0, fill=darken(frame, 0.3), outline="")
    top = BED_HEADBOARD_TOP[style]
    if style == "princess":
        p.rect(-115, top + 12, -92, -10, fill=frame, outline=DARK, width=lw)
        p.circle(-103.5, top + 12, 11.5, fill=frame, outline=DARK, width=lw)
        p.heart(-103.5, top + 35, 8, PINK)
    else:
        p.rect(-118, top, -90, -10, fill=frame, outline=DARK, width=lw)
    if style in ("prince", "king", "queen"):
        _crown(p, -104, top, {"prince": 26, "king": 36, "queen": 28}[style],
               "#DFE6E9" if style == "prince" else GOLD)
    if style == "king":
        for y in (-110, -80):
            p.circle(-104, y, 5, fill=RED, outline=DARK, width=1)
    if style == "queen":
        p.heart(-104, top + 30, 8, PINK)
    p.rect(-95, -45, 115, -12, fill=frame, outline=DARK, width=lw)
    if style != "plain":
        p.line([-95, -28, 115, -28], fill=WHITE if frame == GOLD else GOLD, width=p.w(36))
    p.rect(-92, -68, 112, -44, fill=WHITE, outline=DARK, width=lw)
    p.oval(-88, -85, -38, -58, fill=WHITE, outline=DARK, width=lw)
    _blanket(p, blanket)
    if style in ("princess", "queen"):
        for x in (10, 50, 90):
            p.star(x, -52, 6, WHITE)


def _fridge(p, color):
    lw = p.w(24)
    p.rect(-46, -225, 46, -4, fill=color, outline=DARK, width=lw)
    p.line([-46, -150, 46, -150], fill=DARK, width=lw)
    p.rect(26, -200, 33, -165, fill="#B2BEC3", outline=DARK, width=1)
    p.rect(26, -135, 33, -80, fill="#B2BEC3", outline=DARK, width=1)
    for x, y, c in ((-20, -190, RED), (-5, -180, YELLOW), (-25, -120, GREEN)):
        p.circle(x, y, 6, fill=c, outline="")
    p.rect(-40, -4, -30, 0, fill=DARK, outline="")
    p.rect(30, -4, 40, 0, fill=DARK, outline="")


def _sofa(p, value):
    style, color = value
    lw = p.w(24)
    dark = darken(color, 0.25)
    for x in (-88, 80):
        p.rect(x, -12, x + 8, 0, fill=DARK, outline="")
    if style == "round":
        p.poly([-90, -40, -90, -78, -55, -100, 0, -106, 55, -100, 90, -78, 90, -40], fill=color, outline=DARK,
               width=lw, smooth=True)
        p.rect(-88, -48, 88, -12, fill=lighten(color, 0.15), outline=DARK, width=lw)
        for x in (-92, 92):
            p.oval(x - 15, -72, x + 15, -10, fill=dark, outline=DARK, width=lw)
        p.circle(-40, -66, 14, fill=WHITE, outline=DARK, width=1)
        p.circle(40, -66, 14, fill=YELLOW, outline=DARK, width=1)
        return
    p.rect(-88, -95, 88, -40, fill=color, outline=DARK, width=lw)
    p.rect(-88, -48, 88, -12, fill=lighten(color, 0.15), outline=DARK, width=lw)
    p.line([0, -48, 0, -12], fill=dark, width=lw)
    p.rect(-102, -70, -80, -10, fill=dark, outline=DARK, width=lw)
    p.rect(80, -70, 102, -10, fill=dark, outline=DARK, width=lw)
    if style == "chester":
        for x in (-60, -30, 0, 30, 60):
            for y in (-82, -60):
                p.circle(x + (15 if y == -60 else 0), y, 2.5, fill=dark, outline="")
        for x in (-91, 91):
            p.oval(x - 15, -80, x + 15, -62, fill=dark, outline=DARK, width=lw)
    else:
        p.oval(-70, -85, -30, -50, fill=YELLOW, outline=DARK, width=1)


def _lamp(p, value):
    style, color = value
    lw = p.w(24)
    if style == "mushroom":
        p.oval(-35, -72, 35, -60, fill=lighten(YELLOW, 0.5), outline="")
        p.rect(-12, -66, 12, 0, fill="#FFF3D6", outline=DARK, width=lw)
        p.arc(-45, -115, 45, -35, 0, 180, style="chord", fill=color, outline=DARK, width=lw)
        for x, y, r in ((-22, -88, 7), (8, -100, 6), (26, -82, 5), (0, -82, 4)):
            p.circle(x, y, r, fill=WHITE, outline="")
        return
    if style == "lava":
        p.poly([-12, -30, 12, -30, 18, -80, 8, -120, -8, -120, -18, -80], fill=lighten(color, 0.6), outline=DARK,
               width=lw)
        for x1, y1, x2, y2 in ((-9, -56, 7, -36), (-3, -96, 11, -74), (-10, -114, 0, -104)):
            p.oval(x1, y1, x2, y2, fill=color, outline="")
        p.poly([-22, 0, 22, 0, 12, -30, -12, -30], fill=DARK, outline="")
        p.poly([-8, -120, 8, -120, 5, -135, -5, -135], fill=DARK, outline="")
        return
    p.oval(-22, -8, 22, 0, fill=DARK, outline="")
    p.line([0, -4, 0, -115], fill=DARK, width=p.w(48))
    p.poly([-32, -112, 32, -112, 20, -155, -20, -155], fill=color, outline=DARK, width=lw)
    if style == "star":
        p.star(0, -133, 12, YELLOW)
    else:
        p.oval(-30, -114, 30, -104, fill=lighten(YELLOW, 0.5), outline="")


def _table(p, value):
    style, color = value
    lw = p.w(24)
    if style == "round":
        top = -57
        p.oval(-26, -8, 26, 2, fill=darken(color, 0.3), outline="")
        p.rect(-6, -55, 6, -4, fill=darken(color, 0.2), outline=DARK, width=1)
        p.oval(-48, -64, 48, -46, fill=color, outline=DARK, width=lw)
    else:
        top = -60
        for x in (-40, 32):
            p.rect(x, -50, x + 8, 0, fill=darken(color, 0.2), outline=DARK, width=1)
        p.rect(-48, -60, 48, -48, fill=color, outline=DARK, width=lw)
        if style == "cloth":
            top = -62
            p.rect(-52, -62, 52, -30, fill=WHITE, outline=DARK, width=lw)
            for row, y in enumerate((-62, -51, -40)):
                for x in range(-52 + (row % 2) * 13, 52, 26):
                    p.rect(x, y, min(x + 13, 52), y + 10, fill=color, outline="")
    p.rect(-14, top - 27, 2, top, fill=WHITE, outline=DARK, width=1)
    p.arc(-2, top - 23, 10, top - 7, 270, 180, style="arc", outline=DARK, width=1)
    p.circle(22, top - 7, 8, fill=RED, outline="")


def _rug(p, value):
    style, colors = value
    if style == "oval":
        for i in range(5):
            k = 1 - i * 0.18
            p.oval(-115 * k, -31 * k, 115 * k, 31 * k, fill=colors[i % len(colors)], outline="")
    elif style == "rect":
        for y in range(-24, 25, 8):
            p.line([-119, y, 119, y], fill=colors[0], width=1)
        p.rect(-110, -28, 110, 28, fill=colors[0], outline=darken(colors[0], 0.2), width=p.w(24))
        for i, x in enumerate(range(-90, 91, 30)):
            p.rect(x - 6, -28, x + 6, 28, fill=colors[1 + i % (len(colors) - 1)], outline="")
    else:
        for a in range(6):
            ang = a * math.pi / 3
            cx, cy = 70 * math.cos(ang), 18 * math.sin(ang)
            p.oval(cx - 45, cy - 13, cx + 45, cy + 13, fill=colors[0], outline=darken(colors[0], 0.15))
        p.oval(-48, -15, 48, 15, fill=colors[1], outline="")


def _plant(p, kind):
    lw = p.w(24)
    if kind == "cactus":
        p.rect(-12, -100, 12, -30, fill="#27AE60", outline="#1E8449", width=lw)
        p.rect(-30, -78, -12, -66, fill="#27AE60", outline="#1E8449", width=lw)
        p.rect(-30, -95, -20, -70, fill="#27AE60", outline="#1E8449", width=lw)
        p.rect(12, -70, 28, -60, fill="#27AE60", outline="#1E8449", width=lw)
        p.circle(0, -102, 6, fill=PINK, outline="")
    elif kind == "flower":
        for x, top, c in ((-16, -95, PINK), (0, -108, YELLOW), (16, -92, PURPLE)):
            p.line([x * 0.3, -35, x, top], fill="#27AE60", width=p.w(36))
            for a in range(5):
                ang = a * 2 * math.pi / 5
                p.circle(x + 8 * math.cos(ang), top + 8 * math.sin(ang), 6, fill=c, outline="")
            p.circle(x, top, 5, fill=ORANGE, outline="")
    else:
        p.rect(-5, -70, 5, -35, fill="#8D5524", outline="")
        for x, y, r in ((-18, -80, 22), (18, -82, 22), (0, -98, 24)):
            p.circle(x, y, r, fill="#2ECC71", outline="#1E8449", width=lw)
    p.poly([-28, -40, 28, -40, 20, 0, -20, 0], fill="#D35400", outline=DARK, width=lw)
    p.rect(-31, -44, 31, -36, fill="#E67E22", outline=DARK, width=lw)


PICTURE_SKY = {"sun": "#81ECEC", "mountain": "#74B9FF", "night": "#1B1B3A", "dragon": "#FFEAA7", "sea": "#81ECEC",
               "rainbow": "#DFF9FB", "flowers": "#FFF3D6", "heart": "#FFE4EE", "cat": "#D6EAF8"}


def _picture(p, value, look=None):
    scene, frame, shape = value
    lw = p.w(24)
    sky = PICTURE_SKY[scene]
    if shape == "oval":
        p.oval(-54, -46, 54, 46, fill=frame, outline=DARK, width=lw)
        p.oval(-45, -37, 45, 37, fill=sky, outline="")
    else:
        p.rect(-59, -46, 59, 46, fill=frame, outline=DARK, width=lw)
        p.rect(-50, -37, 50, 37, fill=sky, outline="")
    if scene == "sun":
        p.circle(15, -10, 16, fill=YELLOW, outline=ORANGE, width=lw)
        p.rect(-50, 18, 50, 37, fill="#55EFC4", outline="")
    elif scene == "mountain":
        p.poly([-50, 37, -15, -25, 20, 37], fill="#636E72", outline="")
        p.poly([0, 37, 28, -10, 50, 20, 50, 37], fill="#2D3436", outline="")
        p.poly([-22, -14, -15, -25, -8, -14], fill=WHITE, outline="")
    elif scene == "night":
        p.circle(25, -15, 13, fill="#FFF3B0", outline="")
        for sx, sy in ((-30, -20), (-10, 5), (-35, 20), (10, 25)):
            p.star(sx, sy, 5, YELLOW)
    elif scene == "sea":
        p.circle(30, -18, 10, fill=YELLOW, outline="")
        p.rect(-50, 2, 50, 37, fill="#0984E3", outline="")
        p.line([-50, 3, -37, -2, -25, 3, -12, -2, 0, 3, 12, -2, 25, 3, 37, -2, 50, 3], fill=WHITE, width=p.w(30))
        p.oval(-12, 14, 14, 28, fill=ORANGE, outline="")
        p.poly([-10, 21, -22, 12, -22, 30], fill=ORANGE, outline="")
        p.circle(8, 19, 2, fill=DARK, outline="")
    elif scene == "rainbow":
        for i, color in enumerate((RED, ORANGE, YELLOW, GREEN, BLUE, PURPLE)):
            r = 42 - i * 5
            p.arc(-r, 32 - r, r, 32 + r, 0, 180, style="arc", outline=color, width=p.w(60))
        for cx in (-36, 36):
            p.circle(cx, 28, 9, fill=WHITE, outline="")
            p.circle(cx + (8 if cx < 0 else -8), 31, 7, fill=WHITE, outline="")
    elif scene == "flowers":
        p.poly([-14, 32, 14, 32, 17, 8, -17, 8], fill="#74B9FF", outline=DARK, width=1)
        for x, top, color in ((-16, -16, PINK), (0, -26, YELLOW), (16, -14, PURPLE)):
            p.line([x * 0.4, 8, x, top], fill="#27AE60", width=p.w(24))
            for a in range(5):
                ang = a * 2 * math.pi / 5
                p.circle(x + 6 * math.cos(ang), top + 6 * math.sin(ang), 4.5, fill=color, outline="")
            p.circle(x, top, 3.5, fill=ORANGE, outline="")
    elif scene == "heart":
        p.heart(0, 2, 26, RED)
        p.heart(-28, -16, 7, PINK)
        p.heart(28, -14, 6, PINK)
    elif scene == "cat":
        p.poly([-20, -4, -17, -28, -4, -14], fill=ORANGE, outline=DARK, width=1)
        p.poly([20, -4, 17, -28, 4, -14], fill=ORANGE, outline=DARK, width=1)
        p.circle(0, 6, 22, fill=ORANGE, outline=DARK, width=1)
        for ex in (-8, 8):
            p.circle(ex, 1, 3.5, fill=DARK, outline="")
        p.poly([-3, 9, 3, 9, 0, 13], fill=PINK, outline="")
        for sx in (-1, 1):
            p.line([sx * 6, 12, sx * 24, 8], fill=DARK, width=1)
            p.line([sx * 6, 14, sx * 24, 16], fill=DARK, width=1)
    else:
        draw_dragon(p.c, 2, p.x, p.y + 2 * p.u, look, 0.55 * p.u, tags=p.tags)


def _wall_swatch(p, color):
    p.rect(-45, -38, 45, 38, fill=color, outline=DARK, width=p.w(24))
    p.rect(-20, 10, 32, 30, fill=GRAY, outline=DARK, width=1)
    p.line([6, 10, 6, -4, -30, -4, -30, -30], fill=DARK, width=p.w(36))


FURNITURE_DRAWERS = {"bed": _bed, "fridge": _fridge, "sofa": _sofa, "lamp": _lamp, "table": _table, "rug": _rug,
                     "plant": _plant, "picture": _picture, "wall": _wall_swatch}


def draw_furniture(canvas, item_id, x, y, scale=1.0, tags=(), look=None):
    """Draw a furniture item at its anchor (x, y): bottom center, or center for rugs, pictures and paint."""
    item = FURNITURE_BY_ID[item_id]
    p = Pen(canvas, x, y, scale, tags=tags)
    if item["kind"] == "picture":
        _picture(p, item["value"], look)
    else:
        FURNITURE_DRAWERS[item["kind"]](p, item["value"])


def furniture_icon(canvas, item_id, size, look=None):
    """Draw an item centered in a size x size canvas."""
    kind = FURNITURE_BY_ID[item_id]["kind"]
    w, h = FURNITURE_SIZE[kind]
    scale = min(0.8 * size / w, 0.8 * size / h, 1.0)
    y = size / 2 if kind in CENTERED_KINDS else size / 2 + h * scale / 2
    draw_furniture(canvas, item_id, size / 2, y, scale, look=look)


ROOM_W, ROOM_H = 860, 440
ROOM_ZOOM = 0.76  # the room is drawn in ROOM_W x ROOM_H and shown smaller
FLOOR_Y = 240


ROOM_WALK = (160, 760, 300, 335)  # where the dragon's center may walk: x from, x to, y from, y to
ROOM_START = (470, 318)
FRONT_SLOTS = ("bed", "table", "plant_b")  # standing closer to the viewer than the walking dragon


def room_dragon_scale(stage, sleeping=False):
    if stage == 0:
        return 0.4 if sleeping else 0.6
    return (22 if sleeping else 34) / dragon_unit(stage)


def draw_room(canvas, profile, stage, sleeping=False, highlight=None):
    """The dragon's apartment with all its furniture (and the dragon if it is asleep in bed).
    Whoever walks around is drawn later, between the back furniture and the items tagged "front"."""
    c = canvas
    home = profile["home"]
    look = profile["dragon"]
    c.delete("all")
    wall = FURNITURE_BY_ID[home["wall"]]["value"]
    c.create_rectangle(0, 0, ROOM_W, FLOOR_Y, fill=wall, outline="")
    for x in range(30, ROOM_W, 60):
        c.create_line(x, 0, x, FLOOR_Y, fill=darken(wall, 0.04), width=8)
    c.create_rectangle(0, FLOOR_Y, ROOM_W, ROOM_H, fill="#DEB887", outline="")
    for y in range(FLOOR_Y + 30, ROOM_H, 34):
        c.create_line(0, y, ROOM_W, y, fill="#C8A26B", width=2)
    c.create_rectangle(0, FLOOR_Y - 10, ROOM_W, FLOOR_Y, fill=darken(wall, 0.25), outline="")
    wx, wy = 545, 105
    c.create_rectangle(wx - 62, wy - 55, wx + 62, wy + 55, fill="#81ECEC", outline=WHITE, width=8)
    c.create_line(wx, wy - 55, wx, wy + 55, fill=WHITE, width=6)
    c.create_line(wx - 62, wy, wx + 62, wy, fill=WHITE, width=6)
    c.create_oval(wx + 15, wy - 45, wx + 45, wy - 15, fill=YELLOW if not sleeping else "#FFF3B0", outline="")

    order = ["picture_a", "picture_b", "lamp", "plant_a", "sofa", "fridge", "rug", "bed", "table", "plant_b"]
    positions = {slot: (kind, x, y) for slot, kind, x, y in HOME_SLOTS}
    for slot in order:
        kind, x, y = positions[slot]
        tags = ("front",) if slot in FRONT_SLOTS else ()
        if home[slot]:
            draw_furniture(c, home[slot], x, y, tags=tags, look=look)
        else:
            x1, y1, x2, y2 = furniture_box(kind, x, y)
            c.create_rectangle(x1, y1, x2, y2, outline=GRAY, dash=(4, 6), width=2, tags=tags)
            c.create_text((x1 + x2) / 2, (y1 + y2) / 2, text="+", font=font(22), fill=GRAY, tags=tags)
        if slot == highlight:
            x1, y1, x2, y2 = furniture_box(kind, x, y)
            c.create_rectangle(x1 - 6, y1 - 6, x2 + 6, y2 + 6, outline=PURPLE, width=4, tags=("front",))
    if highlight == "wall":
        c.create_rectangle(4, 4, ROOM_W - 4, FLOOR_Y - 4, outline=PURPLE, width=4, tags=("front",))
    if not sleeping:
        return
    bed_x, bed_y = positions["bed"][1:]
    draw_dragon(c, stage, bed_x + 25, bed_y - (95 if home["bed"] else 38), look, room_dragon_scale(stage, True),
                tags=("dragon",))
    if home["bed"]:
        _blanket(Pen(c, bed_x, bed_y, 1, tags=("dragon",)), FURNITURE_BY_ID[home["bed"]]["value"][1])
    for i, size in enumerate((14, 18, 24)):
        c.create_text(bed_x + 70 + i * 22, bed_y - 150 - i * 25, text="Z", font=font(size), fill=BLUE,
                      tags=("dragon", "zzz"))


def _pet_cat(p):
    fur, lw = "#F0932B", p.w(24)
    p.line([-28, -20, -42, -32, -38, -52], fill=fur, width=p.w(66), smooth=True, capstyle="round")
    for x in (-22, -10, 8, 18):
        p.rect(x - 4, -16, x + 4, 0, fill=fur, outline=DARK, width=1)
    p.oval(-32, -38, 24, -12, fill=fur, outline=DARK, width=lw)
    for x in (-18, -8, 2):
        p.line([x, -37, x + 4, -27], fill=darken(fur, 0.3), width=p.w(30))
    p.poly([14, -50, 15, -68, 25, -56], fill=fur, outline=DARK, width=1)
    p.poly([27, -57, 36, -68, 37, -50], fill=fur, outline=DARK, width=1)
    p.circle(26, -46, 14, fill=fur, outline=DARK, width=lw)
    for x in (21, 31):
        p.circle(x, -48, 2.5, fill="#27AE60", outline=DARK, width=1)
    p.poly([25, -42, 29, -42, 27, -39], fill=PINK, outline="")
    for sy in (-41, -38):
        p.line([31, -40, 44, sy - 2], fill=DARK, width=1)


def _pet_dog(p):
    fur, dark, lw = "#C68642", "#8D5524", p.w(24)
    p.line([-28, -32, -40, -50], fill=fur, width=p.w(66), capstyle="round")
    for x in (-22, -10, 10, 20):
        p.rect(x - 4, -18, x + 4, 0, fill=fur, outline=DARK, width=1)
    p.oval(-32, -42, 28, -14, fill=fur, outline=DARK, width=lw)
    p.oval(-20, -40, -2, -26, fill=dark, outline="")
    p.circle(28, -48, 15, fill=fur, outline=DARK, width=lw)
    p.oval(34, -46, 50, -35, fill=lighten(fur, 0.35), outline=DARK, width=1)
    p.circle(49, -43, 3, fill=DARK, outline="")
    p.circle(31, -52, 2.5, fill=DARK, outline="")
    p.oval(14, -60, 25, -34, fill=dark, outline=DARK, width=1)
    p.line([14, -38, 22, -30], fill=RED, width=p.w(48))


def _pet_rabbit(p):
    fur, lw = "#F5F6FA", p.w(24)
    p.oval(9, -82, 19, -48, fill=fur, outline=DARK, width=lw)
    p.oval(12, -78, 16, -54, fill="#FFB8D1", outline="")
    p.oval(19, -84, 29, -50, fill=fur, outline=DARK, width=lw)
    p.oval(22, -80, 26, -56, fill="#FFB8D1", outline="")
    p.oval(-28, -40, 18, -4, fill=fur, outline=DARK, width=lw)
    p.circle(-28, -20, 7, fill=WHITE, outline=DARK, width=1)
    p.oval(-22, -14, 4, 0, fill=fur, outline=DARK, width=1)
    p.oval(10, -10, 24, 0, fill=fur, outline=DARK, width=1)
    p.circle(20, -40, 13, fill=fur, outline=DARK, width=lw)
    p.circle(24, -43, 2.5, fill=DARK, outline="")
    p.circle(32, -38, 2.2, fill=PINK, outline="")


def _pet_bird(p):
    body, lw = "#74B9FF", p.w(24)
    for x in (-4, 4):
        p.line([x, 0, x, -10], fill=ORANGE, width=p.w(30))
    p.poly([-14, -24, -34, -36, -30, -16], fill=darken(body, 0.25), outline=DARK, width=1)
    p.oval(-20, -42, 18, -8, fill=body, outline=DARK, width=lw)
    p.oval(-6, -20, 12, -12, fill=YELLOW, outline="")
    p.oval(-14, -34, 6, -18, fill=darken(body, 0.25), outline=DARK, width=1)
    p.circle(12, -44, 11, fill=body, outline=DARK, width=lw)
    p.poly([21, -47, 32, -43, 21, -39], fill=ORANGE, outline=DARK, width=1)
    p.circle(15, -47, 2.2, fill=DARK, outline="")
    p.poly([6, -54, 10, -62, 13, -54], fill=RED, outline="")


PET_DRAWERS = {"cat": _pet_cat, "dog": _pet_dog, "rabbit": _pet_rabbit, "bird": _pet_bird}


def draw_pet(canvas, kind, x, y, scale=1.0, facing=1, tags=()):
    """A pet standing on (x, y) (bottom center), about 70 x 60 pixels at scale 1. facing=1 looks right."""
    PET_DRAWERS[kind](Pen(canvas, x, y, scale, facing, tags))


def pet_icon(canvas, kind, size):
    draw_pet(canvas, kind, size / 2 - 4, size * 0.9, size / 100)


def draw_wheel(canvas, cx, cy, r, offset):
    """The wheel of fortune turned by `offset` degrees (counterclockwise). The pointer is drawn separately."""
    canvas.delete("wheel")
    seg = 360 / len(WHEEL_PRIZES)
    canvas.create_oval(cx - r - 12, cy - r - 12, cx + r + 12, cy + r + 12, fill=GOLD, outline=DARK, width=3,
                       tags="wheel")
    for i, prize in enumerate(WHEEL_PRIZES):
        start = offset + i * seg
        canvas.create_arc(cx - r, cy - r, cx + r, cy + r, start=start, extent=seg, fill=prize["color"],
                          outline=WHITE, width=3, tags="wheel")
        mid = math.radians(start + seg / 2)
        canvas.create_text(cx + 0.64 * r * math.cos(mid), cy - 0.64 * r * math.sin(mid), text=prize["title"],
                           font=font(14), fill=DARK if prize["color"] == "#FDCB6E" else WHITE, tags="wheel")
        edge = math.radians(start)
        bx, by = cx + (r + 6) * math.cos(edge), cy - (r + 6) * math.sin(edge)
        canvas.create_oval(bx - 5, by - 5, bx + 5, by + 5, fill=WHITE, outline="", tags="wheel")
    canvas.create_oval(cx - 30, cy - 30, cx + 30, cy + 30, fill=WHITE, outline=DARK, width=3, tags="wheel")
    draw_star(canvas, cx, cy, 20, YELLOW, 1, ("wheel",))
    canvas.tag_raise("pointer")


WHEEL_SPOT = (400, 247, 196)  # center and radius of the wheel on its 800x470 canvas


def draw_wheel_pointer(canvas, cx, top):
    canvas.create_polygon(cx - 20, top - 26, cx + 20, top - 26, cx, top + 18, fill=RED, outline=DARK, width=3,
                          tags="pointer")

def draw_menu_icon(canvas, kind, x, y, r):
    """The little pictures on the menu tiles, drawn in a 20x20 box (r is half of it)."""
    p = Pen(canvas, x, y, r / 10)
    line = dict(outline=DARK, width=p.w(1.5))
    if kind == "levels":  # a hill with a flag on top
        p.poly([-10, 8, -6, -1, -2, -5, 3, 0, 6, -2, 10, 8], fill="#55EFC4", smooth=True, **line)
        p.line([-2, -5, -2, -11], fill=DARK, width=p.w(2))
        p.poly([-2, -11, 4, -9.5, -2, -8], fill=RED, **line)
        p.circle(-5, 5, 1.2, fill=WHITE, outline="")
        p.circle(1, 3, 1.2, fill=WHITE, outline="")
    elif kind == "time":  # a stopwatch
        p.rect(-2, -10.5, 2, -8, fill=GRAY, **line)
        p.circle(0, 1, 8.5, fill=WHITE, outline=DARK, width=p.w(2))
        p.arc(-7, -5.5, 7, 7.5, 90, -110, fill=lighten(RED, 0.4), outline="")
        p.line([0, 1, 0, -5.5], fill=DARK, width=p.w(1.8), capstyle="round")
        p.line([0, 1, 4, 3], fill=RED, width=p.w(1.8), capstyle="round")
        p.circle(0, 1, 1.2, fill=DARK, outline="")
    elif kind == "review":  # a page with a "try again" arrow
        p.rect(-7, -9, 7, 9, fill=WHITE, **line)
        for row in (-5, -2, 1):
            p.line([-4.5, row, 4.5, row], fill=LIGHT_GRAY, width=p.w(1.2))
        p.arc(-4, 0, 4, 8, 60, 260, style="arc", outline=ORANGE, width=p.w(2.5))
        p.poly([1, 0, 5, 1.5, 1.5, 4], fill=ORANGE, outline="")
    elif kind == "home":  # a house
        p.rect(4, -8, 7, -3, fill="#A0522D", **line)
        p.rect(-7, -1, 7, 9, fill="#FFEAA7", **line)
        p.poly([-10, 0, 0, -9, 10, 0], fill=RED, **line)
        p.rect(-5, 3, -1, 9, fill="#A0522D", **line)
        p.rect(2, 2, 5.5, 5.5, fill="#81ECEC", **line)
    elif kind == "market":  # a stall with a striped awning and fruit
        for post in (-8.5, 8.5):
            p.line([post, -5, post, 3], fill=DARK, width=p.w(1.5))
        p.rect(-9.5, 2, 9.5, 9, fill="#E1B382", **line)
        for i in range(5):
            p.rect(-10 + 4 * i, -9, -6 + 4 * i, -4, fill=RED if i % 2 == 0 else WHITE, **line)
        for fx, color in ((-5, RED), (0, ORANGE), (5, "#6AB04C")):
            p.circle(fx, 0, 2.6, fill=color, outline=DARK, width=1)
    elif kind == "challenges":  # a target with an arrow
        for radius, color in ((9, RED), (6.5, WHITE), (4, RED), (1.8, WHITE)):
            p.circle(0, 1, radius, fill=color, outline=DARK, width=1)
        p.line([0, 1, 9, -8], fill=DARK, width=p.w(1.8))
        p.poly([9, -8, 6, -8.5, 9.5, -11.5, 10, -10, 11.5, -9.5, 8.5, -6], fill=BLUE, outline="")
    elif kind == "shop":  # a shopping bag
        p.arc(-4, -9, 4, -1, 0, 180, style="arc", outline=DARK, width=p.w(2))
        p.poly([-7, -4, 7, -4, 8.5, 9, -8.5, 9], fill=PINK, **line)
        p.star(0, 2.5, 3.8, YELLOW)
    elif kind == "leaderboard":  # a podium with a crown
        for x1, top, color, place in ((-3, -1, GOLD, "1"), (3, 2, "#CD7F32", "3"), (-9, 2, "#C0C0C0", "2")):
            p.rect(x1, top, x1 + 6, 9, fill=color, **line)
            canvas.create_text(*p.pt(x1 + 3, (top + 9) / 2), text=place, font=font(max(8, round(r * 0.32))),
                               fill=DARK)
        p.poly([-3, -3, -3, -8, -1.5, -5.5, 0, -9, 1.5, -5.5, 3, -8, 3, -3], fill=GOLD, **line)
    elif kind == "map":  # the times table as colored squares
        colors = [BOX_COLORS[i] for i in (4, 3, 2, 3, 0, 4, 1, 2, 3)]
        for i, color in enumerate(colors):
            cx, cy = -6 + 6 * (i % 3), -6 + 6 * (i // 3)
            p.rect(cx - 2.6, cy - 2.6, cx + 2.6, cy + 2.6, fill=color, outline=DARK, width=1)
        canvas.create_text(x, y, text="\u00D7", font=font(max(8, round(r * 0.5))), fill=DARK)
    elif kind == "achievements":  # a medal
        p.poly([-5, -10, -1, -10, 2, -2, -2, -2], fill=BLUE, outline="")
        p.poly([5, -10, 1, -10, -2, -2, 2, -2], fill=RED, outline="")
        p.circle(0, 3, 6.5, fill=GOLD, **line)
        p.star(0, 3, 3.8, YELLOW)
    elif kind == "wheel":  # a small wheel of fortune
        seg = 360 / len(WHEEL_PRIZES)
        for i, prize in enumerate(WHEEL_PRIZES):
            p.arc(-9, -8, 9, 10, i * seg, seg, fill=prize["color"], outline=WHITE, width=1)
        p.circle(0, 1, 2.2, fill=WHITE, **line)
        p.poly([-2.5, -11, 2.5, -11, 0, -6], fill=RED, **line)
    elif kind == "players":  # two kids
        for kx, shirt, hair in ((-4.5, BLUE, "#6D4C41"), (4.5, PINK, "#F0932B")):
            p.arc(kx - 5, 2, kx + 5, 14, 0, 180, fill=shirt, **line)
            p.circle(kx, -3, 4, fill="#FAD7A0", **line)
            p.arc(kx - 4, -7, kx + 4, 0, 0, 180, fill=hair, outline="")
            p.circle(kx - 1.4, -2.5, 0.6, fill=DARK, outline="")
            p.circle(kx + 1.4, -2.5, 0.6, fill=DARK, outline="")


def slot_at(x, y):
    """The home slot under a click (the smallest box wins), 'wall' for empty wall, or None."""
    hits = []
    for slot, kind, sx, sy in HOME_SLOTS:
        x1, y1, x2, y2 = furniture_box(kind, sx, sy)
        if x1 <= x <= x2 and y1 <= y <= y2:
            hits.append(((x2 - x1) * (y2 - y1), slot))
    if hits:
        return min(hits)[1]
    return "wall" if y < FLOOR_Y else None


# ======================================================================
# THE GAMES (feast, chicken invaders, pizzeria)
# ======================================================================

W, H = 820, 470
# One wide window for every device: a phone held sideways shows all of it without scrolling.
# Every screen keeps its title, details and back button in a column (PANEL_W wide) on the right.
PANEL_W = 130
PAD = 6
WINDOW_W, WINDOW_H = W + PANEL_W + 3 * PAD, H + 2 * PAD
# A phone held upright: the column moves under the screen and its parts stand side by side.
PORTRAIT_PANEL_H = 230
PORTRAIT_W, PORTRAIT_H = W + 2 * PAD, H + 3 * PAD + PORTRAIT_PANEL_H
FRAME_MS = 30
BANNER_H = 80
DRAGON_UNIT = 24
MESSAGE_FONT = font(30)


class Mission:
    choices = 4
    hint = ""

    def __init__(self, app, canvas, profile, on_pick):
        self.app = app
        self.c = canvas
        self.on_pick = on_pick
        self.stage = max(1, rank_stage(profile))
        self.look = profile["dragon"]
        self.scale = DRAGON_UNIT / dragon_unit(self.stage)
        self.keys = set()
        self.active = False
        self.frame = 0
        self.q_start = time.time()
        self.particles = []
        self.rng = random.Random()
        app.bind_key("<KeyPress>", lambda e: self.keys.add(e.keysym))
        app.bind_key("<KeyRelease>", lambda e: self.keys.discard(e.keysym))
        self.draw_background()
        self.c.create_rectangle(W / 2 - 200, 10, W / 2 + 200, BANNER_H - 5, fill=WHITE,
                                outline=PURPLE, width=4, tags="banner")
        self.app.later(FRAME_MS, self._loop)

    # --- to be implemented by missions ---
    def draw_background(self):
        pass

    def spawn(self, choices):
        pass

    def step(self):
        pass

    def reveal(self, result, picked):
        pass

    def next_question(self, rnd):
        """Choose the next question from the Round (the pizzeria plans its questions per order)."""
        return rnd.next_question()

    def result_delay(self, result):
        """How long (ms) to show the result before the next question."""
        return 1100 if result["correct"] else 2400

    def close(self):
        """Called once when the round ends or the player leaves. Returns extra lines for the summary."""
        return []

    # --- shared ---
    def _draw_banner(self, answer="?", color=DARK):
        self.c.delete("qtext")
        draw_question(self.c, self.q, W / 2, BANNER_H / 2 + 2, 34, answer, color, ("banner", "qtext"))

    def set_question(self, question, choices):
        first = not hasattr(self, "q")
        self.q = question
        self._draw_banner()
        self.spawn(choices)
        self.c.tag_raise("banner")
        if first:
            self._show_how_to_play()
        self.q_start = time.time()

    def _show_how_to_play(self):
        """The rules on the game itself at the start (the side column is tiny on a phone)."""
        if not self.hint:
            return
        x, y = W / 2, H / 2 + 10
        round_rect(self.c, x - 280, y - 48, x + 280, y + 48, 18, fill=WHITE, outline=PURPLE, width=3,
                   tags="howto")
        self.c.create_text(x, y - 24, text="איך משחקים?", font=font(16), fill=PURPLE, tags="howto")
        self.c.create_text(x, y + 12, text=self.hint, font=font(15, False), fill=DARK, width=520,
                           justify="center", tags="howto")
        self.app.later(6000, lambda: self.c.delete("howto"))
        self.active = True

    def pick(self, value):
        if self.active:
            self.active = False
            self.on_pick(value)

    def show_result(self, result, picked):
        self.c.delete("howto")
        self._draw_banner(result["correct_answer"], GREEN if result["correct"] else RED)
        self.reveal(result, picked)

    def _loop(self):
        if not self.c.winfo_exists():
            return
        self.frame += 1
        self.step()
        for part in list(self.particles):
            item, dx, dy, life, gravity = part
            self.c.move(item, dx, dy)
            part[2] += gravity
            part[3] -= 1
            if part[3] <= 0:
                self.c.delete(item)
                self.particles.remove(part)
        self.app.later(FRAME_MS, self._loop)

    def burst(self, x, y, colors, count=18, size=6):
        for _ in range(count):
            angle = self.rng.uniform(0, 2 * math.pi)
            speed = self.rng.uniform(2, 7)
            item = self.c.create_oval(x - size / 2, y - size / 2, x + size / 2, y + size / 2,
                                      fill=self.rng.choice(colors), outline="")
            self.particles.append([item, speed * math.cos(angle), speed * math.sin(angle) - 2, 30, 0.35])

    def float_text(self, x, y, text, color):
        item = self.c.create_text(x, y, text=text, font=MESSAGE_FONT, fill=color)
        self.particles.append([item, 0, -1.5, 45, 0])

    def ring(self, x, y, r, tags):
        self.c.create_oval(x - r, y - r, x + r, y + r, outline=GREEN, width=6, tags=tags)


class Invaders(Mission):
    """Chicken-Invaders style: shoot fire at the chicken holding the right answer."""
    choices = 4
    hint = "לוחצים על התרנגולת עם התשובה הנכונה כדי לירות עליה!"
    CHICKEN_R = 36
    DESCENT = 0.28
    DANGER_Y = H - 150

    def __init__(self, app, canvas, profile, on_pick):
        self.x = W / 2 - 60
        self.y = H - 52
        self.target_x = None
        self.fire_on_arrival = False
        self.cooldown = 0
        self.shots = []
        self.chickens = []
        self.fleeing = False
        super().__init__(app, canvas, profile, on_pick)
        draw_dragon(self.c, self.stage, self.x, self.y, self.look, self.scale, tags=("dragon",))
        mx, _ = self._mouth()
        self.aim = self.c.create_line(mx, BANNER_H, mx, self.y - 40, fill=YELLOW, dash=(4, 8), width=2)
        self.c.bind("<Motion>", self._mouse)
        self.c.bind("<Button-1>", self._click)

    def draw_background(self):
        self.c.config(bg="#1B1B3A")
        rng = random.Random(7)
        for _ in range(70):
            x, y, r = rng.randint(0, W), rng.randint(0, H), rng.choice((1, 1, 2))
            self.c.create_oval(x - r, y - r, x + r, y + r, fill=WHITE, outline="")
        self.c.create_oval(30, 20, 100, 90, fill="#FFF3B0", outline="")
        self.c.create_oval(55, 15, 115, 75, fill="#1B1B3A", outline="")
        self.c.create_line(0, self.DANGER_Y + self.CHICKEN_R, W, self.DANGER_Y + self.CHICKEN_R,
                           fill="#E17055", dash=(6, 10))

    def _mouth(self):
        return dragon_mouth(self.stage, self.x, self.y, self.scale)

    def _mouse(self, event):
        self.target_x = event.x - (self._mouth()[0] - self.x)

    def _click(self, event):
        """Fire at the clicked spot. With a mouse the dragon is already under it; a tap on a touch screen
        has no hover before it, so the dragon first walks under the spot and fires when it gets there."""
        self._mouse(event)
        self.fire_on_arrival = True

    def _shoot(self):
        if not self.active or self.cooldown > 0:
            return False
        self.cooldown = 8
        x, y = self._mouth()
        ids = (self.c.create_oval(x - 11, y - 16, x + 11, y + 10, fill=ORANGE, outline="#D63031", width=2),
               self.c.create_oval(x - 5, y - 9, x + 5, y + 3, fill=YELLOW, outline=""))
        self.shots.append([ids, x, y])
        return True

    def spawn(self, choices):
        self.c.delete("chicken")
        self.fleeing = False
        self.chickens = []
        n = len(choices)
        for i, value in enumerate(choices):
            x = W * (i + 0.5) / n
            y = BANNER_H + 70
            tag = "chicken%d" % i
            tags = ("chicken", tag)
            draw_chicken(self.c, x, y, self.CHICKEN_R, tags)
            self.c.create_text(x, y + self.CHICKEN_R * 0.45, text=str(value), font=font(20),
                               fill=DARK, tags=tags)
            self.chickens.append({"x": x, "y": y, "value": value, "tag": tag, "alive": True})

    def step(self):
        dx = 0
        if "Left" in self.keys:
            dx, self.target_x, self.fire_on_arrival = -9, None, False
        elif "Right" in self.keys:
            dx, self.target_x, self.fire_on_arrival = 9, None, False
        elif self.target_x is not None:
            dx = max(-14, min(14, self.target_x - self.x))
        new_x = max(60, min(W - 120, self.x + dx))
        if new_x != self.x:
            self.c.move("dragon", new_x - self.x, 0)
            self.c.move(self.aim, new_x - self.x, 0)
            self.x = new_x
        elif self.fire_on_arrival:
            self.fire_on_arrival = self.active and not self._shoot()
        if "space" in self.keys:
            self._shoot()
        self.cooldown = max(0, self.cooldown - 1)

        for shot in list(self.shots):
            ids, x, y = shot
            for item in ids:
                self.c.move(item, 0, -13)
            shot[2] -= 13
            hit = None
            for ch in self.chickens:
                if ch["alive"] and math.hypot(ch["x"] - x, ch["y"] - shot[2]) < self.CHICKEN_R + 8:
                    hit = ch
            if hit or shot[2] < 0:
                for item in ids:
                    self.c.delete(item)
                self.shots.remove(shot)
            if hit and self.active:
                hit["alive"] = False
                self.c.delete(hit["tag"])
                self.burst(hit["x"], hit["y"], [WHITE, LIGHT_GRAY, YELLOW], count=24)
                self.pick(hit["value"])

        if self.fleeing:
            self.c.move("chicken", 0, -9)
        elif self.active:
            sway = 2.2 * math.cos(self.frame / 25)
            self.c.move("chicken", sway, self.DESCENT)
            for ch in self.chickens:
                ch["x"] += sway
                ch["y"] += self.DESCENT
            if any(ch["alive"] and ch["y"] > self.DANGER_Y for ch in self.chickens):
                self.float_text(W / 2, H / 2, "התרנגולות ברחו!", RED)
                self.pick(None)

    def reveal(self, result, picked):
        if result["correct"]:
            self.fleeing = True
            self.float_text(W / 2, H / 2, result["message"], GREEN)
            return
        for ch in self.chickens:
            if ch["value"] == result["correct_answer"] and ch["alive"]:
                self.ring(ch["x"], ch["y"], self.CHICKEN_R + 12, ("chicken", ch["tag"]))
        if picked is not None:
            self.float_text(W / 2, H / 2, "אופס! זו לא התרנגולת הנכונה", RED)


class Feast(Mission):
    """The dragon walks around a picnic and eats the food showing the right answer."""
    choices = 5
    hint = "לוחצים על המאכל עם התשובה הנכונה והדרקון ילך לאכול אותו!"
    FOOD_R = 30
    SPEED = 7

    def __init__(self, app, canvas, profile, on_pick):
        self.x, self.y = W / 2, H - 80
        self.facing = 1
        self.target = None
        self.goal = None  # the food the player clicked; only it is eaten on the way there
        self.foods = []
        super().__init__(app, canvas, profile, on_pick)
        self._draw_dragon()
        self.c.bind("<Button-1>", self._click)

    def draw_background(self):
        """A sunny garden: sky, trees and a hedge behind a white fence, a striped lawn, a pond and flower beds.
        Tagged "static" so the browser paints it once."""
        c, rng, st = self.c, random.Random(3), ("static",)
        c.config(bg="#7CC35A")
        c.create_rectangle(0, 0, W, 120, fill="#BFE6FF", outline="", tags=st)
        c.create_rectangle(0, 0, W, 40, fill="#A9DBFB", outline="", tags=st)
        for cx, cy, s in ((90, 30, 1.0), (700, 22, 0.8), (380, 45, 0.6)):
            for dx, dy, r in ((-26, 4, 16), (0, -4, 22), (26, 4, 16), (8, 8, 18)):
                c.create_oval(cx + (dx - r) * s, cy + (dy - r) * s, cx + (dx + r) * s, cy + (dy + r) * s,
                              fill=WHITE, outline="", tags=st)
        for x in range(-30, W + 40, 46):  # far hedge and trees
            r = rng.randint(30, 42)
            y = 108 - rng.randint(0, 14)
            c.create_oval(x - r, y - r, x + r, y + r, fill="#3E8E41", outline="", tags=st)
            c.create_oval(x - r + 8, y - r + 6, x + r - 16, y + r - 22, fill="#4FA34F", outline="", tags=st)
        for tx, ty, tr in ((40, 70, 52), (300, 62, 44), (560, 66, 48), (790, 60, 50)):
            c.create_rectangle(tx - 7, ty + 10, tx + 7, ty + 70, fill="#7A5232", outline="", tags=st)
            for dx, dy, r, color in ((-18, 6, tr * 0.7, "#2F7D32"), (20, 4, tr * 0.7, "#2F7D32"),
                                     (0, -14, tr * 0.8, "#388E3C"), (-8, -22, tr * 0.5, "#4CAF50"),
                                     (12, -6, tr * 0.4, "#5CB85C")):
                c.create_oval(tx + dx - r, ty + dy - r, tx + dx + r, ty + dy + r, fill=color, outline="", tags=st)
        c.create_rectangle(0, 128, W, H, fill="#7CC35A", outline="", tags=st)
        y, band = 128, 18
        stripe = False
        while y < H:  # mowed stripes, wider toward the front
            if stripe:
                c.create_rectangle(0, y, W, y + band, fill="#88CC66", outline="", tags=st)
            y, band, stripe = y + band, band + 7, not stripe
        for x in range(4, W, 22):  # white picket fence
            c.create_polygon(x, 112, x + 7, 104, x + 14, 112, x + 14, 146, x, 146, fill="#FDFDFD",
                             outline="#C9CED3", tags=st)
        for ry in (118, 136):
            c.create_rectangle(0, ry, W, ry + 5, fill="#F1F3F5", outline="#C9CED3", tags=st)
        c.create_rectangle(0, 146, W, 152, fill="#5E9E45", outline="", tags=st)
        px, py = 690, 205  # pond with lily pads
        c.create_oval(px - 88, py - 34, px + 88, py + 34, fill="#9C8F7A", outline="", tags=st)
        c.create_oval(px - 80, py - 28, px + 80, py + 28, fill="#4FA3D9", outline="", tags=st)
        c.create_oval(px - 70, py - 22, px + 40, py + 10, fill="#7CC4EE", outline="", tags=st)
        for lx, ly in ((px - 40, py + 6), (px + 30, py - 8), (px + 52, py + 10)):
            c.create_arc(lx - 14, ly - 8, lx + 14, ly + 8, start=30, extent=320, fill="#3E9B3A", outline="#2E7D32",
                         tags=st)
        c.create_oval(px + 24, py - 14, px + 36, py - 4, fill="#F8BBD0", outline="#E091AE", tags=st)
        for sx, sy in ((px - 100, py + 10), (px - 92, py - 20), (px + 95, py - 8)):
            c.create_oval(sx - 12, sy - 8, sx + 12, sy + 8, fill="#B0A99C", outline="#8E877A", tags=st)
        stones = [(420, H - 12), (395, H - 52), (410, H - 92), (450, H - 128), (495, H - 158), (540, H - 190),
                  (585, H - 222)]
        for sx, sy in stones:  # stepping stones toward the pond
            c.create_oval(sx - 24, sy - 10, sx + 24, sy + 12, fill="#8E877A", outline="", tags=st)
            c.create_oval(sx - 24, sy - 13, sx + 24, sy + 9, fill="#C9C2B6", outline="", tags=st)
            c.create_oval(sx - 14, sy - 10, sx + 4, sy - 3, fill="#DDD8CE", outline="", tags=st)
        for _ in range(70):  # grass tufts
            x, y = rng.randint(0, W), rng.randint(160, H)
            shade = rng.choice(["#5FA544", "#6DB34F", "#9AD77A"])
            c.create_line(x - 4, y, x - 2, y - 7, x, y, x + 2, y - 9, x + 4, y, fill=shade, width=2, tags=st)

        def bed(x1, y1, x2, y2, n):
            c.create_oval(x1, y1 + 4, x2, y2 + 4, fill="#4E3523", outline="", tags=st)
            c.create_oval(x1, y1, x2, y2, fill="#6D4A30", outline="", tags=st)
            for _ in range(n):
                fx = rng.uniform(x1 + 14, x2 - 14)
                fy = rng.uniform(y1 + 8, y2 - 6)
                c.create_line(fx, fy, fx, fy - 18, fill="#3E8E41", width=2, tags=st)
                c.create_polygon(fx, fy - 6, fx - 7, fy - 14, fx - 1, fy - 10, fill="#4CAF50", outline="", tags=st)
                kind = rng.random()
                if kind < 0.55:  # tulip
                    color = rng.choice(["#E53935", "#FDD835", "#EC407A", "#FF7043", "#AB47BC"])
                    c.create_polygon(fx - 6, fy - 30, fx - 3, fy - 25, fx, fy - 31, fx + 3, fy - 25, fx + 6, fy - 30,
                                     fx + 6, fy - 20, fx, fy - 16, fx - 6, fy - 20, fill=color,
                                     outline=darken(color, 0.25), smooth=True, tags=st)
                else:  # daisy
                    for k in range(6):
                        a = k * math.pi / 3
                        ex, ey = fx + 5 * math.cos(a), fy - 22 + 5 * math.sin(a)
                        c.create_oval(ex - 4, ey - 4, ex + 4, ey + 4, fill=WHITE, outline="#E0E0E0", tags=st)
                    c.create_oval(fx - 3, fy - 25, fx + 3, fy - 19, fill="#FBC02D", outline="", tags=st)

        bed(-40, H - 70, 170, H + 30, 14)
        bed(W - 150, H - 62, W + 40, H + 30, 11)
        bed(-30, 150, 90, 200, 6)
        for bx, by, color in ((250, 190, "#FFB74D"), (150, 330, "#BA68C8"), (610, 330, "#4FC3F7")):  # butterflies
            for dx in (-1, 1):
                c.create_oval(bx + dx * 2, by - 8, bx + dx * 13, by + 2, fill=color, outline=darken(color, 0.3),
                              tags=st)
                c.create_oval(bx + dx * 2, by, bx + dx * 9, by + 9, fill=lighten(color, 0.3),
                              outline=darken(color, 0.3), tags=st)
            c.create_line(bx, by - 7, bx, by + 7, fill=DARK, width=2, tags=st)

    def _draw_dragon(self):
        self.c.delete("dragon")
        draw_dragon(self.c, self.stage, self.x, self.y, self.look, self.scale, self.facing, tags=("dragon",))
        self.c.tag_raise("banner")
        self.drawn_at = (self.x, self.y)

    def _mouth(self):
        return dragon_mouth(self.stage, self.x, self.y, self.scale, self.facing)

    def _click(self, event):
        """Click somewhere to walk there. Clicking a food (or its number) walks straight to eat it."""
        x, y = event.x, event.y
        self.goal = None
        for food in self.foods:
            if self._in_food(food, x, y, 0):
                x, y = food["x"], food["y"]
                self.goal = food
                break
        self.target = (x, y)  # where the mouth should get to

    def _in_food(self, food, x, y, margin):
        """Is (x, y) on the food or on the number under it?"""
        return (math.hypot(food["x"] - x, food["y"] - y) < self.FOOD_R + 8 + margin
                or (abs(food["x"] - x) < 30 + margin and abs(food["y"] + 48 - y) < 18 + margin))

    def _eat_touched(self):
        """Eat the food as soon as the dragon's mouth or body touches it."""
        mx, my = self._mouth()
        for food in [self.goal] if self.goal else self.foods:
            if self._in_food(food, mx, my, 10) or self._in_food(food, self.x, self.y, 0):
                self.c.delete(food["tag"])
                self.foods.remove(food)
                self.burst(food["x"], food["y"], CONFETTI_COLORS, count=14, size=5)
                self.target = self.goal = None
                self.pick(food["value"])
                return

    def spawn(self, choices):
        self.c.delete("food")
        self.foods = []
        self.goal = None
        kinds = self.rng.sample(FOOD_KINDS, len(choices))
        mouth = self._mouth()
        placed = []
        for i, value in enumerate(choices):
            for _attempt in range(300):
                x = self.rng.randint(60, W - 60)
                y = self.rng.randint(BANNER_H + 50, H - 60)
                if all(math.hypot(x - px, y - py) > 140 for px, py in placed) and \
                        math.hypot(x - mouth[0], y - mouth[1]) > 170:
                    break
            placed.append((x, y))
            tag = "food%d" % i
            tags = ("food", tag)
            draw_food(self.c, kinds[i], x, y, self.FOOD_R, tags)
            self.c.create_oval(x - 26, y + 34, x + 26, y + 62, fill=WHITE, outline=DARK, width=2, tags=tags)
            self.c.create_text(x, y + 48, text=str(value), font=font(17), fill=DARK, tags=tags)
            self.foods.append({"x": x, "y": y, "value": value, "tag": tag, "kind": kinds[i]})
        self.c.tag_raise("dragon")

    def step(self):
        dx = dy = 0
        for key, (kx, ky) in (("Left", (-1, 0)), ("Right", (1, 0)), ("Up", (0, -1)), ("Down", (0, 1))):
            if key in self.keys:
                dx, dy, self.target, self.goal = dx + kx * self.SPEED, dy + ky * self.SPEED, None, None
        if self.target is not None:
            mx, my = self._mouth()
            tx, ty = self.target[0] - mx, self.target[1] - my
            dist = math.hypot(tx, ty)
            if dist < self.SPEED:
                self.target = None
            else:
                dx, dy = tx / dist * (self.SPEED + 1), ty / dist * (self.SPEED + 1)
        if not dx and not dy:
            if self.active:
                self._eat_touched()
            return
        self.x = max(70, min(W - 70, self.x + dx))
        self.y = max(BANNER_H + 60, min(H - 45, self.y + dy))
        facing = 1 if dx > 0 else -1 if dx < 0 else self.facing
        if facing != self.facing:
            self.facing = facing
            self._draw_dragon()
        else:
            self.c.move("dragon", self.x - self.drawn_at[0], self.y - self.drawn_at[1])
            self.drawn_at = (self.x, self.y)
        if self.active:
            self._eat_touched()

    def reveal(self, result, picked):
        mx, my = self._mouth()
        if result["correct"]:
            self.float_text(mx, my - 40, "יאמי! " + result["message"], PURPLE)
            for i in range(5):
                hx = mx + self.rng.randint(-40, 40)
                heart = self.c.create_text(hx, my - 10, text="\u2665", font=font(22), fill=PINK)
                self.particles.append([heart, self.rng.uniform(-1, 1), -2.5 - i * 0.3, 35, 0])
            return
        self.float_text(mx, my - 40, "אופס! לא זה", RED)
        for food in self.foods:
            if food["value"] == result["correct_answer"]:
                self.ring(food["x"], food["y"], self.FOOD_R + 14, ("food", food["tag"]))


def pizza_story(question, units):
    """The line under the banner that tells what the exercise means in the kitchen."""
    n = question.numbers
    if question.kind == "mul":
        return "%d %s, כל אחד עולה %d מטבעות. כמה משלמים?" % (n[0], units, n[1])
    if question.kind == "div":
        return "המחיר של %d %s הוא %d מטבעות. מה המחיר של אחד?" % (n[1], units, n[0])
    if question.kind == "part":
        return "קנינו שקית עם %d %s, ושמים על הפיצה רק חלק. כמה שמים?" % (n[2], units)
    return "הפיצה חתוכה ל-%d משולשים. על כמה משולשים שמים %s?" % (n[2], units)


class Pizza(Mission):
    """The dragon runs a pizzeria: the customer pays up front, the dragon buys each ingredient
    (quantity x price) from the cash box, and what is left when the pizza is ready is the profit."""
    choices = 4
    hint = "קונים מרכיבים מהקופה: לוחצים על התשובה הנכונה. מה שנשאר - הרווח שלכם!"
    PIZZA_X, PIZZA_Y, PIZZA_R = 430, 262, 105
    BUTTON_Y = H - 42

    def __init__(self, app, canvas, profile, on_pick):
        self.profile = profile
        self.kitchen = PizzaKitchen(profile)
        self.just_delivered = False
        self.closed = False
        self.buttons = []
        super().__init__(app, canvas, profile, on_pick)
        draw_dragon(self.c, self.stage, 700, 250, self.look, self.scale * 1.15, -1, ("dragon",), hat="chef")
        self.c.create_text(W - 85, 22, text="קופת הפיצה", font=font(14), fill=DARK)
        self.c.create_oval(W - 150, 38, W - 124, 64, fill=YELLOW, outline=ORANGE, width=3)
        self.cash_text = self.c.create_text(W - 70, 51, text="", font=font(24), fill=ORANGE)
        self.purchase = self.c.create_text(545, BANNER_H + 22, text="", font=font(16), fill=DARK,
                                           width=520, justify="center")
        self._draw_pizza()

    def draw_background(self):
        """A pizzeria kitchen: white tiles, a wooden counter and a round wooden pizza board ("static")."""
        c, st = self.c, ("static",)
        c.config(bg="#F4EFE8")
        for row, y in enumerate(range(0, H - 150, 26)):
            for x in range(-30 * (row % 2), W, 60):
                c.create_rectangle(x + 1, y + 1, x + 59, y + 25, fill="#FBF8F3", outline="#DED6CA", tags=st)
        c.create_rectangle(0, H - 160, W, H - 150, fill="#7A4A25", outline="", tags=st)
        c.create_rectangle(0, H - 150, W, H, fill="#B5793F", outline="", tags=st)
        c.create_rectangle(0, H - 150, W, H - 140, fill="#D49A5C", outline="", tags=st)
        for x in range(0, W, 70):
            c.create_line(x, H - 140, x, H, fill="#9C6533", width=2, tags=st)
        rng = random.Random(5)
        for _ in range(24):
            x, y = rng.randint(0, W), rng.randint(H - 135, H - 5)
            c.create_line(x, y, x + rng.randint(20, 50), y + rng.randint(-2, 2), fill="#A56C37", tags=st)
        bx, by, br = self.PIZZA_X, self.PIZZA_Y, 133
        c.create_oval(bx - br + 8, by - br + 14, bx + br + 8, by + br + 14, fill="#B8A794", outline="", tags=st)
        c.create_oval(bx - br, by - br, bx + br, by + br, fill="#C98E54", outline="#8B5A2B", width=3, tags=st)
        c.create_oval(bx - br + 6, by - br + 6, bx + br - 6, by + br - 6, fill="#DDA868", outline="", tags=st)
        for k in range(1, 5):
            r = br - 6 - k * 24
            c.create_arc(bx - r, by - r, bx + r, by + r, start=20 * k, extent=200, style="arc", outline="#CF985A",
                         width=2, tags=st)

    def _update_cash(self):
        self.c.itemconfig(self.cash_text, text=str(self.kitchen.cash))

    def _draw_order(self):
        c, k = self.c, self.kitchen
        c.delete("order")
        lines = [(s, PIZZA_INGREDIENTS[s][0]) for s in k.steps]
        if not k.sauce:
            lines.insert(0, (None, "בלי רוטב"))
        if not k.cheese:
            lines.insert(1, (None, "בלי גבינה"))
        x1, y1, x2 = 20, 100, 220
        y2 = y1 + 60 + 32 * len(lines) + 40
        c.create_rectangle(x1, y1, x2, y2, fill=WHITE, outline=DARK, width=2, tags="order")
        c.create_text((x1 + x2) / 2, y1 + 22, text="הזמנה מספר %d" % k.order_number, font=font(16),
                      fill=PURPLE, tags="order")
        done = [kind for kind, _q in k.bought]
        current = None if k.is_ready() else k.next_ingredient()
        for i, (kind, text) in enumerate(lines):
            y = y1 + 56 + 32 * i
            if kind is None:
                color, mark = GRAY, "\u2716"
            elif kind in done:
                color, mark = GREEN, "\u2714"
            elif kind == current:
                color, mark = ORANGE, "\u25C0"
            else:
                color, mark = DARK, "\u25CB"
            c.create_text(x2 - 14, y, text=mark, font=font(15), fill=color, anchor="e", tags="order")
            c.create_text(x2 - 40, y, text=text, font=font(16), fill=color, anchor="e", tags="order")
        c.create_line(x1 + 10, y2 - 38, x2 - 10, y2 - 38, fill=LIGHT_GRAY, width=2, tags="order")
        c.create_text((x1 + x2) / 2, y2 - 18, text="הלקוח שילם: %d" % k.price, font=font(16),
                      fill=BLUE, tags="order")

    def _draw_pizza(self):
        self.c.delete("pizza")
        draw_pizza(self.c, self.PIZZA_X, self.PIZZA_Y, self.PIZZA_R, self.kitchen.bought, ("pizza",))

    def next_question(self, rnd):
        k = self.kitchen
        if not k.has_order():
            k.new_order(rnd.next_question, rnd.remaining())
            self.just_delivered = False
            self._draw_order()
            self._draw_pizza()
            self._update_cash()
            self.float_text(self.PIZZA_X, self.PIZZA_Y, "לקוח חדש! שילם %d" % k.price, BLUE)
        question = k.question()
        rnd.ask(question)
        return question

    def set_question(self, question, choices):
        super().set_question(question, choices)
        kind = self.kitchen.next_ingredient()
        self.c.delete("icon")
        draw_ingredient(self.c, kind, 250, BANNER_H + 22, 16, ("icon",))
        self.c.itemconfig(self.purchase, text=pizza_story(question, PIZZA_INGREDIENTS[kind][1]))

    def spawn(self, choices):
        c = self.c
        c.delete("choice")
        self.buttons = []
        n = len(choices)
        for i, value in enumerate(choices):
            x = W - (W - 40) * (i + 0.5) / n - 20
            tag = "choice%d" % i
            tags = ("choice", tag)
            c.create_rectangle(x - 80, self.BUTTON_Y - 28, x + 80, self.BUTTON_Y + 28, fill=YELLOW,
                               outline=ORANGE, width=4, tags=tags)
            c.create_oval(x + 30, self.BUTTON_Y - 14, x + 58, self.BUTTON_Y + 14, fill=ORANGE,
                          outline="", tags=tags)
            c.create_text(x + 44, self.BUTTON_Y, text=str(i + 1), font=font(13), fill=WHITE, tags=tags)
            c.create_text(x - 15, self.BUTTON_Y, text=str(value), font=font(26), fill=DARK, tags=tags)
            c.tag_bind(tag, "<Button-1>", lambda _e, v=value: self.pick(v))
            self.buttons.append({"x": x, "value": value, "tag": tag})

    def step(self):
        if self.active:
            for i, button in enumerate(self.buttons):
                if str(i + 1) in self.keys:
                    self.pick(button["value"])
                    break

    def reveal(self, result, picked):
        k = self.kitchen
        if not result["correct"]:
            k.missed()
            self.float_text(self.PIZZA_X, self.PIZZA_Y, "אופס! התשובה היא %d" % result["correct_answer"], RED)
            for button in self.buttons:
                if button["value"] == result["correct_answer"]:
                    x = button["x"]
                    self.c.create_rectangle(x - 88, self.BUTTON_Y - 36, x + 88, self.BUTTON_Y + 36,
                                            outline=GREEN, width=6, tags="choice")
            return
        cost = k.buy()
        self._draw_pizza()
        self._draw_order()
        self._update_cash()
        self.float_text(W - 70, 90, "-%d" % cost, RED)
        if k.is_ready():
            profit = k.deliver()
            self.just_delivered = True
            self.burst(self.PIZZA_X, self.PIZZA_Y, CONFETTI_COLORS, count=40)
            self.float_text(self.PIZZA_X, self.PIZZA_Y - 30, "הפיצה מוכנה! הרווחתם %d מטבעות" % profit,
                            PURPLE)
        else:
            self.float_text(self.PIZZA_X, self.PIZZA_Y - 30, result["message"], GREEN)

    def result_delay(self, result):
        return 2600 if self.just_delivered else super().result_delay(result)

    def close(self):
        if self.closed:
            return []
        self.closed = True
        k = self.kitchen
        if not k.delivered:
            return []
        return ["הכנתם %d פיצות והרווחתם %d מטבעות!" % (k.delivered, k.profit)]


MISSION_CLASSES = {MISSION_FEAST: Feast, MISSION_INVADERS: Invaders, MISSION_PIZZA: Pizza}


# ======================================================================
# SCREENS
# ======================================================================

DATA_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "save_data.json")


BOX_COLORS = {None: LIGHT_GRAY, 0: "#FF7675", 1: "#FAB1A0", 2: "#FFEAA7", 3: "#A3E4A1", 4: "#00B894"}
BOX_LEGEND = [
    (None, "עוד לא תרגלנו"), (0, "צריך חיזוק"), (1, "בדרך"),
    (2, "כמעט"), (3, "שולטים!"), (4, "אלופים!"),
]
STAR = "\u2605"
FIRE = "\u26A1"


def label(parent, text, size=18, color=DARK, bg=None, bold=True, **kw):
    return tk.Label(parent, text=text, font=font(size, bold), fg=color,
                    bg=bg or parent["bg"], **kw)


def how_to_buy(parent, text, width):
    """A short "how do I buy?" note for the shop and the market."""
    note = tk.Frame(parent, bg=BG)
    note.pack(pady=(8, 0))
    label(note, "איך קונים?", 13, BLUE).pack()
    label(note, text, 11, bold=False, wraplength=width, justify="center").pack()


def round_rect(canvas, x1, y1, x2, y2, r, **kw):
    """A rectangle with round corners (each corner point is doubled so the sides stay straight)."""
    r = min(r, (x2 - x1) / 2, (y2 - y1) / 2)
    pts = [x1 + r, y1, x1 + r, y1, x2 - r, y1, x2 - r, y1, x2, y1, x2, y1 + r, x2, y1 + r, x2, y2 - r,
           x2, y2 - r, x2, y2, x2 - r, y2, x2 - r, y2, x1 + r, y2, x1 + r, y2, x1, y2, x1, y2 - r, x1, y2 - r,
           x1, y1 + r, x1, y1 + r, x1, y1]
    return canvas.create_polygon(pts, smooth=True, **kw)


def puffy_rect(canvas, x1, y1, x2, y2, color, r=18):
    """A soft, toy-like button shape: a darker shadow under it and a shine on top."""
    round_rect(canvas, x1, y1 + 4, x2, y2, r, fill=darken(color, 0.25), outline="")
    round_rect(canvas, x1, y1, x2, y2 - 4, r, fill=color, outline="")
    round_rect(canvas, x1 + 6, y1 + 3, x2 - 6, y1 + (y2 - y1) * 0.42, r * 0.7, fill=lighten(color, 0.16),
               outline="")


class ClickLabel(tk.Canvas):
    """A round, puffy button with white text (tk.Button ignores background colors on macOS).
    width is the least width in digits; box=(w, h) gives it a fixed size."""

    def __init__(self, parent, text, command, color=PURPLE, size=20, padx=20, pady=10, width=None, box=None):
        if box:
            w, h = box
        else:
            f = tkfont.Font(family=FONT, size=size, weight="bold")
            lines = text.split("\n")
            text_w = max(f.measure(line) for line in lines)
            if width:
                text_w = max(text_w, f.measure("0") * width)
            w, h = text_w + 2 * padx, f.metrics("linespace") * len(lines) + 2 * pady + 4
        super().__init__(parent, width=w, height=h, bg=parent["bg"], highlightthickness=0, cursor="hand2")
        self.w, self.h, self.text, self.size, self.color = w, h, text, size, color
        self.paint(color)
        self.bind("<Button-1>", lambda _e: command())
        self.bind("<Enter>", lambda _e: self.paint(lighten(self.color, 0.15)))
        self.bind("<Leave>", lambda _e: self.paint(self.color))

    def paint(self, color):
        self.delete("all")
        puffy_rect(self, 1, 1, self.w - 1, self.h - 1, color, min(18, self.h / 2))
        self.content()

    def content(self):
        self.create_text(self.w / 2, (self.h - 4) / 2 + 1, text=self.text, font=font(self.size), fill=WHITE,
                         justify="center")


class IconButton(ClickLabel):
    """A menu tile: a picture (see draw_menu_icon), a short caption and maybe a little badge."""

    def __init__(self, parent, kind, text, command, color, badge=None, box=(164, 102)):
        self.kind, self.badge = kind, badge
        super().__init__(parent, text, command, color=color, size=15, box=box)

    def content(self):
        w, h = self.w, self.h - 4
        self.create_oval(w / 2 - h * 0.36, h * 0.07, w / 2 + h * 0.36, h * 0.79, fill=lighten(self.color, 0.55),
                         outline="")
        draw_menu_icon(self, self.kind, w / 2, h * 0.43, h * 0.3)
        self.create_text(w / 2, h - 13, text=self.text, font=font(self.size), fill=WHITE)
        if self.badge is not None:
            self.create_oval(8, 8, 46, 36, fill=WHITE, outline=darken(self.color, 0.2), width=2)
            self.create_text(27, 22, text=str(self.badge), font=font(12), fill=darken(self.color, 0.3))


class ZoomCanvas(tk.Canvas):
    """A canvas showing a drawing made for a bigger canvas, shrunk by zoom. Clicks: divide event.x/y by zoom."""

    def __init__(self, parent, width, height, zoom, **kw):
        super().__init__(parent, width=round(width * zoom), height=round(height * zoom), **kw)
        self.zoom = zoom

    def _zoomed(self, kind, args, kw):
        flat = []
        for arg in args:
            flat.extend(arg if isinstance(arg, (list, tuple)) else [arg])
        if "font" in kw:
            family, size, *rest = kw["font"]
            kw["font"] = (family, max(7, round(size * self.zoom)), *rest)
        if kind != "text" and "width" in kw:
            kw["width"] = max(1, kw["width"] * self.zoom)
        return getattr(super(), "create_" + kind)([v * self.zoom for v in flat], **kw)

    def create_line(self, *args, **kw):
        return self._zoomed("line", args, kw)

    def create_polygon(self, *args, **kw):
        return self._zoomed("polygon", args, kw)

    def create_rectangle(self, *args, **kw):
        return self._zoomed("rectangle", args, kw)

    def create_oval(self, *args, **kw):
        return self._zoomed("oval", args, kw)

    def create_arc(self, *args, **kw):
        return self._zoomed("arc", args, kw)

    def create_text(self, *args, **kw):
        return self._zoomed("text", args, kw)

    def move(self, tag_or_id, dx, dy):
        super().move(tag_or_id, dx * self.zoom, dy * self.zoom)


def dragon_canvas(parent, profile, size, stage=None, look=None, bg=None):
    """A square canvas showing the dragon fitted inside it."""
    canvas = tk.Canvas(parent, width=size, height=size, bg=bg or parent["bg"], highlightthickness=0)
    if stage is None:
        stage = rank_stage(profile)
    draw_dragon(canvas, stage, size / 2, size / 2, look or profile["dragon"], size / 200)
    return canvas


def item_tile(parent, draw, lines, border, on_click, size=110):
    """A clickable white card: a picture drawn by draw(canvas) and lines of (text, size, color) under it."""
    tile = tk.Frame(parent, bg=WHITE, cursor="hand2", highlightbackground=border, highlightthickness=4)
    canvas = tk.Canvas(tile, width=size, height=size, bg=WHITE, highlightthickness=0)
    draw(canvas)
    parts = [canvas] + [label(tile, text, text_size, color, bg=WHITE, wraplength=max(size + 20, 100))
                        for text, text_size, color in lines]
    for part in parts:
        part.pack()
    for widget in [tile] + parts:
        widget.bind("<Button-1>", lambda _e: on_click())
    return tile


def vital_color(value):
    return GREEN if value > 50 else ORANGE if value >= LOW_VITAL else RED


def vitals_panel(parent, profile, columns=1, bar_width=130, size=13):
    """Bars showing how full, watered, rested and happy the dragon is."""
    frame = tk.Frame(parent, bg=parent["bg"])
    for i, (key, name, _need) in enumerate(VITALS):
        value = profile["vitals"][key]
        cell = tk.Frame(frame, bg=frame["bg"])
        cell.grid(row=i // columns, column=columns - 1 - i % columns, padx=6, pady=2, sticky="e")
        label(cell, name, size, width=7, anchor="e").pack(side="right", padx=(4, 0))
        bar = tk.Canvas(cell, width=bar_width, height=16, bg=LIGHT_GRAY, highlightthickness=0)
        fill = bar_width * value / 100
        bar.create_rectangle(bar_width - fill, 0, bar_width, 16, fill=vital_color(value), outline="")
        bar.pack(side="right")
    return frame


class Walker:
    """Someone strolling around the home (the dragon or a pet). Remembers where it was between screens."""

    def __init__(self, tag, x, y, foot=0, speed=4):
        self.tag, self.x, self.y, self.facing = tag, x, y, 1
        self.foot = foot  # from (x, y) down to its feet, so whoever stands lower is drawn in front
        self.speed = speed
        self.target = None
        self.rest_until = 0.0
        self.hop = 0
        self.draw = None  # draw(canvas, x, y, facing, tags), set by the home screen

    def redraw(self, canvas):
        canvas.delete(self.tag)
        self.draw(canvas, self.x, self.y + self.hop, self.facing, (self.tag,))

    def go_to(self, x, y):
        self.target = (x, y)
        self.rest_until = 0.0

    def step(self, canvas, frame, pick_target):
        """Walk a bit toward the target; once there, rest a little and then pick_target() a new one."""
        now = time.time()
        if self.target is None and now >= self.rest_until:
            self.target = pick_target()
        dx = dy = 0.0
        hop = 0
        facing = self.facing
        if self.target is not None:
            tx, ty = self.target
            dist = math.hypot(tx - self.x, ty - self.y)
            if dist <= self.speed:
                self.target = None
                self.rest_until = now + random.uniform(1.5, 4)
            else:
                dx, dy = (tx - self.x) / dist * self.speed, (ty - self.y) / dist * self.speed
                hop = -4 if frame % 6 < 3 else 0
                if abs(tx - self.x) > 3:
                    facing = 1 if tx > self.x else -1
        self.x += dx
        self.y += dy
        if facing != self.facing:
            self.facing = facing
            self.hop = hop
            self.redraw(canvas)
        else:
            canvas.move(self.tag, dx, dy + hop - self.hop)
            self.hop = hop


def _sharp_on_windows():
    """Stop Windows display scaling (125%/150%) from blurring the window or making it taller than the screen."""
    if os.name == "nt":
        try:
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except (AttributeError, OSError):
            pass


class App(tk.Tk):
    def __init__(self):
        _sharp_on_windows()
        super().__init__()
        if os.name == "nt":
            self.tk.call("tk", "scaling", 96 / 72)  # same text size relative to the drawings as on a Mac
        self.title("דרקון הכפל")
        self.geometry("%dx%d" % (WINDOW_W, WINDOW_H))
        self.minsize(WINDOW_W, WINDOW_H)
        self.configure(bg=BG)
        self.storage = Storage(DATA_FILE)
        self.data = self.storage.load()
        self.profile = None
        self.round = None
        self.mission = None
        self.sleeping = False
        self.walkers = {}  # tag -> Walker in the home (the dragon and the pets)
        self.screen = None
        self.panel = None  # the column of the current screen
        self.portrait = False
        self._jobs = set()
        self._bound = set()
        self.protocol("WM_DELETE_WINDOW", self.on_close)
        self.show_login()

    # ---------- infrastructure ----------
    def later(self, ms, fn):
        def run():
            self._jobs.discard(job)
            fn()

        job = self.after(ms, run)
        self._jobs.add(job)

    def bind_key(self, sequence, handler):
        """Window-wide key binding that is removed automatically when the screen changes."""
        self.bind(sequence, handler)
        self._bound.add(sequence)

    def close_mission(self):
        """End the running game (e.g. refund an unfinished pizza). Returns its extra summary lines."""
        mission, self.mission = self.mission, None
        return mission.close() if mission else []

    def new_screen(self):
        self.close_mission()
        for job in self._jobs:
            self.after_cancel(job)
        self._jobs = set()
        for sequence in self._bound:
            self.unbind(sequence)
        self._bound = set()
        if self.screen is not None:
            self.screen.destroy()
        self.screen = tk.Frame(self, bg=BG)
        self.screen.pack(fill="both", expand=True, padx=PAD, pady=PAD)
        return self.screen

    def page(self, title, color, subtitle=None, back=None, back_text="חזרה", width=PANEL_W):
        """A new screen with its title, subtitle and back button in a column on the right.
        Returns (side, body): more details go in the side column, the screen itself in the body."""
        s = self.new_screen()
        side = tk.Frame(s, bg=BG)
        side.pack(side="right", fill="y", padx=(PAD, 0))
        self._use_panel(side)
        ClickLabel(side, back_text, back or self.show_menu, color=GRAY, size=15, padx=14, pady=6).pack(
            side="bottom", pady=(4, 0))
        label(side, title, 22, color, wraplength=width, justify="center").pack(pady=(2, 0))
        if subtitle:
            label(side, subtitle, 12, bold=False, wraplength=width, justify="center").pack(pady=(2, 0))
        body = tk.Frame(s, bg=BG)
        body.pack(side="left", fill="both", expand=True)
        return side, body

    def _use_panel(self, side):
        self.panel = side
        if self.portrait:
            self.later(0, self._arrange_panel)  # once the screen has filled the column

    def set_portrait(self, portrait):
        """Called by the web page when the phone is turned."""
        if bool(portrait) == self.portrait:
            return
        self.portrait = bool(portrait)
        self.geometry("%dx%d" % ((PORTRAIT_W, PORTRAIT_H) if self.portrait else (WINDOW_W, WINDOW_H)))
        self._arrange_panel()

    def _arrange_panel(self):
        side = self.panel
        if side is None or not side.winfo_exists():
            return
        if self.portrait:
            side.config(height=PORTRAIT_PANEL_H)
            side.pack_propagate(False)
            side.pack_configure(side="bottom", fill="x", padx=0, pady=(PAD, 0))
        else:
            side.pack_propagate(True)
            side.pack_configure(side="right", fill="y", padx=(PAD, 0), pady=0)
        for child in side.pack_slaves():
            if not hasattr(child, "column_side"):
                child.column_side = child.pack_info().get("side", "top")
            if self.portrait:
                child.pack_configure(side="left" if child.column_side == "bottom" else "right", padx=5)
            else:
                child.pack_configure(side=child.column_side, padx=0)

    def save(self):
        self.storage.save(self.data)

    def on_close(self):
        self.close_mission()
        self.save()
        self.destroy()

    def ask_to_buy(self, title, price, draw, action, can_buy=True):
        """Pop up "do you want to buy ...?" over the screen and call action() only on yes.
        Without can_buy (too few coins etc.) action() runs at once to explain why not."""
        if not can_buy:
            action()
            return
        overlay = tk.Frame(self.screen, bg=DIM)
        overlay.place(relx=0, rely=0, relwidth=1, relheight=1)
        card = tk.Frame(overlay, bg=WHITE, highlightbackground=PURPLE, highlightthickness=5, padx=30, pady=12)
        card.place(relx=0.5, rely=0.5, anchor="center")
        canvas = tk.Canvas(card, width=130, height=130, bg=WHITE, highlightthickness=0)
        draw(canvas)
        canvas.pack()
        label(card, "האם אתם רוצים לקנות את %s?" % title, 20, PURPLE, bg=WHITE).pack(pady=(4, 0))
        label(card, "המחיר: %d מטבעות (יש לכם %d)" % (price, self.profile["coins"]), 15, DARK, bg=WHITE,
              bold=False).pack(pady=(2, 10))
        row = tk.Frame(card, bg=WHITE)
        row.pack()

        def answer(yes):
            overlay.destroy()
            if yes:
                action()

        ClickLabel(row, "כן, לקנות!", lambda: answer(True), color=GREEN, size=18).pack(side="right", padx=8)
        ClickLabel(row, "לא, תודה", lambda: answer(False), color=RED, size=18).pack(side="right", padx=8)

    def stat_tile(self, parent, value, caption, color):
        tile = tk.Frame(parent, bg=WHITE, padx=8, pady=1, highlightbackground=color, highlightthickness=3)
        label(tile, str(value), 18, color, bg=WHITE).pack()
        label(tile, caption, 11, DARK, bg=WHITE, bold=False).pack()
        return tile

    # ---------- login ----------
    def show_login(self):
        s = self.new_screen()
        logo = tk.Frame(s, bg=BG)
        logo.pack(side="right", fill="y", expand=True)
        label(logo, "דרקון הכפל", 46, PURPLE).pack(pady=(20, 0))
        label(logo, "מגדלים דרקון בעזרת\nכפל, חילוק ושברים!", 18, justify="center").pack()
        dragon_canvas(logo, None, 250, stage=3, look=default_look()).pack()

        who = tk.Frame(s, bg=BG)
        who.pack(side="left", fill="y", expand=True)
        players = sorted(self.data["players"])
        if players:
            label(who, "מי משחק היום?", 22, PURPLE).pack(pady=(20, 5))
            grid = tk.Frame(who, bg=BG)
            grid.pack()
            for i, name in enumerate(players[:9]):
                ClickLabel(grid, name, lambda n=name: self.select_player(n),
                           color=CONFETTI_COLORS[i % len(CONFETTI_COLORS)], size=17, width=8,
                           pady=6).grid(row=i // 3, column=2 - i % 3, padx=4, pady=3)
        label(who, "שחקן חדש? כתבו את השם שלכם:", 17).pack(pady=(18 if players else 120, 5))
        row = tk.Frame(who, bg=BG)
        row.pack()
        entry = tk.Entry(row, font=font(20), width=12, justify="right")
        ClickLabel(row, "יאללה!", lambda: self.create_player(entry.get()),
                   color=GREEN, size=17, pady=6).pack(side="left", padx=8)
        entry.pack(side="left")
        entry.focus_set()
        self.bind_key("<Return>", lambda _e: self.create_player(entry.get()))

    def create_player(self, name):
        name = name.strip()[:15]
        if not name:
            messagebox.showinfo("דרקון הכפל", "צריך לכתוב שם")
            return
        if name not in self.data["players"]:
            self.data["players"][name] = new_profile(name)
            self.select_player(name, then=self.show_color_picker)
            return
        self.select_player(name)

    def select_player(self, name, then=None):
        self.profile = self.data["players"][name]
        self.data["last_player"] = name
        self.sleeping = update_vitals(self.profile)
        self.walkers = {}
        ensure_challenges(self.profile)
        self.save()
        if then:
            then()
        elif self.sleeping:
            self.show_home(message="הדרקון ישן כל הלילה. לחצו עליו כדי להעיר אותו!")
        else:
            self.show_menu()

    def show_color_picker(self):
        _side, body = self.page("איזה צבע יהיה הדרקון שלך?", PURPLE, "אפשר להחליף צבע מתי שרוצים בחנות של הדרקון",
                                back_text="אחר כך")
        grid = tk.Frame(body, bg=BG)
        grid.pack(expand=True)
        for i, item_id in enumerate(STARTER_COLORS):
            look = dict(self.profile["dragon"], color=item_id)
            tile = tk.Frame(grid, bg=WHITE, padx=10, pady=2, cursor="hand2",
                            highlightbackground=ITEM_BY_ID[item_id]["value"][0], highlightthickness=4)
            tile.grid(row=i // 3, column=2 - i % 3, padx=10, pady=6)
            parts = [dragon_canvas(tile, self.profile, 160, stage=2, look=look),
                     label(tile, ITEM_BY_ID[item_id]["title"], 17)]
            for part in parts:
                part.pack()
            for widget in [tile] + parts:
                widget.bind("<Button-1>", lambda _e, c=item_id: self.pick_color(c))

    def pick_color(self, item_id):
        equip(self.profile, item_id)
        self.save()
        self.show_menu()

    # ---------- menu ----------
    def show_menu(self):
        p = self.profile
        s = self.new_screen()
        rank, low, high = rank_for(p)

        if update_vitals(p):
            self.sleeping = True
        ensure_challenges(p)
        info = tk.Frame(s, bg=BG)
        info.pack(side="right", fill="y", padx=(PAD, 0))
        self._use_panel(info)
        pictures = tk.Frame(info, bg=BG)
        pictures.pack()
        canvas = dragon_canvas(pictures, p, 160)
        canvas.config(cursor="hand2")
        canvas.bind("<Button-1>", lambda _e: self.show_shop())
        canvas.pack(side="right")
        self._bob(canvas, 1)
        if p["pet"]:
            pet = tk.Canvas(pictures, width=80, height=160, bg=BG, highlightthickness=0, cursor="hand2")
            draw_pet(pet, p["pet"], 40, 145, 0.9, -1)
            pet.bind("<Button-1>", lambda _e: self.show_market("pet"))
            pet.pack(side="right")
            self._bob(pet, -1)
        about = tk.Frame(info, bg=BG)
        about.pack()
        label(about, "שלום, %s!" % p["name"], 22, PURPLE).pack()
        label(about, "הדרקון שלך: " + rank, 15, GREEN).pack()
        if high is not None:
            bar = tk.Canvas(about, width=230, height=18, bg=BG, highlightthickness=0)
            bar.pack(pady=3)
            round_rect(bar, 0, 0, 230, 18, 9, fill=LIGHT_GRAY, outline="")
            fill = max(18, 230 * (p["total_score"] - low) / (high - low))
            round_rect(bar, 230 - fill, 0, 230, 18, 9, fill=YELLOW, outline="")
            label(about, "עוד %d נקודות והדרקון יגדל!" % (high - p["total_score"]), 12, bold=False).pack()
        else:
            label(about, "הדרקון הגיע לדרגה הכי גבוהה!", 12).pack()
        vitals_panel(about, p, bar_width=110, size=12).pack(pady=(6, 0))

        body = tk.Frame(s, bg=BG)
        body.pack(side="left", fill="both", expand=True)
        stats = tk.Frame(body, bg=BG)
        stats.pack(pady=(0, 2))
        tiles = [
            (p["total_score"], "נקודות", PURPLE),
            (p["coins"], "מטבעות", ORANGE),
            (p["day_streak"], "ימים ברצף", RED),
            (p["best_time_attack"], "שיא נגד השעון", BLUE),
            ("%d/%d" % (mastered_count(p), len(ALL_FACT_KEYS)), "תרגילים בשליטה", GREEN),
        ]
        for value, caption, color in tiles:
            self.stat_tile(stats, value, caption, color).pack(side="right", padx=4)
        needs = low_vitals(p)
        if needs:
            ClickLabel(body, "הדרקון %s! לחצו כאן לשוק" % " ו".join(needs), self.show_market, color=RED,
                       size=14, padx=14, pady=3).pack(pady=(2, 0))

        weak = len(weak_facts(p))
        done = sum(ch["done"] for ch in p["challenges"].values())
        buttons = [
            ("levels", "מסע השלבים", self.show_levels, PURPLE, None),
            ("time", "נגד השעון", lambda: self.show_game_picker(MODE_TIME), RED, None),
            ("review", "חזרה על טעויות", lambda: self.show_game_picker(MODE_REVIEW), ORANGE, weak),
            ("home", "הבית", self.show_home, "#6C5CE7", None),
            ("market", "השוק", self.show_market, "#E17055", None),
            ("challenges", "אתגרים", self.show_challenges, "#0984E3", "%d/%d" % (done, len(p["challenges"]))),
            ("shop", "החנות", self.show_shop, "#00A8A8", None),
            ("leaderboard", "האלופים", self.show_leaderboard, "#D35400", None),
            ("map", "מפת הכפל", self.show_map, BLUE, None),
            ("achievements", "הישגים", self.show_achievements, PINK,
             "%d/%d" % (len(p["achievements"]), len(ACHIEVEMENTS))),
            ("wheel", "גלגל המזל", self.show_wheel, "#B8860B", "!" if can_spin(p) else None),
            ("players", "החלפת שחקן", self.show_login, GRAY, None),
        ]
        grid = tk.Frame(body, bg=BG)
        grid.pack(expand=True)
        for i, (kind, text, cmd, color, badge) in enumerate(buttons):
            IconButton(grid, kind, text, cmd, color, badge).grid(row=i // 4, column=3 - i % 4, padx=3, pady=2)

    def _bob(self, canvas, direction):
        if not canvas.winfo_exists():
            return
        canvas.move("all", 0, 4 * direction)
        self.later(600, lambda: self._bob(canvas, -direction))

    # ---------- levels ----------
    def show_levels(self):
        p = self.profile
        _side, body = self.page("מסע השלבים", PURPLE, "עונים נכון על 7 מתוך 10 כדי לפתוח את השלב הבא")
        grid = tk.Frame(body, bg=BG)
        grid.pack(expand=True)
        for i, level in enumerate(LEVELS):
            unlocked = is_level_unlocked(p, i)
            stars = level_stars(p, i)
            color = CONFETTI_COLORS[i % len(CONFETTI_COLORS)] if unlocked else LIGHT_GRAY
            tile = tk.Frame(grid, bg=color, width=230, height=132, cursor="hand2" if unlocked else "")
            tile.grid(row=i // 3, column=2 - i % 3, padx=8, pady=6)
            tile.pack_propagate(False)
            fg = WHITE if unlocked else GRAY
            parts = [
                label(tile, "שלב %d" % (i + 1), 22, fg, bg=color),
                label(tile, level["title"], 16, fg, bg=color),
                label(tile, STAR * stars + "\u2606" * (3 - stars) if unlocked else "נעול",
                      22, YELLOW if unlocked else GRAY, bg=color),
            ]
            for part in parts:
                part.pack(pady=1)
            if unlocked:
                for widget in [tile] + parts:
                    widget.bind("<Button-1>", lambda _e, idx=i: self.show_game_picker(MODE_LEVEL, idx))

    # ---------- choosing a game ----------
    GAMES = [
        (MISSION_FEAST, GREEN, "הדרקון מטייל באחו ואוכל את המאכל עם התשובה הנכונה"),
        (MISSION_INVADERS, BLUE, "תרנגולות פולשות! יורקים אש על התרנגולת עם התשובה הנכונה"),
        (MISSION_PIZZA, ORANGE, "מכינים פיצות לפי הזמנה וקונים מרכיבים במטבעות"),
    ]

    def show_game_picker(self, mode, level_index=0):
        if not Round(self.profile, mode, level_index).has_questions():
            messagebox.showinfo("דרקון הכפל", "אין טעויות לחזור עליהן!\nאיזה יופי, תמשיכו לשחק בשלבים.")
            return
        if mode == MODE_LEVEL:
            subtitle = "שלב %d: %s" % (level_index + 1, LEVELS[level_index]["title"])
        elif mode == MODE_TIME:
            subtitle = "נגד השעון - כמה תספיקו בדקה?"
        else:
            subtitle = "חזרה על טעויות"
        side, body = self.page("איזה משחק נשחק?", PURPLE, subtitle,
                               back=self.show_levels if mode == MODE_LEVEL else self.show_menu)
        if mode != MODE_REVIEW:
            label(side, "מה מתרגלים?", 15).pack(pady=(12, 2))
            for topic, title in TOPICS:
                ClickLabel(side, title, lambda t=topic: self.choose_topic(t, mode, level_index),
                           color=PURPLE if topic == self.profile["topic"] else GRAY, size=15, width=5,
                           pady=4).pack(pady=2)
        row = tk.Frame(body, bg=BG)
        row.pack(expand=True)
        for mission, color, desc in self.GAMES:
            tile = tk.Frame(row, bg=color, width=250, height=330, cursor="hand2")
            tile.pack(side="right", padx=6)
            tile.pack_propagate(False)
            canvas = tk.Canvas(tile, width=230, height=170, bg=WHITE, highlightthickness=0)
            self._game_preview(canvas, mission)
            parts = [canvas, label(tile, MISSIONS[mission], 20, WHITE, bg=color),
                     label(tile, desc, 14, WHITE, bg=color, bold=False, wraplength=230, justify="center")]
            parts[0].pack(pady=(10, 8))
            for part in parts[1:]:
                part.pack(pady=3)
            for widget in [tile] + parts:
                widget.bind("<Button-1>", lambda _e, m=mission: self.start_round(mode, level_index, m))

    def choose_topic(self, topic, mode, level_index):
        self.profile["topic"] = topic
        self.save()
        self.show_game_picker(mode, level_index)

    def _game_preview(self, c, mission):
        stage = max(1, rank_stage(self.profile))
        look = self.profile["dragon"]
        scale = 20 / dragon_unit(stage)
        if mission == MISSION_FEAST:
            c.config(bg="#B8E994")
            for kind, x, y in (("cake", 50, 45), ("apple", 180, 40), ("donut", 190, 120)):
                draw_food(c, kind, x, y, 22)
            draw_dragon(c, stage, 90, 120, look, scale)
        elif mission == MISSION_INVADERS:
            c.config(bg="#1B1B3A")
            for x in (45, 115, 185):
                draw_chicken(c, x, 45, 22)
            draw_dragon(c, stage, 110, 135, look, scale)
        else:
            c.config(bg="#FCE4C4")
            draw_pizza(c, 75, 95, 60, [("tomato_sauce", 1), ("cheese", 4), ("olives", 6), ("basil", 4)])
            draw_dragon(c, stage, 175, 105, look, scale, -1, hat="chef")

    # ---------- game ----------
    def start_round(self, mode, level_index=0, mission=MISSION_FEAST):
        topic = TOPIC_MIX if mode == MODE_REVIEW else self.profile["topic"]
        rnd = Round(self.profile, mode, level_index, mission=mission, topic=topic)
        if not rnd.has_questions():
            self.show_menu()
            return
        self.round = rnd
        self.results = []
        s = self.new_screen()
        cls = MISSION_CLASSES[mission]
        self._round_header(s, cls)
        canvas = tk.Canvas(s, width=W, height=H, highlightthickness=0)
        canvas.pack(side="left")
        self.mission = cls(self, canvas, self.profile, self._mission_pick)
        if mode == MODE_TIME:
            self.deadline = time.time() + TIME_ATTACK_SECONDS
            self._tick()
        self._mission_next()

    def _round_header(self, s, cls):
        """The column beside the game: score, streak, title, progress, how to play and the exit button."""
        rnd = self.round
        if rnd.mode == MODE_LEVEL:
            title = "שלב %d" % (rnd.level_index + 1)
        elif rnd.mode == MODE_TIME:
            title = "נגד השעון!"
        else:
            title = "חזרה על טעויות"
        if rnd.mode != MODE_REVIEW:
            title += "\n" + TOPIC_NAMES[rnd.topic]

        top = tk.Frame(s, bg=BG)
        top.pack(side="right", fill="y", padx=(PAD, 0))
        self._use_panel(top)
        ClickLabel(top, "יציאה", self.quit_round, color=GRAY, size=14).pack(side="bottom", pady=(4, 0))
        self.score_lbl = label(top, "0", 26, PURPLE)
        self.score_lbl.pack()
        label(top, "נקודות", 12, bold=False).pack()
        self.streak_lbl = label(top, "", 18, ORANGE)
        self.streak_lbl.pack(pady=2)
        label(top, title, 16, PURPLE, wraplength=PANEL_W).pack(pady=2)
        self.progress_cols, self.dot_pitch = 4, 32
        if rnd.size is None:  # against the clock: a time bar instead of dots
            height = 40
        else:
            height = (self.dot_pitch - 8) * -(-rnd.size // self.progress_cols) + 8
        self.progress = tk.Canvas(top, width=PANEL_W, height=height, bg=BG, highlightthickness=0)
        self.progress.pack(pady=2)
        label(top, cls.hint, 12, bold=False, wraplength=PANEL_W).pack(pady=4)

    def _mission_next(self):
        question = self.mission.next_question(self.round)
        self.mission.set_question(question, answer_choices(question, self.mission.choices, self.round.rng))
        self._draw_progress()

    def _mission_pick(self, value):
        rnd = self.round
        result = rnd.answer(value, time.time() - self.mission.q_start)
        self.results.append(result["correct"])
        if rnd.mode == MODE_TIME and not result["correct"]:
            self.deadline -= TIME_ATTACK_PENALTY
        self.score_lbl.config(text=str(rnd.score))
        streak = result["streak"]
        self.streak_lbl.config(text="%s %d ברצף" % (FIRE, streak) if streak >= 2 else "",
                               fg=RED if streak >= 10 else ORANGE)
        self._draw_progress()
        self.mission.show_result(result, value)
        self.later(self.mission.result_delay(result), self._after_answer)

    def _after_answer(self):
        if self.round.is_over():
            self.finish_round()
        else:
            self._mission_next()

    def _draw_progress(self):
        c, w = self.progress, PANEL_W
        c.delete("all")
        if self.round.mode == MODE_TIME:
            remaining = max(0.0, self.deadline - time.time())
            frac = remaining / TIME_ATTACK_SECONDS
            color = GREEN if remaining > 20 else ORANGE if remaining > 10 else RED
            c.create_rectangle(10, 8, w - 10, 32, fill=LIGHT_GRAY, outline="")
            c.create_rectangle(10, 8, 10 + (w - 20) * frac, 32, fill=color, outline="")
            c.create_text(w / 2, 20, text=str(int(math.ceil(remaining))), font=font(16), fill=DARK)
            return
        for i in range(self.round.size):
            row, col = divmod(i, self.progress_cols)
            pitch = self.dot_pitch
            r = pitch * 0.3
            x = w - (w - pitch * (self.progress_cols - 1)) / 2 - col * pitch
            y = r + 5 + row * (pitch - 8)
            if i < len(self.results):
                fill = GREEN if self.results[i] else RED
            else:
                fill = YELLOW if i == len(self.results) else LIGHT_GRAY
            c.create_oval(x - r, y - r, x + r, y + r, fill=fill, outline=DARK, width=2)

    def _tick(self):
        if self.deadline - time.time() <= 0:
            self.finish_round()
            return
        self._draw_progress()
        self.later(100, self._tick)

    def quit_round(self):
        self.save()
        self.show_menu()

    def finish_round(self):
        rank_before = rank_for(self.profile)[0]
        kitchen = getattr(self.mission, "kitchen", None)
        notes = self.close_mission()
        summary = self.round.finish(pizzas=kitchen.delivered if kitchen else 0)
        summary["notes"] = notes
        self.save()
        self.show_summary(summary, rank_before)

    # ---------- summary ----------
    def show_summary(self, summary, rank_before):
        p = self.profile
        rnd = self.round
        good = False
        if summary["mode"] == MODE_LEVEL:
            stars = summary["stars"]
            headline = ["כמעט! עוד ניסיון קטן", "עברתם את השלב!", "כל הכבוד!", "מושלם!!!"][stars]
        elif summary["mode"] == MODE_TIME:
            headline = "נגמר הזמן!"
        else:
            headline = "סיימתם חזרה!" if summary["correct"] >= 7 else "ממשיכים להתאמן!"
        side, body = self.page(headline, PURPLE, back_text="לתפריט")
        nxt = rnd.level_index + 1
        if summary["mode"] == MODE_LEVEL and nxt < len(LEVELS) and is_level_unlocked(p, nxt):
            ClickLabel(side, "לשלב הבא", lambda: self.show_game_picker(MODE_LEVEL, nxt), color=GREEN, size=17,
                       width=6, pady=6).pack(pady=(10, 2))
        ClickLabel(side, "עוד סיבוב!", lambda: self.start_round(rnd.mode, rnd.level_index, rnd.mission),
                   color=PURPLE, size=17, width=6, pady=6).pack(pady=(10, 2))
        ClickLabel(side, "לשוק", self.show_market, color="#E17055", size=17, width=6, pady=6).pack(pady=2)
        self.bind_key("<Return>", lambda _e: self.start_round(rnd.mode, rnd.level_index, rnd.mission))

        canvas = tk.Canvas(body, width=780, height=120, bg=BG, highlightthickness=0)
        canvas.pack()
        cx = 390
        if summary["mode"] == MODE_LEVEL:
            for i in range(3):
                self.later(300 + i * 350, lambda i=i: draw_star(
                    canvas, cx + (i - 1) * 110, 62, 48, YELLOW if i < stars else LIGHT_GRAY))
            good = stars >= 2
        elif summary["mode"] == MODE_TIME:
            canvas.create_text(cx, 48, text=str(summary["correct"]), font=font(60), fill=BLUE)
            canvas.create_text(cx, 104, text="תשובות נכונות בדקה", font=font(16), fill=DARK)
            good = summary["correct"] >= 10
        else:
            canvas.create_text(cx, 60, text="%d / %d" % (summary["correct"], summary["asked"]),
                               font=font(56), fill=ORANGE)
            good = summary["correct"] >= 7
        if good or summary["records"] or summary["new_achievements"]:
            self._confetti(canvas)

        stats = tk.Frame(body, bg=BG)
        stats.pack(pady=4)
        for value, caption, color in [
            (summary["score"], "נקודות", PURPLE),
            ("%d/%d" % (summary["correct"], summary["asked"]), "נכונות", GREEN),
            (summary["best_streak"], "הרצף הכי ארוך", ORANGE),
            ("+%d" % summary["coins"], "מטבעות", ORANGE),
        ]:
            self.stat_tile(stats, value, caption, color).pack(side="right", padx=6)

        notes = []
        if summary["neglected"]:
            notes.append(("הדרקון היה %s ולכן קיבלתם רק חצי מטבעות. קנו לו בשוק!" % " ו".join(summary["neglected"]),
                          WHITE, RED))
        if summary["rewards"]:
            notes.append(("     ".join("%s +%d" % reward for reward in summary["rewards"]), WHITE, BLUE))
        notes += [(note, WHITE, ORANGE) for note in summary["notes"]]
        rank_after = rank_for(p)[0]
        if rank_after != rank_before:
            notes.append(("הדרקון גדל! עכשיו הוא " + rank_after, WHITE, GREEN))
        notes += [("שיא חדש! " + record, DARK, YELLOW) for record in summary["records"]]
        notes += [("הישג חדש: %s - %s" % (title, desc), WHITE, PINK)
                  for _id, title, desc in summary["new_achievements"]]
        columns = 2 if len(notes) > 3 else 1  # a busy round's notes in two columns, so they still fit
        box = tk.Frame(body, bg=BG)
        box.pack()
        for i, (text, fg, bg) in enumerate(notes):
            label(box, text, 14 if columns == 1 else 13, fg, bg=bg, padx=10, pady=1,
                  wraplength=760 // columns - 30).grid(row=i // columns, column=columns - 1 - i % columns, padx=3,
                                                       pady=2)

        if summary["mistakes"]:
            seen = []
            for question, _given in summary["mistakes"]:
                if question.key not in [q.key for q in seen]:
                    seen.append(question)
            label(body, "כדאי לזכור:", 14).pack(pady=(4, 0))
            row = tk.Canvas(body, width=780, height=50, bg=BG, highlightthickness=0)
            row.pack()
            shown = seen[:4]
            for i, question in enumerate(shown):
                draw_question(row, question, 780 - 195 * (i + 0.5) - (4 - len(shown)) * 97, 25, 16,
                              question.answer, RED)

    def _confetti(self, canvas):
        pieces = []
        for _ in range(70):
            x, y = random.randint(0, int(canvas["width"])), random.randint(-200, 0)
            size = random.randint(6, 12)
            item = canvas.create_rectangle(x, y, x + size, y + size,
                                           fill=random.choice(CONFETTI_COLORS), outline="")
            canvas.tag_lower(item)
            pieces.append((item, random.uniform(-1.5, 1.5), random.uniform(3, 7)))

        def step(frame=0):
            if frame > 90 or not canvas.winfo_exists():
                return
            for item, dx, dy in pieces:
                canvas.move(item, dx, dy)
            self.later(30, lambda: step(frame + 1))

        step()

    # ---------- shop ----------
    def show_shop(self, category="color", preview_id=None):
        p = self.profile
        stage = max(1, rank_stage(p))
        side, main = self.page("החנות של הדרקון", "#00A8A8", width=190)
        look = dict(p["dragon"])
        if preview_id:
            look[ITEM_BY_ID[preview_id]["category"]] = preview_id
        dragon_canvas(side, p, 170, stage=stage, look=look, bg=WHITE).pack(pady=(4, 0))
        about = tk.Frame(side, bg=BG)
        about.pack()
        label(about, "%d מטבעות" % p["coins"], 18, ORANGE).pack(pady=2)
        if rank_stage(p) == 0:
            label(about, "הביצה תבקע כשתגיעו ל-200 נקודות", 12, GRAY, bold=False, wraplength=190).pack()
        if not preview_id:
            how_to_buy(about, "לוחצים על פריט כדי למדוד אותו על הדרקון, ואז על \"לקנות\" ומאשרים.", 190)
        if preview_id:
            item = ITEM_BY_ID[preview_id]
            label(about, "מודדים: " + item["title"], 14, wraplength=190).pack()
            status = buy_status(p, preview_id)
            if status == "ok":
                ClickLabel(about, "לקנות ב-%d" % item["price"],
                           lambda: self.ask_to_buy(item["title"], item["price"],
                                                   lambda c: draw_dragon(c, stage, 65, 65, look, 130 / 200),
                                                   lambda: self.buy_item(preview_id, category)),
                           color=GREEN, size=16, pady=6).pack(pady=2)
            elif status == "poor":
                label(about, "חסרים עוד %d מטבעות" % (item["price"] - p["coins"]), 14, RED).pack()
                label(about, "משחקים עוד סיבוב ואוספים!", 12, bold=False).pack()
            elif status == "locked":
                label(about, "נפתח כשהדרקון יגיע לדרגה:", 13, RED).pack()
                label(about, RANKS[item["min_stage"]][1], 15, RED).pack()

        tabs = tk.Frame(main, bg=BG)
        tabs.pack(pady=(0, 6))
        for cat, title in SHOP_CATEGORIES:
            ClickLabel(tabs, title, lambda c=cat: self.show_shop(c), color=PURPLE if cat == category else GRAY,
                       size=14, padx=12, pady=4).pack(side="right", padx=2)

        grid = tk.Frame(main, bg=BG)
        grid.pack()
        for i, item in enumerate(items_in(category)):
            self._shop_tile(grid, item, stage, item["id"] == preview_id).grid(
                row=i // 5, column=4 - i % 5, padx=3, pady=3)

    def _shop_tile(self, parent, item, stage, previewing):
        p = self.profile
        status = buy_status(p, item["id"])
        worn = p["dragon"][item["category"]] == item["id"]
        border = GREEN if worn else PURPLE if previewing else LIGHT_GRAY
        look = dict(p["dragon"], **{item["category"]: item["id"]})
        if status == "locked":
            caption, color = "נעול", GRAY
        elif worn:
            caption, color = "עליו עכשיו", GREEN
        elif status == "owned":
            caption, color = "שלך", BLUE
        else:
            caption, color = "%d מטבעות" % item["price"], ORANGE if status == "ok" else RED
        return item_tile(parent, lambda c: draw_dragon(c, stage, 50, 50, look, 100 / 200),
                         [(item["title"], 13, DARK), (caption, 12, color)], border,
                         lambda: self.shop_click(item["id"]), size=100)

    def shop_click(self, item_id):
        category = ITEM_BY_ID[item_id]["category"]
        if equip(self.profile, item_id):
            self.save()
            self.show_shop(category)
        else:
            self.show_shop(category, preview_id=item_id)

    def buy_item(self, item_id, category):
        if buy(self.profile, item_id):
            self.save()
        self.show_shop(category)

    # ---------- the dragon's home ----------
    def pager(self, parent, page, count, per_page, go):
        """Arrows for flipping between pages of items; go(page) shows another page. None if one page is enough."""
        pages = -(-count // per_page)
        if pages <= 1:
            return None
        row = tk.Frame(parent, bg=parent["bg"])
        ClickLabel(row, "\u25B6", lambda: go((page - 1) % pages), color=PURPLE, size=14, padx=8, pady=2).pack(
            side="right")
        label(row, "%d/%d" % (page + 1, pages), 14).pack(side="right", padx=6)
        ClickLabel(row, "\u25C0", lambda: go((page + 1) % pages), color=PURPLE, size=14, padx=8, pady=2).pack(
            side="right")
        return row

    def show_home(self, slot=None, message=None, page=None):
        p = self.profile
        if update_vitals(p):
            self.sleeping = True
        side, body = self.page("הבית של הדרקון", PURPLE, "%d מטבעות" % p["coins"])
        ClickLabel(side, "לשוק", self.show_market, color="#E17055", size=15, padx=14, pady=6).pack(pady=8)
        vitals_panel(side, p, bar_width=60, size=11).pack()

        canvas = ZoomCanvas(body, ROOM_W, ROOM_H, ROOM_ZOOM, bg=BG, highlightthickness=0, cursor="hand2")
        canvas.pack()
        draw_room(canvas, p, rank_stage(p), self.sleeping, highlight=slot)
        canvas.bind("<Button-1>", lambda e: self._home_click(canvas, e))
        if self.sleeping:
            self._snore(canvas, True)
        walkers = self._home_walkers()
        for walker, _pick in walkers:
            walker.hop = 0
            walker.redraw(canvas)
        if walkers:
            self._home_walk(canvas, walkers)

        bottom = tk.Frame(body, bg=BG)
        bottom.pack(fill="x")
        if message:
            label(side, message, 13, BLUE, wraplength=PANEL_W, justify="center").pack(pady=(8, 0))
        if slot is None:
            if not message:
                label(bottom, "לחצו על הרצפה כדי שהדרקון ילך לשם, על מקום בבית כדי לשים בו רהיט, או על הקיר כדי לצבוע אותו",
                      13, wraplength=800).pack()
            return
        kind = SLOT_KIND[slot]
        items = furniture_of(kind)
        per_page = 6
        if page is None:
            ids = [item["id"] for item in items]
            page = ids.index(p["home"][slot]) // per_page if p["home"][slot] in ids else 0
        row = tk.Frame(bottom, bg=BG)
        row.pack()
        label(side, dict(FURNITURE_KINDS)[kind], 16, BLUE).pack(pady=(8, 2))
        for item in items[page * per_page:(page + 1) * per_page]:
            self._furniture_tile(row, item, p["home"][slot] == item["id"],
                                 lambda i=item["id"]: self.ask_to_buy_furniture(
                                     i, lambda: self.home_choose(slot, i, page)), 58).pack(side="right", padx=3)
        if slot != "wall":
            item_tile(row, lambda c: c.create_text(29, 29, text="\u2715", font=font(24), fill=GRAY),
                      [("להוריד", 12, DARK), ("", 11, GRAY)], PURPLE if p["home"][slot] is None else LIGHT_GRAY,
                      lambda: self.home_choose(slot, None, page), 58).pack(side="right", padx=3)
        nav = self.pager(side, page, len(items), per_page, lambda n: self.show_home(slot, page=n))
        if nav:
            nav.pack()

    def _home_walkers(self):
        """[(walker, pick_target)] for whoever walks around the home now: the dragon (unless asleep) and the pets."""
        p = self.profile
        stage = rank_stage(p)
        look = p["dragon"]
        x1, x2, y1, y2 = ROOM_WALK
        dragon = self.walkers.setdefault("dragon", Walker("dragon", ROOM_START[0], ROOM_START[1], foot=54))
        dragon.draw = lambda c, x, y, f, tags: draw_dragon(c, stage, x, y, look, room_dragon_scale(stage), f, tags=tags)
        walkers = [] if self.sleeping else [(dragon, lambda: (random.uniform(x1, x2), random.uniform(y1, y2)))]

        def near_dragon():
            if self.sleeping:
                return random.uniform(x1, x2), random.uniform(y1 + 54, y2 + 54)
            side = random.choice((-1, 1))
            x = dragon.x + side * random.uniform(80, 130)
            return min(max(x, 110), 800), min(max(dragon.y + 54 + random.uniform(-12, 14), 352), 392)

        for i, kind in enumerate(p["pets"]):
            tag = "pet_" + kind
            pet = self.walkers.setdefault(tag, Walker(tag, ROOM_START[0] + 110 + 30 * i, ROOM_START[1] + 60, speed=5))
            pet.draw = lambda c, x, y, f, tags, kind=kind: draw_pet(c, kind, x, y, 1.0, f, tags)
            walkers.append((pet, near_dragon))
        return walkers

    def _home_walk(self, canvas, walkers, frame=0):
        """Everyone in the home strolls: walk to a spot, rest a little, pick a new spot."""
        if not canvas.winfo_exists():
            return
        for walker, pick in walkers:
            walker.step(canvas, frame, pick)
        for walker, _pick in sorted(walkers, key=lambda wp: wp[0].y + wp[0].foot):
            canvas.tag_raise(walker.tag)
        canvas.tag_raise("front")
        self.later(50, lambda: self._home_walk(canvas, walkers, frame + 1))

    def _snore(self, canvas, up):
        if canvas.winfo_exists() and self.sleeping:
            canvas.move("zzz", 0, -6 if up else 6)
            self.later(600, lambda: self._snore(canvas, not up))

    def _home_click(self, canvas, event):
        p = self.profile
        x, y = event.x / canvas.zoom, event.y / canvas.zoom
        current = canvas.find_withtag("current")
        tags = canvas.gettags(current[0]) if current else ()
        pet = next((tag[4:] for tag in tags if tag.startswith("pet_")), None)
        if pet:
            self.show_home(message=PET_BY_ID[pet]["sound"])
            return
        if "dragon" in tags:
            if self.sleeping:
                self.sleeping = False
                self.show_home(message="בוקר טוב! הדרקון התעורר מלא אנרגיה")
                return
            needs = low_vitals(p)
            self.show_home(message="הדרקון %s! אפשר לקנות לו בשוק" % " ו".join(needs) if needs
                           else "הדרקון מרגיש מצוין!")
            return
        if y > FLOOR_Y + 30 and not self.sleeping and "dragon" in self.walkers:
            x1, x2, y1, y2 = ROOM_WALK
            self.walkers["dragon"].go_to(min(max(x, x1), x2), min(max(y - 50, y1), y2))
        slot = slot_at(x, y)
        if slot:
            self.show_home(slot)

    def home_choose(self, slot, item_id, page=None):
        p = self.profile
        message = None
        if item_id is None or owns_furniture(p, item_id):
            arrange_furniture(p, slot, item_id)
        else:
            item = FURNITURE_BY_ID[item_id]
            if buy_furniture(p, item_id, slot):
                message = "קניתם %s! הדרקון שמח" % item["title"]
            else:
                message = "חסרים עוד %d מטבעות - משחקים עוד סיבוב ואוספים!" % (item["price"] - p["coins"])
        self.save()
        self.show_home(slot, message, page)

    def ask_to_buy_furniture(self, item_id, action):
        """Furniture the player already owns is just placed; new furniture asks first."""
        p, item = self.profile, FURNITURE_BY_ID[item_id]
        self.ask_to_buy(item["title"], item["price"], lambda c: furniture_icon(c, item_id, 130, p["dragon"]),
                        action, not owns_furniture(p, item_id) and p["coins"] >= item["price"])

    def _furniture_tile(self, parent, item, selected, on_click, size):
        p = self.profile
        if item["id"] in p["home"].values():
            caption, color = "בבית", GREEN
        elif owns_furniture(p, item["id"]):
            caption, color = "שלך", BLUE
        else:
            caption, color = "%d מטבעות" % item["price"], ORANGE if p["coins"] >= item["price"] else RED
        return item_tile(parent, lambda c: furniture_icon(c, item["id"], size, p["dragon"]),
                         [(item["title"], 12, DARK), (caption, 11, color)],
                         PURPLE if selected else LIGHT_GRAY, on_click, size)

    # ---------- market ----------
    def show_market(self, category="fruit", kind="bed", message=None, good=True, page=0):
        p = self.profile
        update_vitals(p)
        side, main = self.page("השוק של הדרקון", "#E17055", width=170)
        dragon_canvas(side, p, 130, stage=max(1, rank_stage(p)), bg=WHITE).pack(pady=(4, 0))
        label(side, "%d מטבעות" % p["coins"], 17, ORANGE).pack(pady=2)
        vitals_panel(side, p, bar_width=70, size=11).pack()
        if message:
            label(side, message, 13, GREEN if good else RED, wraplength=170, justify="center").pack(pady=4)
        else:
            how_to_buy(side, "לוחצים על פריט ומאשרים ב\"כן\". את המטבעות מרוויחים במשחקים.", 170)

        tabs = tk.Frame(main, bg=BG)
        tabs.pack(pady=(0, 4))
        for cat, title in MARKET_CATEGORIES:
            ClickLabel(tabs, title, lambda c=cat: self.show_market(c), color=PURPLE if cat == category else GRAY,
                       size=14, padx=10, pady=4).pack(side="right", padx=2)
        if category == "furniture":
            kinds = tk.Frame(main, bg=BG)
            kinds.pack(pady=(0, 4))
            for k, title in FURNITURE_KINDS:
                ClickLabel(kinds, title, lambda k=k: self.show_market("furniture", k),
                           color=BLUE if k == kind else LIGHT_GRAY, size=12, padx=6, pady=2).pack(side="right", padx=1)

        if category == "pet":
            label(main, "חיה נפתחת אחרי כמה ימים ברצף של משחק (השיא שלכם: %d ימים). חיית מחמד משמחת את הדרקון "
                  "והשעמום שלו עולה לאט יותר" % p["best_day_streak"], 13, GRAY, bold=False,
                  wraplength=700, justify="right").pack(pady=(0, 4))
        grid = tk.Frame(main, bg=BG)
        grid.pack()
        per_page = 10
        if category == "pet":
            items = PETS
        elif category == "furniture":
            items = furniture_of(kind)
        else:
            items = [item for item in MARKET_ITEMS if item["category"] == category]
        for i, item in enumerate(items[page * per_page:(page + 1) * per_page]):
            if category == "pet":
                tile = self._pet_tile(grid, item)
            elif category == "furniture":
                tile = self._furniture_tile(grid, item, False,
                                            lambda i=item["id"]: self.ask_to_buy_furniture(
                                                i, lambda: self.market_furniture(i, page)), 80)
            else:
                color = ORANGE if p["coins"] >= item["price"] else RED
                tile = item_tile(
                    grid, lambda c, i=item["id"]: market_icon(c, i, 40, 42, 28),
                    [(item["title"], 13, DARK), (effects_text(item["effects"]), 11, GRAY),
                     ("%d מטבעות" % item["price"], 12, color)],
                    LIGHT_GRAY, lambda item=item: self.ask_to_buy(
                        item["title"], item["price"], lambda c, i=item["id"]: market_icon(c, i, 65, 67, 44),
                        lambda: self.market_buy(item["id"], page), market_status(p, item["id"]) == "ok"), 80)
            tile.grid(row=i // 5, column=4 - i % 5, padx=3, pady=3)
        nav = self.pager(main, page, len(items), per_page, lambda n: self.show_market(category, kind, page=n))
        if nav:
            nav.pack(pady=2)

    def _pet_tile(self, parent, pet):
        p = self.profile
        status = pet_status(p, pet["id"])
        if status == "owned":
            line = "מלווה את הדרקון" if p["pet"] == pet["id"] else "שלכם - לחצו שילווה"
            lines = [(pet["title"], 13, DARK), (line, 11, GREEN), ("", 12, ORANGE)]
        else:
            line = "נפתח אחרי %d ימים ברצף" % pet["days"] if status == "locked" else "אפשר לקנות!"
            lines = [(pet["title"], 13, DARK), (line, 11, RED if status == "locked" else GREEN),
                     ("%d מטבעות" % pet["price"], 12, ORANGE if status == "ok" else RED)]
        border = PURPLE if p["pet"] == pet["id"] else LIGHT_GRAY
        return item_tile(parent, lambda c: pet_icon(c, pet["id"], 80), lines, border,
                         lambda: self.ask_to_buy(pet["title"], pet["price"], lambda c: pet_icon(c, pet["id"], 130),
                                                 lambda: self.market_pet(pet["id"]),
                                                 pet_status(p, pet["id"]) == "ok"), 80)

    def market_pet(self, pet_id):
        p = self.profile
        pet = PET_BY_ID[pet_id]
        status = pet_status(p, pet_id)
        good = False
        if status == "owned":
            p["pet"] = pet_id
            self.save()
            message, good = "ה%s מלווה עכשיו את הדרקון" % pet["title"], True
        elif status == "locked":
            message = "ה%s נפתח אחרי %d ימים ברצף של משחק. השיא שלכם: %d" % (
                pet["title"], pet["days"], p["best_day_streak"])
        elif status == "poor":
            message = "חסרים עוד %d מטבעות - משחקים עוד סיבובים ואוספים!" % (pet["price"] - p["coins"])
        else:
            buy_pet(p, pet_id)
            self.save()
            message, good = "יש לדרקון חבר חדש: %s! בואו לראות אותו בבית" % pet["title"], True
        self.show_market("pet", message=message, good=good)

    # ---------- wheel of fortune ----------
    def show_wheel(self):
        p = self.profile
        bottom, body = self.page("גלגל המזל היומי", "#B8860B")
        canvas = tk.Canvas(body, width=800, height=H, bg=BG, highlightthickness=0)
        canvas.pack()
        cx, cy, r = WHEEL_SPOT
        draw_wheel_pointer(canvas, cx, cy - r - 12)
        start = 90 - 360 / len(WHEEL_PRIZES) / 2
        if not can_spin(p) and p["wheel_prize"] is not None:
            start = 90 - (p["wheel_prize"] + 0.5) * 360 / len(WHEEL_PRIZES)
        draw_wheel(canvas, cx, cy, r, start)
        bottom = tk.Frame(bottom, bg=BG)
        bottom.pack(pady=20)
        if can_spin(p):
            spin = lambda: self._spin(canvas, bottom, start)
            ClickLabel(bottom, "סובבו!", spin, color=RED, size=22, padx=20, pady=8).pack()
            self.bind_key("<Return>", lambda _e: spin())
        else:
            if p["wheel_prize"] is not None:
                label(bottom, "היום כבר סובבתם - " + prize_text(p["wheel_prize"]), 16, GREEN,
                      wraplength=PANEL_W).pack()
            label(bottom, "חוזרים מחר לסיבוב חדש!", 14, BLUE, wraplength=PANEL_W).pack(pady=6)

    def _spin(self, canvas, bottom, start):
        if not can_spin(self.profile):
            return
        index = spin_wheel(self.profile)
        self.save()
        for child in bottom.winfo_children():
            child.destroy()
        label(bottom, "מסתובב...", 16, GRAY).pack()
        seg = 360 / len(WHEEL_PRIZES)
        final = start - 360 * 4 - ((start - (90 - (index + 0.5) * seg)) % 360)
        began = time.time()
        duration = 3.6

        def turn():
            if not canvas.winfo_exists():
                return
            t = min(1.0, (time.time() - began) / duration)
            draw_wheel(canvas, *WHEEL_SPOT, start + (final - start) * (1 - (1 - t) ** 3))
            if t < 1:
                self.later(30, turn)
                return
            for child in bottom.winfo_children():
                child.destroy()
            label(bottom, prize_text(index), 20, GREEN, wraplength=PANEL_W).pack()
            label(bottom, "חוזרים מחר לסיבוב חדש", 14, BLUE, wraplength=PANEL_W).pack(pady=6)
            self._confetti(canvas)
        turn()

    def market_buy(self, item_id, page=0):
        p = self.profile
        item = MARKET_BY_ID[item_id]
        result = buy_market_item(p, item_id)
        if result == "ok":
            self.save()
            verb = "אכל" if item["category"] in ("fruit", "food") else "שתה"
            message = "ממממ! הדרקון %s %s. תודה!" % (verb, item["title"])
        elif result == "full":
            message = "הדרקון לא צריך את זה עכשיו - הוא מלא!"
        else:
            message = "חסרים עוד %d מטבעות - משחקים עוד סיבוב ואוספים!" % (item["price"] - p["coins"])
        self.show_market(item["category"], message=message, good=result == "ok", page=page)

    def market_furniture(self, item_id, page=0):
        p = self.profile
        item = FURNITURE_BY_ID[item_id]
        if owns_furniture(p, item_id):
            placed = [slot for slot, current in p["home"].items() if current == item_id]
            self.show_home(placed[0] if placed else slots_of(item["kind"])[0])
            return
        if buy_furniture(p, item_id):
            self.save()
            self.show_market("furniture", item["kind"], "קניתם %s! הוא כבר מחכה בבית" % item["title"], page=page)
        else:
            self.show_market("furniture", item["kind"],
                             "חסרים עוד %d מטבעות - משחקים עוד סיבוב ואוספים!" % (item["price"] - p["coins"]),
                             good=False, page=page)

    # ---------- challenges ----------
    def _challenge_card(self, parent, ch, which, color):
        """A white card with the challenge's title, prize and text (the progress goes below it)."""
        card = tk.Frame(parent, bg=WHITE, highlightbackground=GREEN if ch["done"] else color, highlightthickness=4,
                        padx=12, pady=4)
        top = tk.Frame(card, bg=WHITE)
        top.pack(fill="x")
        label(top, CHALLENGE_TITLES[which], 17, color).pack(side="right")
        label(top, ("הושלם! " + STAR) if ch["done"] else "פרס: %d מטבעות" % CHALLENGE_REWARD[which], 15,
              GREEN if ch["done"] else ORANGE).pack(side="left")
        label(card, challenge_text(ch), 14, wraplength=760 if which == "topics" else 330,
              justify="right").pack(anchor="e", pady=2)
        return card

    def _progress_bar(self, parent, value, total, width, color):
        bar = tk.Canvas(parent, width=width, height=24, bg=LIGHT_GRAY, highlightthickness=0)
        fill = width * min(value, total) / total
        bar.create_rectangle(width - fill, 0, width, 24, fill=color, outline="")
        bar.create_text(width / 2, 12, text="%d / %d" % (min(value, total), total), font=font(12), fill=DARK)
        return bar

    def show_challenges(self):
        p = self.profile
        challenges = ensure_challenges(p)
        side, s = self.page("אתגרים", "#0984E3",
                            "משלימים אתגר ומקבלים מטבעות. אתגר יומי חדש כל יום, ואתגרים שבועיים חדשים כל שבוע")
        weak = len(weak_facts(p))
        if weak:
            ClickLabel(side, "חזרה על\nטעויות (%d)" % weak, lambda: self.show_game_picker(MODE_REVIEW),
                       color=ORANGE, size=15, padx=12, pady=6).pack(pady=10)
        else:
            label(side, "אין טעויות לתרגל - כל הכבוד!", 14, GREEN, wraplength=PANEL_W).pack(pady=10)
        row = tk.Frame(s, bg=BG)
        row.pack(fill="x")
        for which, color in (("daily", BLUE), ("weekly", PURPLE)):
            card = self._challenge_card(row, challenges[which], which, color)
            card.pack(side="right", fill="both", expand=True, padx=4, pady=3)
            self._progress_bar(card, challenges[which]["progress"], challenges[which]["target"], 330,
                               GREEN if challenges[which]["done"] else color).pack(anchor="e")
        ch = challenges["topics"]
        card = self._challenge_card(s, ch, "topics", "#00A8A8")
        card.pack(fill="x", padx=4, pady=3)
        bars = tk.Frame(card, bg=WHITE)
        bars.pack(anchor="e")
        for topic, name in TOPICS:
            done = ch["by_topic"].get(topic, 0)
            cell = tk.Frame(bars, bg=WHITE, cursor="hand2")
            cell.pack(side="right", padx=8)
            parts = [label(cell, name, 15, DARK, bg=WHITE),
                     self._progress_bar(cell, done, TOPICS_PER_TOPIC, 150,
                                        GREEN if done >= TOPICS_PER_TOPIC else "#00A8A8")]
            for part in parts:
                part.pack()
            for widget in [cell] + parts:
                widget.bind("<Button-1>", lambda _e, t=topic: self.choose_topic(t, MODE_TIME, 0))
        if not ch["done"]:
            label(card, "לוחצים על נושא כדי לשחק בו", 12, GRAY, bg=WHITE, bold=False).pack(anchor="e")

        label(s, "פרס על למידה רציפה", 18, RED).pack(pady=(4, 0))
        today = datetime.date.today()
        yesterday = (today - datetime.timedelta(days=1)).isoformat()
        streak = p["day_streak"] if p["last_play_date"] in (today.isoformat(), yesterday) else 0
        if p["last_play_date"] == today.isoformat():
            text = "%d ימים ברצף! קיבלתם את הפרס של היום - חוזרים מחר!" % streak
        else:
            text = "משחקים סיבוב היום ומקבלים %d מטבעות!" % day_streak_reward(streak + 1)
        label(s, text, 14, bold=False).pack()
        ladder = tk.Frame(s, bg=BG)
        ladder.pack(pady=4)
        for day in (1, 2, 3, 4, 5, 6, 7, 14, 30):
            reached = day <= streak
            tile = tk.Frame(ladder, bg=GREEN if reached else WHITE, padx=8, pady=4,
                            highlightbackground=RED if day in (7, 14, 30) else LIGHT_GRAY, highlightthickness=2)
            tile.pack(side="right", padx=3)
            fg = WHITE if reached else DARK
            label(tile, "יום %d" % day, 13, fg).pack()
            label(tile, "+%d" % day_streak_reward(day), 14, WHITE if reached else ORANGE).pack()


    # ---------- leaderboard ----------
    def show_leaderboard(self, sort="score"):
        side, s = self.page("לוח האלופים", "#D35400", "כל השחקנים שמשחקים במחשב הזה")
        label(side, "לסדר:", 14).pack(pady=(10, 2))
        for key, title in (("score", "לפי נקודות"), ("time", "נגד השעון"), ("mastery", "שליטה בלוח")):
            ClickLabel(side, title, lambda k=key: self.show_leaderboard(k),
                       color=PURPLE if key == sort else GRAY, size=13, width=7, padx=6, pady=4).pack(pady=2)

        table = tk.Frame(s, bg=BG)
        table.pack(expand=True)
        headers = ["מקום", "", "שם", "דרגה", "נקודות", "כוכבים", "שליטה בלוח", "שיא דקה", "ימים ברצף"]
        ncols = len(headers)
        for c, text in enumerate(headers):
            label(table, text, 13, GRAY).grid(row=0, column=ncols - 1 - c, padx=6)

        players = leaderboard(self.data["players"], sort)
        shown = players[:6]
        if self.profile not in shown:
            shown.append(self.profile)
        for r, p in enumerate(shown, start=1):
            place = players.index(p) + 1
            bg = "#FFF1B8" if p is self.profile else WHITE
            medal = {1: YELLOW, 2: "#C0C0C0", 3: "#CD7F32"}.get(place, LIGHT_GRAY)
            mastered = mastered_count(p)
            mastery = tk.Frame(table, bg=bg)
            bar = tk.Canvas(mastery, width=110, height=16, bg=LIGHT_GRAY, highlightthickness=0)
            bar.create_rectangle(0, 0, 110 * mastered / len(ALL_FACT_KEYS), 16, fill=GREEN, outline="")
            bar.pack(pady=(4, 0))
            label(mastery, "%d/%d" % (mastered, len(ALL_FACT_KEYS)), 12, bg=bg, bold=False).pack()
            cells = [
                label(table, str(place), 18, DARK, bg=medal, width=3),
                dragon_canvas(table, p, 50, bg=bg),
                label(table, p["name"], 17, PURPLE, bg=bg),
                label(table, rank_for(p)[0], 14, GREEN, bg=bg),
                label(table, str(p["total_score"]), 17, DARK, bg=bg),
                label(table, "%d/%d" % (total_stars(p), 3 * len(LEVELS)), 15, ORANGE, bg=bg),
                mastery,
                label(table, str(p["best_time_attack"]), 17, BLUE, bg=bg),
                label(table, str(p["day_streak"]), 17, RED, bg=bg),
            ]
            for c, cell in enumerate(cells):
                cell.grid(row=r, column=ncols - 1 - c, padx=4, pady=2, sticky="nsew")
        if len(players) == 1:
            label(side, "עוד אין שחקנים אחרים. הזמינו חברים ואחים לשחק ולהתחרות!", 12, bold=False,
                  wraplength=PANEL_W).pack(pady=8)

    # ---------- map & achievements ----------
    def show_map(self):
        p = self.profile
        side, s = self.page("מפת הכפל שלי", BLUE, "כל משבצת נצבעת לפי כמה טוב אתם יודעים את התרגיל")
        for box, text in BOX_LEGEND:
            label(side, text, 12, DARK, bg=BOX_COLORS[box], width=11, pady=1).pack(pady=2)
        grid = tk.Frame(s, bg=BG)
        grid.pack(expand=True)
        label(grid, "\u00D7", 16, WHITE, bg=PURPLE, width=4, pady=3).grid(row=0, column=0, padx=1, pady=1)
        for n in ALL_TABLES:
            label(grid, str(n), 16, WHITE, bg=PURPLE, width=4, pady=3).grid(row=0, column=n, padx=1, pady=1)
            label(grid, str(n), 16, WHITE, bg=PURPLE, width=4, pady=3).grid(row=n, column=0, padx=1, pady=1)
        for a in ALL_TABLES:
            for b in ALL_TABLES:
                box = fact_box(p, fact_key(a, b))
                label(grid, str(a * b), 15, DARK, bg=BOX_COLORS[box], width=4, pady=4,
                      bold=box is not None and box >= 3).grid(row=a, column=b, padx=1, pady=1)

    def show_achievements(self):
        p = self.profile
        _side, s = self.page("ההישגים שלי", PINK, "%d מתוך %d" % (len(p["achievements"]), len(ACHIEVEMENTS)))
        grid = tk.Frame(s, bg=BG)
        grid.pack(expand=True)
        for i, (ach_id, title, desc) in enumerate(ACHIEVEMENTS):
            have = ach_id in p["achievements"]
            tile = tk.Frame(grid, bg=YELLOW if have else LIGHT_GRAY, width=262, height=80)
            tile.grid(row=i // 3, column=2 - i % 3, padx=3, pady=3)
            tile.pack_propagate(False)
            label(tile, (STAR + " " if have else "") + title, 15, DARK if have else GRAY).pack(anchor="e", padx=8)
            label(tile, desc, 12, DARK if have else GRAY, bold=False, wraplength=246, justify="right").pack(
                anchor="e", padx=8)


if __name__ == "__main__":
    App().mainloop()
