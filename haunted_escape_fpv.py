"""
ESCAPE THE HAUNTED ROOM — First Person
Pure Python / Tkinter raycaster. No external dependencies.

Run:  python3 haunted_escape_fpv.py
Controls:
  W/A/S/D or Arrow keys — Move
  Left/Right arrows      — Turn (or Q/E keys)
  Shift                  — Run
  F                      — Interact
  Esc                    — Pause / Menu
"""

import tkinter as tk
import math
import time
import random
import sys
from dataclasses import dataclass, field
from typing import Optional, List, Dict

# ── Constants ────────────────────────────────────────────────────────────────
W, H          = 960, 600
HALF_H        = H // 2
FOV           = math.pi / 2.5
RAYS          = 160           # raycasting columns
MAX_DEPTH     = 18.0
PLAYER_SPEED  = 4.5
PLAYER_RUN    = 8.0
TURN_SPEED    = 2.6           # rad/s
TARGET_FPS    = 60
MS_PER_FRAME  = 1000 // TARGET_FPS

# Wall cell types
FLOOR, WALL, DOOR_LOCK, DOOR_OPEN, EXIT_CELL = 0, 1, 2, 3, 4

# ── Colour helpers ────────────────────────────────────────────────────────────
def rgb(r, g, b):
    r, g, b = max(0, min(255, r)), max(0, min(255, g)), max(0, min(255, b))
    return f"#{r:02x}{g:02x}{b:02x}"

def blend(c1, c2, t):
    """Blend two (r,g,b) tuples by factor t (0=c1, 1=c2)."""
    return tuple(int(c1[i] + (c2[i] - c1[i]) * t) for i in range(3))

def fog_color(base_rgb, dist, max_dist):
    t = min(1.0, dist / max_dist) ** 1.3
    dark = (4, 3, 8)
    return blend(base_rgb, dark, t)

# ── Map Data ──────────────────────────────────────────────────────────────────
MAPS: Dict[str, dict] = {
    "bedroom": {
        "name": "Bedroom",
        "data": [
            [1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1],
            [1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],
            [1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],
            [1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],
            [1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],
            [1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],
            [1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],
            [1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],
            [1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],
            [1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],
            [1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],
            [1,1,1,1,1,1,1,2,2,1,1,1,1,1,1,1],
        ],
        "connects":    {"south": "hallway"},
        "doors":       {"south": (7, 11)},
        "spawn":       (7.5, 5.5, math.pi),
        "locked_doors":{"south": "bedroom_key"},
        "items": [
            {"type":"note",       "x":2.5, "y":3.5,
             "text":"I remember waking here...\nThe door is locked.\nI need a KEY.\nThe kitchen might have something useful."},
            {"type":"key",        "x":12.5,"y":8.5, "id":"bedroom_key",
             "desc":"An old brass key — unlocks the bedroom door."},
            {"type":"flashlight", "x":5.5, "y":2.5},
        ],
    },
    "hallway": {
        "name": "Hallway",
        "data": [
            [1,1,1,1,1,1,1,3,3,1,1,1,1,1,1,1],
            [1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],
            [1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],
            [1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],
            [2,0,0,0,0,0,0,0,0,0,0,0,0,0,0,2],
            [2,0,0,0,0,0,0,0,0,0,0,0,0,0,0,2],
            [1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],
            [1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],
            [1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],
            [1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],
            [1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],
            [1,1,1,1,1,1,1,2,2,1,1,1,1,1,1,1],
        ],
        "connects":     {"north":"bedroom","west":"kitchen","east":"storage","south":"basement"},
        "doors":        {"north":(7,0),"west":(0,4),"east":(15,4),"south":(7,11)},
        "spawn":        (7.5, 5.5, 0.0),
        "locked_doors": {"west":"kitchen_key","south":"storage_key"},
        "items": [
            {"type":"note","x":7.5,"y":5.5,
             "text":"She walked these halls at night.\nThey say she never left.\nThe STORAGE ROOM holds the final key."},
        ],
    },
    "kitchen": {
        "name": "Kitchen",
        "data": [
            [1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1],
            [1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],
            [1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],
            [1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],
            [3,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],
            [3,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],
            [1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],
            [1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],
            [1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],
            [1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],
            [1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],
            [1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1],
        ],
        "connects":     {"east":"hallway"},
        "doors":        {"east":(15,4)},
        "spawn":        (8.5, 5.5, 0.0),
        "locked_doors": {},
        "items": [
            {"type":"key",     "x":10.5,"y":8.5,"id":"kitchen_key",
             "desc":"Kitchen key — opens the west hallway door."},
            {"type":"note",    "x":3.5, "y":3.5,
             "text":"She cooked here every evening\nuntil the accident.\nFind the POWER BOX in storage\n— restore power to open the final exit."},
            {"type":"battery", "x":7.5, "y":2.5},
        ],
    },
    "storage": {
        "name": "Storage Room",
        "data": [
            [1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1],
            [1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],
            [1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],
            [1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],
            [3,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],
            [3,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],
            [1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],
            [1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],
            [1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],
            [1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],
            [1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],
            [1,1,1,1,1,1,1,1,1,1,1,1,1,1,1,1],
        ],
        "connects":     {"west":"hallway"},
        "doors":        {"west":(0,4)},
        "spawn":        (8.5, 5.5, math.pi),
        "locked_doors": {},
        "items": [
            {"type":"key",      "x":12.5,"y":9.5,"id":"storage_key",
             "desc":"Heavy iron key — unlocks the basement."},
            {"type":"powerbox", "x":14.5,"y":5.5},
            {"type":"note",     "x":2.5, "y":8.5,
             "text":"She wanted to protect this place.\nMaybe she isn't trying to stop you —\nmaybe she's trying to warn you.\nThe TRUTH is in the basement."},
        ],
    },
    "basement": {
        "name": "Basement",
        "data": [
            [1,1,1,1,1,1,1,3,3,1,1,1,1,1,1,1],
            [1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],
            [1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],
            [1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],
            [1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],
            [1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],
            [1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],
            [1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],
            [1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],
            [1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],
            [1,0,0,0,0,0,0,0,0,0,0,0,0,0,0,1],
            [1,1,1,1,1,1,4,4,4,1,1,1,1,1,1,1],
        ],
        "connects":     {"north":"hallway"},
        "doors":        {"north":(7,0)},
        "spawn":        (7.5, 5.5, math.pi / 2),
        "locked_doors": {},
        "exit_cell":    (7, 11),
        "items": [
            {"type":"note","x":4.5,"y":4.5,
             "text":"I am the one who died here.\nYou — you were the one who left me.\nThe door ahead leads out...\nbut can you live with what you did?"},
            {"type":"note","x":10.5,"y":8.5,
             "text":"FINAL EXIT requires POWER.\nGo back. Restore power. Then return."},
        ],
    },
}

