"""
CS-клон в 3D: pygame + PyOpenGL.   Версия 3.1 (большие карты ~100x100 м).

Установка:  pip install pygame PyOpenGL
Запуск:     python cs_ultimate_3d.py            (полный экран)
            python cs_ultimate_3d.py --window   (окно 1280x720)

КАРТЫ  Dust II, Oasis, Office, Factory - большие, с несколькими маршрутами, окнами, контейнерами и т.д.

РЕЖИМЫ
  Закладка бомбы - раунды. T закладывают бомбу на A/B, CT мешают и обезвреживают.
                   Экономика: деньги за убийства, победы и поражения. До 8 побед.
  Дезматч        - командный, с возрождением. Оружие бесплатное. До 50 убийств / 5 минут.

УПРАВЛЕНИЕ
  W/A/S/D  движение        Мышь   обзор            ЛКМ  огонь / (мёртв) следующий игрок
  ПКМ      прицел (снайперки) / (мёртв) прошлый игрок
  Пробел   прыжок          Ctrl   присесть         Shift  тихий шаг (точнее и тихо)
  R        перезарядка     1/2/3  осн./пистолет/нож
  E (держать)  заложить бомбу (T, на точке A/B) или обезвредить (CT)
  B        меню покупки (в бомбе - во время заморозки, в дезматче - всегда)
  Tab      таблица игроков     C / X   цвет / стиль прицела
  Esc      назад в меню (из главного меню - выход)
"""
import heapq
import math
import random
import sys

import pygame
from pygame.locals import (DOUBLEBUF, OPENGL, FULLSCREEN, QUIT, KEYDOWN, MOUSEBUTTONDOWN, K_ESCAPE, K_r,
                           K_RETURN, K_UP, K_DOWN, K_LEFT, K_RIGHT, K_c, K_x, K_w, K_a, K_s, K_d, K_e, K_b,
                           K_SPACE, K_TAB, K_LSHIFT, K_LCTRL, K_1, K_2, K_3)
from OpenGL.GL import *
from OpenGL.GLU import gluPerspective, gluProject, gluBuild2DMipmaps, gluLookAt

# реальный размер окна и виртуальные координаты интерфейса (720 по высоте)
W, H = 1280, 720
VW, VH, S = 1280.0, 720.0, 1.0

WALL_H = 3.4
CRATE_H = 1.25
EYE_H = 1.62
CROUCH_H = 1.15
SENS = 0.11
START_MONEY, MAX_MONEY = 800, 16000
FREEZE, ROUND_TIME, WIN_ROUNDS = 12.0, 125.0, 8
BOMB_TIME, PLANT_TIME = 40.0, 3.2
DM_TIME, DM_KILLS = 300.0, 50
DIFFS = [("Лёгкая", (0.42, 0.62), 0.65), ("Нормальная", (0.62, 0.82), 0.80),
         ("Сложная", (0.80, 1.00), 0.95), ("Эксперт", (0.95, 1.15), 1.10)]


def lerp(a, b, t):
    return a + (b - a) * t


def ang(a):
    return (a + 180.0) % 360.0 - 180.0


# =====================================================================
#                                КАРТЫ
# =====================================================================
# Карты строятся из комнат-прямоугольников и укрытий; размер ~100x100 м (1 клетка = 1 м).
# Символы: # стена, . пол, c ящик, C стопка ящиков, K контейнер, l низкая стенка, b бочка.

THEME_DUST = dict(wall=(196, 164, 112), mortar=(120, 100, 72), floor=(180, 154, 110), grout=(112, 94, 66),
                  crate=(150, 104, 58), frame=(96, 62, 32), roof=(92, 86, 78), win=(0.16, 0.19, 0.24),
                  barrel=[(0.55, 0.16, 0.10), (0.18, 0.32, 0.50), (0.28, 0.42, 0.22)],
                  sky_top=(0.28, 0.48, 0.85), sky_mid=(0.58, 0.72, 0.90), sky_hor=(0.88, 0.82, 0.70),
                  fog=(0.84, 0.78, 0.66), fog_range=(45, 190), sun=(1.0, 0.94, 0.80), amb=(0.42, 0.40, 0.38),
                  sun_dir=(0.45, 1.0, 0.35))
THEME_OASIS = dict(wall=(214, 196, 158), mortar=(150, 132, 104), floor=(168, 160, 142), grout=(118, 112, 98),
                   crate=(120, 92, 62), frame=(74, 54, 34), roof=(140, 96, 74), win=(0.18, 0.30, 0.40),
                   barrel=[(0.20, 0.45, 0.55), (0.60, 0.40, 0.12), (0.30, 0.50, 0.25)],
                   sky_top=(0.20, 0.50, 0.92), sky_mid=(0.55, 0.76, 0.95), sky_hor=(0.90, 0.90, 0.82),
                   fog=(0.80, 0.84, 0.86), fog_range=(50, 200), sun=(1.0, 0.97, 0.88), amb=(0.45, 0.44, 0.42),
                   sun_dir=(-0.4, 1.0, 0.5))
THEME_OFFICE = dict(wall=(190, 192, 200), mortar=(130, 132, 140), floor=(86, 96, 128), grout=(60, 66, 90),
                    crate=(170, 140, 95), frame=(110, 85, 50), roof=(225, 225, 230), win=(0.30, 0.40, 0.55),
                    barrel=[(0.3, 0.3, 0.35), (0.5, 0.2, 0.2), (0.2, 0.35, 0.5)],
                    sky_top=(0.6, 0.62, 0.66), sky_mid=(0.6, 0.62, 0.66), sky_hor=(0.6, 0.62, 0.66),
                    fog=(0.60, 0.62, 0.66), fog_range=(25, 95), sun=(0.85, 0.9, 1.0), amb=(0.55, 0.55, 0.60),
                    sun_dir=(0.2, 1.0, 0.2))
THEME_FACTORY = dict(wall=(140, 140, 145), mortar=(80, 80, 85), floor=(110, 108, 104), grout=(70, 70, 68),
                     crate=(150, 110, 60), frame=(80, 56, 30), roof=(70, 70, 76), win=(0.22, 0.25, 0.28),
                     barrel=[(0.7, 0.45, 0.10), (0.15, 0.35, 0.55), (0.55, 0.12, 0.10)],
                     sky_top=(0.34, 0.38, 0.46), sky_mid=(0.52, 0.56, 0.60), sky_hor=(0.72, 0.72, 0.70),
                     fog=(0.62, 0.63, 0.64), fog_range=(40, 150), sun=(0.95, 0.92, 0.85), amb=(0.42, 0.42, 0.45),
                     sun_dir=(0.3, 1.0, 0.4))
THEMES = {"dust": THEME_DUST, "oasis": THEME_OASIS, "office": THEME_OFFICE, "factory": THEME_FACTORY}


class Grid:
    def __init__(self, w, h):
        self.w, self.h = w, h
        self.g = [['#'] * w for _ in range(h)]
        self.roofs = []
        self.zones = []

    # --- построение ---
    def room(self, x0, z0, x1, z1, roof=False, zone=None):
        for z in range(z0, z1):
            for x in range(x0, x1):
                self.g[z][x] = '.'
        if roof:
            self.roofs.append((x0, z0, x1, z1))
        if zone:
            self.zones.append((x0, z0, x1, z1, zone))

    def wall(self, x0, z0, x1, z1, ch='#'):
        for z in range(z0, z1):
            for x in range(x0, x1):
                if 0 <= x < self.w and 0 <= z < self.h:
                    self.g[z][x] = ch

    def put(self, x, z, ch='c'):
        if 0 <= x < self.w and 0 <= z < self.h and self.g[z][x] == '.':
            self.g[z][x] = ch

    def block(self, x0, z0, x1, z1, ch):
        """Заполнить прямоугольник символом ch, только на полу."""
        for z in range(z0, z1):
            for x in range(x0, x1):
                self.put(x, z, ch)

    def pts(self, ch, *cells):
        for (x, z) in cells:
            self.put(x, z, ch)

    def ring(self, x0, z0, x1, z1, ch):
        """Рамка из символов (внутри остаётся пусто)."""
        for x in range(x0, x1):
            self.put(x, z0, ch)
            self.put(x, z1 - 1, ch)
        for z in range(z0, z1):
            self.put(x0, z, ch)
            self.put(x1 - 1, z, ch)

    def scatter(self, rect, n, chars, rng, wall_only=True, gap=1):
        """Случайные укрытия вдоль стен (чтобы не перекрывать проходы)."""
        x0, z0, x1, z1 = rect
        tries = 0
        placed = 0
        while placed < n and tries < n * 60:
            tries += 1
            x, z = rng.randrange(x0, x1), rng.randrange(z0, z1)
            if self.g[z][x] != '.':
                continue
            nb = [self.at(x + 1, z), self.at(x - 1, z), self.at(x, z + 1), self.at(x, z - 1)]
            if wall_only and '#' not in nb:
                continue
            # не лепим вплотную к другим укрытиям
            if any(self.at(x + dx, z + dz) not in '.#' for dx in range(-gap, gap + 1) for dz in range(-gap, gap + 1)
                   if (dx or dz)):
                continue
            self.g[z][x] = rng.choice(chars)
            placed += 1

    def at(self, x, z):
        if 0 <= x < self.w and 0 <= z < self.h:
            return self.g[z][x]
        return '#'

    def lines(self):
        return [''.join(r) for r in self.g]


# =====================================================================
#                            DUST II
# =====================================================================
def dust2():
    rng = random.Random(2)
    G = Grid(104, 96)
    R = G.room
    # --- спавны ---
    R(14, 78, 54, 94, zone="floor3")                        # T спавн
    R(38, 6, 66, 24, zone="floor3")                         # CT спавн
    # --- мид ---
    R(44, 24, 62, 38)                                       # CT-мид
    R(46, 38, 58, 78)                                       # улица мида
    G.wall(46, 40, 49, 44)                                  # двери мида (проём 6 м)
    G.wall(55, 40, 58, 44)
    # --- длинная A ---
    R(54, 82, 98, 94)                                       # outside long
    R(84, 36, 98, 84)                                       # Long A
    R(98, 46, 103, 60)                                      # pit
    G.wall(84, 66, 88, 70)                                  # длинные двери (проём 6 м)
    G.wall(94, 66, 98, 70)
    # --- сайт A ---
    R(68, 8, 100, 36, zone="floor2")
    R(58, 46, 76, 56, roof=True)                            # короткая A (от мида на восток)
    R(70, 36, 76, 46)                                       # катвок (на север к сайту A)
    R(64, 12, 72, 24, roof=True)                            # CT -> A
    # --- сайт B ---
    R(6, 8, 32, 36, zone="floor2")
    R(8, 36, 28, 46)                                        # выход туннелей
    R(30, 14, 40, 24, roof=True)                            # CT -> B
    R(28, 40, 46, 46, roof=True)                            # мид -> B (окно)
    # --- туннели ---
    R(12, 46, 20, 62, roof=True)                            # верхние туннели 1
    R(16, 58, 28, 68, roof=True)                            # изгиб
    R(12, 66, 22, 80, roof=True)                            # к T спавну
    R(28, 60, 46, 68, roof=True)                            # нижние туннели

    # перегородки (делят большие залы на части)
    G.wall(34, 78, 36, 83)                                  # T спавн: запад / восток
    G.wall(34, 89, 36, 94)
    G.wall(78, 10, 82, 14)                                  # сайт A: будка
    G.wall(14, 56, 16, 58)
    G.wall(100, 36, 103, 46)

    # ---------------- укрытия ----------------
    # A site
    G.block(83, 18, 86, 21, 'C')                            # default
    G.pts('c', (87, 21), (87, 22), (88, 22))
    G.block(86, 11, 88, 13, 'C')                            # ninja
    G.pts('c', (97, 10), (98, 10), (97, 11))                # goose
    G.block(71, 27, 75, 29, 'K')                            # car
    G.pts('b', (99, 20), (99, 21), (70, 10), (70, 11))
    G.pts('c', (76, 14), (77, 14), (92, 28), (93, 28), (80, 30))
    G.pts('l', (79, 24), (80, 24), (81, 24))
    # B site
    G.block(17, 19, 20, 22, 'C')                            # big box
    G.block(9, 11, 11, 13, 'C')                             # closet / back plat
    G.pts('c', (24, 12), (25, 12), (24, 13), (26, 28), (27, 28), (12, 30), (13, 30))
    G.block(8, 24, 14, 25, 'l')                             # платформа
    G.pts('b', (30, 10), (30, 11), (7, 20), (7, 21))
    G.pts('c', (22, 30), (22, 31))
    # long
    G.block(89, 49, 92, 52, 'K')                            # синий контейнер
    G.pts('c', (86, 58), (87, 58), (95, 62), (96, 62), (86, 44), (95, 40), (96, 40))
    G.pts('b', (85, 74), (85, 75), (96, 74), (96, 75))
    G.pts('c', (99, 48), (100, 48), (101, 57))
    G.pts('l', (89, 71), (90, 71), (91, 71), (92, 71))
    G.pts('C', (85, 52), (95, 56))
    # outside long
    G.pts('c', (60, 84), (61, 84), (62, 84), (70, 90), (71, 90), (80, 84), (81, 84), (90, 91), (91, 91))
    G.pts('b', (66, 91), (67, 91), (76, 83), (77, 83))
    # T spawn
    G.pts('c', (16, 80), (17, 80), (16, 81), (40, 80), (41, 80), (50, 90), (51, 90), (20, 92), (21, 92))
    G.pts('b', (44, 92), (45, 92), (35, 79), (36, 79))
    G.block(30, 82, 32, 84, 'C')
    # mid
    G.block(51, 58, 53, 60, 'C')                            # xbox
    G.pts('b', (47, 50), (47, 51), (56, 66), (56, 67), (47, 70), (56, 74))
    G.pts('c', (47, 60), (47, 61), (56, 52), (56, 53), (47, 44))
    G.pts('l', (50, 68), (51, 68), (52, 68), (53, 68))
    # кэтвок
    G.pts('c', (60, 47), (61, 47), (70, 54), (71, 54), (70, 40), (75, 43))
    G.pts('l', (64, 51), (65, 51), (66, 51))
    G.pts('b', (59, 54), (74, 47), (75, 38))
    # CT
    G.pts('c', (42, 8), (43, 8), (60, 8), (61, 8), (42, 20), (61, 20))
    G.pts('b', (40, 22), (63, 22))
    G.block(50, 16, 54, 17, 'l')
    G.pts('c', (46, 28), (47, 28), (58, 28), (59, 28))
    # туннели
    G.pts('b', (13, 50), (13, 51), (18, 55), (17, 60), (26, 66), (14, 70), (20, 76))
    G.pts('c', (14, 64), (15, 64), (24, 60), (25, 60))
    G.pts('c', (31, 62), (32, 62), (40, 66), (41, 66), (36, 61))
    G.pts('b', (30, 66), (44, 61))
    G.pts('c', (31, 40), (32, 40), (38, 44), (39, 44), (43, 40))
    # выход туннелей
    G.pts('c', (10, 38), (11, 38), (24, 42), (25, 42), (14, 44))
    G.pts('b', (9, 42), (26, 38))
    # CT -> A/B
    G.pts('c', (33, 16), (34, 16), (36, 22), (66, 14), (67, 14), (69, 22))

    wp = {
        "T_SPAWN": (30, 86), "T_MIDEXIT": (50, 80), "T_TUNEXIT": (18, 82), "T_LONGEXIT": (58, 87),
        "OUT_LONG1": (72, 87), "OUT_LONG2": (86, 87), "LONG_S": (91, 76), "LONG_DOORS": (91, 68),
        "LONG_MID": (91, 58), "LONG_CORNER": (90, 44), "LONG_TOP": (90, 38), "A_RAMP": (88, 33),
        "A_SITE": (84, 24), "A_SITE2": (92, 16), "A_GOOSE": (94, 14), "A_SHORT": (72, 31),
        "SHORT_ENTRY": (60, 50), "SHORT_MID": (68, 50), "CATWALK": (73, 42), "SHORT_TOP": (73, 37), "MID_BOT": (52, 75), "MID_LOW": (52, 66),
        "MID_XBOX": (52, 55), "MID_MID": (52, 48), "MID_DOORS": (52, 42), "MID_TOP": (52, 35),
        "CT_SPAWN": (52, 14), "CT_MID": (52, 30), "CT_A": (68, 18), "CT_B": (34, 20),
        "B_SITE": (18, 25), "B_SITE2": (12, 16), "B_SITE3": (26, 16), "B_EXIT": (16, 41),
        "B_WIN": (34, 42), "B_WIN_MID": (42, 42), "TUN1": (15, 52), "TUN2": (22, 62),
        "TUN3": (16, 73), "LOW_TUN": (38, 64), "LOW_TUN2": (30, 64),
    }
    routes = {
        "A": ["T_LONGEXIT", "OUT_LONG1", "OUT_LONG2", "LONG_S", "LONG_DOORS", "LONG_MID", "LONG_CORNER", "A_RAMP",
              "A_SITE", "A_SITE2"],
        "B": ["T_TUNEXIT", "TUN3", "TUN2", "TUN1", "B_EXIT", "B_SITE", "B_SITE2"],
        "M": ["T_MIDEXIT", "MID_BOT", "MID_LOW", "MID_XBOX", "SHORT_ENTRY", "SHORT_MID", "CATWALK", "SHORT_TOP",
              "A_SHORT", "A_SITE", "A_SITE2"],
        "L": ["T_MIDEXIT", "MID_BOT", "MID_LOW", "LOW_TUN", "LOW_TUN2", "TUN2", "TUN1", "B_EXIT", "B_SITE", "B_SITE2"],
        "W": ["T_MIDEXIT", "MID_BOT", "MID_XBOX", "MID_MID", "B_WIN_MID", "B_WIN", "B_EXIT", "B_SITE", "B_SITE2"],
    }
    plans = [["A", "A", "A", "M", "L"], ["B", "B", "W", "M", "A"], ["M", "M", "A", "B", "L"],
             ["A", "A", "B", "B", "M"], ["W", "L", "B", "B", "A"], ["A", "M", "M", "A", "A"]]
    ct_roles = [("A_SITE", "LONG_CORNER"), ("B_SITE", "B_EXIT"), ("MID_TOP", "MID_MID"), ("CT_A", "A_SHORT"),
                ("B_SITE2", "B_WIN")]
    return dict(name="Dust II", theme="dust", roof_all=False, grid=G.lines(), roofs=G.roofs, zones=G.zones, wp=wp,
                routes=routes, plans=plans, ct_roles=ct_roles,
                sites=[("A", "A_SITE", 10.0), ("B", "B_SITE", 9.0)],
                ct_pos=[(46.5, 9.5), (50.5, 9.5), (54.5, 9.5), (48.5, 13.5), (52.5, 13.5)],
                t_pos=[(24.5, 88.5), (28.5, 88.5), (32.5, 88.5), (26.5, 84.5), (30.5, 86.5)])


# =====================================================================
#                         ПРОВЕРКА КАРТ
# =====================================================================
SOLID = set('#cCKlb')


def wide_free(lines, x, z):
    """Клетка и все 8 соседей свободны (проход шириной >= 3)."""
    h, w = len(lines), len(lines[0])
    for dz in (-1, 0, 1):
        for dx in (-1, 0, 1):
            xx, zz = x + dx, z + dz
            if not (0 <= xx < w and 0 <= zz < h) or lines[zz][xx] in SOLID:
                return False
    return True


def flood(lines, start, wide=True):
    h, w = len(lines), len(lines[0])
    ok = (lambda x, z: wide_free(lines, x, z)) if wide else (lambda x, z: lines[z][x] not in SOLID)
    seen = {start}
    st = [start]
    while st:
        x, z = st.pop()
        for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nx, nz = x + dx, z + dz
            if 0 <= nx < w and 0 <= nz < h and (nx, nz) not in seen and ok(nx, nz):
                seen.add((nx, nz))
                st.append((nx, nz))
    return seen


def check(d, verbose=True):
    L, wp = d["grid"], d["wp"]
    problems = []
    # 1) вейпоинты стоят на полу с запасом
    for n, (x, z) in wp.items():
        if L[z][x] in SOLID:
            problems.append(f"вейпоинт {n} {x,z} в стене/укрытии ({L[z][x]})")
        elif not wide_free(L, x, z):
            problems.append(f"вейпоинт {n} {x,z} тесно (рядом укрытие/стена)")
    # 2) всё достижимо по широким проходам
    start = wp["CT_SPAWN"]
    reach = flood(L, start, wide=True)
    for n, (x, z) in wp.items():
        if (x, z) not in reach and wide_free(L, x, z):
            problems.append(f"вейпоинт {n} {x,z} недостижим по широкому проходу")
    # 3) каждая пара соседних точек маршрута связана
    for rn, route in d["routes"].items():
        for a, b in zip(route, route[1:]):
            r = flood(L, wp[a], wide=True)
            if wp[b] not in r:
                problems.append(f"маршрут {rn}: {a}->{b} не связаны")
    # 4) спавны
    reach_loose = flood(L, start, wide=False)
    for key in ("ct_pos", "t_pos"):
        for (x, z) in d[key]:
            if L[int(z)][int(x)] in SOLID or (int(x), int(z)) not in reach_loose:
                problems.append(f"спавн {key} {x,z} недоступен")
    # 5) роли CT
    for hold, watch in d["ct_roles"]:
        if hold not in wp or watch not in wp:
            problems.append(f"роль CT {hold}/{watch}: нет вейпоинта")
    # 6) планы
    for pl in d["plans"]:
        for r in pl:
            if r not in d["routes"]:
                problems.append(f"план: нет маршрута {r}")
    # 7) сайты
    for lab, wn, r in d["sites"]:
        cx, cz = wp[wn]
        free = sum(1 for zz in range(len(L)) for xx in range(len(L[0]))
                   if L[zz][xx] == '.' and (xx - cx - .5) ** 2 + (zz - cz - .5) ** 2 < r * r)
        if free < 60:
            problems.append(f"сайт {lab}: мало свободных клеток ({free})")
    free_total = sum(row.count('.') for row in L)
    if verbose:
        print(f"{d['name']}: {len(L[0])}x{len(L)}, свободных клеток {free_total}, проблем {len(problems)}")
        for p in problems:
            print("  -", p)
    return problems