# ── Item ──────────────────────────────────────────────────────────────────────
@dataclass
class Item:
    type:      str
    x:         float
    y:         float
    id:        str   = ""
    desc:      str   = ""
    text:      str   = ""
    collected: bool  = False

    COLORS = {
        "key":       (230, 200,  50),
        "note":      ( 50, 200, 210),
        "flashlight":(200, 120,  30),
        "battery":   ( 50, 200,  90),
        "powerbox":  (160,  60, 220),
    }
    LETTERS = {"key":"K","note":"N","flashlight":"F","battery":"B","powerbox":"P"}

# ── Ghost ─────────────────────────────────────────────────────────────────────
class Ghost:
    def __init__(self, x, y):
        self.x = float(x)
        self.y = float(y)
        self.state = "idle"   # idle | alert | chase | search
        self.alert_timer  = 0
        self.search_timer = 0
        self.last_kx = x;  self.last_ky = y
        self.wander_tx = x; self.wander_ty = y
        self.wander_t  = 0
        self.vis_alpha  = 0.0   # 0..1
        self.phase      = 0.0
        self.aggression = 0.0

    def update(self, px, py, noise, room_data, dt, rooms_visited):
        self.phase += dt * 2.5
        # Aggression scales more slowly — 5 rooms to reach max
        self.aggression = min(1.0, rooms_visited * 0.15)
        # Slower base speed with gentler aggression multiplier
        spd = 1.2 * (1 + self.aggression * 0.5)
        gd  = math.hypot(px - self.x, py - self.y)

        if self.state == "idle":
            self.vis_alpha = max(0.0, self.vis_alpha - dt * 0.5)
            # Much harder to trigger: needs louder noise or very close proximity
            if noise > 0.75 or gd < 2.0:
                self.state = "alert"; self.alert_timer = 1.5
            self._wander(room_data, dt)

        elif self.state == "alert":
            self.vis_alpha = min(0.55, self.vis_alpha + dt * 0.7)
            self.alert_timer -= dt
            # Chase only if very close or very loud — gives player time to back off
            if gd < 1.5 or noise > 0.95:
                self.state = "chase"
            elif self.alert_timer <= 0:
                self.state = "idle"
            # Creeps slowly while alert — player has room to breathe
            self._move_toward(px, py, spd * 0.3, room_data, dt)

        elif self.state == "chase":
            self.vis_alpha = min(0.9, self.vis_alpha + dt * 1.2)
            # Gives up more readily — shorter distance & quieter threshold
            if gd > 5 and noise < 0.3:
                self.state = "search"
                self.last_kx, self.last_ky = px, py
                self.search_timer = 3.5
            else:
                self._move_toward(px, py, spd, room_data, dt)

        elif self.state == "search":
            self.vis_alpha = max(0.2, self.vis_alpha - dt * 0.15)
            self.search_timer -= dt
            if gd < 1.5:  self.state = "chase"
            elif self.search_timer <= 0: self.state = "idle"
            self._move_toward(self.last_kx, self.last_ky, spd * 0.7, room_data, dt)

    def _move_toward(self, tx, ty, spd, room_data, dt):
        dx, dy = tx - self.x, ty - self.y
        d = math.hypot(dx, dy)
        if d < 0.05: return
        step = spd * dt
        nx = self.x + dx/d * step
        ny = self.y + dy/d * step
        r = 0.22
        if not _wall_at(room_data, nx + r, self.y) and not _wall_at(room_data, nx - r, self.y):
            self.x = nx
        if not _wall_at(room_data, self.x, ny + r) and not _wall_at(room_data, self.x, ny - r):
            self.y = ny

    def _wander(self, room_data, dt):
        self.wander_t -= dt
        if self.wander_t <= 0:
            self.wander_t = random.uniform(1.5, 4.0)
            rows = len(room_data); cols = len(room_data[0])
            for _ in range(30):
                r = random.randint(1, rows-2)
                c = random.randint(1, cols-2)
                if room_data[r][c] == FLOOR:
                    self.wander_tx = c + 0.5
                    self.wander_ty = r + 0.5
                    break
        self._move_toward(self.wander_tx, self.wander_ty, 1.0, room_data, dt)

# ── Map helpers ───────────────────────────────────────────────────────────────
def _cell(room_data, cx, cy):
    r, c = int(cy), int(cx)
    if r < 0 or r >= len(room_data) or c < 0 or c >= len(room_data[0]):
        return WALL
    return room_data[r][c]