# =====================================================================
#                      OASIS (городской двор, 3 линии + мид)
# =====================================================================
def oasis():
    G = Grid(100, 100)
    R = G.room
    # спавны
    R(38, 6, 64, 22, zone="floor3")                         # CT
    R(10, 76, 44, 94, zone="floor3")                        # T
    # сайты
    R(72, 22, 98, 50, zone="floor2")                        # A
    R(4, 22, 28, 48, zone="floor2")                         # B
    # CT -> сайты
    R(18, 10, 40, 20, roof=True)
    R(16, 20, 28, 22)
    R(62, 10, 82, 20, roof=True)
    R(76, 20, 84, 22)
    # коннектор CT -> площадь
    R(46, 22, 56, 40)
    # центральная площадь
    R(28, 40, 72, 72)
    R(30, 72, 42, 76)                                       # T -> площадь
    # западная линия (апартаменты)
    R(10, 46, 24, 76)
    R(24, 54, 30, 62, roof=True)                            # западный подземный проход
    # восточная линия (рампа)
    R(44, 80, 92, 94)
    R(78, 50, 92, 80)
    R(70, 56, 78, 64, roof=True)                            # восточный подземный проход
    # короткие проходы к сайтам
    R(26, 34, 38, 44)                                       # short B
    R(62, 34, 74, 44)                                       # short A
    # центральный дом на площади
    G.wall(42, 50, 58, 62)
    R(44, 52, 56, 60, roof=True)
    R(47, 50, 53, 52)
    R(47, 60, 53, 62)
    R(42, 53, 44, 59)
    R(56, 53, 58, 59)
    # перегородка в апартаментах
    G.wall(16, 52, 18, 72)
    R(16, 60, 18, 66)
    # дополнительные стены
    G.wall(34, 80, 38, 94)                                  # T спавн: делит запад/восток
    R(34, 84, 38, 90)
    G.wall(66, 12, 70, 16)
    G.wall(92, 22, 98, 24)

    # ----- укрытия -----
    # площадь
    G.block(34, 44, 36, 46, 'C'); G.block(64, 44, 66, 46, 'C')
    G.block(34, 66, 36, 68, 'C'); G.block(64, 66, 66, 68, 'C')
    G.pts('l', (38, 56), (38, 57), (38, 58), (62, 56), (62, 57), (62, 58))
    G.pts('c', (31, 48), (31, 49), (68, 48), (68, 49), (31, 64), (68, 64), (68, 65))
    G.pts('b', (40, 44), (60, 44), (40, 68), (60, 68), (44, 46), (56, 46), (44, 66), (56, 66))
    G.pts('l', (50, 44), (51, 44), (49, 68), (50, 68), (51, 68))
    # дом внутри
    G.pts('l', (46, 55), (47, 55), (48, 55), (52, 57), (53, 57), (54, 57))
    G.pts('c', (45, 53), (54, 53), (45, 58), (54, 58))
    # апартаменты
    G.pts('c', (11, 70), (12, 70), (22, 66), (22, 67), (11, 56), (21, 56), (14, 50), (21, 48))
    G.pts('b', (11, 62), (22, 60), (20, 72), (21, 74))
    # подземные проходы
    G.pts('c', (26, 55), (27, 61), (73, 57), (74, 63))
    G.pts('b', (25, 61), (76, 57))
    # B сайт
    G.block(12, 30, 15, 33, 'C')                            # скамья/фургон
    G.block(20, 36, 22, 38, 'C')
    G.pts('c', (8, 26), (9, 26), (8, 27), (24, 26), (25, 26), (6, 42), (7, 42), (24, 44), (25, 44))
    G.pts('l', (10, 38), (11, 38), (12, 38), (16, 26), (17, 26), (18, 26))
    G.pts('b', (5, 30), (5, 31), (26, 32))
    # A сайт
    G.block(82, 32, 85, 35, 'C')                            # тетрис
    G.block(88, 28, 91, 30, 'C')
    G.block(80, 40, 82, 42, 'C')
    G.pts('c', (76, 26), (77, 26), (94, 26), (95, 26), (94, 46), (95, 46), (76, 46), (74, 38))
    G.pts('l', (86, 40), (87, 40), (88, 40), (84, 26), (85, 26), (86, 26))
    G.pts('b', (96, 32), (96, 33), (73, 30))
    # восточная линия
    G.block(84, 62, 87, 65, 'K')                            # фургон
    G.pts('c', (80, 54), (81, 54), (90, 58), (90, 59), (80, 72), (90, 74), (91, 74))
    G.pts('b', (79, 66), (91, 66), (80, 78), (90, 78))
    G.pts('c', (50, 82), (51, 82), (60, 91), (61, 91), (72, 82), (73, 82), (84, 91), (88, 82))
    G.pts('b', (46, 92), (56, 82), (68, 92), (80, 92))
    # T спавн
    G.pts('c', (12, 78), (13, 78), (12, 79), (24, 92), (25, 92), (40, 78), (41, 78), (40, 92), (28, 78))
    G.pts('b', (15, 92), (30, 92), (42, 92), (36, 78))
    G.block(22, 84, 24, 86, 'C')
    # CT
    G.pts('c', (42, 8), (43, 8), (60, 8), (61, 8), (42, 20), (61, 20), (51, 16), (52, 16))
    G.pts('b', (40, 12), (62, 12), (48, 30), (54, 34), (48, 26))
    G.pts('c', (20, 12), (21, 12), (36, 17), (66, 18), (78, 12), (79, 12))
    G.pts('l', (20, 17), (21, 17), (22, 17), (74, 17), (75, 17))
    # короткие проходы
    G.pts('c', (28, 36), (29, 36), (36, 42), (64, 36), (65, 36), (72, 42))
    G.pts('b', (27, 42), (37, 36), (66, 42), (73, 36))

    wp = {
        "T_SPAWN": (26, 86), "T_PLAZA": (36, 74), "T_WEST": (16, 80), "T_EAST": (50, 86),
        "WL_BOT": (13, 72), "WL_MID": (13, 62), "WL_TOP": (13, 52), "B_FRONT": (15, 45),
        "B_SITE": (14, 36), "B_SITE2": (22, 28), "B_BACK": (8, 30),
        "UW_W": (27, 58), "PLAZA_S": (38, 70), "PLAZA_C": (36, 56), "PLAZA_N": (38, 47),
        "PLAZA_E": (66, 56), "PLAZA_NE": (62, 47), "PLAZA_SE": (62, 69),
        "BSHORT": (32, 38), "ASHORT": (68, 38), "CONN_S": (51, 38), "CONN_N": (51, 26),
        "CT_SPAWN": (51, 12), "CT_B": (28, 14), "CT_A": (72, 15),
        "EL_BOT": (60, 87), "EL_BOT2": (84, 87), "EL_MID": (84, 70), "EL_TOP": (84, 55), "A_FRONT": (84, 46),
        "A_SITE": (86, 36), "A_SITE2": (92, 28), "A_BACK": (92, 42), "UW_E": (74, 60),
        "HOUSE": (50, 56), "HOUSE_N": (50, 51),
    }
    routes = {
        "A": ["T_EAST", "EL_BOT", "EL_BOT2", "EL_MID", "EL_TOP", "A_FRONT", "A_SITE", "A_SITE2"],
        "B": ["T_WEST", "WL_BOT", "WL_MID", "WL_TOP", "B_FRONT", "B_SITE", "B_SITE2"],
        "M": ["T_PLAZA", "PLAZA_S", "PLAZA_SE", "PLAZA_E", "PLAZA_NE", "ASHORT", "A_SITE", "A_SITE2"],
        "H": ["T_PLAZA", "PLAZA_S", "PLAZA_C", "PLAZA_N", "BSHORT", "B_SITE", "B_SITE2"],
        "U": ["T_PLAZA", "PLAZA_S", "PLAZA_C", "UW_W", "WL_MID", "WL_TOP", "B_FRONT", "B_SITE", "B_SITE2"],
        "V": ["T_PLAZA", "PLAZA_S", "PLAZA_SE", "UW_E", "EL_MID", "EL_TOP", "A_FRONT", "A_SITE", "A_SITE2"],
    }
    plans = [["A", "A", "M", "H", "B"], ["B", "B", "H", "M", "U"], ["M", "V", "A", "H", "U"],
             ["A", "V", "B", "U", "M"], ["H", "H", "U", "B", "A"], ["V", "M", "A", "A", "B"]]
    ct_roles = [("A_SITE", "EL_TOP"), ("B_SITE", "WL_TOP"), ("CONN_N", "PLAZA_N"), ("CT_A", "ASHORT"),
                ("CT_B", "BSHORT")]
    return dict(name="Oasis", theme="oasis", roof_all=False, grid=G.lines(), roofs=G.roofs, zones=G.zones, wp=wp,
                routes=routes, plans=plans, ct_roles=ct_roles,
                sites=[("A", "A_SITE", 10.0), ("B", "B_SITE", 9.5)],
                ct_pos=[(44.5, 10.5), (48.5, 10.5), (52.5, 10.5), (56.5, 10.5), (50.5, 14.5)],
                t_pos=[(20.5, 88.5), (24.5, 90.5), (28.5, 88.5), (22.5, 82.5), (30.5, 82.5)])



# =====================================================================
#                      OFFICE (офисный этаж с потолком)
# =====================================================================
def office():
    G = Grid(88, 84)
    R = G.room
    R(26, 66, 62, 80, roof=True, zone="floor3")             # T (парковка)
    R(30, 4, 58, 18, roof=True, zone="floor3")              # CT (приёмная)
    R(34, 18, 54, 66, roof=True)                            # атриум
    R(4, 22, 30, 52, roof=True, zone="floor2")              # левое крыло (A)
    R(58, 22, 84, 52, roof=True, zone="floor2")             # правое крыло (B)
    # коридоры от T
    R(6, 52, 22, 72, roof=True)
    R(22, 66, 28, 74, roof=True)
    R(66, 52, 82, 72, roof=True)
    R(60, 66, 66, 74, roof=True)
    # коридоры от CT
    R(8, 10, 32, 18, roof=True)
    R(8, 18, 24, 22, roof=True)
    R(56, 10, 80, 18, roof=True)
    R(62, 18, 80, 22, roof=True)
    # проёмы из атриума в крылья (шириной 6)
    R(30, 28, 34, 34, roof=True)
    R(30, 42, 34, 48, roof=True)
    R(54, 28, 58, 34, roof=True)
    R(54, 42, 58, 48, roof=True)
    # колонны атриума (2x2 стены)
    for (x, z) in ((38, 26), (49, 26), (38, 38), (49, 38), (38, 50), (49, 50), (38, 58), (49, 58)):
        G.wall(x, z, x + 2, z + 2)
    # переговорные: стены с проёмами внутри крыльев
    G.wall(4, 36, 12, 38)                                   # стенка переговорной
    G.wall(18, 22, 20, 28)                                  # перегородка левого крыла
    G.wall(68, 22, 70, 28)
    G.wall(72, 44, 84, 46)
    G.room(76, 44, 82, 46)                                  # дверь в переговорную справа
    G.wall(4, 44, 14, 46)
    G.room(7, 44, 13, 46)
    # кубиклы: низкие стенки рядами
    for zrow in (26, 32, 40, 47):
        for x0 in (20, 25):
            for x in range(x0, x0 + 4):
                G.put(x, zrow, 'l')
    for zrow in (26, 32, 40, 47):
        for x0 in (60, 65):
            for x in range(x0, x0 + 4):
                G.put(x, zrow, 'l')
    # столы и растения
    G.pts('c', (6, 24), (7, 24), (6, 30), (9, 30), (14, 50), (15, 50), (25, 50), (26, 50), (27, 24), (28, 30))
    G.pts('c', (82, 24), (81, 24), (80, 30), (74, 50), (75, 50), (60, 50), (61, 50), (66, 24), (72, 30), (82, 34))
    G.pts('b', (5, 40), (5, 41), (28, 40), (28, 41), (83, 40), (83, 41), (59, 40), (59, 41))
    # ресепшн в атриуме
    G.block(42, 30, 46, 31, 'l'); G.pts('c', (41, 30), (46, 30))
    G.block(42, 54, 46, 55, 'l')
    G.pts('b', (35, 22), (52, 22), (35, 62), (52, 62), (35, 44), (52, 44))
    G.pts('c', (44, 44), (45, 44), (41, 47), (47, 47))
    # коридоры и парковка
    G.pts('c', (8, 56), (9, 56), (19, 60), (8, 66), (19, 68), (14, 54))
    G.pts('c', (68, 56), (69, 56), (79, 60), (68, 66), (79, 68), (74, 54))
    G.pts('b', (7, 62), (20, 56), (68, 62), (80, 56))
    G.pts('c', (28, 68), (29, 68), (58, 68), (59, 68), (30, 78), (31, 78), (56, 78), (57, 78))
    G.block(36, 70, 40, 72, 'C'); G.block(48, 70, 52, 72, 'C')
    G.pts('b', (27, 74), (60, 74), (44, 78))
    # CT
    G.pts('c', (32, 6), (33, 6), (54, 6), (55, 6), (44, 12), (45, 12))
    G.pts('b', (31, 16), (56, 16))
    G.pts('c', (12, 12), (13, 12), (20, 16), (76, 12), (77, 12), (68, 16))
    G.pts('l', (14, 20), (15, 20), (16, 20), (70, 20), (71, 20), (72, 20))

    wp = {
        "T_SPAWN": (44, 74), "T_LEFT": (24, 70), "T_RIGHT": (64, 70), "T_MID": (44, 66),
        "LC_BOT": (12, 68), "LC_MID": (12, 60), "LC_TOP": (12, 53),
        "A_FRONT": (14, 48), "A_SITE": (14, 33), "A_SITE2": (9, 26),
        "RC_BOT": (74, 68), "RC_MID": (74, 60), "RC_TOP": (77, 53),
        "B_FRONT": (72, 48), "B_SITE": (73, 33), "B_SITE2": (79, 26),
        "ATR_BOT": (44, 62), "ATR_MID": (44, 46), "ATR_TOP": (44, 24), "ATR_C": (44, 36),
        "A_DOOR": (31, 31), "A_DOOR2": (31, 45), "B_DOOR": (56, 31), "B_DOOR2": (56, 45),
        "CT_SPAWN": (44, 10), "CT_LEFT": (16, 14), "CT_RIGHT": (72, 14),
        "A_NORTH": (12, 24), "B_NORTH": (76, 24),
    }
    routes = {
        "A": ["T_LEFT", "LC_BOT", "LC_MID", "LC_TOP", "A_FRONT", "A_SITE", "A_SITE2"],
        "B": ["T_RIGHT", "RC_BOT", "RC_MID", "RC_TOP", "B_FRONT", "B_SITE", "B_SITE2"],
        "M": ["T_MID", "ATR_BOT", "ATR_MID", "A_DOOR2", "A_SITE", "A_SITE2"],
        "N": ["T_MID", "ATR_BOT", "ATR_MID", "B_DOOR2", "B_SITE", "B_SITE2"],
        "X": ["T_MID", "ATR_BOT", "ATR_C", "A_DOOR", "A_SITE", "A_SITE2"],
        "Y": ["T_MID", "ATR_BOT", "ATR_C", "B_DOOR", "B_SITE", "B_SITE2"],
    }
    plans = [["A", "A", "M", "X", "B"], ["B", "B", "N", "Y", "A"], ["M", "N", "A", "B", "X"],
             ["A", "B", "Y", "M", "N"], ["X", "Y", "A", "B", "M"]]
    ct_roles = [("A_SITE", "A_DOOR"), ("B_SITE", "B_DOOR"), ("ATR_TOP", "ATR_MID"), ("CT_LEFT", "A_FRONT"),
                ("CT_RIGHT", "B_FRONT")]
    return dict(name="Office", theme="office", roof_all=True, grid=G.lines(), roofs=G.roofs, zones=G.zones, wp=wp,
                routes=routes, plans=plans, ct_roles=ct_roles,
                sites=[("A", "A_SITE", 9.0), ("B", "B_SITE", 9.0)],
                ct_pos=[(36.5, 8.5), (40.5, 8.5), (44.5, 8.5), (48.5, 8.5), (52.5, 8.5)],
                t_pos=[(32.5, 74.5), (38.5, 76.5), (44.5, 76.5), (50.5, 76.5), (56.5, 74.5)])


# =====================================================================
#                      FACTORY (двор с контейнерами + 2 цеха)
# =====================================================================
def factory():
    G = Grid(112, 80)
    R = G.room
    R(4, 26, 26, 54, zone="floor3")                         # T
    R(86, 26, 108, 54, zone="floor3")                       # CT
    R(26, 28, 86, 52)                                       # двор
    R(40, 6, 72, 26, roof=True, zone="floor2")              # цех A (север)
    R(40, 54, 72, 74, roof=True, zone="floor2")             # цех B (юг)
    # ворота в цеха (6 м)
    R(44, 26, 50, 28, roof=True); R(62, 26, 68, 28, roof=True)
    R(44, 52, 50, 54, roof=True); R(62, 52, 68, 54, roof=True)
    # боковые линии
    R(8, 14, 20, 26); R(8, 8, 40, 18, roof=True)
    R(8, 54, 20, 66); R(8, 62, 40, 72, roof=True)
    R(92, 14, 104, 26); R(72, 8, 104, 18, roof=True)
    R(92, 54, 104, 66); R(72, 62, 104, 72, roof=True)

    # контейнеры во дворе
    for x in (32, 42, 52, 62, 72):
        G.block(x, 31, x + 3, 33, 'K')
    for x in (37, 47, 57, 67, 77):
        G.block(x, 47, x + 3, 49, 'K')
    G.block(36, 38, 39, 40, 'K'); G.block(46, 40, 49, 42, 'K')
    G.block(63, 38, 66, 40, 'K'); G.block(73, 40, 76, 42, 'K')
    G.wall(55, 38, 57, 40)                                  # опора крана
    G.pts('l', (53, 41), (54, 41), (55, 41), (56, 41), (57, 41), (58, 41))
    G.pts('b', (30, 36), (30, 37), (82, 42), (82, 43), (52, 36), (60, 44), (44, 36), (68, 44))
    G.pts('c', (28, 30), (29, 30), (28, 50), (29, 50), (83, 30), (84, 30), (83, 50), (84, 50), (50, 45), (51, 45),
          (58, 35), (59, 35))
    # цех A: стеллажи
    for x in (46, 56, 66):
        G.block(x, 9, x + 1, 15, 'C')
    G.block(48, 20, 52, 21, 'C'); G.block(60, 20, 64, 21, 'C')
    G.wall(44, 12, 46, 14); G.wall(68, 12, 70, 14)
    G.pts('c', (42, 7), (43, 7), (70, 7), (71, 7), (42, 24), (71, 24), (54, 7), (55, 7), (62, 24))
    G.pts('b', (52, 12), (60, 12), (43, 18), (70, 18))
    G.pts('l', (50, 16), (51, 16), (52, 16), (60, 16), (61, 16), (62, 16))
    # цех B: стеллажи
    for x in (46, 56, 66):
        G.block(x, 59, x + 1, 65, 'C')
    G.block(48, 54 + 2, 52, 57, 'C'); G.block(60, 56, 64, 57, 'C')
    G.wall(44, 60, 46, 62); G.wall(68, 60, 70, 62)
    G.pts('c', (42, 72), (43, 72), (70, 72), (71, 72), (42, 56), (71, 56), (54, 72), (55, 72), (62, 70))
    G.pts('b', (52, 62), (60, 62), (43, 68), (70, 68))
    G.pts('l', (50, 68), (51, 68), (52, 68), (60, 68), (61, 68), (62, 68))
    # линии
    G.pts('c', (12, 10), (13, 10), (24, 16), (25, 16), (34, 10), (35, 10), (16, 20), (17, 22))
    G.pts('c', (12, 70), (13, 70), (24, 64), (25, 64), (34, 70), (35, 70), (16, 60), (17, 58))
    G.pts('c', (100, 10), (99, 10), (88, 16), (87, 16), (78, 10), (77, 10), (96, 20), (95, 22))
    G.pts('c', (100, 70), (99, 70), (88, 64), (87, 64), (78, 70), (77, 70), (96, 60), (95, 58))
    G.pts('b', (10, 16), (18, 24), (10, 68), (18, 56), (102, 16), (94, 24), (102, 68), (94, 56))
    # спавны
    G.pts('c', (6, 28), (7, 28), (6, 52), (7, 52), (24, 30), (24, 50), (14, 28), (14, 52))
    G.pts('b', (5, 40), (5, 41), (22, 44))
    G.block(10, 36, 12, 38, 'C'); G.block(10, 42, 12, 44, 'C')
    G.pts('c', (105, 28), (104, 28), (105, 52), (104, 52), (88, 30), (88, 50), (98, 28), (98, 52))
    G.pts('b', (106, 40), (106, 41), (89, 44))
    G.block(98, 36, 100, 38, 'C'); G.block(98, 42, 100, 44, 'C')

    wp = {
        "T_SPAWN": (16, 40), "T_YARD": (28, 40), "T_N": (14, 22), "T_S": (14, 58),
        "NW_C": (14, 16), "NW_E1": (26, 12), "NW_E2": (36, 12), "A_WEST": (44, 15),
        "SW_C": (14, 64), "SW_E1": (26, 67), "SW_E2": (36, 67), "B_WEST": (44, 64),
        "A_SITE": (56, 17), "A_SITE2": (64, 12), "A_SOUTH": (56, 23),
        "B_SITE": (54, 63), "B_SITE2": (64, 68), "B_NORTH": (56, 57),
        "A_DOORW": (47, 26), "A_DOORE": (65, 26), "B_DOORW": (47, 53), "B_DOORE": (65, 53),
        "YARD_W": (30, 40), "YARD_NW": (31, 29), "YARD_SW": (31, 50), "YARD_C": (51, 40),
        "YARD_N": (50, 29), "YARD_S": (50, 50), "YARD_NE": (81, 29), "YARD_SE": (81, 50), "YARD_E": (82, 40),
        "YARD_N2": (70, 29), "YARD_S2": (70, 50),
        "CT_SPAWN": (98, 40), "CT_YARD": (84, 40), "CT_N": (98, 22), "CT_S": (98, 58),
        "NE_C": (98, 16), "NE_E1": (86, 12), "NE_E2": (76, 12), "A_EAST": (68, 15),
        "SE_C": (98, 64), "SE_E1": (86, 67), "SE_E2": (76, 67), "B_EAST": (68, 64),
    }
    routes = {
        "N": ["T_N", "NW_C", "NW_E1", "NW_E2", "A_WEST", "A_SITE", "A_SITE2"],
        "S": ["T_S", "SW_C", "SW_E1", "SW_E2", "B_WEST", "B_SITE", "B_SITE2"],
        "Y": ["T_YARD", "YARD_NW", "YARD_N", "A_DOORW", "A_SOUTH", "A_SITE", "A_SITE2"],
        "Z": ["T_YARD", "YARD_SW", "YARD_S", "B_DOORW", "B_NORTH", "B_SITE", "B_SITE2"],
        "C": ["T_YARD", "YARD_NW", "YARD_N", "YARD_N2", "A_DOORE", "A_SOUTH", "A_SITE", "A_SITE2"],
        "D": ["T_YARD", "YARD_SW", "YARD_S", "YARD_S2", "B_DOORE", "B_NORTH", "B_SITE", "B_SITE2"],
    }
    plans = [["N", "N", "Y", "C", "S"], ["S", "S", "Z", "D", "N"], ["Y", "Z", "C", "D", "N"],
             ["N", "Y", "S", "Z", "C"], ["C", "D", "Y", "Z", "N"], ["N", "S", "C", "D", "Y"]]
    ct_roles = [("A_SITE", "A_DOORW"), ("B_SITE", "B_DOORW"), ("YARD_E", "YARD_C"), ("A_EAST", "A_DOORE"),
                ("B_EAST", "B_DOORE")]
    return dict(name="Factory", theme="factory", roof_all=False, grid=G.lines(), roofs=G.roofs, zones=G.zones, wp=wp,
                routes=routes, plans=plans, ct_roles=ct_roles,
                sites=[("A", "A_SITE", 10.0), ("B", "B_SITE", 10.0)],
                ct_pos=[(96.5, 34.5), (96.5, 38.5), (96.5, 42.5), (96.5, 46.5), (92.5, 40.5)],
                t_pos=[(16.5, 34.5), (16.5, 38.5), (16.5, 42.5), (16.5, 46.5), (20.5, 40.5)])


# =====================================================================
#                 АКТИВНАЯ КАРТА, СТОЛКНОВЕНИЯ, НАВИГАЦИЯ
# =====================================================================
MAPS = [dust2(), oasis(), office(), factory()]

SOLIDS = "#cCKlb"                 # непроходимые клетки
TALL = "#CK"                      # закрывают обзор
HEIGHTS = {"#": WALL_H, "c": CRATE_H, "C": 2.5, "K": 2.7, "l": 1.1, "b": 0.95}

# --- активная карта (глобальное состояние) ---
MW = MH = 0
MAP = []
CUR = MAPS[0]
PLANS = []
WP, ROUTES, CT_ROLES, CT_POS, T_POS, SITES, THEME, SPAWNS = {}, {}, [], [], [], [], {}, []
RADAR_C = 2.0


def load_map(i):
    global MW, MH, MAP, CUR, PLANS, WP, ROUTES, CT_ROLES, CT_POS, T_POS, SITES, THEME, SPAWNS, RADAR_C
    d = MAPS[i]
    CUR = d
    MAP = d["grid"]
    MH, MW = len(MAP), len(MAP[0])
    WP, ROUTES, PLANS = d["wp"], d["routes"], d["plans"]
    CT_ROLES, CT_POS, T_POS, THEME = d["ct_roles"], d["ct_pos"], d["t_pos"], THEMES[d["theme"]]
    SITES = [(lab, WP[w], r) for (lab, w, r) in d["sites"]]
    RADAR_C = min(4.0, 210.0 / max(MW, MH))
    build_nav()
    SPAWNS = [(x + 0.5, z + 0.5) for (x, z) in WP.values() if wide_free(MAP, x, z)] + list(CT_POS) + list(T_POS)


def cell_char(x, z):
    if x < 0 or z < 0:
        return "#"
    xi, zi = int(x), int(z)
    if xi >= MW or zi >= MH:
        return "#"
    return MAP[zi][xi]


def solid(x, z):
    return cell_char(x, z) in SOLIDS


def is_tall(x, z):
    return cell_char(x, z) in TALL


def height_at(x, z):
    return HEIGHTS.get(cell_char(x, z), 0.0)


def can_stand(x, z, r=0.28):
    return not (solid(x - r, z - r) or solid(x + r, z - r) or solid(x - r, z + r) or solid(x + r, z + r))


def los(x0, z0, x1, z1):
    """Прямая видимость по сетке (точный обход клеток)."""
    xi, zi, xe, ze = int(x0), int(z0), int(x1), int(z1)
    if xi == xe and zi == ze:
        return True
    dx, dz = x1 - x0, z1 - z0
    INFT = 1e18
    if dx > 0:
        sx, tdx, nx = 1, 1.0 / dx, (xi + 1 - x0) / dx
    elif dx < 0:
        sx, tdx, nx = -1, -1.0 / dx, (x0 - xi) / -dx
    else:
        sx, tdx, nx = 0, INFT, INFT
    if dz > 0:
        sz, tdz, nz = 1, 1.0 / dz, (zi + 1 - z0) / dz
    elif dz < 0:
        sz, tdz, nz = -1, -1.0 / dz, (z0 - zi) / -dz
    else:
        sz, tdz, nz = 0, INFT, INFT
    for _ in range(abs(xe - xi) + abs(ze - zi) + 2):
        if nx < nz:
            xi += sx
            nx += tdx
        else:
            zi += sz
            nz += tdz
        if xi < 0 or zi < 0 or xi >= MW or zi >= MH or MAP[zi][xi] in TALL:
            return False
        if xi == xe and zi == ze:
            return True
    return True


def can_clear(x0, z0, x1, z1, r=0.3):
    d = math.hypot(x1 - x0, z1 - z0)
    n = max(1, int(d / 0.3))
    for i in range(1, n + 1):
        t = i / n
        if not can_stand(x0 + (x1 - x0) * t, z0 + (z1 - z0) * t, r):
            return False
    return True


def site_at(x, z):
    for i, (lab, (cx, cz), r) in enumerate(SITES):
        if math.hypot(x - cx - 0.5, z - cz - 0.5) < r:
            return i
    return None


# ---------------- навигация (поля расстояний по плоским массивам) ----------------
INF = 1e9
DIRS = [(1, 0, 1.0), (-1, 0, 1.0), (0, 1, 1.0), (0, -1, 1.0),
        (1, 1, 1.414), (1, -1, 1.414), (-1, 1, 1.414), (-1, -1, 1.414)]
_FIELDS = {}
_ADJ = []


def free_cell(x, z):
    return 0 <= x < MW and 0 <= z < MH and MAP[z][x] not in SOLIDS


def build_nav():
    """Список соседей для каждой клетки. Клетки у стен/укрытий чуть 'дороже' - боты держатся от них подальше."""
    global _ADJ
    _FIELDS.clear()
    fr = [[MAP[z][x] not in SOLIDS for x in range(MW)] for z in range(MH)]

    def pen(x, z):
        for dz in (-1, 0, 1):
            for dx in (-1, 0, 1):
                xx, zz = x + dx, z + dz
                if not (0 <= xx < MW and 0 <= zz < MH) or not fr[zz][xx]:
                    return 0.9
        return 0.0
    pn = [[pen(x, z) if fr[z][x] else 0.0 for x in range(MW)] for z in range(MH)]
    adj = [None] * (MW * MH)
    for z in range(MH):
        for x in range(MW):
            if not fr[z][x]:
                continue
            lst = []
            for dx, dz, c in DIRS:
                nx, nz = x + dx, z + dz
                if not (0 <= nx < MW and 0 <= nz < MH) or not fr[nz][nx]:
                    continue
                if dx and dz and not (fr[z][x + dx] and fr[z + dz][x]):
                    continue
                lst.append((nz * MW + nx, c + pn[nz][nx]))
            adj[z * MW + x] = lst
    _ADJ = adj


def field(cell):
    f = _FIELDS.get(cell)
    if f is not None:
        return f
    if len(_FIELDS) > 220:
        _FIELDS.clear()
    d = [INF] * (MW * MH)
    cx, cz = cell
    if 0 <= cx < MW and 0 <= cz < MH and _ADJ[cz * MW + cx] is not None:
        s = cz * MW + cx
        d[s] = 0.0
        pq = [(0.0, s)]
        pop, push, adj = heapq.heappop, heapq.heappush, _ADJ
        while pq:
            c, i = pop(pq)
            if c > d[i]:
                continue
            for j, w in adj[i]:
                nc = c + w
                if nc < d[j]:
                    d[j] = nc
                    push(pq, (nc, j))
    _FIELDS[cell] = d
    return d


# =====================================================================
#                      ОРУЖИЕ, СКИНЫ, ПЕРСОНАЖИ
# =====================================================================
def _w(name, cls, slot, price, reward, dmg, rate, mag, res, spread, recoil, auto, reload, **kw):
    d = dict(name=name, cls=cls, slot=slot, price=price, reward=reward, dmg=dmg, rate=rate, mag=mag, res=res,
             spread=spread, recoil=recoil, auto=auto, reload=reload, pellets=1, speed=1.0)
    d.update(kw)
    return d


WEAPONS = [
    _w("Glock-18", "pistol", "secondary", 0, 300, 24, 0.14, 20, 120, 0.010, 0.6, False, 1.6),
    _w("USP-S", "pistol", "secondary", 0, 300, 27, 0.16, 12, 72, 0.007, 0.5, False, 1.7),
    _w("P250", "pistol", "secondary", 300, 300, 33, 0.17, 13, 52, 0.009, 0.8, False, 1.7),
    _w("Desert Eagle", "pistol", "secondary", 700, 300, 58, 0.30, 7, 35, 0.008, 2.8, False, 2.0),
    _w("MAC-10", "smg", "primary", 1050, 600, 18, 0.06, 30, 100, 0.020, 0.45, True, 2.1),
    _w("UMP-45", "smg", "primary", 1200, 600, 24, 0.09, 25, 100, 0.015, 0.55, True, 2.2),
    _w("MP5", "smg", "primary", 1500, 600, 21, 0.075, 30, 120, 0.016, 0.5, True, 2.0),
    _w("P90", "smg", "primary", 2350, 300, 20, 0.066, 50, 100, 0.018, 0.5, True, 3.0),
    _w("Galil AR", "rifle", "primary", 1800, 300, 28, 0.09, 35, 90, 0.013, 1.0, True, 2.4),
    _w("FAMAS", "rifle", "primary", 2050, 300, 28, 0.09, 25, 90, 0.011, 0.9, True, 2.2),
    _w("AK-47", "rifle", "primary", 2700, 300, 34, 0.10, 30, 90, 0.012, 1.1, True, 2.4, wood=True),
    _w("M4A4", "rifle", "primary", 3100, 300, 31, 0.09, 30, 90, 0.009, 0.8, True, 2.2),
    _w("SG 553", "rifle", "primary", 3000, 300, 30, 0.09, 30, 90, 0.008, 0.9, True, 2.3),
    _w("AUG", "rifle", "primary", 3300, 300, 29, 0.09, 30, 90, 0.008, 0.8, True, 2.3),
    _w("Nova", "shotgun", "primary", 1050, 900, 11, 0.90, 8, 32, 0.050, 2.0, False, 3.2, pellets=9, speed=0.95),
    _w("XM1014", "shotgun", "primary", 2000, 900, 10, 0.35, 7, 32, 0.055, 1.5, False, 3.0, pellets=7, speed=0.95),
    _w("M249", "lmg", "primary", 5200, 300, 32, 0.08, 100, 200, 0.020, 1.0, True, 5.0, speed=0.85),
    _w("SSG 08", "sniper", "primary", 1700, 300, 88, 1.25, 10, 90, 0.04, 2.5, False, 2.5, scope=True, scoped_spread=0.0008),
    _w("AWP", "sniper", "primary", 4750, 100, 115, 1.45, 10, 30, 0.06, 3.5, False, 3.0, scope=True, scoped_spread=0.0006),
    _w("G3SG1", "sniper", "primary", 5000, 300, 80, 0.25, 20, 90, 0.05, 1.8, False, 3.5, scope=True, scoped_spread=0.002),
    _w("Нож", "knife", "knife", 0, 1500, 40, 0.5, 1, 0, 0.0, 0.0, False, 0.1, melee=2.4, speed=1.12),
]
WID = {w["name"]: i for i, w in enumerate(WEAPONS)}
KNIFE = WID["Нож"]
DEFAULT_PISTOL = {0: WID["USP-S"], 1: WID["Glock-18"]}
PREF = {"pistol": 9, "smg": 8, "rifle": 14, "sniper": 24, "shotgun": 5, "lmg": 13, "knife": 2}
TIPS = {"pistol": 0.30, "smg": 0.58, "rifle": 0.85, "sniper": 1.05, "shotgun": 0.95, "lmg": 0.95}
PRIMARIES = [i for i, w in enumerate(WEAPONS) if w["slot"] == "primary"]

SKINS = [("Стандарт", {}),
         ("Золото", dict(metal=(0.9, 0.72, 0.15), dark=(0.6, 0.45, 0.08), wood=(1.0, 0.85, 0.3), green=(0.85, 0.7, 0.2))),
         ("Неон", dict(metal=(0.05, 0.9, 0.95), dark=(0.9, 0.1, 0.8), wood=(0.1, 0.1, 0.15), green=(0.1, 0.9, 0.9))),
         ("Камуфляж", dict(metal=(0.28, 0.36, 0.2), dark=(0.2, 0.2, 0.12), wood=(0.4, 0.32, 0.18), green=(0.3, 0.4, 0.22))),
         ("Огонь", dict(metal=(0.85, 0.25, 0.05), dark=(0.2, 0.05, 0.02), wood=(1.0, 0.6, 0.1), green=(0.9, 0.3, 0.05))),
         ("Лёд", dict(metal=(0.6, 0.85, 1.0), dark=(0.3, 0.5, 0.75), wood=(0.85, 0.95, 1.0), green=(0.5, 0.75, 0.95))),
         ("Карбон", dict(metal=(0.10, 0.10, 0.11), dark=(0.2, 0.2, 0.22), wood=(0.05, 0.05, 0.06), green=(0.12, 0.12, 0.14)))]
BASE_PAL = dict(metal=(0.13, 0.13, 0.15), dark=(0.07, 0.07, 0.08), wood=(0.45, 0.28, 0.12), green=(0.2, 0.3, 0.2),
                blade=(0.75, 0.75, 0.8))

CT_SKINS = [dict(body=(0.16, 0.22, 0.38), vest=(0.10, 0.12, 0.18), pants=(0.12, 0.14, 0.22), head="helmet", hc=(0.1, 0.12, 0.18), pack=True),
            dict(body=(0.20, 0.20, 0.24), vest=(0.28, 0.28, 0.30), pants=(0.15, 0.15, 0.18), head="beret", hc=(0.15, 0.2, 0.4), pack=False),
            dict(body=(0.35, 0.38, 0.42), vest=(0.20, 0.22, 0.25), pants=(0.22, 0.24, 0.28), head="cap", hc=(0.15, 0.2, 0.3), pack=True)]
T_SKINS = [dict(body=(0.46, 0.38, 0.25), vest=(0.22, 0.18, 0.13), pants=(0.30, 0.26, 0.18), head="wrap", hc=(0.78, 0.72, 0.6), pack=False),
           dict(body=(0.25, 0.33, 0.20), vest=(0.15, 0.20, 0.12), pants=(0.20, 0.26, 0.15), head="cap", hc=(0.2, 0.28, 0.15), pack=True),
           dict(body=(0.12, 0.12, 0.13), vest=(0.20, 0.20, 0.22), pants=(0.10, 0.10, 0.11), head="mask", hc=(0.1, 0.1, 0.1), pack=True)]


def gun_boxes(w, skin=0):
    pal = dict(BASE_PAL)
    pal.update(SKINS[skin % len(SKINS)][1])
    M, D, WD, G = pal["metal"], pal["dark"], pal["wood"], pal["green"]
    c = w["cls"]
    if c == "pistol":
        return [(-0.03, 0.0, -0.02, 0.03, 0.07, 0.30, M), (-0.025, -0.13, -0.02, 0.025, 0.0, 0.07, D)]
    if c == "smg":
        return [(-0.035, -0.03, -0.1, 0.035, 0.07, 0.40, M), (-0.02, -0.17, 0.10, 0.02, -0.03, 0.17, D),
                (-0.01, 0.02, 0.40, 0.01, 0.05, 0.58, D), (-0.02, 0.0, -0.32, 0.02, 0.06, -0.10, D)]
    if c == "rifle":
        hand = WD if w.get("wood") else M
        return [(-0.035, -0.02, -0.05, 0.035, 0.08, 0.45, M), (-0.04, -0.02, 0.20, 0.04, 0.07, 0.56, hand),
                (-0.012, 0.03, 0.56, 0.012, 0.06, 0.85, D), (-0.02, -0.21, 0.15, 0.02, -0.02, 0.23, D),
                (-0.03, -0.02, -0.42, 0.03, 0.08, -0.05, hand), (-0.01, 0.08, 0.38, 0.01, 0.12, 0.42, D)]
    if c == "shotgun":
        return [(-0.03, 0.0, -0.1, 0.03, 0.07, 0.55, M), (-0.04, -0.03, 0.25, 0.04, 0.05, 0.45, WD),
                (-0.02, 0.04, 0.55, 0.02, 0.08, 0.95, D), (-0.03, -0.02, -0.45, 0.03, 0.08, -0.10, WD)]
    if c == "lmg":
        return [(-0.05, -0.03, -0.1, 0.05, 0.10, 0.5, M), (-0.06, -0.16, 0.05, 0.06, -0.03, 0.22, D),
                (-0.015, 0.04, 0.5, 0.015, 0.08, 0.95, D), (-0.03, -0.02, -0.4, 0.03, 0.09, -0.1, D)]
    if c == "knife":
        return [(-0.015, -0.02, -0.05, 0.015, 0.02, 0.1, D), (-0.006, -0.02, 0.1, 0.006, 0.03, 0.42, pal["blade"])]
    return [(-0.035, -0.03, -0.1, 0.035, 0.08, 0.5, G), (-0.015, 0.02, 0.5, 0.015, 0.06, 1.05, M),
            (-0.03, 0.10, 0.08, 0.03, 0.17, 0.48, (0.02, 0.02, 0.02)), (-0.03, -0.04, -0.48, 0.03, 0.08, -0.10, G),
            (-0.02, -0.15, 0.10, 0.02, -0.03, 0.17, D)]


# =====================================================================
#                           ЛОГИКА: АКТЁРЫ
# =====================================================================
class Actor:
    def __init__(self, team, name):
        self.team, self.name = team, name
        self.x = self.z = 0.0
        self.yaw = self.pitch = 0.0
        self.hp, self.armor, self.helmet, self.kit = 100, 0, False, False
        self.alive = True
        self.death_t = 0.0
        self.money = START_MONEY
        self.slots = {"primary": None, "secondary": None, "knife": KNIFE}
        self.ammo = {}
        self.cur = "secondary"
        self.cd = self.reload_t = self.flash = 0.0
        self.kills = self.deaths = 0
        self.phase = 0.0
        self.moving = False
        self.cskin = self.wskin = 0
        self.prot = 0.0
        self.respawn_t = 0.0
        self.killer = None
        self.reset_gear()

    # --- оружие ---
    @property
    def wep(self):
        return WEAPONS[self.slots[self.cur]]

    @property
    def mag(self):
        return self.ammo[self.cur][0]

    @mag.setter
    def mag(self, v):
        self.ammo[self.cur][0] = v

    @property
    def reserve(self):
        return self.ammo[self.cur][1]

    @reserve.setter
    def reserve(self, v):
        self.ammo[self.cur][1] = v

    def give(self, wi, equip=True):
        w = WEAPONS[wi]
        s = w["slot"]
        self.slots[s] = wi
        self.ammo[s] = [w["mag"], w["res"]]
        if equip and s != "knife":
            self.cur = s
            self.reload_t = 0.0
            self.cd = 0.3

    def reset_gear(self):
        self.slots = {"primary": None, "secondary": None, "knife": KNIFE}
        self.ammo = {}
        self.give(KNIFE, False)
        self.give(DEFAULT_PISTOL[self.team], True)
        self.armor, self.helmet, self.kit = 0, False, False

    def spawn(self, x, z, yaw):
        self.x, self.z, self.yaw, self.pitch = x, z, yaw, 0.0
        self.hp, self.alive, self.death_t = 100, True, 0.0
        self.cd = self.reload_t = self.flash = 0.0
        self.killer = None
        if self.slots["primary"] is not None:
            self.cur = "primary"
        else:
            self.cur = "secondary"

    def take_damage(self, dmg, att, head, g):
        if not self.alive or self.prot > 0:
            return
        if self.armor > 0:
            ab = min(self.armor, dmg * 0.5)
            self.armor -= ab
            dmg -= ab
        self.hp -= dmg
        g.blood(self.x, 1.6 if head else 1.2, self.z, 8 if head else 4)
        if att is not None:
            if self is g.player:
                self.hurt = 0.4
                self.hurt_from = (att.x, att.z)
            if att is g.player:
                g.hitmark = 0.25
            if isinstance(self, Bot) and self.hp > 0 and att is not self:
                self.heard = (att.x, att.z, g.time)
                if self.target is None:
                    self.target, self.react, self.aim_t = att, 0.2, 0.0
        elif self is g.player:
            self.hurt = 0.4
        if self.hp <= 0:
            g.on_death(self, att, head)