def _wall_at(room_data, cx, cy):
    c = _cell(room_data, cx, cy)
    return c in (WALL, DOOR_LOCK)

# ── DDA Raycaster ─────────────────────────────────────────────────────────────
def cast_ray(room_data, px, py, angle):
    sin_a = math.sin(angle)
    cos_a = math.cos(angle)
    eps = 1e-9
    cos_a = cos_a if abs(cos_a) > eps else eps
    sin_a = sin_a if abs(sin_a) > eps else eps

    map_x = int(px); map_y = int(py)
    delta_x = abs(1 / cos_a); delta_y = abs(1 / sin_a)

    if cos_a < 0: step_x = -1; side_x = (px - map_x) * delta_x
    else:         step_x =  1; side_x = (map_x + 1 - px) * delta_x
    if sin_a < 0: step_y = -1; side_y = (py - map_y) * delta_y
    else:         step_y =  1; side_y = (map_y + 1 - py) * delta_y

    side = 0; cell = FLOOR; wall_type = FLOOR
    for _ in range(int(MAX_DEPTH * 12)):
        if side_x < side_y:
            side_x += delta_x; map_x += step_x; side = 0
        else:
            side_y += delta_y; map_y += step_y; side = 1
        cell = _cell(room_data, map_x, map_y)
        if cell in (WALL, DOOR_LOCK, EXIT_CELL):
            wall_type = cell; break

    if side == 0:
        dist = (map_x - px + (1 - step_x) / 2) / cos_a
    else:
        dist = (map_y - py + (1 - step_y) / 2) / sin_a

    dist = max(0.05, dist)
    return dist, wall_type, side