class Player(Actor):
    def __init__(self):
        super().__init__(0, "Ты")
        self.y = self.vy = 0.0
        self.eye_h = EYE_H
        self.speed = 0.0
        self.spray = 0.0
        self.hurt = 0.0
        self.hurt_from = (0, 0)
        self.scoped = False
        self.trig_prev = False
        self.crouch = False
        self.bob = 0.0
        self.swing = 0.0

    def spawn(self, x, z, yaw):
        super().spawn(x, z, yaw)
        self.y = self.vy = 0.0
        self.eye_h = EYE_H
        self.hurt = self.spray = self.swing = 0.0
        self.scoped = False

    @property
    def eye(self):
        return (self.x, self.eye_h + self.y, self.z)

    def forward(self):
        yw, pt = math.radians(self.yaw), math.radians(self.pitch)
        return (math.sin(yw) * math.cos(pt), -math.sin(pt), -math.cos(yw) * math.cos(pt))

    def spread(self):
        w = self.wep
        if w["cls"] == "knife":
            return 0.0
        base = (w["scoped_spread"] if self.scoped else w["spread"]) if w.get("scope") else w["spread"]
        s = base
        if w["pellets"] == 1:
            s += self.spray * 0.0015 * w["recoil"] + self.speed * 0.0018 + (0.03 if self.y > 0.01 else 0.0)
        return s * (0.6 if self.crouch else 1.0)

    def switch(self, slot):
        if self.slots.get(slot) is None or slot == self.cur:
            return
        self.cur = slot
        self.reload_t = 0.0
        self.cd = 0.35
        self.scoped = False

    def start_reload(self):
        w = self.wep
        if w["cls"] == "knife":
            return
        if self.reload_t <= 0 and self.mag < w["mag"] and self.reserve > 0:
            self.reload_t = w["reload"]
            self.scoped = False

    def update(self, dt, keys, g, move_ok):
        self.cd = max(0, self.cd - dt)
        self.flash = max(0, self.flash - dt)
        self.hurt = max(0, self.hurt - dt)
        self.swing = max(0, self.swing - dt)
        self.spray = max(0, self.spray - 7 * dt)
        if self.reload_t > 0:
            self.reload_t -= dt
            if self.reload_t <= 0:
                w = self.wep
                take = min(w["mag"] - self.mag, self.reserve)
                self.mag += take
                self.reserve -= take
        if not self.alive or not move_ok:
            self.speed = 0.0
            return
        yw = math.radians(self.yaw)
        fx, fz, rx, rz = math.sin(yw), -math.cos(yw), math.cos(yw), math.sin(yw)
        mx = mz = 0.0
        if keys[K_w]: mx += fx; mz += fz
        if keys[K_s]: mx -= fx; mz -= fz
        if keys[K_d]: mx += rx; mz += rz
        if keys[K_a]: mx -= rx; mz -= rz
        self.crouch = bool(keys[K_LCTRL])
        n = math.hypot(mx, mz)
        sp = 5.0
        if keys[K_LSHIFT]: sp = 2.6
        if self.crouch: sp = 2.2
        sp *= self.wep["speed"]
        ox, oz = self.x, self.z
        if n:
            k = sp * dt / n
            if can_stand(self.x + mx * k, self.z, 0.3): self.x += mx * k
            if can_stand(self.x, self.z + mz * k, 0.3): self.z += mz * k
        self.speed = math.hypot(self.x - ox, self.z - oz) / max(dt, 1e-4)
        self.bob += self.speed * dt * 1.7
        self.moving = self.speed > 0.5
        self.eye_h += ((CROUCH_H if self.crouch else EYE_H) - self.eye_h) * min(1, 12 * dt)
        if keys[K_SPACE] and self.y <= 0.001 and not self.crouch:
            self.vy = 5.2
        self.vy -= 14.0 * dt
        self.y = max(0.0, self.y + self.vy * dt)
        if self.y == 0.0 and self.vy < 0:
            self.vy = 0.0

    def try_fire(self, g, pressed):
        w = self.wep
        auto = w["auto"] or w["cls"] == "knife"
        fire = pressed if auto else (pressed and not self.trig_prev)
        self.trig_prev = pressed
        if not fire or not self.alive or self.reload_t > 0 or self.cd > 0:
            return
        o = self.eye
        d0 = self.forward()
        if w["cls"] == "knife":
            self.cd = w["rate"]
            self.swing = 0.22
            wall_t = g.ray_world(o, d0, w["melee"])
            best, bt = None, min(wall_t, w["melee"])
            for e in g.actors:
                if e.team != self.team and e.alive:
                    t = ray_aabb(o, d0, (e.x - 0.35, 0.0, e.z - 0.35), (e.x + 0.35, 1.78, e.z + 0.35))
                    if t is not None and t < bt:
                        best, bt = e, t
            if best:
                best.take_damage(w["dmg"], self, False, g)
            return
        if self.mag <= 0:
            self.start_reload()
            return
        self.mag -= 1
        self.cd = w["rate"]
        self.flash = 0.06
        s = self.spread()
        self.spray = min(10, self.spray + 1)
        self.pitch = max(-89, self.pitch - w["recoil"] * random.uniform(0.35, 0.6))
        self.yaw += random.uniform(-1, 1) * w["recoil"] * 0.18
        self.scoped = False if w.get("scope") else self.scoped
        for _ in range(w["pellets"]):
            d = (d0[0] + random.uniform(-s, s), d0[1] + random.uniform(-s, s), d0[2] + random.uniform(-s, s))
            n = math.sqrt(d[0] ** 2 + d[1] ** 2 + d[2] ** 2)
            d = (d[0] / n, d[1] / n, d[2] / n)
            wall_t = g.ray_world(o, d)
            best, bt = None, wall_t
            for e in g.actors:
                if e.team != self.team and e.alive:
                    t = ray_aabb(o, d, (e.x - 0.3, 0.0, e.z - 0.3), (e.x + 0.3, 1.78, e.z + 0.3))
                    if t is not None and t < bt:
                        best, bt = e, t
            end = (o[0] + d[0] * bt, o[1] + d[1] * bt, o[2] + d[2] * bt)
            yr = math.radians(self.yaw)
            g.tracers.append([o[0] + d[0] * 0.8 + math.cos(yr) * 0.15, o[1] - 0.15, o[2] + d[2] * 0.8 + math.sin(yr) * 0.15,
                              end[0], end[1], end[2], 0.07, (1.0, 0.9, 0.5)])
            if best:
                head = end[1] > 1.45
                if w["cls"] == "sniper":
                    fall = 1.0
                elif w["pellets"] > 1:
                    fall = max(0.15, 1 - bt * 0.07)
                else:
                    fall = max(0.55, 1 - bt * 0.012)
                mult = (2.2 if best.helmet else 4.0) if head else 1.0
                best.take_damage(w["dmg"] * fall * mult, self, head, g)
            else:
                g.sparks(end[0], end[1], end[2])
        g.fire_event(self)


def ray_aabb(o, d, mn, mx):
    tmin, tmax = 0.0, 1e9
    for i in range(3):
        if abs(d[i]) < 1e-9:
            if o[i] < mn[i] or o[i] > mx[i]:
                return None
        else:
            t1, t2 = (mn[i] - o[i]) / d[i], (mx[i] - o[i]) / d[i]
            if t1 > t2:
                t1, t2 = t2, t1
            tmin, tmax = max(tmin, t1), min(tmax, t2)
            if tmin > tmax:
                return None
    return tmin