# ── Game class ────────────────────────────────────────────────────────────────
class HauntedGame:
    def __init__(self, root):
        self.root = root
        root.title("ESCAPE THE HAUNTED ROOM")
        root.configure(bg="black")
        root.resizable(False, False)

        self.canvas = tk.Canvas(root, width=W, height=H, bg="black",
                                highlightthickness=0, cursor="none")
        self.canvas.pack()

        self._draw_buf: list = []

        self._bind_keys()
        self._init_state()
        self.state = "menu"
        self.last_time = time.time()
        self._draw_menu()
        self._schedule()

    # ── Init ──────────────────────────────────────────────────────────────────
    def _init_state(self):
        self.rooms: Dict[str, dict] = {}
        for k, v in MAPS.items():
            self.rooms[k] = {
                **v,
                "data":  [list(row) for row in v["data"]],
                "items": [Item(**{kk: vv for kk, vv in it.items()}) for it in v["items"]],
            }

        self.current_room = "bedroom"
        sx, sy, sa = MAPS["bedroom"]["spawn"]
        self.px = sx; self.py = sy; self.pa = sa
        self.speed = 0.0; self.noise = 0.0
        self.sanity = 100.0
        self.battery = 100.0
        self.has_light = False
        self.inventory: List[Item] = []
        self.power_on = False
        self.notes_read: set = set()
        self.rooms_visited: set = {"bedroom"}

        self.ghost = Ghost(sx + 3.0, sy + 2.0)

        self.message = ""
        self.msg_until = 0.0
        self.ending = "escape"
        self.tick = 0
        self.bob_phase = 0.0
        self.jumpscare_until = 0.0
        self.alive = True

        self.keys_down: set = set()

    # ── Key bindings ──────────────────────────────────────────────────────────
    def _bind_keys(self):
        self.root.bind("<KeyPress>",   self._on_key_down)
        self.root.bind("<KeyRelease>", self._on_key_up)
        self.root.focus_set()

    def _on_key_down(self, e):
        k = e.keysym.lower()
        self.keys_down.add(k)
        if self.state == "menu":
            if k == "return": self._start_game()
        elif self.state == "playing":
            if k == "f":       self._interact()
            if k == "escape":  self._show_pause()
        elif self.state == "paused":
            if k in ("escape","p"): self._resume()
            if k == "q":            self._show_menu()
        elif self.state in ("gameover","win"):
            if k == "return": self._show_menu()

    def _on_key_up(self, e):
        self.keys_down.discard(e.keysym.lower())

    def _key(self, *names):
        return any(n in self.keys_down for n in names)

    # ── Scheduling ────────────────────────────────────────────────────────────
    def _schedule(self):
        self.root.after(MS_PER_FRAME, self._tick)

    def _tick(self):
        now = time.time()
        dt  = min(0.05, now - self.last_time)
        self.last_time = now
        self.tick += 1

        if self.state == "playing":
            self._update(dt)
            self._render()
        elif self.state == "menu":
            self._animate_menu()
        elif self.state == "paused":
            pass
        self._schedule()

    # ── State transitions ─────────────────────────────────────────────────────
    def _start_game(self):
        self._init_state()
        self.state = "playing"
        self.canvas.delete("all")
        self._render()

    def _show_menu(self):
        self.state = "menu"
        self._draw_menu()

    def _show_pause(self):
        self.state = "paused"
        self._draw_overlay_pause()

    def _resume(self):
        self.state = "playing"
        self.canvas.delete("overlay")

    def _game_over(self):
        self.state = "gameover"
        self._draw_overlay_gameover()

    def _trigger_win(self):
        n = len(self.notes_read)
        self.ending = "dark" if n >= 4 else ("loop" if n == 0 else "escape")
        self.state = "win"
        self._draw_overlay_win()

    # ── Update ────────────────────────────────────────────────────────────────
    def _update(self, dt):
        p = self
        t = time.time()

        running = self._key("shift_l","shift_r")
        spd = (PLAYER_RUN if running else PLAYER_SPEED) * dt
        dx = dy = 0.0
        if self._key("w","up"):    dx += math.cos(p.pa)*spd; dy += math.sin(p.pa)*spd
        if self._key("s","down"):  dx -= math.cos(p.pa)*spd*0.6; dy -= math.sin(p.pa)*spd*0.6
        if self._key("a"):         dx += math.cos(p.pa-math.pi/2)*spd*0.6; dy += math.sin(p.pa-math.pi/2)*spd*0.6
        if self._key("d"):         dx += math.cos(p.pa+math.pi/2)*spd*0.6; dy += math.sin(p.pa+math.pi/2)*spd*0.6

        if self._key("left","q"):  p.pa -= TURN_SPEED * dt
        if self._key("right","e"): p.pa += TURN_SPEED * dt

        rd = self.rooms[self.current_room]["data"]
        r = 0.28
        nx, ny = p.px + dx, p.py + dy
        if not _wall_at(rd, nx + r, p.py) and not _wall_at(rd, nx - r, p.py): p.px = nx
        if not _wall_at(rd, p.px, ny + r) and not _wall_at(rd, p.px, ny - r): p.py = ny

        moved = abs(dx) + abs(dy) > 0.001
        p.speed = math.hypot(dx, dy) / dt if dt > 0 else 0
        if moved:
            p.bob_phase += (0.18 if running else 0.1)
            p.noise = min(1.0, p.noise + (0.06 if running else 0.012))
        else:
            p.noise = max(0.0, p.noise - 0.03)

        if p.has_light: p.battery = max(0.0, p.battery - 0.012)

        room_data = self.rooms[self.current_room]["data"]
        self.ghost.update(p.px, p.py, p.noise, room_data, dt, len(self.rooms_visited))

        gd = math.hypot(p.px - self.ghost.x, p.py - self.ghost.y)
        if not p.has_light or p.battery <= 0:
            p.sanity = max(0.0, p.sanity - 0.035)
        if gd < 3.0:
            p.sanity = max(0.0, p.sanity - (3.0 - gd) * 0.1)
        else:
            p.sanity = min(100.0, p.sanity + 0.015)

        # Tighter kill radius — ghost must be right on top of you
        if gd < 0.5 and self.ghost.state == "chase" and p.alive:
            p.alive = False
            p.jumpscare_until = t + 2.0

        if not p.alive:
            if t >= p.jumpscare_until:
                self._game_over()
            return

        self._check_door_proximity()

        rdata = MAPS[self.current_room]
        if "exit_cell" in rdata:
            ec, er = rdata["exit_cell"]
            if math.hypot(p.px - (ec+1.0), p.py - (er+0.5)) < 1.3:
                if self.power_on:
                    self._trigger_win()
                else:
                    self._show_msg("The exit needs POWER.\nRestore power in the Storage Room.", 4.0)

    # ── Interact ──────────────────────────────────────────────────────────────
    def _interact(self):
        room = self.rooms[self.current_room]
        for item in room["items"]:
            if item.collected: continue
            d = math.hypot(self.px - item.x, self.py - item.y)
            if d < 1.6:
                self._collect(item); return
        self._check_door_interact()

    def _collect(self, item):
        t = item.type
        if t == "note":
            self._show_msg(item.text, 6.0)
            item.collected = True
            self.notes_read.add(item.text[:20])
        elif t == "flashlight":
            self.has_light = True; item.collected = True
            self._show_msg("Flashlight acquired.\nKeep the battery charged.", 3.0)
        elif t == "battery":
            self.battery = min(100.0, self.battery + 50.0); item.collected = True
            self._show_msg("Battery found.  +50%", 2.0)
        elif t == "powerbox":
            self.power_on = True; item.collected = True
            self._show_msg("POWER RESTORED!\nThe exit is now active.", 4.0)
        elif t == "key":
            if len(self.inventory) < 6:
                self.inventory.append(item); item.collected = True
                self._show_msg(f"Key: {item.desc}", 3.0)
            else:
                self._show_msg("Inventory full!", 2.0)

    def _check_door_proximity(self):
        rdata = MAPS[self.current_room]
        for direction, target in rdata.get("connects", {}).items():
            dk = rdata.get("doors", {}).get(direction)
            if not dk: continue
            dc, dr = dk
            d = math.hypot(self.px - (dc+0.5), self.py - (dr+0.5))
            if d < 0.9:
                room_data = self.rooms[self.current_room]["data"]
                cell = room_data[dr][dc]
                if cell in (DOOR_OPEN, FLOOR):
                    self._transition(target, direction)
                    return

    def _check_door_interact(self):
        rdata = MAPS[self.current_room]
        locked = rdata.get("locked_doors", {})
        for direction, target in rdata.get("connects", {}).items():
            dk = rdata.get("doors", {}).get(direction)
            if not dk: continue
            dc, dr = dk
            d = math.hypot(self.px - (dc+0.5), self.py - (dr+0.5))
            if d < 2.2:
                room_data = self.rooms[self.current_room]["data"]
                cell = room_data[dr][dc]
                if cell == DOOR_LOCK:
                    req = locked.get(direction)
                    if req and any(i.id == req for i in self.inventory):
                        for rr in range(max(0, dr-1), min(len(room_data), dr+2)):
                            for cc in range(max(0, dc-1), min(len(room_data[0]), dc+2)):
                                if room_data[rr][cc] == DOOR_LOCK:
                                    room_data[rr][cc] = DOOR_OPEN
                        self._show_msg("Door unlocked!", 2.0)
                    else:
                        self._show_msg("This door is LOCKED.\nYou need a key.", 2.5)
                    return
                elif cell in (DOOR_OPEN, FLOOR):
                    self._transition(target, direction)
                    return

    def _transition(self, new_room, from_dir):
        opp = {"north":"south","south":"north","east":"west","west":"east"}
        rdata = MAPS[new_room]
        spawn_door = rdata.get("doors", {}).get(opp.get(from_dir, "north"))
        if spawn_door:
            dc, dr = spawn_door
            self.px = dc + 0.5
            offsets = {"north": 1.5,"south":-1.5,"east":-1.5,"west": 1.5}
            self.py = dr + 0.5 + offsets.get(from_dir, 0)
            face = {"north":math.pi/2,"south":-math.pi/2,"east":math.pi,"west":0.0}
            self.pa = face.get(from_dir, 0.0)
        else:
            sx, sy, sa = rdata["spawn"]
            self.px, self.py, self.pa = sx, sy, sa

        self.current_room = new_room
        self.rooms_visited.add(new_room)
        self.ghost.x = self.px + random.choice([-1,1]) * 4
        self.ghost.y = self.py + random.choice([-1,1]) * 3
        self.ghost.state = "idle"
        self._show_msg(f"[ {rdata['name']} ]", 2.0)

    # ── Message ───────────────────────────────────────────────────────────────
    def _show_msg(self, text, duration=3.0):
        self.message = text
        self.msg_until = time.time() + duration

    # ── Render ────────────────────────────────────────────────────────────────
    def _render(self):
        c = self.canvas
        c.delete("frame")

        t = time.time()
        sanity = self.sanity
        has_light = self.has_light and self.battery > 0
        bob_y = int(math.sin(self.bob_phase) * (4 if self.speed > 0.5 else 0))

        light_r = (0.5 + self.battery/100 * 0.5) * MAX_DEPTH * 0.55 if has_light else MAX_DEPTH * 0.09

        room = self.rooms[self.current_room]
        rd   = room["data"]

        c.create_rectangle(0, 0, W, HALF_H + bob_y, fill="#080610", outline="", tags="frame")
        c.create_rectangle(0, HALF_H + bob_y, W, H, fill="#060408", outline="", tags="frame")

        col_w   = W / RAYS
        z_buf   = []
        distort = math.sin(self.tick * 0.07) * (40 - sanity) * 0.004 if sanity < 40 else 0.0

        for i in range(RAYS):
            ray_a = self.pa - FOV/2 + (i / RAYS) * FOV + distort * math.sin(i * 0.12)
            raw, wall_type, side = cast_ray(rd, self.px, self.py, ray_a)
            corr = max(0.05, raw * math.cos(ray_a - self.pa))
            z_buf.append(corr)

            wall_h  = min(H * 2.5, H / corr)
            wall_top = HALF_H - wall_h / 2 + bob_y

            if wall_type == DOOR_LOCK:
                base = (130, 75, 25)
            elif wall_type == EXIT_CELL:
                if self.power_on:
                    pulse = 0.7 + 0.3 * math.sin(self.tick * 0.12)
                    base = (20, int(170*pulse), 55)
                else:
                    base = (25, 25, 38)
            else:
                base = (48, 38, 58) if side == 0 else (36, 28, 44)

            fc   = fog_color(base, corr, light_r)
            col  = rgb(*fc)
            x0   = int(i * col_w)
            x1   = int((i+1) * col_w) + 1
            c.create_rectangle(x0, wall_top, x1, wall_top + wall_h,
                                fill=col, outline="", tags="frame")

        # ── Ghost billboard ────────────────────────────────────────────────
        g = self.ghost
        if g.vis_alpha > 0.02:
            dx = g.x - self.px; dy = g.y - self.py
            g_dist = math.hypot(dx, dy)
            if 0.3 < g_dist < MAX_DEPTH:
                g_angle = math.atan2(dy, dx) - self.pa
                while g_angle < -math.pi: g_angle += math.pi*2
                while g_angle >  math.pi: g_angle -= math.pi*2
                if abs(g_angle) < FOV * 0.55:
                    sx = (0.5 + g_angle / FOV) * W
                    col_idx = int(sx / W * RAYS)
                    if 0 <= col_idx < RAYS and z_buf[col_idx] > g_dist:
                        sp_h = min(H * 1.6, H / g_dist * 0.9)
                        sp_w = sp_h * 0.55
                        st   = HALF_H - sp_h / 2 + bob_y
                        wobble = math.sin(self.tick * 0.12) * 5

                        fog_t = min(1.0, g_dist / light_r) ** 1.2
                        alpha_eff = g.vis_alpha * (1 - fog_t * 0.7)

                        gc = rgb(
                            max(0, int(blend((180,200,255),(4,3,8), fog_t*0.8)[0])),
                            max(0, int(blend((180,200,255),(4,3,8), fog_t*0.8)[1])),
                            max(0, int(blend((180,200,255),(4,3,8), fog_t*0.8)[2])),
                        )
                        gr = int(sp_w * 1.6)
                        glow_fill = rgb(*[max(0, int(v * alpha_eff * 0.3)) for v in (80,100,180)])
                        c.create_oval(sx - gr + wobble, HALF_H - gr + bob_y,
                                      sx + gr + wobble, HALF_H + gr + bob_y,
                                      fill=glow_fill, outline="", tags="frame")
                        bw, bh = int(sp_w*0.42), int(sp_h*0.38)
                        c.create_oval(sx - bw + wobble, st,
                                      sx + bw + wobble, st + int(sp_h*0.65),
                                      fill=gc, outline="", tags="frame")
                        for ti in range(4):
                            tx2 = sx + wobble + (ti - 1.5) * sp_w * 0.22
                            ty2 = st + sp_h * 0.72 + math.sin(self.tick*0.09 + ti) * sp_h*0.04
                            tr  = max(2, int(sp_w * 0.08))
                            c.create_oval(tx2-tr, ty2-tr*2, tx2+tr, ty2+tr*2,
                                          fill=gc, outline="", tags="frame")
                        ec2 = rgb(220, 30, 30)
                        er  = max(1, int(sp_w * 0.07))
                        c.create_oval(sx+wobble - int(sp_w*0.14) - er, st+int(sp_h*0.26)-er,
                                      sx+wobble - int(sp_w*0.14) + er, st+int(sp_h*0.26)+er,
                                      fill=ec2, outline="", tags="frame")
                        c.create_oval(sx+wobble + int(sp_w*0.14) - er, st+int(sp_h*0.26)-er,
                                      sx+wobble + int(sp_w*0.14) + er, st+int(sp_h*0.26)+er,
                                      fill=ec2, outline="", tags="frame")

        # ── Item billboards ────────────────────────────────────────────────
        item_data = []
        for item in room["items"]:
            if item.collected: continue
            dx = item.x - self.px; dy = item.y - self.py
            d  = math.hypot(dx, dy)
            if d < 0.2 or d > MAX_DEPTH: continue
            i_angle = math.atan2(dy, dx) - self.pa
            while i_angle < -math.pi: i_angle += math.pi*2
            while i_angle >  math.pi: i_angle -= math.pi*2
            item_data.append((d, item, i_angle))

        item_data.sort(key=lambda x: -x[0])
        for i_dist, item, i_angle in item_data:
            if abs(i_angle) >= FOV * 0.55: continue
            isx   = (0.5 + i_angle / FOV) * W
            col_i = int(isx / W * RAYS)
            if not (0 <= col_i < RAYS): continue
            if z_buf[col_i] < i_dist: continue

            sp_h  = min(80, H * 0.18 / max(0.1, i_dist))
            bob_i = math.sin(self.tick * 0.06) * 5
            isy   = HALF_H + bob_y + bob_i
            r2    = max(3, int(sp_h / 2))

            fog_t   = min(1.0, i_dist / light_r) ** 1.2
            base_c  = Item.COLORS.get(item.type, (200, 200, 200))
            fc2     = fog_color(base_c, i_dist, light_r)

            gr2 = r2 * 2
            gc2 = rgb(*[max(0,int(v*(1-fog_t)*0.4)) for v in base_c])
            c.create_oval(isx-gr2, isy-gr2, isx+gr2, isy+gr2,
                          fill=gc2, outline="", tags="frame")
            ic = rgb(*fc2)
            c.create_oval(isx-r2, isy-r2, isx+r2, isy+r2,
                          fill=ic, outline="white", width=1, tags="frame")
            letter = Item.LETTERS.get(item.type, "?")
            fs = max(7, int(sp_h * 0.55))
            c.create_text(isx, isy, text=letter, fill="black",
                          font=("Courier", fs, "bold"), tags="frame")

        # ── Darkness overlay ───────────────────────────────────────────────
        if has_light:
            base_dark = 0.65
        else:
            base_dark = 0.85 + (1 - sanity/100) * 0.12
        base_dark = min(0.97, base_dark)

        vis_r = int(W * 0.28 * (self.battery/100 * 0.5 + 0.5)) if has_light else int(W * 0.10)
        if sanity < 40:
            vis_r = max(30, int(vis_r * (0.4 + sanity/40 * 0.6)))

        steps = 20
        for s in range(steps):
            t2 = (steps - s) / steps
            r3 = int(vis_r + (max(W,H) - vis_r) * (1 - t2**0.7))
            a_frac = base_dark * (1 - t2 ** 0.4)
            shade = int(255 * a_frac / steps)
            if shade < 1: continue
            c.create_oval(W//2 - r3, HALF_H + bob_y - r3,
                          W//2 + r3, HALF_H + bob_y + r3,
                          fill="", outline=rgb(0,0,0), width=int(max(W,H)*0.04),
                          tags="frame")

        corner_r = vis_r + 10
        mask_c   = rgb(0,0,0)
        c.create_rectangle(0, 0, W, max(0, HALF_H + bob_y - corner_r),
                            fill=mask_c, outline="", tags="frame")
        c.create_rectangle(0, min(H, HALF_H + bob_y + corner_r), W, H,
                            fill=mask_c, outline="", tags="frame")
        c.create_rectangle(0, 0, max(0, W//2 - corner_r), H,
                            fill=mask_c, outline="", tags="frame")
        c.create_rectangle(min(W, W//2 + corner_r), 0, W, H,
                            fill=mask_c, outline="", tags="frame")

        # ── Sanity vignette ────────────────────────────────────────────────
        if sanity < 60:
            si = (60 - sanity) / 60
            pulse = abs(math.sin(self.tick * 0.04)) * 0.3
            vig_a = si * (0.5 + pulse)
            bw2 = int(W * 0.15 * si)
            bh2 = int(H * 0.15 * si)
            for layer in range(4):
                lr = layer * 0.25
                lc = rgb(int(60*vig_a*(1-lr)), 0, 0)
                lbw = bw2 - layer * 8
                lbh = bh2 - layer * 8
                if lbw > 0:
                    c.create_rectangle(0, 0, lbw, H, fill=lc, outline="", tags="frame")
                    c.create_rectangle(W-lbw, 0, W, H, fill=lc, outline="", tags="frame")
                if lbh > 0:
                    c.create_rectangle(0, 0, W, lbh, fill=lc, outline="", tags="frame")
                    c.create_rectangle(0, H-lbh, W, H, fill=lc, outline="", tags="frame")

        # ── Jumpscare ──────────────────────────────────────────────────────
        if not self.alive:
            c.create_rectangle(0, 0, W, H, fill="#cc0000", outline="", tags="frame")
            c.create_text(W//2, H//2, text="IT FOUND YOU",
                          fill="white", font=("Courier", 52, "bold"), tags="frame")

        # ── Crosshair ─────────────────────────────────────────────────────
        cx2, cy2 = W//2, HALF_H + bob_y
        c.create_line(cx2-10, cy2, cx2+10, cy2, fill="#882222", width=1, tags="frame")
        c.create_line(cx2, cy2-10, cx2, cy2+10, fill="#882222", width=1, tags="frame")

        self._draw_hud(c, bob_y)

    def _draw_hud(self, c, bob_y):
        room_name = MAPS[self.current_room]["name"].upper()
        c.create_text(W//2, 14, text=f"[ {room_name} ]",
                      fill="#aa99bb", font=("Georgia", 12, "italic"), tags="frame")

        bw = 140; bh = 10; bx = 14; by = H - 90
        c.create_rectangle(bx, by, bx+bw, by+bh, fill="#14101e", outline="#332244", tags="frame")
        sw = int(bw * self.sanity / 100)
        sc2 = (int(180*(1-self.sanity/100)), int(120*self.sanity/100), 40)
        c.create_rectangle(bx, by, bx+sw, by+bh, fill=rgb(*sc2), outline="", tags="frame")
        c.create_text(bx, by-14, text="SANITY", fill="#887799",
                      font=("Courier", 9), anchor="w", tags="frame")

        if self.has_light:
            by2 = H - 60
            c.create_rectangle(bx, by2, bx+bw, by2+bh, fill="#0e0c14", outline="#224433", tags="frame")
            baw = int(bw * self.battery / 100)
            bc  = (int(150*(1-self.battery/100)), int(160*self.battery/100), 50)
            c.create_rectangle(bx, by2, bx+baw, by2+bh, fill=rgb(*bc), outline="", tags="frame")
            c.create_text(bx, by2-14, text="BATTERY", fill="#668877",
                          font=("Courier", 9), anchor="w", tags="frame")

        ix = W - 220; iy = H - 55
        c.create_text(ix, iy - 18, text="INVENTORY:", fill="#887799",
                      font=("Courier", 9), anchor="w", tags="frame")
        icolors = Item.COLORS
        for i in range(6):
            sx2 = ix + i * 34
            c.create_rectangle(sx2, iy, sx2+30, iy+30, fill="#0a080f", outline="#332244", tags="frame")
            if i < len(self.inventory):
                item = self.inventory[i]
                ic   = rgb(*icolors.get(item.type, (200,200,200)))
                c.create_rectangle(sx2, iy, sx2+30, iy+30, fill="#0a080f", outline=ic, tags="frame")
                c.create_text(sx2+15, iy+15, text=item.type[0].upper(),
                              fill=ic, font=("Courier", 11, "bold"), tags="frame")

        now = time.time()
        if self.message and now < self.msg_until:
            lines = self.message.split("\n")
            max_len = max(len(l) for l in lines)
            bw2 = max_len * 8 + 30
            bh2 = len(lines) * 22 + 18
            mx  = W//2 - bw2//2
            my  = H - 165
            c.create_rectangle(mx, my, mx+bw2, my+bh2,
                                fill="#080512", outline="#6644aa", width=1, tags="frame")
            for j, line in enumerate(lines):
                c.create_text(mx + bw2//2, my + 10 + j*22, text=line,
                              fill="#c8bde0", font=("Georgia", 11), tags="frame")

        gd = math.hypot(self.px - self.ghost.x, self.py - self.ghost.y)
        if gd < 4.0:
            pulse = abs(math.sin(self.tick * 0.25)) * (4.0 - gd) / 4.0
            if pulse > 0.3:
                c.create_text(W - 20, H//2, text="♥",
                              fill=rgb(int(200*pulse), 0, 0),
                              font=("", 18), tags="frame")

        c.create_text(W//2, H - 10,
                      text="WASD/Arrows: Move  |  Q/E or ←/→: Turn  |  F: Interact  |  ESC: Pause",
                      fill="#33294a", font=("Courier", 8), tags="frame")

        dirs = ["N","NE","E","SE","S","SW","W","NW"]
        di   = round(((self.pa + math.pi/8) / (math.pi*2) * 8 + 8)) % 8
        c.create_text(W - 20, 14, text=dirs[di], fill="#554466",
                      font=("Courier", 10), tags="frame")

    # ── Overlay screens ───────────────────────────────────────────────────────
    def _draw_menu(self):
        c = self.canvas
        c.delete("all")
        c.create_rectangle(0, 0, W, H, fill="#050310", outline="", tags="menu")
        fl = 0.7 + 0.3 * abs(math.sin(time.time() * 1.5))
        tc = rgb(int(200*fl), int(30*fl), int(30*fl))
        c.create_text(W//2, 160, text="ESCAPE THE HAUNTED ROOM",
                      fill=tc, font=("Georgia", 36, "bold"), tags="menu")
        c.create_text(W//2, 230, text="You wake up.  The door is locked.",
                      fill="#775588", font=("Georgia", 14, "italic"), tags="menu")
        c.create_text(W//2, 254, text="Something is here with you.",
                      fill="#665577", font=("Georgia", 13, "italic"), tags="menu")
        c.create_text(W//2, 310, text="[ PRESS ENTER TO BEGIN ]",
                      fill=rgb(int(120+80*abs(math.sin(time.time()*2))),
                               int(90+60*abs(math.sin(time.time()*2))),
                               int(160+80*abs(math.sin(time.time()*2)))),
                      font=("Courier", 14, "bold"), tags="menu")
        controls = [
            "YOUR GOAL:",
            "  1. Find the FLASHLIGHT in this room",
            "  2. Grab the BRASS KEY and unlock the south door",
            "  3. Explore the Hallway, Kitchen & Storage Room",
            "  4. Collect KEYS to unlock new doors",
            "  5. Find the POWER BOX in Storage — activate it",
            "  6. Head to the Basement and reach the EXIT",
            "",
            "CONTROLS:",
            "  WASD / Arrow Keys — Move   |   Q / E — Turn",
            "  Shift — Run (makes noise!) |   F — Interact / Pick up",
            "  Esc — Pause",
            "",
            "Stay quiet. Stay in the light. Don't let it find you.",
        ]
        for i, line in enumerate(controls):
            bold = line.endswith(":") or line == "Stay quiet. Stay in the light. Don't let it find you."
            color = "#bb99dd" if line.startswith("  ") else ("#ffdd88" if line.endswith(":") else "#776688")
            c.create_text(W//2, 330 + i * 19, text=line,
                          fill=color,
                          font=("Courier", 9, "bold" if bold else "normal"), tags="menu")

    def _animate_menu(self):
        c = self.canvas
        c.delete("menu")
        self._draw_menu()

    def _draw_overlay_pause(self):
        c = self.canvas
        c.delete("overlay")
        c.create_rectangle(0, 0, W, H, fill="", stipple="gray50",
                           outline="", tags="overlay")
        c.create_rectangle(W//2-180, H//2-100, W//2+180, H//2+120,
                           fill="#080512", outline="#443366", width=2, tags="overlay")
        c.create_text(W//2, H//2 - 60, text="PAUSED",
                      fill="#9977cc", font=("Georgia", 32, "bold"), tags="overlay")
        c.create_text(W//2, H//2, text="ESC / P — Resume",
                      fill="#776688", font=("Courier", 12), tags="overlay")
        c.create_text(W//2, H//2 + 34, text="Q — Quit to Menu",
                      fill="#665577", font=("Courier", 12), tags="overlay")

    def _draw_overlay_gameover(self):
        c = self.canvas
        c.delete("all")
        c.create_rectangle(0, 0, W, H, fill="#080000", outline="")
        fl = 0.7 + 0.3 * abs(math.sin(time.time() * 2))
        c.create_text(W//2, H//2 - 80,
                      text="YOU WERE FOUND.",
                      fill=rgb(int(200*fl), 0, 0),
                      font=("Georgia", 44, "bold"))
        c.create_text(W//2, H//2,
                      text="She will not let you leave.",
                      fill="#886688", font=("Georgia", 16, "italic"))
        c.create_text(W//2, H//2 + 60,
                      text="[ ENTER ] — Try Again",
                      fill="#665577", font=("Courier", 12))
        self._anim_gameover()

    def _anim_gameover(self):
        if self.state != "gameover": return
        c = self.canvas
        fl  = 0.7 + 0.3 * abs(math.sin(time.time() * 2))
        col = rgb(int(200*fl), 0, 0)
        c.delete("go_title")
        c.create_text(W//2, H//2 - 80, text="YOU WERE FOUND.",
                      fill=col, font=("Georgia", 44, "bold"), tags="go_title")
        self.root.after(80, self._anim_gameover)

    def _draw_overlay_win(self):
        endings = {
            "escape": {
                "title": "YOU ESCAPED.",
                "color": (60, 180, 90),
                "label": "GOOD ENDING",
                "lines": ["The cold night air hits your face.",
                          "You run and never look back.",
                          "But somewhere behind you...",
                          "a light flickers on in the window."],
            },
            "dark": {
                "title": "THE TRUTH.",
                "color": (150, 50, 210),
                "label": "DARK ENDING",
                "lines": ["You read every note. You saw it all.",
                          "You were there the night she died.",
                          "You are the reason she never left.",
                          "The door is open. But can you walk through it?"],
            },
            "loop": {
                "title": "YOU WAKE UP.",
                "color": (40, 180, 210),
                "label": "LOOP ENDING",
                "lines": ["Strange. This room again.",
                          "The door is locked.",
                          "You have no memory of how you got here.",
                          "You never did."],
            },
        }
        e  = endings.get(self.ending, endings["escape"])
        c  = self.canvas
        c.delete("all")
        c.create_rectangle(0, 0, W, H, fill="#050510", outline="")
        fl  = 0.7 + 0.3 * abs(math.sin(time.time() * 0.8))
        tc  = rgb(*[int(v*fl) for v in e["color"]])
        c.create_text(W//2, 150, text=e["title"],
                      fill=tc, font=("Georgia", 48, "bold"))
        for i, line in enumerate(e["lines"]):
            c.create_text(W//2, 250 + i * 44, text=line,
                          fill="#aa99bb", font=("Georgia", 14, "italic"))
        c.create_text(W//2, 460, text=f"— {e['label']} —",
                      fill="#443355", font=("Courier", 10))
        c.create_text(W//2, 510, text="[ ENTER ] — Return to Menu",
                      fill="#554466", font=("Courier", 11))

# ── Entry point ───────────────────────────────────────────────────────────────
if __name__ == "__main__":
    root = tk.Tk()
    game = HauntedGame(root)
    root.mainloop()