# =====================================================================
#                           ЛОГИКА: БОТЫ
# =====================================================================
class Bot(Actor):
    def __init__(self, team, name, skill):
        super().__init__(team, name)
        self.skill = skill
        self.route, self.route_i = [], 0
        self.hold, self.hold_yaw = None, 0.0
        self.target = None
        self.visible_now = False
        self.lost_t = 0.0
        self.last_seen = None
        self.react = 0.0
        self.aim_t = 0.0
        self.scan_t = random.random() * 0.1
        self.heard = None
        self.goal, self.goal_t = None, 0.0
        self.tgt, self.tgt_t = None, 0.0
        self.st_x, self.st_z, self.st_t = 0.0, 0.0, 0.0
        self.unstick_t, self.unstick_s = 0.0, 1
        self.wait_t = 0.0
        self.strafe_dir = 1
        self.strafe_t = 0.5
        self.stand = False
        self.burst_left = 4
        self.burst_pause = 0.0
        self.retreat_t = 0.0
        self.spawn_cell = (0, 0)
        self.sweep = random.random() * 6
        self.cskin = random.randrange(3)
        self.wskin = random.choice([0, 0, 0, 1, 2, 3, 4, 5, 6])

    def give(self, wi, equip=True):
        super().give(wi, equip)
        s = WEAPONS[wi]["slot"]
        if s != "knife":
            self.ammo[s][1] = 999

    # ----- движение -----
    def step(self, vx, vz, dt, g):
        nx, nz = self.x + vx * dt, self.z + vz * dt
        if can_stand(nx, self.z): self.x = nx
        if can_stand(self.x, nz): self.z = nz
        for o in g.actors:
            if o is not self and o.alive:
                dx, dz = self.x - o.x, self.z - o.z
                d = math.hypot(dx, dz)
                if 1e-4 < d < 0.6:
                    k = (0.6 - d) * 0.5
                    px, pz = self.x + dx / d * k, self.z + dz / d * k
                    if can_stand(px, pz):
                        self.x, self.z = px, pz

    def turn_to(self, want, dt, speed=None):
        speed = speed or (300 + self.skill * 250)
        diff = ang(want - self.yaw)
        m = speed * dt
        self.yaw += max(-m, min(m, diff))
        return diff

    def follow(self, f):
        """Следующая точка пути по полю расстояний (до 6 клеток вперёд, пока путь прямой)."""
        cx, cz = int(self.x), int(self.z)
        if not (0 <= cx < MW and 0 <= cz < MH):
            return None
        i = cz * MW + cx
        if f[i] >= INF:
            return None
        path = []
        for _ in range(6):
            best, bv = None, f[i]
            for j, w in (_ADJ[i] or ()):
                if f[j] < bv:
                    bv, best = f[j], j
            if best is None:
                break
            i = best
            path.append(best)
        tgt = None
        for j in path:
            px, pz = j % MW + 0.5, j // MW + 0.5
            if can_clear(self.x, self.z, px, pz):
                tgt = (px, pz)
            else:
                break
        if tgt is None and path:
            tgt = (path[0] % MW + 0.5, path[0] // MW + 0.5)
        return tgt

    def nav(self, goal, dt, g, speed):
        """Идти к клетке goal. True - если пришли."""
        if self.goal is None or abs(goal[0] - self.goal[0]) + abs(goal[1] - self.goal[1]) > 2 or self.goal_t <= 0:
            self.goal, self.goal_t, self.tgt = goal, 1.2, None
        if int(self.x) == self.goal[0] and int(self.z) == self.goal[1]:
            return True
        self.tgt_t -= dt
        if self.tgt is None or self.tgt_t <= 0:
            self.tgt = self.follow(field(self.goal))
            self.tgt_t = 0.15
        t = self.tgt
        if t is None:
            return True
        dx, dz = t[0] - self.x, t[1] - self.z
        d = math.hypot(dx, dz)
        if d < 0.05:
            self.tgt = None
            return False
        vx, vz = dx / d, dz / d
        if self.unstick_t > 0:               # застряли - немного обходим боком
            self.unstick_t -= dt
            vx, vz = vx * 0.3 - vz * self.unstick_s, vz * 0.3 + vx * self.unstick_s
        self.turn_to(math.degrees(math.atan2(vx, -vz)), dt, 420)
        self.step(vx * speed, vz * speed, dt, g)
        self.st_t += dt
        if self.st_t >= 1.0:
            if math.hypot(self.x - self.st_x, self.z - self.st_z) < 0.45:
                self.unstick_t, self.unstick_s, self.tgt = 0.6, random.choice((-1, 1)), None
            self.st_x, self.st_z, self.st_t = self.x, self.z, 0.0
        return False

    # ----- восприятие -----
    def can_see(self, a):
        dx, dz = a.x - self.x, a.z - self.z
        d = math.hypot(dx, dz)
        if d > 62:
            return False
        if d > 3.0 and abs(ang(math.degrees(math.atan2(dx, -dz)) - self.yaw)) > 78:
            return False
        return los(self.x, self.z, a.x, a.z)

    def scan(self, g):
        vis = [a for a in g.actors if a.alive and a.team != self.team and self.can_see(a)]
        for a in vis:
            g.intel[self.team] = (a.x, a.z, g.time)
            g.spotted[(self.team, id(a))] = g.time
        if vis:
            near = min(vis, key=lambda a: math.hypot(a.x - self.x, a.z - self.z))
            if self.target is None or self.target not in vis:
                self.react = random.uniform(0.2, 0.45) / (0.6 + self.skill * 0.6)
                self.aim_t = 0.0
                self.target = near
            self.visible_now = True
            self.lost_t = 0.0
            self.last_seen = (self.target.x, self.target.z)
        elif self.target is not None:
            self.visible_now = False
            self.lost_t += 0.14
            if not self.target.alive or self.lost_t > 5.0:
                self.target = None

    # ----- стрельба -----
    def try_fire(self, g, d):
        w = self.wep
        if self.reload_t > 0 or self.cd > 0:
            return
        if self.mag <= 0:
            self.reload_t = w["reload"]
            return
        if w["auto"] and self.burst_pause > 0:
            return
        if w["auto"]:
            self.burst_left -= 1
            if self.burst_left <= 0:
                self.burst_pause = random.uniform(0.18, 0.45)
                self.burst_left = random.randint(3, 7)
        self.mag -= 1
        self.cd = w["rate"] * (1.0 if w["auto"] else random.uniform(1.0, 1.5))
        self.flash = 0.06
        t = self.target
        acc = self.skill * (1.0 if self.stand else 0.55) * (0.35 + 0.65 * self.aim_t)
        if w["cls"] == "sniper":
            acc *= 1.25
        yaw = math.radians(self.yaw)
        mx, mz = self.x + math.sin(yaw) * 0.5, self.z - math.cos(yaw) * 0.5
        hits, head = 0, False
        if w["pellets"] > 1:
            pp = max(0.02, min(0.9, acc * 1.4 / (1 + d * 0.28)))
            hits = sum(1 for _ in range(w["pellets"]) if random.random() < pp)
        else:
            p = max(0.04, min(0.95, acc * 1.2 / (1 + d * 0.07)))
            if random.random() < p:
                hits = 1
                head = random.random() < 0.20 * self.skill
        if hits:
            ey = 1.55 if head else 1.1
            ex, ez = t.x, t.z
            fall = 1.0 if w["cls"] == "sniper" else max(0.5, 1 - d * (0.05 if w["pellets"] > 1 else 0.012))
            mult = (2.2 if t.helmet else 3.5) if head else 1.0
            t.take_damage(w["dmg"] * hits * fall * mult * g.bot_dmg, self, head, g)
        else:
            ex, ey, ez = t.x + random.uniform(-1.2, 1.2), random.uniform(0.2, 1.8), t.z + random.uniform(-1.2, 1.2)
        g.tracers.append([mx, 1.3, mz, ex, ey, ez, 0.07, (1.0, 0.9, 0.5)])
        g.fire_event(self)

    # ----- цели -----
    def pick_goal(self, g):
        b = g.bomb
        planted = bool(b and b["state"] == "planted")
        if planted and self.team == 0 and b["defuser"] is self:
            return (int(b["pos"][0]), int(b["pos"][1]))
        best = None
        for info in (self.heard, g.intel[self.team]):
            if info and g.time - info[2] < 9.0 and (best is None or info[2] > best[2]):
                best = info
        if best:
            ref = self.hold if (self.hold and (self.team == 0 or planted) and g.mode == "bomb") else None
            if ref:
                rr = 34 if (self.team == 0 and g.time - best[2] < 4.0) else 17   # CT помогают соседям, пока след свежий
                near = math.hypot(best[0] - (ref[0] + 0.5), best[1] - (ref[1] + 0.5)) < rr
            else:
                near = math.hypot(best[0] - self.x, best[1] - self.z) < 16
            if near:
                if math.hypot(best[0] - self.x, best[1] - self.z) < 2.2:
                    self.heard = None
                    if g.intel[self.team] == best:
                        g.intel[self.team] = None
                else:
                    c = (int(best[0]), int(best[1]))
                    if free_cell(*c):
                        return c
        if g.mode == "dm":
            if self.route_i >= len(self.route):
                self.route = [WP[random.choice(list(WP))]]
                self.route_i = 0
            return self.route[self.route_i]
        if planted:
            return self.hold
        if self.team == 1:
            return self.route[self.route_i] if self.route_i < len(self.route) else None
        return self.hold

    def update(self, dt, g):
        if not self.alive:
            return
        self.cd = max(0, self.cd - dt)
        self.flash = max(0, self.flash - dt)
        self.goal_t -= dt
        self.burst_pause = max(0, self.burst_pause - dt)
        self.retreat_t = max(0, self.retreat_t - dt)
        if self.reload_t > 0:
            self.reload_t -= dt
            if self.reload_t <= 0:
                self.mag = self.wep["mag"]
        self.scan_t -= dt
        if self.scan_t <= 0:
            self.scan_t = 0.12 + random.random() * 0.05
            self.scan(g)
        if self.target is not None and not self.target.alive:
            self.target = None
        if self.target is not None:
            moving = self.combat(dt, g)
        else:
            moving = self.navigate(dt, g)
            if self.mag < self.wep["mag"] * 0.4 and self.reload_t <= 0:
                self.reload_t = self.wep["reload"]
        self.moving = moving
        if moving:
            self.phase += dt * 9

    def navigate(self, dt, g):
        if self.wait_t > 0:
            self.wait_t -= dt
            return False
        goal = self.pick_goal(g)
        if goal is None:
            self.sweep += dt
            self.turn_to(self.hold_yaw + 38 * math.sin(self.sweep * 0.8), dt, 90)
            return False
        speed = 4.2 * self.wep["speed"]
        arrived = self.nav(goal, dt, g, speed)
        if not arrived:
            self.hold_yaw = self.yaw
            return True
        b = g.bomb
        if b and self.team == 1 and b["state"] == "carried" and b["carrier"] is self \
                and site_at(self.x, self.z) is not None and self.route_i >= len(self.route) - 2:
            g.plant_progress(self, dt, True, True)
            return False
        if b and b["state"] == "planted" and self.team == 0 and b["defuser"] is self \
                and goal == (int(b["pos"][0]), int(b["pos"][1])):
            g.defuse_progress(self, dt, True)
            return False
        if (g.mode == "dm" or self.team == 1) and self.route_i < len(self.route) and goal == self.route[self.route_i]:
            self.route_i += 1
            self.wait_t = random.uniform(0.2, 0.9)
            return False
        self.sweep += dt
        self.turn_to(self.hold_yaw + 38 * math.sin(self.sweep * 0.8), dt, 90)
        return False

    def combat(self, dt, g):
        t = self.target
        dx, dz = t.x - self.x, t.z - self.z
        d = math.hypot(dx, dz) + 1e-6
        if not self.visible_now:
            if self.last_seen:
                c = (int(self.last_seen[0]), int(self.last_seen[1]))
                if free_cell(*c):
                    self.nav(c, dt, g, 4.0)
                    return True
            return False
        diff = self.turn_to(math.degrees(math.atan2(dx, -dz)), dt)
        aimed = abs(diff) < 8
        self.react -= dt
        if aimed:
            self.aim_t = min(1.0, self.aim_t + dt / (0.9 - 0.3 * min(1.0, self.skill)))
        pref = PREF[self.wep["cls"]]
        if self.hp < 28 and self.retreat_t <= 0 and random.random() < 0.02 * self.skill:
            self.retreat_t = 4.0
        self.strafe_t -= dt
        if self.strafe_t <= 0:
            self.stand = not self.stand
            self.strafe_t = random.uniform(0.25, 0.5) if self.stand else random.uniform(0.5, 1.2)
            self.strafe_dir = random.choice((-1, 1))
        if self.reload_t > 0:
            self.stand = False
        speed = 3.6 * self.wep["speed"]
        vx = vz = 0.0
        yaw = math.radians(self.yaw)
        fx, fz = math.sin(yaw), -math.cos(yaw)
        rx, rz = -fz, fx
        moved = False
        if self.retreat_t > 0:
            tg = self.follow(field(self.spawn_cell))
            if tg:
                ddx, ddz = tg[0] - self.x, tg[1] - self.z
                dd = math.hypot(ddx, ddz) + 1e-6
                vx, vz, moved = ddx / dd * speed, ddz / dd * speed, True
        elif d > pref + 3 or not los(self.x, self.z, t.x, t.z):
            if can_clear(self.x, self.z, t.x, t.z, 0.3):
                vx, vz, moved = dx / d * speed, dz / d * speed, True
            else:
                self.nav((int(t.x), int(t.z)), dt, g, speed)
        elif d < pref - 4:
            vx, vz, moved = -fx * speed, -fz * speed, True
        elif not self.stand:
            vx, vz, moved = rx * self.strafe_dir * speed, rz * self.strafe_dir * speed, True
        if moved and (vx or vz):
            if can_stand(self.x + vx * 0.2, self.z + vz * 0.2, 0.3):
                self.step(vx, vz, dt, g)
            else:
                self.strafe_dir = -self.strafe_dir
        if self.react <= 0 and aimed:
            self.try_fire(g, d)
        return moved


# =====================================================================
#                           ЛОГИКА: МАТЧ
# =====================================================================
ALLY_NAMES = ["Скаут", "Гадюка", "Ладья", "Призрак"]
ENEMY_NAMES = ["Рейдер", "Кобра", "Волк", "Ястреб", "Медведь"]
TEAM_NAME = {0: "CT", 1: "T"}


def buy_items(cat, team):
    def ws(pred):
        return [("w", i, w["name"], w["price"]) for i, w in enumerate(WEAPONS) if pred(w)]
    if cat == 0: return ws(lambda w: w["cls"] == "pistol")
    if cat == 1: return ws(lambda w: w["cls"] == "smg")
    if cat == 2: return ws(lambda w: w["cls"] == "rifle")
    if cat == 3: return ws(lambda w: w["cls"] in ("shotgun", "lmg", "sniper"))
    items = [("armor", None, "Кевлар", 650), ("helmet", None, "Кевлар + шлем", 1000)]
    if team == 0:
        items.append(("kit", None, "Набор сапёра", 400))
    return items


BUY_CATS = ["Пистолеты", "Пистолеты-пулемёты", "Винтовки", "Тяжёлое", "Снаряжение"]


class Match:
    def __init__(self, cfg):
        self.cfg = cfg
        self.mode = "bomb" if cfg["mode"] == 0 else "dm"
        pt = cfg["team"]
        diff = DIFFS[cfg["diff"]]
        self.bot_dmg = diff[2]
        self.time = self.dt = 0.0
        self.player = Player()
        self.player.team = pt
        self.player.cskin, self.player.wskin = cfg["cskin"], cfg["wskin"]
        self.player.reset_gear()
        allies = [Bot(pt, ALLY_NAMES[i], random.uniform(0.72, 0.92)) for i in range(4)]
        foes = [Bot(1 - pt, ENEMY_NAMES[i], random.uniform(*diff[1])) for i in range(5)]
        self.bots = allies + foes
        self.actors = [self.player] + self.bots
        self.particles, self.tracers, self.feed, self.popups = [], [], [], []
        self.intel = [None, None]
        self.spotted = {}
        self.score = [0, 0]
        self.loss_streak = [0, 0]
        self.round = 0
        self.state = "freeze"
        self.timer = 0.0
        self.round_time = ROUND_TIME
        self.time_left = DM_TIME
        self.winner_text = ""
        self.hitmark = self.hitmark_kill = self.flash = 0.0
        self.menu_open = True
        self.buy_msg = ""
        self.buy_msg_t = 0.0
        self.spec = None
        self.cam = None
        self.noise_t = 0.0
        self.bomb = None
        self.over_text = ""
        if self.mode == "bomb":
            self.new_round()
        else:
            self.start_dm()

    # ------------------ утилиты ------------------
    def members(self, t):
        return [a for a in self.actors if a.team == t]

    def alive(self, team):
        return sum(1 for a in self.actors if a.team == team and a.alive)

    @staticmethod
    def yaw_to(a, b):
        return math.degrees(math.atan2(b[0] - a[0], -(b[1] - a[1])))

    def reset_bot(self, b, pos):
        b.target, b.heard, b.goal, b.last_seen = None, None, None, None
        b.visible_now, b.lost_t, b.wait_t = False, 0.0, random.uniform(0, 0.4)
        b.spawn_cell = (int(pos[0]), int(pos[1]))
        b.burst_left, b.retreat_t = random.randint(3, 7), 0.0
        b.route, b.route_i, b.hold = [], 0, None

    def center_of(self, plist):
        return (sum(p[0] for p in plist) / len(plist), sum(p[1] for p in plist) / len(plist))

    # ------------------ покупки ------------------
    def try_buy(self, a, item, free=False):
        kind, key, name, price = item
        cost = 0 if free else price
        if a.money < cost:
            return "Не хватает денег"
        if kind == "w":
            a.money -= cost
            a.give(key)
        elif kind == "armor":
            if a.armor >= 100:
                return "Броня уже есть"
            a.money -= cost
            a.armor = 100
        elif kind == "helmet":
            if a.armor >= 100 and a.helmet:
                return "Уже куплено"
            a.money -= cost
            a.armor, a.helmet = 100, True
        elif kind == "kit":
            if a.team != 0 or a.kit:
                return "Недоступно"
            a.money -= cost
            a.kit = True
        return "Куплено: " + name

    def bot_buy(self, b):
        m = b.money
        if m < 2500 and random.random() < 0.2:
            return
        if b.slots["primary"] is None:
            if m >= 4900 and random.random() < 0.25: tier = [WID["AWP"]]
            elif m >= 3100: tier = [WID["AK-47"], WID["M4A4"], WID["SG 553"], WID["AUG"], WID["M4A4"], WID["AK-47"]]
            elif m >= 2100: tier = [WID["FAMAS"], WID["Galil AR"], WID["P90"], WID["XM1014"], WID["SSG 08"]]
            elif m >= 1200: tier = [WID["UMP-45"], WID["MP5"], WID["Nova"], WID["MAC-10"]]
            elif m >= 700 and random.random() < 0.6: tier = [WID["Desert Eagle"], WID["P250"]]
            elif m >= 300 and random.random() < 0.5: tier = [WID["P250"]]
            else: tier = []
            if tier:
                wi = random.choice(tier)
                self.try_buy(b, ("w", wi, WEAPONS[wi]["name"], WEAPONS[wi]["price"]))
        if b.money >= 1000 and random.random() < 0.85:
            self.try_buy(b, ("helmet", None, "", 1000))
        elif b.money >= 650:
            self.try_buy(b, ("armor", None, "", 650))
        if b.team == 0 and b.money >= 400 and random.random() < 0.6:
            self.try_buy(b, ("kit", None, "", 400))
        b.cur = "primary" if b.slots["primary"] is not None else "secondary"

    # ------------------ раунды (бомба) ------------------
    def new_round(self):
        self.round += 1
        pt = self.player.team
        self.state, self.timer = "freeze", FREEZE
        self.round_time = ROUND_TIME
        self.winner_text = ""
        self.intel = [None, None]
        self.spotted.clear()
        self.tracers.clear()
        self.particles.clear()
        self.popups.clear()
        self.flash = 0.0
        self.cam = None
        for a in self.actors:
            keep = a.alive and self.round > 1
            if not keep:
                a.reset_gear()
            a.prot = 0.0
            a.respawn_t = 0.0
        ct_c, t_c = self.center_of(CT_POS), self.center_of(T_POS)
        for t in (0, 1):
            plist = CT_POS if t == 0 else T_POS
            yaw = self.yaw_to(ct_c if t == 0 else t_c, t_c if t == 0 else ct_c)
            for i, a in enumerate(self.members(t)):
                a.spawn(plist[i][0], plist[i][1], yaw)
                if isinstance(a, Bot):
                    self.reset_bot(a, plist[i])
        for a in self.bots:
            self.bot_buy(a)
        ctb = [a for a in self.members(0) if isinstance(a, Bot)]
        for i, b in enumerate(ctb):
            hold, watch = CT_ROLES[i % len(CT_ROLES)]
            b.hold = WP[hold]
            b.hold_yaw = self.yaw_to(WP[hold], WP[watch])
        tb = [a for a in self.members(1) if isinstance(a, Bot)]
        plan = random.choice(PLANS)
        for i, b in enumerate(tb):
            rn = plan[i % len(plan)]
            b.route = [WP[n] for n in ROUTES[rn]]
            b.route_i = 0
            b.hold = None
            b.hold_yaw = b.yaw
        tm = self.members(1)
        carrier = self.player if self.player in tm else random.choice(tb)
        self.bomb = dict(state="carried", carrier=carrier, site=None, pos=None, timer=BOMB_TIME,
                         plant_prog=0.0, plant_flag=False, def_prog=0.0, def_flag=False, defuser=None, need=10.0)
        self.menu_open = True
        self.spec = None

    def end_round(self, winner, text, how):
        self.state, self.timer = "end", 5.0
        self.winner_text = text
        self.score[winner] += 1
        loser = 1 - winner
        self.loss_streak[winner] = 0
        self.loss_streak[loser] = min(4, self.loss_streak[loser] + 1)
        for a in self.actors:
            if a.team == winner:
                a.money = min(MAX_MONEY, a.money + (3500 if how == "boom" else 3250))
            else:
                a.money = min(MAX_MONEY, a.money + 1400 + 500 * (self.loss_streak[loser] - 1))
        if self.score[winner] >= WIN_ROUNDS:
            self.over_text = f"Матч окончен: победили {TEAM_NAME[winner]}  ({self.score[0]}:{self.score[1]})"
        self.menu_open = False

    # ------------------ дезматч ------------------
    def pick_spawn(self, a):
        enemies = [e for e in self.actors if e.alive and e.team != a.team]
        best, bs = SPAWNS[0], -1
        for pos in SPAWNS:
            d = min([math.hypot(pos[0] - e.x, pos[1] - e.z) for e in enemies] or [99]) + random.random() * 12
            if d > bs:
                bs, best = d, pos
        return best

    def dm_spawn(self, a):
        pos = self.pick_spawn(a)
        c = (MW / 2.0, MH / 2.0)
        a.spawn(pos[0], pos[1], self.yaw_to(pos, c))
        a.prot = 2.0
        if isinstance(a, Bot):
            a.reset_gear()
            a.give(random.choice(PRIMARIES))
            a.cur = "primary"
            self.reset_bot(a, pos)
            a.route = [WP[random.choice(list(WP))]]

    def start_dm(self):
        self.state = "play"
        self.time_left = DM_TIME
        for a in self.actors:
            a.reset_gear()
        self.player.give(WID["M4A4"] if self.player.team == 0 else WID["AK-47"])
        for a in self.actors:
            self.dm_spawn(a)
        self.menu_open = True

    # ------------------ бомба ------------------
    def plant_progress(self, a, dt, hold, still):
        b = self.bomb
        if not b or b["state"] != "carried" or b["carrier"] is not a or not a.alive:
            return
        if hold and still and site_at(a.x, a.z) is not None:
            b["plant_prog"] += dt
            b["plant_flag"] = True
            if b["plant_prog"] >= PLANT_TIME:
                self.do_plant(a)

    def do_plant(self, a):
        b = self.bomb
        b["state"], b["pos"], b["timer"] = "planted", (a.x, a.z), BOMB_TIME
        b["site"] = site_at(a.x, a.z)
        a.money = min(MAX_MONEY, a.money + 300)
        self.feed.append([f"Бомба заложена на точке {SITES[b['site']][0]}", 5.0, 1])
        for bot in self.bots:
            if not bot.alive:
                continue
            for _ in range(30):
                cx = int(a.x + random.uniform(-8, 8))
                cz = int(a.z + random.uniform(-8, 8))
                if free_cell(cx, cz) and los(a.x, a.z, cx + 0.5, cz + 0.5) and math.hypot(cx + .5 - a.x, cz + .5 - a.z) > 1.5:
                    bot.hold = (cx, cz)
                    bot.hold_yaw = self.yaw_to((a.x, a.z), (cx + 0.5, cz + 0.5))
                    break
            else:
                bot.hold = (int(a.x), int(a.z))
        self.assign_defuser()

    def assign_defuser(self):
        b = self.bomb
        cts = [x for x in self.bots if x.alive and x.team == 0]
        b["defuser"] = min(cts, key=lambda x: math.hypot(x.x - b["pos"][0], x.z - b["pos"][1])) if cts else None

    def defuse_progress(self, a, dt, hold):
        b = self.bomb
        if not b or b["state"] != "planted" or a.team != 0 or not a.alive or b["def_flag"]:
            return
        if hold and math.hypot(a.x - b["pos"][0], a.z - b["pos"][1]) < 1.9:
            b["def_flag"] = True
            b["need"] = 5.0 if a.kit else 10.0
            b["def_prog"] += dt
            if b["def_prog"] >= b["need"]:
                b["state"] = "defused"
                a.money = min(MAX_MONEY, a.money + 300)
                self.end_round(0, "CT победили: бомба обезврежена", "defuse")

    def explode(self):
        b = self.bomb
        b["state"] = "exploded"
        self.flash = 1.0
        px, pz = b["pos"]
        for _ in range(160):
            self.particles.append([px, 0.5, pz, random.uniform(-6, 6), random.uniform(1, 9), random.uniform(-6, 6),
                                   random.uniform(0.5, 1.4), 1.0, random.uniform(0.3, 0.7), 0.1])
        for a in self.actors:
            if a.alive:
                d = math.hypot(a.x - px, a.z - pz)
                if d < 20:
                    a.prot = 0.0
                    a.take_damage(520 * (1 - d / 20), None, False, self)
        self.end_round(1, "T победили: бомба взорвалась", "boom")

    # ------------------ события ------------------
    def on_death(self, v, att, head):
        v.alive, v.death_t, v.killer = False, 0.0, att
        v.deaths += 1
        if att is not None and att is not v:
            att.kills += 1
            if self.mode == "dm":
                self.score[att.team] += 1
            else:
                r = att.wep["reward"]
                att.money = min(MAX_MONEY, att.money + r)
                if att is self.player:
                    self.popups.append([f"+${r}", 2.0])
            self.add_feed(att, v, head)
        if self.mode == "dm":
            v.respawn_t = 3.0
        b = self.bomb
        if b and b["state"] == "carried" and b["carrier"] is v:
            mates = [a for a in self.actors if a.team == 1 and a.alive and a is not v]
            if mates:
                nc = random.choice(mates)
                b["carrier"] = nc
                b["plant_prog"] = 0.0
                if isinstance(nc, Bot):
                    nc.route = [random.choice(SITES)[1]]
                    nc.route_i = 0
                self.feed.append([f"Бомбу подобрал {nc.name}", 4.0, 1])
            else:
                b["carrier"] = None
        if v is self.player:
            self.spec = None

    def add_feed(self, att, vic, head):
        self.feed.append([f"{att.name}  [{att.wep['name']}]  {'HS ' if head else ''}{vic.name}", 5.0, att.team])

    def fire_event(self, shooter):
        for a in self.actors:
            if isinstance(a, Bot) and a.alive and a.team != shooter.team:
                if math.hypot(a.x - shooter.x, a.z - shooter.z) < 38:
                    a.heard = (shooter.x, shooter.z, self.time)

    def blood(self, x, y, z, n):
        for _ in range(n):
            self.particles.append([x, y, z, random.uniform(-1.5, 1.5), random.uniform(0.5, 2.5),
                                   random.uniform(-1.5, 1.5), random.uniform(0.3, 0.7), 0.7, 0.05, 0.05])

    def sparks(self, x, y, z):
        for _ in range(5):
            self.particles.append([x, y, z, random.uniform(-1.2, 1.2), random.uniform(0.3, 2.0),
                                   random.uniform(-1.2, 1.2), random.uniform(0.2, 0.45), 0.9, 0.8, 0.5])

    def ray_world(self, o, d, max_t=140.0):
        """Расстояние до первого препятствия (стены, укрытия, пол) - обход клеток по лучу."""
        ox, oy, oz = o
        dx, dy, dz = d
        if oy < 0:
            return 0.0
        tmax = max_t
        if dy < 0:
            tmax = min(tmax, -oy / dy)
        xi, zi = int(math.floor(ox)), int(math.floor(oz))
        if 0 <= xi < MW and 0 <= zi < MH and oy < HEIGHTS.get(MAP[zi][xi], 0.0):
            return 0.0
        BIG = 1e18
        if dx > 0:
            sx, tdx, tx = 1, 1.0 / dx, (xi + 1 - ox) / dx
        elif dx < 0:
            sx, tdx, tx = -1, -1.0 / dx, (ox - xi) / -dx
        else:
            sx, tdx, tx = 0, BIG, BIG
        if dz > 0:
            sz, tdz, tz = 1, 1.0 / dz, (zi + 1 - oz) / dz
        elif dz < 0:
            sz, tdz, tz = -1, -1.0 / dz, (oz - zi) / -dz
        else:
            sz, tdz, tz = 0, BIG, BIG
        while True:
            if tx < tz:
                te = tx
                xi += sx
                tx += tdx
            else:
                te = tz
                zi += sz
                tz += tdz
            if te >= tmax:
                return tmax
            if not (0 <= xi < MW and 0 <= zi < MH):
                return te
            h = HEIGHTS.get(MAP[zi][xi], 0.0)
            if h:
                ye = oy + dy * te
                if ye < h:
                    return te
                tn = min(tx, tz)
                if dy < 0 and oy + dy * tn < h:
                    return min(tmax, (h - oy) / dy)

    def player_vision(self):
        p = self.player
        if not p.alive:
            return
        for a in self.actors:
            if a.alive and a.team != p.team and math.hypot(a.x - p.x, a.z - p.z) < 60:
                dx, dz = a.x - p.x, a.z - p.z
                if abs(ang(math.degrees(math.atan2(dx, -dz)) - p.yaw)) < 55 and los(p.x, p.z, a.x, a.z):
                    self.spotted[(p.team, id(a))] = self.time

    # ------------------ наблюдение ------------------
    def spec_candidates(self):
        p = self.player
        c = [a for a in self.actors if a.alive and a.team == p.team and a is not p]
        return c or [a for a in self.actors if a.alive and a is not p]

    def spec_cycle(self, d):
        c = self.spec_candidates()
        if not c:
            self.spec = None
            return
        i = c.index(self.spec) if self.spec in c else -1
        self.spec = c[(i + d) % len(c)]

    def ensure_spec(self):
        p = self.player
        if p.alive:
            self.spec = None
            return
        s = self.spec
        if s is None or not s.alive or s is p:
            k = p.killer
            c = self.spec_candidates()
            if self.mode == "dm" and k is not None and k.alive and k is not p:
                self.spec = k
            else:
                self.spec = c[0] if c else None

    def camera(self):
        p = self.player
        if p.alive:
            e = p.eye
            self.cam = [e[0], e[1], e[2], p.yaw, p.pitch]
            return self.cam
        s = self.spec
        if s is not None and s.alive:
            tx, ty, tz, tyaw, tp = s.x, EYE_H, s.z, s.yaw, s.pitch
            c = self.cam if self.cam else [tx, ty, tz, tyaw, tp]
            k = min(1.0, self.dt * 10)
            c[0] += (tx - c[0]) * k
            c[1] += (ty - c[1]) * k
            c[2] += (tz - c[2]) * k
            c[3] += ang(tyaw - c[3]) * min(1.0, self.dt * 12)
            c[4] += (tp - c[4]) * k
            self.cam = c
            return c
        if not self.cam:
            self.cam = [p.x, 1.2, p.z, p.yaw, 10.0]
        return self.cam

    # ------------------ обновление ------------------
    def update_fx(self, dt):
        self.time += dt
        self.dt = dt
        newp = []
        for q in self.particles:
            q[6] -= dt
            q[4] -= 9.0 * dt
            q[0] += q[3] * dt; q[1] += q[4] * dt; q[2] += q[5] * dt
            if q[1] < 0.03:
                q[1], q[4], q[3], q[5] = 0.03, 0.0, q[3] * 0.4, q[5] * 0.4
            if q[6] > 0:
                newp.append(q)
        self.particles = newp[-600:]
        for t in self.tracers:
            t[6] -= dt
        self.tracers = [t for t in self.tracers if t[6] > 0]
        for lst in (self.feed, self.popups):
            for f in lst:
                f[1] -= dt
        self.feed = [f for f in self.feed if f[1] > 0]
        self.popups = [f for f in self.popups if f[1] > 0]
        self.hitmark = max(0, self.hitmark - dt)
        self.hitmark_kill = max(0, self.hitmark_kill - dt)
        self.flash = max(0, self.flash - dt * 0.8)
        self.buy_msg_t = max(0, self.buy_msg_t - dt)
        for a in self.actors:
            a.prot = max(0, a.prot - dt)
            if not a.alive:
                a.death_t += dt

    def noise(self, dt):
        p = self.player
        self.noise_t -= dt
        if self.noise_t <= 0:
            self.noise_t = 0.4
            if p.alive and p.speed > 4.2:
                for a in self.bots:
                    if a.alive and a.team != p.team and math.hypot(a.x - p.x, a.z - p.z) < 30:
                        a.heard = (p.x, p.z, self.time)

    def update(self, dt, keys, mouse):
        self.update_fx(dt)
        p = self.player
        p.scoped = bool(p.alive and p.wep.get("scope") and mouse[2] and p.reload_t <= 0 and not self.menu_open
                        and self.state == "play")
        if self.mode == "dm":
            self.update_dm(dt, keys, mouse)
        else:
            self.update_bomb(dt, keys, mouse)
        self.ensure_spec()

    def update_bomb(self, dt, keys, mouse):
        p = self.player
        st = self.state
        if st == "freeze":
            p.update(dt, keys, self, False)
            self.timer -= dt
            if self.timer <= 0:
                self.state = "play"
                self.menu_open = False
        elif st == "play":
            ok = not self.menu_open
            p.update(dt, keys, self, ok)
            if ok:
                p.try_fire(self, bool(mouse[0]) and p.alive)
            self.noise(dt)
            b = self.bomb
            b["plant_flag"] = b["def_flag"] = False
            if ok and keys[K_e] and p.alive:
                self.plant_progress(p, dt, True, p.speed < 0.6)
                self.defuse_progress(p, dt, True)
            for bot in self.bots:
                bot.update(dt, self)
            if b["state"] == "planted":
                if b["defuser"] is None or not b["defuser"].alive:
                    self.assign_defuser()
                b["timer"] -= dt
                if b["timer"] <= 0 and self.state == "play":
                    self.explode()
            else:
                self.round_time -= dt
            if not b["plant_flag"]:
                b["plant_prog"] = 0.0
            if not b["def_flag"]:
                b["def_prog"] = 0.0
            self.player_vision()
            if self.state == "play":
                ct, tt = self.alive(0), self.alive(1)
                planted = b["state"] == "planted"
                if ct == 0:
                    self.end_round(1, "T победили: все CT уничтожены", "elim")
                elif tt == 0 and not planted:
                    self.end_round(0, "CT победили: все T уничтожены", "elim")
                elif not planted and self.round_time <= 0:
                    self.end_round(0, "Время вышло: победа CT", "time")
        elif st == "end":
            self.timer -= dt
            if self.timer <= 0:
                if self.over_text:
                    self.state = "over"
                else:
                    self.new_round()

    def update_dm(self, dt, keys, mouse):
        p = self.player
        if self.state == "over":
            return
        ok = not self.menu_open
        p.update(dt, keys, self, ok)
        if ok:
            p.try_fire(self, bool(mouse[0]) and p.alive)
        self.noise(dt)
        for bot in self.bots:
            bot.update(dt, self)
        for a in self.actors:
            if not a.alive and a.respawn_t > 0:
                a.respawn_t -= dt
                if a.respawn_t <= 0:
                    self.dm_spawn(a)
        self.player_vision()
        self.time_left -= dt
        if self.time_left <= 0 or max(self.score) >= DM_KILLS:
            self.state = "over"
            w = 0 if self.score[0] > self.score[1] else 1 if self.score[1] > self.score[0] else None
            self.over_text = ("Ничья" if w is None else f"Победили {TEAM_NAME[w]}") + f"  ({self.score[0]}:{self.score[1]})"
            self.menu_open = False


# =====================================================================
#                           ГРАФИКА: ТЕКСТУРЫ
# =====================================================================
def _noise(s, amt, n):
    w, h = s.get_size()
    for _ in range(n):
        x, y = random.randrange(w), random.randrange(h)
        c = s.get_at((x, y))
        d = random.randint(-amt, amt)
        s.set_at((x, y), (max(0, min(255, c[0] + d)), max(0, min(255, c[1] + d)), max(0, min(255, c[2] + d))))


def _tint(c, v):
    return tuple(max(0, min(255, k + v)) for k in c)


def tex_wall(th):
    s = pygame.Surface((256, 256))
    s.fill(th["mortar"])
    for row in range(8):
        off = 0 if row % 2 == 0 else 32
        for col in range(-1, 5):
            v = random.randint(-14, 14)
            pygame.draw.rect(s, _tint(th["wall"], v), (col * 64 + off + 2, row * 32 + 2, 60, 28))
            pygame.draw.rect(s, _tint(th["wall"], v + 18), (col * 64 + off + 2, row * 32 + 2, 60, 4))
    _noise(s, 18, 9000)
    return s


def tex_floor(th):
    s = pygame.Surface((256, 256))
    s.fill(th["grout"])
    for gz in range(4):
        for gx in range(4):
            pygame.draw.rect(s, _tint(th["floor"], random.randint(-12, 12)), (gx * 64 + 3, gz * 64 + 3, 58, 58), border_radius=6)
    _noise(s, 20, 12000)
    return s


def tex_crate(th):
    s = pygame.Surface((256, 256))
    s.fill(th["crate"])
    for i in range(1, 5):
        pygame.draw.line(s, _tint(th["crate"], -45), (i * 51, 0), (i * 51, 255), 3)
    pygame.draw.rect(s, th["frame"], (0, 0, 256, 256), 22)
    pygame.draw.rect(s, _tint(th["crate"], -25), (22, 22, 212, 212), 4)
    pygame.draw.line(s, th["frame"], (22, 22), (234, 234), 14)
    pygame.draw.line(s, th["frame"], (234, 22), (22, 234), 14)
    _noise(s, 16, 9000)
    return s


def tex_roof(th):
    s = pygame.Surface((256, 256))
    s.fill(th["roof"])
    for i in range(0, 256, 64):
        pygame.draw.line(s, _tint(th["roof"], -35), (i, 0), (i, 255), 3)
        pygame.draw.line(s, _tint(th["roof"], -35), (0, i), (255, i), 3)
    _noise(s, 14, 8000)
    return s


def tex_floor2(th):
    """Площадки у точек A/B: светлая плитка помельче."""
    s = pygame.Surface((256, 256))
    s.fill(th["grout"])
    for gz in range(8):
        for gx in range(8):
            pygame.draw.rect(s, _tint(th["floor"], random.randint(-10, 10) + 16), (gx * 32 + 2, gz * 32 + 2, 28, 28))
    _noise(s, 18, 12000)
    return s


def tex_floor3(th):
    """Зоны спавна: тёмный бетон с швами."""
    s = pygame.Surface((256, 256))
    base = _tint(th["floor"], -34)
    s.fill(base)
    for i in range(0, 256, 128):
        pygame.draw.line(s, _tint(base, -28), (i, 0), (i, 255), 4)
        pygame.draw.line(s, _tint(base, -28), (0, i), (255, i), 4)
    for _ in range(40):
        x, y = random.randrange(256), random.randrange(256)
        pygame.draw.circle(s, _tint(base, random.randint(-14, 10)), (x, y), random.randint(4, 14))
    _noise(s, 22, 14000)
    return s


def tex_container(th):
    """Серый гофрированный металл (цвет контейнера задаётся glColor)."""
    s = pygame.Surface((256, 256))
    s.fill((200, 200, 200))
    for i in range(0, 256, 16):
        pygame.draw.rect(s, (226, 226, 226), (i + 2, 0, 5, 256))
        pygame.draw.rect(s, (160, 160, 160), (i + 9, 0, 4, 256))
    pygame.draw.rect(s, (120, 120, 120), (0, 0, 256, 256), 8)
    pygame.draw.line(s, (90, 90, 90), (128, 0), (128, 255), 3)
    _noise(s, 16, 8000)
    return s


def upload(s):
    w, h = s.get_size()
    data = pygame.image.tostring(s, "RGB", False)
    t = glGenTextures(1)
    glBindTexture(GL_TEXTURE_2D, t)
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, GL_REPEAT)
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, GL_REPEAT)
    gluBuild2DMipmaps(GL_TEXTURE_2D, 3, w, h, GL_RGB, GL_UNSIGNED_BYTE, data)
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR_MIPMAP_LINEAR)
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_LINEAR)
    return t


# =====================================================================
#                           ГРАФИКА: ПРИМИТИВЫ
# =====================================================================
def box(x0, y0, z0, x1, y1, z1, c=(1, 1, 1), t=1.0):
    glColor3f(*c)
    glBegin(GL_QUADS)
    glNormal3f(0, 1, 0)
    glTexCoord2f(x0 * t, z0 * t); glVertex3f(x0, y1, z0)
    glTexCoord2f(x1 * t, z0 * t); glVertex3f(x1, y1, z0)
    glTexCoord2f(x1 * t, z1 * t); glVertex3f(x1, y1, z1)
    glTexCoord2f(x0 * t, z1 * t); glVertex3f(x0, y1, z1)
    glNormal3f(0, -1, 0)
    glTexCoord2f(x0 * t, z0 * t); glVertex3f(x0, y0, z0)
    glTexCoord2f(x0 * t, z1 * t); glVertex3f(x0, y0, z1)
    glTexCoord2f(x1 * t, z1 * t); glVertex3f(x1, y0, z1)
    glTexCoord2f(x1 * t, z0 * t); glVertex3f(x1, y0, z0)
    glNormal3f(1, 0, 0)
    glTexCoord2f(z0 * t, y0 * t); glVertex3f(x1, y0, z0)
    glTexCoord2f(z1 * t, y0 * t); glVertex3f(x1, y0, z1)
    glTexCoord2f(z1 * t, y1 * t); glVertex3f(x1, y1, z1)
    glTexCoord2f(z0 * t, y1 * t); glVertex3f(x1, y1, z0)
    glNormal3f(-1, 0, 0)
    glTexCoord2f(z0 * t, y0 * t); glVertex3f(x0, y0, z0)
    glTexCoord2f(z0 * t, y1 * t); glVertex3f(x0, y1, z0)
    glTexCoord2f(z1 * t, y1 * t); glVertex3f(x0, y1, z1)
    glTexCoord2f(z1 * t, y0 * t); glVertex3f(x0, y0, z1)
    glNormal3f(0, 0, 1)
    glTexCoord2f(x0 * t, y0 * t); glVertex3f(x0, y0, z1)
    glTexCoord2f(x0 * t, y1 * t); glVertex3f(x0, y1, z1)
    glTexCoord2f(x1 * t, y1 * t); glVertex3f(x1, y1, z1)
    glTexCoord2f(x1 * t, y0 * t); glVertex3f(x1, y0, z1)
    glNormal3f(0, 0, -1)
    glTexCoord2f(x0 * t, y0 * t); glVertex3f(x0, y0, z0)
    glTexCoord2f(x1 * t, y0 * t); glVertex3f(x1, y0, z0)
    glTexCoord2f(x1 * t, y1 * t); glVertex3f(x1, y1, z0)
    glTexCoord2f(x0 * t, y1 * t); glVertex3f(x0, y1, z0)
    glEnd()


def limb(p0, p1, w, c):
    """Параллелепипед между двумя точками (руки, ноги)."""
    dx, dy, dz = p1[0] - p0[0], p1[1] - p0[1], p1[2] - p0[2]
    L = math.sqrt(dx * dx + dy * dy + dz * dz)
    if L < 1e-6:
        return
    ux, uy, uz = dx / L, dy / L, dz / L
    ax, az = -uz, ux
    s = math.hypot(ax, az)
    glPushMatrix()
    glTranslatef(*p0)
    if s > 1e-6:
        glRotatef(math.degrees(math.acos(max(-1.0, min(1.0, -uy)))), ax, 0, az)
    elif uy > 0:
        glRotatef(180, 1, 0, 0)
    box(-w, -L, -w, w, 0, w, c)
    glPopMatrix()


def ik(S_, T, l1, l2, hint):
    dx, dy, dz = T[0] - S_[0], T[1] - S_[1], T[2] - S_[2]
    dl = math.sqrt(dx * dx + dy * dy + dz * dz) + 1e-9
    u = (dx / dl, dy / dl, dz / dl)
    d = max(0.05, min(dl, l1 + l2 - 0.02))
    along = (l1 * l1 - l2 * l2 + d * d) / (2 * d)
    h = math.sqrt(max(0.0, l1 * l1 - along * along))
    dot = hint[0] * u[0] + hint[1] * u[1] + hint[2] * u[2]
    hp = (hint[0] - u[0] * dot, hint[1] - u[1] * dot, hint[2] - u[2] * dot)
    hl = math.sqrt(hp[0] ** 2 + hp[1] ** 2 + hp[2] ** 2) + 1e-9
    elbow = (S_[0] + u[0] * along + hp[0] / hl * h, S_[1] + u[1] * along + hp[1] / hl * h, S_[2] + u[2] * along + hp[2] / hl * h)
    hand = (S_[0] + u[0] * d, S_[1] + u[1] * d, S_[2] + u[2] * d)
    return elbow, hand


def draw_gun(w, skin=0, flash=False):
    for b in gun_boxes(w, skin):
        box(*b)
    if flash and w["cls"] != "knife":
        tip = TIPS[w["cls"]]
        glDisable(GL_LIGHTING)
        box(-0.03, 0.0, tip, 0.03, 0.08, tip + 0.18, (1.0, 0.85, 0.3))
        glEnable(GL_LIGHTING)


FORE = {"pistol": 0.06, "smg": 0.22, "rifle": 0.30, "sniper": 0.30, "shotgun": 0.28, "lmg": 0.30}
SKIN_TONE = (0.82, 0.66, 0.53)


def draw_actor(a, t_now):
    sk = (CT_SKINS if a.team == 0 else T_SKINS)[a.cskin % 3]
    glPushMatrix()
    glTranslatef(a.x, 0, a.z)
    glDisable(GL_LIGHTING)
    glDepthMask(GL_FALSE)
    glColor4f(0, 0, 0, 0.35)
    glBegin(GL_TRIANGLE_FAN)
    glVertex3f(0, 0.03, 0)
    for i in range(17):
        tt = i / 16 * 2 * math.pi
        glVertex3f(math.cos(tt) * 0.5, 0.03, math.sin(tt) * 0.5)
    glEnd()
    glDepthMask(GL_TRUE)
    glEnable(GL_LIGHTING)
    glRotatef(180 - a.yaw, 0, 1, 0)
    if not a.alive:
        glRotatef(-min(90.0, a.death_t * 260), 1, 0, 0)
    mv = a.alive and a.moving
    # ноги
    for side in (-1, 1):
        sw = math.sin(a.phase + (0 if side < 0 else math.pi)) * 0.6 if mv else 0.0
        hip = (side * 0.115, 0.92, 0.0)
        knee = (hip[0], hip[1] - 0.45 * math.cos(sw), hip[2] + 0.45 * math.sin(sw))
        sh = sw - max(0.0, -sw) * 1.2
        ankle = (knee[0], knee[1] - 0.45 * math.cos(sh), knee[2] + 0.45 * math.sin(sh))
        limb(hip, knee, 0.085, sk["pants"])
        limb(knee, ankle, 0.07, sk["pants"])
        box(ankle[0] - 0.08, max(0.0, ankle[1] - 0.04), ankle[2] - 0.09, ankle[0] + 0.08, ankle[1] + 0.07, ankle[2] + 0.17, (0.08, 0.08, 0.08))
    # торс
    box(-0.21, 0.86, -0.12, 0.21, 1.02, 0.12, (0.1, 0.1, 0.1))
    box(-0.24, 1.0, -0.15, 0.24, 1.45, 0.15, sk["body"])
    box(-0.26, 1.04, -0.17, 0.26, 1.42, 0.17, sk["vest"])
    for px in (-0.19, -0.04, 0.11):
        box(px, 1.05, 0.17, px + 0.10, 1.20, 0.22, _tint3(sk["vest"], 0.08))
    box(-0.34, 1.36, -0.08, -0.20, 1.47, 0.08, sk["vest"])
    box(0.20, 1.36, -0.08, 0.34, 1.47, 0.08, sk["vest"])
    if sk["pack"]:
        box(-0.18, 1.05, -0.30, 0.18, 1.40, -0.15, _tint3(sk["body"], -0.05))
    # голова
    box(-0.06, 1.45, -0.06, 0.06, 1.53, 0.06, SKIN_TONE)
    box(-0.12, 1.52, -0.12, 0.12, 1.76, 0.12, SKIN_TONE)
    box(-0.07, 1.63, 0.118, -0.03, 1.66, 0.13, (0.05, 0.05, 0.05))
    box(0.03, 1.63, 0.118, 0.07, 1.66, 0.13, (0.05, 0.05, 0.05))
    hd, hc = sk["head"], sk["hc"]
    if hd == "helmet":
        box(-0.145, 1.66, -0.145, 0.145, 1.82, 0.145, hc)
        box(-0.145, 1.62, -0.145, 0.145, 1.66, -0.1, hc)
    elif hd == "beret":
        box(-0.15, 1.73, -0.15, 0.15, 1.78, 0.15, hc)
        box(-0.13, 1.70, -0.14, 0.13, 1.73, 0.13, hc)
    elif hd == "cap":
        box(-0.13, 1.71, -0.13, 0.13, 1.79, 0.13, hc)
        box(-0.12, 1.71, 0.12, 0.12, 1.73, 0.24, hc)
    elif hd == "wrap":
        box(-0.135, 1.67, -0.135, 0.135, 1.79, 0.135, hc)
        box(-0.135, 1.52, -0.135, 0.135, 1.62, 0.135, hc)
    else:
        box(-0.13, 1.71, -0.13, 0.13, 1.79, 0.13, hc)
        box(-0.125, 1.52, 0.0, 0.125, 1.62, 0.125, hc)
    # оружие и руки
    w = a.wep
    G = (-0.10, 1.10, 0.22)
    skin_wp = getattr(a, "wskin", 0)
    glPushMatrix()
    glTranslatef(*G)
    draw_gun(w, skin_wp, a.alive and a.flash > 0)
    glPopMatrix()
    r_sh, l_sh = (-0.30, 1.40, 0.0), (0.30, 1.40, 0.0)
    cls = w["cls"]
    r_el, r_hand = ik(r_sh, G, 0.33, 0.32, (-1.0, -1.0, -0.3))
    if cls == "knife":
        l_target = (0.32, 0.86, 0.05)
    else:
        l_target = (-0.04, 1.06, 0.22 + FORE[cls])
    l_el, l_hand = ik(l_sh, l_target, 0.33, 0.32, (1.0, -1.0, -0.3))
    for (s_, e_, h_) in ((r_sh, r_el, r_hand), (l_sh, l_el, l_hand)):
        limb(s_, e_, 0.06, sk["body"])
        limb(e_, h_, 0.052, sk["body"])
        box(h_[0] - 0.05, h_[1] - 0.05, h_[2] - 0.05, h_[0] + 0.05, h_[1] + 0.05, h_[2] + 0.05, (0.1, 0.1, 0.1))
    glPopMatrix()


def _tint3(c, v):
    return (max(0, min(1, c[0] + v)), max(0, min(1, c[1] + v)), max(0, min(1, c[2] + v)))


def draw_bomb(b, t):
    if not b or b["state"] != "planted":
        return
    x, z = b["pos"]
    glPushMatrix()
    glTranslatef(x, 0, z)
    box(-0.28, 0.0, -0.2, 0.28, 0.17, 0.2, (0.18, 0.2, 0.15))
    box(-0.24, 0.17, -0.16, -0.04, 0.2, 0.16, (0.08, 0.08, 0.08))
    rate = 2.0 + max(0.0, (BOMB_TIME - b["timer"]) / BOMB_TIME) * 8.0
    if int(t * rate) % 2 == 0:
        glDisable(GL_LIGHTING)
        box(0.05, 0.17, -0.05, 0.15, 0.22, 0.05, (1.0, 0.1, 0.05))
        glEnable(GL_LIGHTING)
    glPopMatrix()


# =====================================================================
#                      ГРАФИКА: МИР / НЕБО / ПОДГОТОВКА
# =====================================================================
A_ = {}


def prism(cx, cz, r, y0, y1, col, n=10, cap=None):
    """Многогранная колонна (бочка)."""
    pts = [(cx + math.cos(k / n * 2 * math.pi) * r, cz + math.sin(k / n * 2 * math.pi) * r) for k in range(n)]
    glColor3f(*col)
    glBegin(GL_QUADS)
    for k in range(n):
        (xa, za), (xb, zb) = pts[k], pts[(k + 1) % n]
        am = (k + 0.5) / n * 2 * math.pi
        glNormal3f(math.cos(am), 0, math.sin(am))
        glVertex3f(xa, y0, za); glVertex3f(xb, y0, zb); glVertex3f(xb, y1, zb); glVertex3f(xa, y1, za)
    glEnd()
    if cap is not None:
        glColor3f(*cap)
        glNormal3f(0, 1, 0)
        glBegin(GL_POLYGON)
        for (x, z) in pts:
            glVertex3f(x, y1, z)
        glEnd()


def merge_rects(chs):
    """Склеиваем клетки с символами из chs в прямоугольники (меньше геометрии)."""
    seen = set()
    out = []
    for z in range(MH):
        for x in range(MW):
            if MAP[z][x] in chs and (x, z) not in seen:
                x1 = x
                while x1 + 1 < MW and MAP[z][x1 + 1] in chs and (x1 + 1, z) not in seen:
                    x1 += 1
                z1 = z
                while z1 + 1 < MH and all(MAP[z1 + 1][xx] in chs and (xx, z1 + 1) not in seen for xx in range(x, x1 + 1)):
                    z1 += 1
                for zz in range(z, z1 + 1):
                    for xx in range(x, x1 + 1):
                        seen.add((xx, zz))
                out.append((x, z, x1 + 1, z1 + 1))
    return out


def wall_runs():
    """Видимые грани стен, склеенные в полосы: (сторона, плоскость, от, до)."""
    def fl(x, z):
        return 0 <= x < MW and 0 <= z < MH and MAP[z][x] != "#"
    runs = []
    for z in range(MH):
        for side, dz in (("N", -1), ("S", 1)):
            x = 0
            while x < MW:
                if MAP[z][x] == "#" and fl(x, z + dz):
                    x0 = x
                    while x < MW and MAP[z][x] == "#" and fl(x, z + dz):
                        x += 1
                    runs.append((side, z if side == "N" else z + 1, x0, x))
                else:
                    x += 1
    for x in range(MW):
        for side, dx in (("W", -1), ("E", 1)):
            z = 0
            while z < MH:
                if MAP[z][x] == "#" and fl(x + dx, z):
                    z0 = z
                    while z < MH and MAP[z][x] == "#" and fl(x + dx, z):
                        z += 1
                    runs.append((side, x if side == "W" else x + 1, z0, z))
                else:
                    z += 1
    return runs


def vquad(side, plane, a0, a1, y0, y1, off=0.0, t=0.25):
    """Вертикальный прямоугольник на грани стены (смещён наружу на off)."""
    if side in ("N", "S"):
        z = plane - off if side == "N" else plane + off
        glNormal3f(0, 0, -1 if side == "N" else 1)
        glTexCoord2f(a0 * t, y0 * t); glVertex3f(a0, y0, z)
        glTexCoord2f(a1 * t, y0 * t); glVertex3f(a1, y0, z)
        glTexCoord2f(a1 * t, y1 * t); glVertex3f(a1, y1, z)
        glTexCoord2f(a0 * t, y1 * t); glVertex3f(a0, y1, z)
    else:
        x = plane - off if side == "W" else plane + off
        glNormal3f(-1 if side == "W" else 1, 0, 0)
        glTexCoord2f(a0 * t, y0 * t); glVertex3f(x, y0, a0)
        glTexCoord2f(a1 * t, y0 * t); glVertex3f(x, y0, a1)
        glTexCoord2f(a1 * t, y1 * t); glVertex3f(x, y1, a1)
        glTexCoord2f(a0 * t, y1 * t); glVertex3f(x, y1, a0)


def hquad(side, plane, a0, a1, y, off, w, up):
    """Горизонтальная полочка (верх плинтуса / низ карниза), выступает на off."""
    if side in ("N", "S"):
        za = plane - off if side == "N" else plane
        zb = plane if side == "N" else plane + off
        glNormal3f(0, 1 if up else -1, 0)
        glVertex3f(a0, y, za); glVertex3f(a1, y, za); glVertex3f(a1, y, zb); glVertex3f(a0, y, zb)
    else:
        xa = plane - off if side == "W" else plane
        xb = plane if side == "W" else plane + off
        glNormal3f(0, 1 if up else -1, 0)
        glVertex3f(xa, y, a0); glVertex3f(xa, y, a1); glVertex3f(xb, y, a1); glVertex3f(xb, y, a0)


LETTERS = {
    "A": [".###.", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"],
    "B": ["####.", "#...#", "#...#", "####.", "#...#", "#...#", "####."],
}


def draw_site_marks(sites):
    """Жёлтые буквы и кольцо на земле у точек закладки."""
    glDisable(GL_TEXTURE_2D)
    glNormal3f(0, 1, 0)
    for (lab, (cx, cz), r) in sites:
        mx, mz = cx + 0.5, cz + 0.5
        glColor3f(0.95, 0.8, 0.12)
        glBegin(GL_QUADS)
        for row, line in enumerate(LETTERS.get(lab, LETTERS["A"])):
            for col, ch in enumerate(line):
                if ch == "#":
                    x0, z0 = mx + (col - 2.5) * 0.9, mz + (row - 3.5) * 0.9
                    glVertex3f(x0, 0.03, z0); glVertex3f(x0 + 0.9, 0.03, z0)
                    glVertex3f(x0 + 0.9, 0.03, z0 + 0.9); glVertex3f(x0, 0.03, z0 + 0.9)
        rr = min(7.5, r * 0.75)
        n = 56
        for k in range(n):
            if k % 2:
                continue
            a0, a1 = k / n * 2 * math.pi, (k + 1) / n * 2 * math.pi
            ax, az = mx + math.cos(a0) * rr, mz + math.sin(a0) * rr
            bx, bz = mx + math.cos(a1) * rr, mz + math.sin(a1) * rr
            ix, iz = math.cos((a0 + a1) / 2) * 0.22, math.sin((a0 + a1) / 2) * 0.22
            glVertex3f(ax - ix, 0.03, az - iz); glVertex3f(bx - ix, 0.03, bz - iz)
            glVertex3f(bx + ix, 0.03, bz + iz); glVertex3f(ax + ix, 0.03, az + iz)
        glEnd()


def build_assets():
    for k in ("main", "roof", "radar"):
        if k in A_:
            glDeleteLists(A_[k], 1)
    for t in A_.get("tex", {}).values():
        glDeleteTextures([t])
    th = THEME
    tex = {k: upload(f(th)) for k, f in (("wall", tex_wall), ("floor", tex_floor), ("crate", tex_crate), ("roof", tex_roof),
                                          ("floor2", tex_floor2), ("floor3", tex_floor3), ("cont", tex_container))}
    A_["tex"] = tex
    rnd = random.Random(7)
    zone = [[None] * MW for _ in range(MH)]
    for (x0, z0, x1, z1, nm) in CUR["zones"]:
        for z in range(z0, z1):
            for x in range(x0, x1):
                zone[z][x] = nm
    L = glGenLists(1)
    glNewList(L, GL_COMPILE)
    glEnable(GL_TEXTURE_2D)
    glColor3f(1, 1, 1)
    glNormal3f(0, 1, 0)
    # --- пол (по зонам) ---
    for nm, key in ((None, "floor"), ("floor2", "floor2"), ("floor3", "floor3")):
        glBindTexture(GL_TEXTURE_2D, tex[key])
        glBegin(GL_QUADS)
        for z in range(MH):
            row = MAP[z]
            for x in range(MW):
                if row[x] != "#" and zone[z][x] == nm:
                    glTexCoord2f(x * .25, z * .25); glVertex3f(x, 0, z)
                    glTexCoord2f((x + 1) * .25, z * .25); glVertex3f(x + 1, 0, z)
                    glTexCoord2f((x + 1) * .25, (z + 1) * .25); glVertex3f(x + 1, 0, z + 1)
                    glTexCoord2f(x * .25, (z + 1) * .25); glVertex3f(x, 0, z + 1)
        if nm is None:
            for (a, b, c2, d2) in [(-150, -150, MW + 150, 0), (-150, MH, MW + 150, MH + 150), (-150, 0, 0, MH), (MW, 0, MW + 150, MH)]:
                glTexCoord2f(a * .25, b * .25); glVertex3f(a, -0.02, b)
                glTexCoord2f(c2 * .25, b * .25); glVertex3f(c2, -0.02, b)
                glTexCoord2f(c2 * .25, d2 * .25); glVertex3f(c2, -0.02, d2)
                glTexCoord2f(a * .25, d2 * .25); glVertex3f(a, -0.02, d2)
        glEnd()
    # --- стены: полосы, плинтус, карниз, окна ---
    glBindTexture(GL_TEXTURE_2D, tex["wall"])
    runs = wall_runs()
    glBegin(GL_QUADS)
    for (side, plane, a0, a1) in runs:
        v = rnd.uniform(0.88, 1.0)
        glColor3f(v, v, v)
        vquad(side, plane, a0, a1, 0, WALL_H)
    glColor3f(0.72, 0.70, 0.68)                       # плинтус
    for (side, plane, a0, a1) in runs:
        vquad(side, plane, a0, a1, 0, 0.32, 0.07)
        hquad(side, plane, a0, a1, 0.32, 0.07, 0, True)
    glColor3f(0.92, 0.90, 0.86)                       # карниз
    for (side, plane, a0, a1) in runs:
        vquad(side, plane, a0, a1, WALL_H - 0.28, WALL_H, 0.09)
        hquad(side, plane, a0, a1, WALL_H - 0.28, 0.09, 0, False)
    glEnd()
    # верх стен (сплошными прямоугольниками)
    glBegin(GL_QUADS)
    glColor3f(0.8, 0.8, 0.8)
    glNormal3f(0, 1, 0)
    for (x0, z0, x1, z1) in merge_rects("#"):
        glTexCoord2f(x0 * .25, z0 * .25); glVertex3f(x0, WALL_H, z0)
        glTexCoord2f(x1 * .25, z0 * .25); glVertex3f(x1, WALL_H, z0)
        glTexCoord2f(x1 * .25, z1 * .25); glVertex3f(x1, WALL_H, z1)
        glTexCoord2f(x0 * .25, z1 * .25); glVertex3f(x0, WALL_H, z1)
    glEnd()
    # окна / проёмы на стенах (тёмное стекло в рамке)
    glDisable(GL_TEXTURE_2D)
    glBegin(GL_QUADS)
    for (side, plane, a0, a1) in runs:
        for k in range(a0, a1):
            if k - a0 >= 1 and k + 1 < a1 and (k * 7 + plane * 13 + a0) % 11 == 0:
                glColor3f(0.85, 0.85, 0.82)
                vquad(side, plane, k + 0.12, k + 0.88, 1.55, 2.75, 0.03)
                glColor3f(*th["win"])
                vquad(side, plane, k + 0.2, k + 0.8, 1.65, 2.65, 0.05)
    glEnd()
    # --- укрытия ---
    glEnable(GL_TEXTURE_2D)
    glBindTexture(GL_TEXTURE_2D, tex["crate"])
    for z in range(MH):
        for x in range(MW):
            ch = MAP[z][x]
            if ch == "c":
                v = rnd.uniform(0.86, 1.0)
                box(x + 0.03, 0, z + 0.03, x + 0.97, CRATE_H, z + 0.97, (v, v, v), 0.8)
            elif ch == "C":
                v = rnd.uniform(0.86, 1.0)
                box(x + 0.03, 0, z + 0.03, x + 0.97, CRATE_H, z + 0.97, (v, v, v), 0.8)
                v = rnd.uniform(0.80, 0.95)
                box(x + 0.05, CRATE_H, z + 0.05, x + 0.95, 2.5, z + 0.95, (v, v * 0.95, v * 0.9), 0.8)
    glBindTexture(GL_TEXTURE_2D, tex["cont"])
    pal = [(0.62, 0.20, 0.16), (0.17, 0.34, 0.55), (0.22, 0.45, 0.28), (0.78, 0.60, 0.16), (0.50, 0.50, 0.52), (0.45, 0.22, 0.12)]
    for (x0, z0, x1, z1) in merge_rects("K"):
        col = rnd.choice(pal)
        box(x0 + 0.04, 0, z0 + 0.04, x1 - 0.04, 2.7, z1 - 0.04, col, 0.5)
        box(x0 + 0.02, 2.6, z0 + 0.02, x1 - 0.02, 2.7, z1 - 0.02, (col[0] * 0.7, col[1] * 0.7, col[2] * 0.7), 0.5)
    glBindTexture(GL_TEXTURE_2D, tex["wall"])
    for (x0, z0, x1, z1) in merge_rects("l"):
        box(x0 + 0.05, 0, z0 + 0.05, x1 - 0.05, 1.1, z1 - 0.05, (0.82, 0.82, 0.8), 0.5)
        box(x0, 1.0, z0, x1, 1.1, z1, (0.95, 0.95, 0.92), 0.5)
    glDisable(GL_TEXTURE_2D)
    bc = th["barrel"]
    for z in range(MH):
        for x in range(MW):
            if MAP[z][x] == "b":
                col = bc[(x * 3 + z * 5) % len(bc)]
                prism(x + 0.5, z + 0.5, 0.40, 0, 0.95, col, 10, cap=(0.25, 0.25, 0.27))
                prism(x + 0.5, z + 0.5, 0.43, 0.28, 0.34, (col[0] * 0.6, col[1] * 0.6, col[2] * 0.6), 10)
                prism(x + 0.5, z + 0.5, 0.43, 0.62, 0.68, (col[0] * 0.6, col[1] * 0.6, col[2] * 0.6), 10)
    draw_site_marks(SITES)
    glEndList()
    A_["main"] = L
    # --- крыша и потолочные лампы (отдельным списком, в меню не рисуется) ---
    R = glGenLists(1)
    glNewList(R, GL_COMPILE)
    glEnable(GL_TEXTURE_2D)
    glBindTexture(GL_TEXTURE_2D, tex["roof"])
    glColor3f(1, 1, 1)
    glNormal3f(0, -1, 0)
    roofed = [[False] * MW for _ in range(MH)]
    if CUR["roof_all"]:
        for z in range(MH):
            for x in range(MW):
                roofed[z][x] = MAP[z][x] != "#"
    else:
        for (x0, z0, x1, z1) in CUR["roofs"]:
            for z in range(z0, z1):
                for x in range(x0, x1):
                    roofed[z][x] = True
    glBegin(GL_QUADS)
    for z in range(MH):
        for x in range(MW):
            if roofed[z][x] and MAP[z][x] != "#":
                glTexCoord2f(x * .25, z * .25); glVertex3f(x, WALL_H, z)
                glTexCoord2f(x * .25, (z + 1) * .25); glVertex3f(x, WALL_H, z + 1)
                glTexCoord2f((x + 1) * .25, (z + 1) * .25); glVertex3f(x + 1, WALL_H, z + 1)
                glTexCoord2f((x + 1) * .25, z * .25); glVertex3f(x + 1, WALL_H, z)
    glEnd()
    glDisable(GL_TEXTURE_2D)
    glDisable(GL_LIGHTING)
    glBegin(GL_QUADS)
    glColor3f(1.0, 0.98, 0.9)
    for z in range(2, MH - 2):
        for x in range(2, MW - 2):
            if roofed[z][x] and x % 8 == 4 and z % 7 == 3 and all(roofed[z + dz][x + dx] and MAP[z + dz][x + dx] != "#"
                                                                 for dx in (-1, 0, 1) for dz in (-1, 0, 1)):
                glVertex3f(x - 0.8, WALL_H - 0.02, z - 0.25); glVertex3f(x + 0.8, WALL_H - 0.02, z - 0.25)
                glVertex3f(x + 0.8, WALL_H - 0.02, z + 0.25); glVertex3f(x - 0.8, WALL_H - 0.02, z + 0.25)
    glEnd()
    glEnable(GL_LIGHTING)
    glEndList()
    A_["roof"] = R
    # --- радар ---
    RD = glGenLists(1)
    glNewList(RD, GL_COMPILE)
    c = RADAR_C
    glColor4f(0, 0, 0, 0.55)
    glBegin(GL_QUADS)
    glVertex2f(6, 6); glVertex2f(14 + MW * c, 6); glVertex2f(14 + MW * c, 14 + MH * c); glVertex2f(6, 14 + MH * c)
    glEnd()
    glBegin(GL_QUADS)
    for z in range(MH):
        for x in range(MW):
            ch = MAP[z][x]
            if ch == "#":
                continue
            if ch == ".":
                glColor4f(0.72, 0.68, 0.55, 1)
            else:
                glColor4f(0.5, 0.35, 0.2, 1)
            glVertex2f(10 + x * c, 10 + z * c); glVertex2f(10 + x * c + c, 10 + z * c)
            glVertex2f(10 + x * c + c, 10 + z * c + c); glVertex2f(10 + x * c, 10 + z * c + c)
    glEnd()
    glEndList()
    A_["radar"] = RD
    apply_theme()


def apply_theme():
    th = THEME
    glLightModelfv(GL_LIGHT_MODEL_AMBIENT, (*th["amb"], 1))
    glLightfv(GL_LIGHT0, GL_DIFFUSE, (*th["sun"], 1))
    glFogfv(GL_FOG_COLOR, (*th["fog"], 1))
    glFogf(GL_FOG_START, th["fog_range"][0])
    glFogf(GL_FOG_END, th["fog_range"][1])
    glClearColor(*th["fog"], 1)


def draw_sky():
    th = THEME
    glDisable(GL_LIGHTING); glDisable(GL_FOG); glDisable(GL_TEXTURE_2D)
    glDepthMask(GL_FALSE)
    R = 90.0

    def col(h):
        if h <= 0:
            return th["sky_hor"]
        if h <= 30:
            k = h / 30.0
            return tuple(lerp(th["sky_hor"][i], th["sky_mid"][i], k) for i in range(3))
        k = min(1.0, (h - 30) / 55.0)
        return tuple(lerp(th["sky_mid"][i], th["sky_top"][i], k) for i in range(3))
    hs = [-30, 0, 12, 30, 60, 85]
    for i in range(len(hs) - 1):
        h0, h1 = hs[i], hs[i + 1]
        r0 = math.sqrt(max(1.0, R * R - max(0, h0) ** 2))
        r1 = math.sqrt(max(1.0, R * R - max(0, h1) ** 2))
        glBegin(GL_QUAD_STRIP)
        for k in range(25):
            a = k / 24 * 2 * math.pi
            glColor3f(*col(h0)); glVertex3f(math.cos(a) * r0, h0, math.sin(a) * r0)
            glColor3f(*col(h1)); glVertex3f(math.cos(a) * r1, h1, math.sin(a) * r1)
        glEnd()
    glBegin(GL_TRIANGLE_FAN)
    glColor3f(*col(90)); glVertex3f(0, 90, 0)
    r = math.sqrt(R * R - 85 * 85)
    for k in range(25):
        a = k / 24 * 2 * math.pi
        glVertex3f(math.cos(a) * r, 85, math.sin(a) * r)
    glEnd()
    sd = th["sun_dir"]
    n = math.sqrt(sum(v * v for v in sd))
    glEnable(GL_POINT_SMOOTH)
    glPointSize(70)
    glBegin(GL_POINTS)
    glColor3f(*th["sun"])
    glVertex3f(sd[0] / n * 80, sd[1] / n * 80, sd[2] / n * 80)
    glEnd()
    glDepthMask(GL_TRUE)


def set_perspective(fov):
    glMatrixMode(GL_PROJECTION)
    glLoadIdentity()
    gluPerspective(fov, W / H, 0.08, 240)
    glMatrixMode(GL_MODELVIEW)


def render_world_cam(cx, cy, cz, yaw, pitch, fov, roofs=True):
    glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)
    set_perspective(fov)
    glLoadIdentity()
    glRotatef(pitch, 1, 0, 0)
    glRotatef(yaw, 0, 1, 0)
    draw_sky()
    glEnable(GL_LIGHTING); glEnable(GL_FOG)
    glTranslatef(-cx, -cy, -cz)
    sd = THEME["sun_dir"]
    glLightfv(GL_LIGHT0, GL_POSITION, (sd[0], sd[1], sd[2], 0.0))
    glCallList(A_["main"])
    if roofs:
        glCallList(A_["roof"])


def render_world_orbit(t):
    glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)
    set_perspective(60)
    glLoadIdentity()
    glRotatef(35, 1, 0, 0)
    glRotatef(math.degrees(t * 0.15), 0, 1, 0)
    draw_sky()
    glEnable(GL_LIGHTING); glEnable(GL_FOG)
    glLoadIdentity()
    cx, cz = MW / 2, MH / 2
    r = max(MW, MH) * 0.55
    gluLookAt(cx + math.cos(t * 0.15) * r, max(MW, MH) * 0.55, cz + math.sin(t * 0.15) * r, cx, 0.5, cz, 0, 1, 0)
    sd = THEME["sun_dir"]
    glLightfv(GL_LIGHT0, GL_POSITION, (sd[0], sd[1], sd[2], 0.0))
    glCallList(A_["main"])


def draw_viewmodel(a, bob, swing, skin):
    glClear(GL_DEPTH_BUFFER_BIT)
    glLoadIdentity()
    glLightfv(GL_LIGHT0, GL_POSITION, (0.3, 0.8, 0.6, 0.0))
    w = a.wep
    dip = 0.0
    if a.reload_t > 0:
        dip = 0.3 * math.sin(min(1.0, (w["reload"] - a.reload_t) / max(0.1, w["reload"])) * math.pi)
    kick = 0.06 if a.flash > 0 else 0.0
    bx, by = math.sin(bob) * 0.012, abs(math.cos(bob)) * 0.012
    glTranslatef(0.22 + bx, -0.26 + by - dip, -0.5 + kick)
    sk = (CT_SKINS if a.team == 0 else T_SKINS)[a.cskin % 3]
    if w["cls"] == "knife":
        glRotatef(-swing * 260, 1, 0, 0)
    glRotatef(180, 0, 1, 0)
    draw_gun(w, skin, a.flash > 0)
    box(-0.045, -0.14, -0.06, 0.045, -0.02, 0.06, (0.1, 0.1, 0.1))
    if w["cls"] != "knife":
        box(-0.045, -0.07, 0.22, 0.045, 0.0, 0.36, (0.1, 0.1, 0.1))
    box(-0.06, -0.20, -0.5, 0.06, -0.04, -0.06, sk["body"])


def draw_preview(wi, skin, t, x=1.15, y=-0.05):
    glClear(GL_DEPTH_BUFFER_BIT)
    set_perspective(60)
    glLoadIdentity()
    glEnable(GL_LIGHTING)
    glDisable(GL_FOG)
    glLightfv(GL_LIGHT0, GL_POSITION, (0.3, 0.8, 0.6, 0.0))
    glTranslatef(x, y, -2.0)
    glRotatef(15, 1, 0, 0)
    glRotatef(math.degrees(t * 0.8), 0, 1, 0)
    glScalef(1.6, 1.6, 1.6)
    glTranslatef(0, 0, -0.35)
    draw_gun(WEAPONS[wi], skin, False)
    glEnable(GL_FOG)


# =====================================================================
#                           ГРАФИКА: 2D / HUD
# =====================================================================
def begin2d():
    glDisable(GL_DEPTH_TEST); glDisable(GL_FOG); glDisable(GL_LIGHTING); glDisable(GL_TEXTURE_2D)
    glEnable(GL_BLEND)
    glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)
    glMatrixMode(GL_PROJECTION); glPushMatrix(); glLoadIdentity(); glOrtho(0, VW, VH, 0, -1, 1)
    glMatrixMode(GL_MODELVIEW); glPushMatrix(); glLoadIdentity()


def end2d():
    glPopMatrix()
    glMatrixMode(GL_PROJECTION); glPopMatrix(); glMatrixMode(GL_MODELVIEW)
    glDisable(GL_BLEND)
    glEnable(GL_DEPTH_TEST); glEnable(GL_FOG); glEnable(GL_LIGHTING)


def rect(x, y, w, h, c):
    glColor4f(*c)
    glBegin(GL_QUADS)
    glVertex2f(x, y); glVertex2f(x + w, y); glVertex2f(x + w, y + h); glVertex2f(x, y + h)
    glEnd()


def line(x0, y0, x1, y1, c, wd=2):
    glLineWidth(wd * S)
    glColor4f(*c)
    glBegin(GL_LINES)
    glVertex2f(x0, y0); glVertex2f(x1, y1)
    glEnd()


_tc = {}


def text(font, s, x, y, color=(255, 255, 255), center=False, right=False, shadow=True):
    key = (id(font), s, color)
    if key not in _tc:
        if len(_tc) > 500:
            _tc.clear()
        surf = font.render(s, True, color)
        w, h = surf.get_size()
        tex = glGenTextures(1)
        glBindTexture(GL_TEXTURE_2D, tex)
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR)
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_LINEAR)
        glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA, w, h, 0, GL_RGBA, GL_UNSIGNED_BYTE, pygame.image.tostring(surf, "RGBA", False))
        _tc[key] = (tex, w, h)
    tex, w, h = _tc[key]
    vw, vh = w / S, h / S
    if center:
        x -= vw / 2
    elif right:
        x -= vw
    glEnable(GL_TEXTURE_2D)
    glBindTexture(GL_TEXTURE_2D, tex)
    for (ox, a) in ([(2, 0.6)] if shadow else []) + [(0, 1.0)]:
        k = 0.0 if a < 1 else 1.0
        glColor4f(k, k, k, a)
        glBegin(GL_QUADS)
        glTexCoord2f(0, 0); glVertex2f(x + ox, y + ox)
        glTexCoord2f(1, 0); glVertex2f(x + vw + ox, y + ox)
        glTexCoord2f(1, 1); glVertex2f(x + vw + ox, y + vh + ox)
        glTexCoord2f(0, 1); glVertex2f(x + ox, y + vh + ox)
        glEnd()
    glDisable(GL_TEXTURE_2D)


def bar(x, y, w, h, frac, c, bg=(0.2, 0.2, 0.2, 0.9)):
    rect(x, y, w, h, bg)
    rect(x, y, w * max(0.0, min(1.0, frac)), h, c)


CROSS_COLORS = [(0.2, 1.0, 0.2), (1.0, 1.0, 1.0), (1.0, 0.2, 0.2), (0.2, 0.9, 1.0), (1.0, 0.9, 0.1)]


def draw_crosshair(m, ui):
    p = m.player
    cx, cy = VW / 2, VH / 2
    col = (*CROSS_COLORS[ui["cc"]], 1.0)
    gap = 5 + p.spread() * 650
    st = ui["cs"]
    if st in (0, 1):
        L = 10
        line(cx - gap - L, cy, cx - gap, cy, col); line(cx + gap, cy, cx + gap + L, cy, col)
        line(cx, cy - gap - L, cx, cy - gap, col); line(cx, cy + gap, cx, cy + gap + L, col)
    if st in (1, 2):
        rect(cx - 1.5, cy - 1.5, 3, 3, col)
    if st == 3:
        glLineWidth(2 * S); glColor4f(*col)
        glBegin(GL_LINE_LOOP)
        for i in range(32):
            t = i / 32 * 2 * math.pi
            glVertex2f(cx + math.cos(t) * (gap + 6), cy + math.sin(t) * (gap + 6))
        glEnd()
        rect(cx - 1, cy - 1, 2, 2, col)
    if m.hitmark > 0:
        c = (1, 0.2, 0.2, 1) if m.hitmark_kill > 0 else (1, 1, 1, 1)
        for sx, sy in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
            line(cx + sx * 8, cy + sy * 8, cx + sx * 15, cy + sy * 15, c)


def draw_scope():
    cx, cy, R = VW / 2, VH / 2, VH * 0.46
    glColor4f(0, 0, 0, 1)
    glBegin(GL_TRIANGLE_STRIP)
    for i in range(65):
        t = i / 64 * 2 * math.pi
        glVertex2f(cx + math.cos(t) * R, cy + math.sin(t) * R)
        glVertex2f(cx + math.cos(t) * 3000, cy + math.sin(t) * 3000)
    glEnd()
    line(0, cy, VW, cy, (0, 0, 0, 0.9), 1)
    line(cx, 0, cx, VH, (0, 0, 0, 0.9), 1)


def fmt_time(s):
    s = max(0, int(s))
    return f"{s // 60}:{s % 60:02d}"


def draw_hud(m, fonts, ui, mvp):
    p = m.player
    font, big, small = fonts
    pt = p.team
    if p.alive and not m.menu_open:
        if p.scoped:
            draw_scope()
        else:
            draw_crosshair(m, ui)
    # виньетка / урон / взрыв
    hv = 0.0
    if p.alive and p.hurt > 0:
        hv = p.hurt / 0.4
    if p.alive and p.hp < 30:
        hv = max(hv, 0.25 + 0.15 * math.sin(m.time * 6))
    for (x, y, w, h, vert) in ((0, 0, 170, VH, False), (VW - 170, 0, 170, VH, False), (0, 0, VW, 120, True), (0, VH - 120, VW, 120, True)):
        edge = (0.6, 0, 0, 0.35 + 0.55 * hv) if hv > 0 else (0, 0, 0, 0.38)
        inn = (edge[0], edge[1], edge[2], 0.0)
        glBegin(GL_QUADS)
        if not vert:
            c0, c1 = (edge, inn) if x == 0 else (inn, edge)
            glColor4f(*c0); glVertex2f(x, y); glColor4f(*c1); glVertex2f(x + w, y)
            glColor4f(*c1); glVertex2f(x + w, y + h); glColor4f(*c0); glVertex2f(x, y + h)
        else:
            c0, c1 = (edge, inn) if y == 0 else (inn, edge)
            glColor4f(*c0); glVertex2f(x, y); glColor4f(*c0); glVertex2f(x + w, y)
            glColor4f(*c1); glVertex2f(x + w, y + h); glColor4f(*c1); glVertex2f(x, y + h)
        glEnd()
    if m.flash > 0:
        rect(0, 0, VW, VH, (1, 0.9, 0.6, min(1.0, m.flash)))
    # радар
    glCallList(A_["radar"])
    c = RADAR_C
    for a in m.actors:
        if not a.alive or a is p:
            continue
        if a.team == pt or m.time - m.spotted.get((pt, id(a)), -99) < 1.8:
            col = (0.3, 0.55, 1, 1) if a.team == 0 else (1, 0.55, 0.2, 1)
            rect(10 + a.x * c - 2.5, 10 + a.z * c - 2.5, 5, 5, col)
    px, pz = 10 + p.x * c, 10 + p.z * c
    if p.alive:
        rect(px - 3, pz - 3, 6, 6, (1, 1, 1, 1))
        yw = math.radians(p.yaw)
        line(px, pz, px + math.sin(yw) * 14, pz - math.cos(yw) * 14, (1, 1, 1, 1))
    b = m.bomb
    if b and b["state"] == "planted" and int(m.time * 3) % 2 == 0:
        rect(10 + b["pos"][0] * c - 3.5, 10 + b["pos"][1] * c - 3.5, 7, 7, (1, 0.1, 0.1, 1))
    if m.mode == "bomb":
        for (lab, (sx, sz), r) in SITES:
            text(small, lab, 10 + (sx + 0.5) * c, 10 + (sz + 0.5) * c - 8, (255, 255, 120), center=True, shadow=False)
    # здоровье / броня / деньги
    hp = max(0, int(p.hp))
    hc = (255, 210, 60) if hp > 30 else (255, 70, 50)
    rect(16, VH - 100, 250, 82, (0, 0, 0, 0.45))
    text(big, f"HP {hp}", 28, VH - 106, hc)
    if p.armor > 0:
        text(small, f"{'Шлем+' if p.helmet else ''}Броня {int(p.armor)}", 30, VH - 56, (150, 190, 255))
    if m.mode == "bomb":
        text(font, f"$ {p.money}", 30, VH - 38, (120, 230, 120))
    # оружие / патроны
    rect(VW - 330, VH - 130, 314, 112, (0, 0, 0, 0.45))
    wp_ = p.wep
    text(small, wp_["name"], VW - 316, VH - 126, (220, 220, 220))
    if wp_["cls"] == "knife":
        ammo = "—"
    else:
        ammo = "ПЕРЕЗАРЯДКА..." if p.reload_t > 0 else f"{p.mag} / {p.reserve}"
    text(big, ammo, VW - 316, VH - 104, (255, 210, 60))
    for i, (sl, key) in enumerate((("primary", "1"), ("secondary", "2"), ("knife", "3"))):
        wi = p.slots[sl]
        if wi is not None:
            cur = sl == p.cur
            text(small, f"{key} {WEAPONS[wi]['name']}", VW - 316 + i * 100, VH - 50, (255, 230, 120) if cur else (150, 150, 150), shadow=False)
    # табло
    rect(VW / 2 - 160, 8, 320, 50, (0, 0, 0, 0.5))
    text(big, str(m.score[0]), VW / 2 - 148, 4, (110, 160, 255))
    text(big, str(m.score[1]), VW / 2 + 122, 4, (255, 170, 80))
    if m.mode == "dm":
        text(font, fmt_time(m.time_left), VW / 2, 12, (255, 255, 255), center=True)
    else:
        if b and b["state"] == "planted":
            text(font, f"БОМБА {max(0, int(b['timer']))}", VW / 2, 12, (255, 90, 70), center=True)
        else:
            text(font, fmt_time(m.round_time), VW / 2, 12, (255, 255, 255), center=True)
        for i in range(5):
            rect(VW / 2 - 110 + i * 14, 42, 10, 8, (0.3, 0.55, 1, 1) if i < m.alive(0) else (0.3, 0.3, 0.3, 0.8))
            rect(VW / 2 + 46 + i * 14, 42, 10, 8, (1, 0.6, 0.2, 1) if i < m.alive(1) else (0.3, 0.3, 0.3, 0.8))
        text(small, f"Раунд {m.round}", VW / 2, 60, (200, 200, 200), center=True, shadow=False)
    # килфид / бонусы
    for i, (s, ttl, tm) in enumerate(m.feed[-6:]):
        text(small, s, VW - 24, 70 + i * 22, (130, 170, 255) if tm == 0 else (255, 180, 100), right=True)
    for i, (s, ttl) in enumerate(m.popups[-4:]):
        text(font, s, VW / 2 + 40, VH / 2 + 40 + i * 24, (120, 255, 120), shadow=True)
    # имена союзников
    model, proj, view = mvp
    if p.alive:
        for a in m.bots:
            if a.alive and a.team == pt and los(p.x, p.z, a.x, a.z):
                try:
                    sx, sy, sz = gluProject(a.x, 2.05, a.z, model, proj, view)
                except Exception:
                    continue
                if 0 < sz < 1 and 0 < sx < W:
                    text(small, f"{a.name} {int(a.hp)}", sx / S, VH - sy / S, (140, 180, 255), center=True)
    # подсказки / прогресс
    if m.mode == "bomb" and b and p.alive and not m.menu_open and m.state == "play":
        if pt == 1 and b["state"] == "carried" and b["carrier"] is p:
            if site_at(p.x, p.z) is not None:
                text(font, "[E] Держать - заложить бомбу", VW / 2, VH / 2 + 90, (255, 255, 120), center=True)
            else:
                text(font, "У тебя бомба - иди на точку A или B", VW / 2, VH / 2 + 90, (255, 255, 255), center=True)
            if b["plant_prog"] > 0:
                bar(VW / 2 - 100, VH / 2 + 130, 200, 12, b["plant_prog"] / PLANT_TIME, (1, 0.8, 0.2, 1))
        if pt == 0 and b["state"] == "planted" and math.hypot(p.x - b["pos"][0], p.z - b["pos"][1]) < 1.9:
            text(font, "[E] Держать - обезвредить", VW / 2, VH / 2 + 90, (255, 255, 120), center=True)
            if b["def_prog"] > 0:
                bar(VW / 2 - 100, VH / 2 + 130, 200, 12, b["def_prog"] / b["need"], (0.3, 0.8, 1, 1))
    # наблюдение
    if not p.alive and m.state in ("play", "end"):
        if m.spec is not None:
            text(font, f"Наблюдаешь: {m.spec.name}", VW / 2, VH - 150, (255, 220, 140), center=True)
            text(small, "ЛКМ / ПКМ - сменить игрока", VW / 2, VH - 120, (200, 200, 200), center=True)
        if m.mode == "dm" and p.respawn_t > 0:
            text(big, f"Возрождение через {int(p.respawn_t) + 1}", VW / 2, VH / 2 - 60, (255, 120, 100), center=True)
    if m.mode == "bomb" and m.state == "freeze":
        text(big, f"Раунд {m.round}: начало через {int(m.timer) + 1}   (B - магазин)", VW / 2, 90, (255, 255, 255), center=True)
    if m.state == "end":
        text(big, m.winner_text, VW / 2, VH / 2 - 160, (255, 230, 120), center=True)
    if m.state == "over":
        rect(0, 0, VW, VH, (0, 0, 0, 0.6))
        text(big, m.over_text, VW / 2, VH / 2 - 40, (255, 230, 120), center=True)
        text(font, "Enter - в главное меню", VW / 2, VH / 2 + 20, (220, 220, 220), center=True)
    if m.mode == "dm" and m.menu_open is False and m.state == "play" and p.alive and m.time < 6:
        text(small, "B - выбрать оружие (бесплатно)", VW / 2, VH - 170, (255, 255, 255), center=True)


def draw_scoreboard(m, fonts):
    font, big, small = fonts
    rect(VW / 2 - 330, 90, 660, 420, (0, 0, 0, 0.78))
    text(font, f"CT {m.score[0]}  :  {m.score[1]} T", VW / 2, 98, (255, 255, 255), center=True)
    for col, t in ((0, 0), (1, 1)):
        x0 = VW / 2 - 320 + col * 330
        text(small, "Игрок", x0, 135, (170, 170, 170), shadow=False)
        text(small, "У", x0 + 170, 135, (170, 170, 170), shadow=False)
        text(small, "С", x0 + 200, 135, (170, 170, 170), shadow=False)
        text(small, "$", x0 + 235, 135, (170, 170, 170), shadow=False)
        for i, a in enumerate(m.members(t)):
            c = (255, 255, 255) if a is m.player else ((130, 170, 255) if t == 0 else (255, 180, 100))
            if not a.alive:
                c = (120, 120, 120)
            y = 160 + i * 30
            text(small, a.name, x0, y, c, shadow=False)
            text(small, str(a.kills), x0 + 170, y, c, shadow=False)
            text(small, str(a.deaths), x0 + 200, y, c, shadow=False)
            if m.mode == "bomb":
                text(small, str(a.money), x0 + 235, y, c, shadow=False)


def draw_buy_menu(m, fonts, buy, t, skin):
    font, big, small = fonts
    p = m.player
    free = m.mode == "dm"
    items = buy_items(buy["cat"], p.team)
    buy["idx"] = max(0, min(buy["idx"], len(items) - 1))
    begin2d()
    rect(0, 0, VW, VH, (0, 0, 0, 0.55))
    rect(VW / 2 - 400, 60, 800, 560, (0.08, 0.08, 0.1, 0.92))
    end2d()
    kind, key = items[buy["idx"]][0], items[buy["idx"]][1]
    if kind == "w":
        draw_preview(key, skin, t)
    begin2d()
    text(big, "МАГАЗИН" if not free else "ВЫБОР ОРУЖИЯ (бесплатно)", VW / 2, 66, (255, 210, 60), center=True)
    if not free:
        text(font, f"$ {p.money}", VW / 2 + 380, 76, (120, 230, 120), right=True)
    for i, nm in enumerate(BUY_CATS):
        sel = i == buy["cat"]
        text(small, nm, VW / 2 - 380 + i * 158, 118, (255, 255, 255) if sel else (140, 140, 140), shadow=False)
        if sel:
            rect(VW / 2 - 382 + i * 158, 140, 140, 3, (1, 0.8, 0.2, 1))
    for i, (kd, ky, nm, pr) in enumerate(items):
        y = 160 + i * 38
        sel = i == buy["idx"]
        if sel:
            rect(VW / 2 - 390, y - 4, 440, 34, (0.9, 0.7, 0.1, 0.25))
        owned = kd == "w" and p.slots.get(WEAPONS[ky]["slot"]) == ky
        col = (255, 255, 255) if sel else (180, 180, 180)
        text(font, nm + ("  ✓" if owned else ""), VW / 2 - 380, y, col, shadow=False)
        text(font, "бесплатно" if (free or pr == 0) else f"${pr}", VW / 2 + 40, y, (120, 230, 120) if (free or p.money >= pr) else (230, 90, 90), right=True, shadow=False)
    if kind == "w":
        w = WEAPONS[key]
        x0, y0 = VW / 2 + 90, 360
        stats = (("Урон", min(1.0, w["dmg"] * w["pellets"] / 120), (1, 0.4, 0.3, 1)),
                 ("Темп", min(1.0, (1 / w["rate"]) / 15), (0.4, 0.8, 1, 1)),
                 ("Точность", max(0.1, 1 - w["spread"] * 12), (0.5, 1, 0.5, 1)),
                 ("Магазин", min(1.0, w["mag"] / 50), (1, 0.9, 0.4, 1)))
        for i, (nm, v, c) in enumerate(stats):
            text(small, nm, x0, y0 + i * 32, (190, 190, 190), shadow=False)
            bar(x0 + 90, y0 + i * 32 + 6, 190, 10, v, c)
        text(small, f"Награда за убийство: ${w['reward']}", x0, y0 + 140, (200, 200, 120), shadow=False)
    text(small, "←/→ категория   ↑/↓ выбор   Enter - купить   Q/E - скин оружия   Пробел / B - закрыть",
         VW / 2, 586, (200, 200, 200), center=True, shadow=False)
    text(small, f"Скин: {SKINS[skin][0]}", VW / 2 + 380, 586, (255, 220, 140), right=True, shadow=False)
    if m.buy_msg_t > 0:
        text(font, m.buy_msg, VW / 2, 540, (255, 255, 160), center=True)
    end2d()


MENU_ROWS = ["Карта", "Режим", "Команда", "Сложность", "Скин оружия", "Скин персонажа"]
MODE_NAMES = ["Закладка бомбы", "Дезматч (команды)"]
TEAM_NAMES = ["CT  (защита)", "T  (атака)"]


def draw_main_menu(ui, fonts, t):
    font, big, small = fonts
    begin2d()
    rect(0, 0, VW, VH, (0, 0, 0, 0.35))
    rect(60, 70, 520, 520, (0.05, 0.05, 0.08, 0.88))
    end2d()
    draw_preview(WID["AK-47"], ui["wskin"], t, x=1.55, y=0.1)
    begin2d()
    text(big, "MINI CS 3D", 80, 80, (255, 210, 60))
    vals = [MAPS[ui["map"]]["name"], MODE_NAMES[ui["mode"]], TEAM_NAMES[ui["team"]], DIFFS[ui["diff"]][0],
            SKINS[ui["wskin"]][0], f"Вариант {ui['cskin'] + 1}"]
    for i, (nm, v) in enumerate(zip(MENU_ROWS, vals)):
        y = 150 + i * 56
        sel = i == ui["row"]
        if sel:
            rect(70, y - 6, 500, 48, (0.9, 0.7, 0.1, 0.25))
        text(small, nm, 90, y - 4, (170, 170, 170), shadow=False)
        text(font, ("◄ " if sel else "") + v + (" ►" if sel else ""), 90, y + 12, (255, 255, 255) if sel else (200, 200, 200), shadow=False)
    text(font, "Enter - НАЧАТЬ ИГРУ", 80, 510, (120, 255, 120))
    text(small, "↑/↓ выбрать строку, ←/→ изменить.   Esc - выход", 80, 548, (180, 180, 180), shadow=False)
    desc = ("T закладывают бомбу, CT мешают. Деньги за убийства и победы." if ui["mode"] == 0
            else "Командный бой с возрождением. Оружие бесплатное.")
    text(small, desc, 80, 566, (200, 200, 140), shadow=False)
    end2d()


# =====================================================================
#                               MAIN
# =====================================================================
def main():
    global W, H, VW, VH, S
    pygame.init()
    pygame.display.set_caption("Mini CS 3D")
    windowed = "--window" in sys.argv
    size = (1280, 720) if windowed else (0, 0)
    flags = DOUBLEBUF | OPENGL | (0 if windowed else FULLSCREEN)
    try:
        pygame.display.gl_set_attribute(pygame.GL_MULTISAMPLEBUFFERS, 1)
        pygame.display.gl_set_attribute(pygame.GL_MULTISAMPLESAMPLES, 4)
        pygame.display.set_mode(size, flags)
    except pygame.error:
        pygame.display.gl_set_attribute(pygame.GL_MULTISAMPLEBUFFERS, 0)
        pygame.display.gl_set_attribute(pygame.GL_MULTISAMPLESAMPLES, 0)
        pygame.display.set_mode(size, flags)
    W, H = pygame.display.get_surface().get_size()
    VH = 720.0
    VW = VH * W / H
    S = H / 720.0
    pygame.event.set_grab(True)
    pygame.mouse.set_visible(False)
    pygame.mouse.get_rel()
    fonts = (pygame.font.SysFont("arial", int(22 * S), bold=True), pygame.font.SysFont("arial", int(40 * S), bold=True),
             pygame.font.SysFont("arial", int(16 * S), bold=True))
    clock = pygame.time.Clock()

    try:
        glEnable(GL_MULTISAMPLE)
    except Exception:
        pass
    glEnable(GL_DEPTH_TEST)
    glShadeModel(GL_SMOOTH)
    glEnable(GL_LIGHTING)
    glEnable(GL_LIGHT0)
    glEnable(GL_COLOR_MATERIAL)
    glColorMaterial(GL_FRONT_AND_BACK, GL_AMBIENT_AND_DIFFUSE)
    glEnable(GL_NORMALIZE)
    glLightfv(GL_LIGHT0, GL_AMBIENT, (0.0, 0.0, 0.0, 1))
    glEnable(GL_FOG)
    glFogi(GL_FOG_MODE, GL_LINEAR)
    glHint(GL_FOG_HINT, GL_NICEST)

    ui = dict(map=0, mode=0, team=0, diff=1, wskin=0, cskin=0, row=0, cc=0, cs=0)
    load_map(ui["map"])
    build_assets()
    scene, m = "menu", None
    buy = dict(cat=0, idx=0)
    t_now = 0.0

    while True:
        dt = min(clock.tick(120) / 1000.0, 0.05)
        t_now += dt
        for ev in pygame.event.get():
            if ev.type == QUIT:
                pygame.quit(); sys.exit()
            if scene == "menu" and ev.type == KEYDOWN:
                k = ev.key
                if k == K_ESCAPE:
                    pygame.quit(); sys.exit()
                if k == K_UP: ui["row"] = (ui["row"] - 1) % len(MENU_ROWS)
                elif k == K_DOWN: ui["row"] = (ui["row"] + 1) % len(MENU_ROWS)
                elif k in (K_LEFT, K_RIGHT):
                    d = 1 if k == K_RIGHT else -1
                    r = ui["row"]
                    if r == 0:
                        ui["map"] = (ui["map"] + d) % len(MAPS)
                        load_map(ui["map"]); build_assets()
                    elif r == 1: ui["mode"] = (ui["mode"] + d) % 2
                    elif r == 2: ui["team"] = (ui["team"] + d) % 2
                    elif r == 3: ui["diff"] = (ui["diff"] + d) % len(DIFFS)
                    elif r == 4: ui["wskin"] = (ui["wskin"] + d) % len(SKINS)
                    elif r == 5: ui["cskin"] = (ui["cskin"] + d) % 3
                elif k == K_RETURN:
                    m = Match(dict(ui))
                    buy.update(cat=0, idx=0)
                    scene = "game"
                    pygame.mouse.get_rel()
            elif scene == "game" and m is not None:
                p = m.player
                if ev.type == MOUSEBUTTONDOWN and not p.alive and not m.menu_open:
                    if ev.button == 1: m.spec_cycle(1)
                    elif ev.button == 3: m.spec_cycle(-1)
                if ev.type == KEYDOWN:
                    k = ev.key
                    if k == K_ESCAPE:
                        if m.menu_open and m.state != "freeze":
                            m.menu_open = False
                        else:
                            scene = "menu"
                        continue
                    if m.state == "over":
                        if k == K_RETURN:
                            scene = "menu"
                        continue
                    if k == K_c: ui["cc"] = (ui["cc"] + 1) % len(CROSS_COLORS)
                    if k == K_x: ui["cs"] = (ui["cs"] + 1) % 4
                    can_menu = p.alive and (m.mode == "dm" or m.state == "freeze")
                    if m.menu_open:
                        items = buy_items(buy["cat"], p.team)
                        if k == K_LEFT: buy["cat"] = (buy["cat"] - 1) % len(BUY_CATS); buy["idx"] = 0
                        elif k == K_RIGHT: buy["cat"] = (buy["cat"] + 1) % len(BUY_CATS); buy["idx"] = 0
                        elif k == K_UP: buy["idx"] = (buy["idx"] - 1) % len(items)
                        elif k == K_DOWN: buy["idx"] = (buy["idx"] + 1) % len(items)
                        elif k == pygame.K_q:
                            ui["wskin"] = (ui["wskin"] - 1) % len(SKINS); p.wskin = ui["wskin"]
                        elif k == pygame.K_e:
                            ui["wskin"] = (ui["wskin"] + 1) % len(SKINS); p.wskin = ui["wskin"]
                        elif k == K_RETURN:
                            m.buy_msg = m.try_buy(p, items[buy["idx"]], free=(m.mode == "dm"))
                            m.buy_msg_t = 2.0
                        elif k in (K_SPACE, K_b):
                            m.menu_open = False
                    else:
                        if k == K_b and can_menu: m.menu_open = True
                        elif k == K_1: p.switch("primary")
                        elif k == K_2: p.switch("secondary")
                        elif k == K_3: p.switch("knife")
                        elif k == K_r and p.alive: p.start_reload()

        if scene == "menu":
            render_world_orbit(t_now)
            begin2d(); end2d()
            draw_main_menu(ui, fonts, t_now)
            pygame.display.flip()
            continue

        p = m.player
        keys = pygame.key.get_pressed()
        rx, ry = pygame.mouse.get_rel()
        zoom = 24.0 / 75.0 if p.scoped else 1.0
        if p.alive and not m.menu_open and m.state != "over":
            p.yaw += rx * SENS * zoom
            p.pitch = max(-89, min(89, p.pitch + ry * SENS * zoom))
        m.update(dt, keys, pygame.mouse.get_pressed())

        # ---------- рендер ----------
        cx, cy, cz, cyaw, cpitch = m.camera()
        fov = 24.0 if p.scoped else 75.0
        render_world_cam(cx, cy, cz, cyaw, cpitch, fov)
        for a in m.actors:
            if a is p and p.alive:
                continue
            if a is m.spec and not p.alive:
                continue
            draw_actor(a, m.time)
        draw_bomb(m.bomb, m.time)
        glDisable(GL_LIGHTING); glDisable(GL_FOG)
        glEnable(GL_BLEND); glBlendFunc(GL_SRC_ALPHA, GL_ONE)
        glLineWidth(2 * S)
        glBegin(GL_LINES)
        for t in m.tracers:
            glColor4f(t[7][0], t[7][1], t[7][2], t[6] / 0.07)
            glVertex3f(t[0], t[1], t[2]); glVertex3f(t[3], t[4], t[5])
        glEnd()
        glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)
        glPointSize(4 * S)
        glBegin(GL_POINTS)
        for q in m.particles:
            glColor4f(q[7], q[8], q[9], min(1.0, q[6] * 3))
            glVertex3f(q[0], q[1], q[2])
        glEnd()
        glDisable(GL_BLEND)
        glEnable(GL_LIGHTING); glEnable(GL_FOG)
        mvp = (glGetDoublev(GL_MODELVIEW_MATRIX), glGetDoublev(GL_PROJECTION_MATRIX), glGetIntegerv(GL_VIEWPORT))

        # оружие от первого лица (своё или наблюдаемого)
        if p.alive and not p.scoped and not m.menu_open:
            draw_viewmodel(p, p.bob, p.swing, p.wskin)
        elif not p.alive and m.spec is not None and m.spec.alive:
            draw_viewmodel(m.spec, m.spec.phase * 0.2, 0.0, m.spec.wskin)

        begin2d()
        draw_hud(m, fonts, ui, mvp)
        if keys[K_TAB]:
            draw_scoreboard(m, fonts)
        end2d()
        if m.menu_open and m.state != "over":
            draw_buy_menu(m, fonts, buy, t_now, ui["wskin"])
        pygame.display.flip()


if __name__ == "__main__":
    main()