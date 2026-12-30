#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
NEBULA RUNNER: QUANTUM EDITION v2
Fullscreen vertical, 15 ships shop, bigger player ship (4x),
shooting enemies as mini-ships, new surround-fire powerup,
5 upgrade types. Optimized for Pydroid 3.
"""

import pygame
import math
import random
import sys
import os
import json
import time
import array

try:
    import numpy as np
    HAS_NUMPY = True
except ImportError:
    HAS_NUMPY = False

# ==============================================================================
# CONFIG
# ==============================================================================

class Config:
    # Will be set to real screen size at runtime for fullscreen
    WIDTH = 480
    HEIGHT = 800
    FPS = 55
    TITLE = "NEBULA RUNNER QUANTUM"

    BLACK = (5, 3, 15)
    DARK = (12, 8, 28)
    WHITE = (240, 248, 255)
    CYAN = (0, 255, 255)
    MAGENTA = (255, 20, 180)
    YELLOW = (255, 230, 40)
    LIME = (80, 255, 120)
    ORANGE = (255, 140, 30)
    PURPLE = (160, 60, 255)
    RED = (255, 50, 70)
    BLUE = (40, 140, 255)
    PINK = (255, 100, 200)
    GRAY = (90, 90, 120)

    SHIP_BASE_SPEED = 20.0            # fast left/right
    SHIP_BOOST_MULT = 1.55
    SHIP_VERT_SPEED = 15.0          # forward / backward speed
    MAX_PARTICLES = 200
    MAX_ASTEROIDS = 16
    MAX_ENEMIES = 14
    MAX_BULLETS = 55
    MAX_POWERUPS = 6

    FRICTION = 0.84
    ACCEL = 0.52
    # APK: app-private folder survives updates; Pydroid 3: same as before
    SAVE_FILE = (os.path.join(os.environ["ANDROID_PRIVATE"], "nebula_quantum_save.json")
                 if "ANDROID_ARGUMENT" in os.environ else "nebula_quantum_save.json")
    SAMPLE_RATE = 22050

# ==============================================================================
# AUDIO - procedural SFX + simple music (no external files needed)
# ==============================================================================

class AudioManager:
    def __init__(self):
        self.enabled = False
        self.sfx_vol = 0.7
        self.music_vol = 0.45
        self.sounds = {}
        self.music_channel = None
        self.current_music = None
        try:
            self._init_mixer()
            if self.enabled:
                self._build_sounds()
        except Exception:
            self.enabled = False
            self.sounds = {}

    def _init_mixer(self):
        try:
            # mono 16-bit - more compatible on Android/Pydroid
            if not pygame.mixer.get_init():
                pygame.mixer.init(Config.SAMPLE_RATE, -16, 1, 1024)
            pygame.mixer.set_num_channels(12)
            self.enabled = True
        except Exception:
            self.enabled = False

    def _make_sound_from_samples(self, samples):
        """Create Sound from array.array('h') - works without sndarray"""
        try:
            return pygame.mixer.Sound(buffer=samples)
        except Exception:
            # last resort: write temp raw and load (some builds need this)
            try:
                raw = samples.tobytes()
                return pygame.mixer.Sound(buffer=raw)
            except Exception:
                return None

    def _tone(self, freq, duration, volume=0.4, wave="sine", decay=True):
        """Generate mono 16-bit PCM without pygame.sndarray (Pydroid-safe)"""
        n = max(1, int(Config.SAMPLE_RATE * duration))
        samples = array.array("h")
        for i in range(n):
            t = i / float(Config.SAMPLE_RATE)
            if wave == "noise":
                val = random.uniform(-1.0, 1.0)
            elif wave == "square":
                val = 1.0 if math.sin(2 * math.pi * freq * t) >= 0 else -1.0
            elif wave == "saw":
                val = 2.0 * ((t * freq) % 1.0) - 1.0
            else:
                val = math.sin(2 * math.pi * freq * t)
            if decay:
                val *= (1.0 - i / float(n)) ** 1.5
            samples.append(int(max(-1.0, min(1.0, val)) * volume * 30000))
        return self._make_sound_from_samples(samples)

    def _chord(self, freqs, duration, volume=0.3, wave="sine"):
        n = max(1, int(Config.SAMPLE_RATE * duration))
        samples = array.array("h")
        inv = 1.0 / max(len(freqs), 1)
        for i in range(n):
            t = i / float(Config.SAMPLE_RATE)
            val = 0.0
            for f in freqs:
                val += math.sin(2 * math.pi * f * t)
            val *= inv
            val *= (1.0 - i / float(n)) ** 1.2
            samples.append(int(max(-1.0, min(1.0, val)) * volume * 30000))
        return self._make_sound_from_samples(samples)

    def _build_sounds(self):
        try:
            self.sounds["rock"] = self._tone(80, 0.18, 0.55, "noise", True)
            self.sounds["enemy"] = self._tone(220, 0.22, 0.5, "saw", True)
            self.sounds["pop"] = self._tone(440, 0.08, 0.35, "square", True)
            self.sounds["boss"] = self._chord([180, 140, 100, 70], 0.7, 0.5, "saw")
            self.sounds["power"] = self._tone(660, 0.12, 0.4, "sine", True)
            self.sounds["hit"] = self._tone(120, 0.25, 0.5, "noise", True)
            self.sounds["click"] = self._tone(880, 0.05, 0.3, "square", True)
            self.sounds["menu_loop"] = self._chord([130, 164, 196, 261], 1.4, 0.2, "sine")
            self.sounds["play_loop"] = self._chord([98, 123, 146], 1.8, 0.14, "sine")
            # drop any that failed
            self.sounds = {k: v for k, v in self.sounds.items() if v is not None}
            if not self.sounds:
                self.enabled = False
        except Exception:
            self.sounds = {}
            self.enabled = False

    def set_sfx_vol(self, v):
        self.sfx_vol = clamp(v, 0.0, 1.0)

    def set_music_vol(self, v):
        self.music_vol = clamp(v, 0.0, 1.0)
        if self.music_channel and self.enabled:
            self.music_channel.set_volume(self.music_vol)

    def play_sfx(self, name):
        if not self.enabled or name not in self.sounds:
            return
        try:
            s = self.sounds[name]
            s.set_volume(self.sfx_vol)
            s.play()
        except Exception:
            pass

    def play_music(self, name, loops=-1):
        if not self.enabled or name not in self.sounds:
            return
        if self.current_music == name:
            return
        self.stop_music()
        try:
            self.music_channel = self.sounds[name].play(loops=loops)
            if self.music_channel:
                self.music_channel.set_volume(self.music_vol)
            self.current_music = name
        except Exception:
            pass

    def stop_music(self):
        if self.music_channel:
            try:
                self.music_channel.stop()
            except Exception:
                pass
        self.current_music = None

# ==============================================================================
# 15 SHIPS DATA  (price higher = better stats)
# ==============================================================================

SHIPS = [
    # id, name, price, color, engine, weapon, armor, energy, special, scale
    {"id": 0,  "name": "Scout",       "price": 0,      "color": (0, 220, 255),   "engine": 1, "weapon": 1, "armor": 1, "energy": 1, "special": 0, "desc": "Starter ship"},
    {"id": 1,  "name": "Dart",        "price": 1200,   "color": (80, 255, 180),  "engine": 2, "weapon": 1, "armor": 1, "energy": 1, "special": 0, "desc": "Fast & light"},
    {"id": 2,  "name": "Falcon",      "price": 3500,   "color": (255, 200, 40),  "engine": 2, "weapon": 2, "armor": 1, "energy": 2, "special": 1, "desc": "Balanced fighter"},
    {"id": 3,  "name": "Viper",       "price": 7000,   "color": (255, 80, 120),  "engine": 3, "weapon": 2, "armor": 2, "energy": 1, "special": 1, "desc": "Aggressive"},
    {"id": 4,  "name": "Phantom",     "price": 12000,  "color": (180, 100, 255), "engine": 2, "weapon": 3, "armor": 2, "energy": 2, "special": 1, "desc": "Stealth firepower"},
    {"id": 5,  "name": "Titan",       "price": 20000,  "color": (100, 140, 255), "engine": 1, "weapon": 2, "armor": 4, "energy": 2, "special": 1, "desc": "Heavy armor"},
    {"id": 6,  "name": "Nova",        "price": 32000,  "color": (255, 140, 0),   "engine": 3, "weapon": 3, "armor": 2, "energy": 3, "special": 2, "desc": "Energy beast"},
    {"id": 7,  "name": "Spectre",     "price": 48000,  "color": (200, 50, 255),  "engine": 3, "weapon": 3, "armor": 3, "energy": 2, "special": 2, "desc": "Elite interceptor"},
    {"id": 8,  "name": "Destroyer",   "price": 70000,  "color": (255, 60, 60),   "engine": 2, "weapon": 4, "armor": 3, "energy": 3, "special": 2, "desc": "High damage"},
    {"id": 9,  "name": "Aurora",      "price": 100000, "color": (0, 255, 200),   "engine": 4, "weapon": 3, "armor": 3, "energy": 3, "special": 3, "desc": "Speed demon"},
    {"id": 10, "name": "Obsidian",    "price": 140000, "color": (80, 60, 140),   "engine": 3, "weapon": 4, "armor": 4, "energy": 3, "special": 3, "desc": "Dark tank"},
    {"id": 11, "name": "Quantum",     "price": 200000, "color": (0, 255, 255),   "engine": 4, "weapon": 4, "armor": 3, "energy": 4, "special": 3, "desc": "Advanced tech"},
    {"id": 12, "name": "Eclipse",     "price": 280000, "color": (255, 20, 180),  "engine": 4, "weapon": 5, "armor": 4, "energy": 3, "special": 4, "desc": "Boss killer"},
    {"id": 13, "name": "Celestial",   "price": 400000, "color": (255, 255, 120), "engine": 5, "weapon": 5, "armor": 4, "energy": 4, "special": 4, "desc": "Near god-tier"},
    {"id": 14, "name": "Omega",       "price": 600000, "color": (255, 255, 255), "engine": 5, "weapon": 5, "armor": 5, "energy": 5, "special": 5, "desc": "Ultimate ship"},
]

# ==============================================================================
# UTILS
# ==============================================================================

def clamp(v, lo, hi):
    return max(lo, min(hi, v))

def length(x, y):
    return math.sqrt(x * x + y * y)

def angle_to(x1, y1, x2, y2):
    return math.atan2(y2 - y1, x2 - x1)

def soft(c, f=0.5):
    return tuple(int(x * f) for x in c)

def bright(c, a=40):
    return tuple(min(255, x + a) for x in c)

# ==============================================================================
# PARTICLES
# ==============================================================================

class Particle:
    __slots__ = ("x", "y", "vx", "vy", "life", "max_life", "size", "color", "gravity")
    def __init__(self, x, y, vx, vy, life, size, color, gravity=0.05):
        self.x, self.y = x, y
        self.vx, self.vy = vx, vy
        self.life = self.max_life = life
        self.size = size
        self.color = color
        self.gravity = gravity

class ParticleSystem:
    def __init__(self, limit=Config.MAX_PARTICLES):
        self.parts = []
        self.limit = limit

    def emit(self, x, y, color, n=8, speed=3.5, life=0.55, size=3.0, angle=None, spread=math.tau, gravity=0.05):
        for _ in range(n):
            if len(self.parts) >= self.limit:
                self.parts.pop(0)
            a = random.uniform(0, math.tau) if angle is None else angle + random.uniform(-spread/2, spread/2)
            spd = random.uniform(speed * 0.4, speed)
            self.parts.append(Particle(x, y, math.cos(a)*spd, math.sin(a)*spd,
                                       life * random.uniform(0.7, 1.1),
                                       size * random.uniform(0.6, 1.2), color, gravity))

    def explosion(self, x, y, color, intensity=1.0):
        self.emit(x, y, color, int(12*intensity), 6.0*intensity, 0.65, 4.2, gravity=0.07)
        self.emit(x, y, Config.WHITE, int(5*intensity), 7.5, 0.3, 2.0, gravity=0.02)

    def trail(self, x, y, color, boost=False):
        self.emit(x, y, color, 3 if boost else 2, 4.2 if boost else 2.6, 0.25,
                  3.0 if boost else 2.2, angle=math.pi/2, spread=0.55, gravity=0.01)

    def update(self, dt):
        alive = []
        for p in self.parts:
            p.life -= dt
            if p.life > 0:
                p.x += p.vx * dt * 60
                p.y += p.vy * dt * 60
                p.vy += p.gravity * dt * 60
                p.vx *= 0.99
                alive.append(p)
        self.parts = alive

    def draw(self, surf):
        for p in self.parts:
            a = p.life / p.max_life
            s = max(1, int(p.size * a))
            col = tuple(int(c * a) for c in p.color)
            pygame.draw.circle(surf, col, (int(p.x), int(p.y)), s)

    def clear(self):
        self.parts.clear()

# ==============================================================================
# STARFIELD
# ==============================================================================

class StarField:
    def __init__(self):
        self.stars = []
        for layer in range(4):
            for _ in range(30 + layer * 22):
                self.stars.append({
                    "x": random.uniform(0, Config.WIDTH),
                    "y": random.uniform(0, Config.HEIGHT),
                    "spd": (0.5 + layer * 1.0) * random.uniform(0.7, 1.3),
                    "sz": random.uniform(0.7, 1.7) * (0.5 + layer * 0.3),
                    "b": random.randint(min(240, 90 + layer*25), min(255, 190 + layer*12))
                })

    def update(self, dt, mult=1.0):
        for s in self.stars:
            s["y"] += s["spd"] * mult * dt * 60
            if s["y"] > Config.HEIGHT + 4:
                s["y"] = -4
                s["x"] = random.uniform(0, Config.WIDTH)

    def draw(self, surf):
        for s in self.stars:
            b = max(0, min(255, int(s["b"])))
            pygame.draw.circle(surf, (b, b, min(255, b+25)), (int(s["x"]), int(s["y"])), max(1, int(s["sz"])))

# ==============================================================================
# BULLET
# ==============================================================================

class Bullet:
    __slots__ = ("x", "y", "vx", "vy", "dmg", "life", "color", "size", "player")
    def __init__(self, x, y, vx, vy, dmg=10, color=Config.CYAN, size=3, player=True, life=2.4):
        self.x, self.y, self.vx, self.vy = x, y, vx, vy
        self.dmg, self.life, self.color, self.size, self.player = dmg, life, color, size, player

    def update(self, dt):
        self.x += self.vx * dt * 60
        self.y += self.vy * dt * 60
        self.life -= dt
        return self.life > 0 and -40 < self.x < Config.WIDTH+40 and -40 < self.y < Config.HEIGHT+40

    def draw(self, surf):
        pygame.draw.circle(surf, self.color, (int(self.x), int(self.y)), self.size)
        pygame.draw.circle(surf, Config.WHITE, (int(self.x), int(self.y)), max(1, self.size-1))

    def rect(self):
        s = self.size + 2
        return pygame.Rect(self.x-s, self.y-s, s*2, s*2)

# ==============================================================================
# POWERUPS  (including new SURROUND fire)
# ==============================================================================

class PowerUp:
    TYPES = ["shield", "rapid", "magnet", "slowmo", "bomb", "heal", "surround", "coin"]
    COLORS = {
        "shield": Config.CYAN, "rapid": Config.YELLOW, "magnet": Config.MAGENTA,
        "slowmo": Config.PURPLE, "bomb": Config.ORANGE, "heal": Config.LIME,
        "surround": (255, 180, 255),
        "coin": (255, 215, 60),  # bonus credits pickup
    }
    def __init__(self, x, y, ptype=None):
        self.x, self.y = x, y
        self.vy = random.uniform(1.7, 3.0)
        self.vx = random.uniform(-0.5, 0.5)
        self.type = ptype or random.choice(PowerUp.TYPES)
        self.r = 15
        self.phase = random.uniform(0, math.tau)
        self.life = 11.0

    def update(self, dt):
        self.y += self.vy * dt * 60
        self.x += self.vx * dt * 60
        self.phase += dt * 5
        self.life -= dt
        if self.x < 20 or self.x > Config.WIDTH-20:
            self.vx *= -1
        return self.life > 0 and self.y < Config.HEIGHT + 40

    def draw(self, surf):
        pulse = 0.75 + 0.25 * math.sin(self.phase)
        col = PowerUp.COLORS.get(self.type, Config.WHITE)
        r = int(self.r * pulse)
        pygame.draw.circle(surf, soft(col, 0.35), (int(self.x), int(self.y)), r+5, 2)
        pygame.draw.circle(surf, col, (int(self.x), int(self.y)), r)
        pygame.draw.circle(surf, Config.WHITE, (int(self.x), int(self.y)), max(3, r//2))

    def rect(self):
        return pygame.Rect(self.x-self.r, self.y-self.r, self.r*2, self.r*2)

# ==============================================================================
# ENEMIES  (shooting ones look like mini ships)
# ==============================================================================

_HULL_CACHE = {}

def hull(surf, pts, color):
    """Draw a ship hull with a generated metal texture (cached, no image files)."""
    left = int(min(p[0] for p in pts))
    top = int(min(p[1] for p in pts))
    local = tuple((int(round(px - left)), int(round(py - top))) for px, py in pts)
    key = (local, tuple(color[:3]))
    tex = _HULL_CACHE.get(key)
    if tex is None:
        w = max(p[0] for p in local) + 1
        h = max(p[1] for p in local) + 1
        rng = random.Random(w * 1000 + h)      # own generator: game randomness unchanged

        def shade(f):
            return tuple(max(0, min(255, int(c * f))) for c in color[:3])

        tex = pygame.Surface((w, h), pygame.SRCALPHA)
        for x in range(w):                     # rounded-metal shading, light in the middle
            d = abs(x - w / 2) / (w / 2)
            pygame.draw.line(tex, shade(1.2 - 0.6 * d), (x, 0), (x, h))
        step = max(7, h // 6)
        for y in range(step, h, step):         # armor plates
            pygame.draw.line(tex, shade(0.55), (0, y), (w, y), 1)
            pygame.draw.line(tex, shade(1.35), (0, y + 1), (w, y + 1), 1)
            off = rng.randrange(3, 12)
            for x in range(off, w, 14):        # seams and rivets
                pygame.draw.line(tex, shade(0.6), (x, y - step), (x, y), 1)
                pygame.draw.circle(tex, shade(1.5), (x + 3, y - 3), 1)
        for _ in range(w * h // 45):           # wear and grain
            tex.fill(shade(rng.uniform(0.6, 1.4)),
                     (rng.randrange(w), rng.randrange(h), 2, 1))
        mask = pygame.Surface((w, h), pygame.SRCALPHA)
        pygame.draw.polygon(mask, (255, 255, 255, 255), local)
        tex.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
        if len(_HULL_CACHE) > 200:
            _HULL_CACHE.clear()
        _HULL_CACHE[key] = tex
    surf.blit(tex, (left, top))


class Level:
    """Difficulty: one step harder every 4 waves, maximum reached near wave 500."""
    MAX_TIER = 124

    def __init__(self, wave=1):
        self.tier = min((max(1, wave) - 1) // 4, self.MAX_TIER)
        p = self.tier / self.MAX_TIER          # 0.0 .. 1.0
        q = math.sqrt(p)                       # grows faster in early waves
        self.hp = 1.0 + 0.07 * self.tier       # health   (up to x9.7)
        self.size = 1.0 + 0.5 * q              # body     (up to x1.5)
        self.speed = 1.0 + 0.9 * q             # speed    (up to x1.9)
        self.power = 1.0 + 1.5 * q             # damage   (up to x2.5)
        self.fire = 1.0 + 0.7 * q              # fire rate
        self.max_asteroids = Config.MAX_ASTEROIDS + int(14 * q)
        self.max_enemies = Config.MAX_ENEMIES + int(12 * q)
        self.max_bullets = Config.MAX_BULLETS + int(45 * q)
        self.spawn_delay = 0.50 - 0.34 * q
        self.spawn_count = 1 + int(2 * q)


class Asteroid:
    def __init__(self, lv):
        self.x = random.uniform(40, Config.WIDTH-40)
        self.y = random.uniform(-70, -25)
        self.r = random.uniform(18, 36) * lv.size
        self.vy = random.uniform(2.3, 5.0) * 1.03 * lv.speed
        self.vx = random.uniform(-1.3, 1.3)
        self.rot = random.uniform(0, math.tau)
        self.spin = random.uniform(-0.08, 0.08)
        self.hp = int((self.r / lv.size * 0.75 + 6) * lv.hp)
        self.max_hp = self.hp
        self.alive = True
        self.points = int(self.r * 1.6 * (1 + lv.tier * 0.05))
        self.verts = []
        n = random.randint(6, 9)
        for i in range(n):
            a = i * math.tau / n + random.uniform(-0.2, 0.2)
            rad = self.r * random.uniform(0.7, 1.15)
            self.verts.append((math.cos(a)*rad, math.sin(a)*rad))
        self.color = random.choice([(140,90,60), (100,100,130), (80,60,100), (120,70,50)])

    def update(self, dt, mult=1.0):
        if not self.alive: return False
        self.y += self.vy * mult * dt * 60
        self.x += self.vx * dt * 60
        self.rot += self.spin
        if self.x < -40 or self.x > Config.WIDTH+40: self.vx *= -1
        return self.y < Config.HEIGHT + 60

    def damage(self, d):
        self.hp -= d
        if self.hp <= 0:
            self.alive = False
            return True
        return False

    def draw(self, surf):
        if not self.alive: return
        pts = []
        cr, sr = math.cos(self.rot), math.sin(self.rot)
        for vx, vy in self.verts:
            pts.append((self.x + vx*cr - vy*sr, self.y + vx*sr + vy*cr))
        pygame.draw.polygon(surf, self.color, pts)
        pygame.draw.polygon(surf, soft(Config.WHITE, 0.45), pts, 1)
        if self.hp < self.max_hp:
            ratio = self.hp / self.max_hp
            bw = self.r * 1.3
            pygame.draw.rect(surf, Config.RED, (self.x-bw/2, self.y-self.r-8, bw, 3))
            pygame.draw.rect(surf, Config.LIME, (self.x-bw/2, self.y-self.r-8, bw*ratio, 3))

    def rect(self):
        r = self.r * 0.72
        return pygame.Rect(self.x-r, self.y-r, r*2, r*2)


class MiniShip:
    """Shooting enemies now look like small ships"""
    def __init__(self, lv, kind="drone"):
        self.kind = kind
        self.x = random.uniform(45, Config.WIDTH-45)
        self.y = random.uniform(-55, -15)
        self.vx = random.uniform(-1.6, 1.6)
        self.vy = random.uniform(1.5, 3.0) * 1.04 * lv.speed
        self.alive = True
        self.phase = random.uniform(0, math.tau)
        self.shoot_cd = random.uniform(0.7, 1.6)

        if kind == "drone":
            self.hp = 21
            self.points = 35
            self.w, self.h = 40, 48          # 2x bigger
            self.color = Config.MAGENTA
            self.fire_dmg = 7
            self.fire_spd = 5.2
        elif kind == "heavy":
            self.hp = 47
            self.points = 70
            self.w, self.h = 56, 52          # 2x bigger
            self.color = (200, 70, 90)
            self.fire_dmg = 12
            self.fire_spd = 4.3
            self.vy *= 0.75
        elif kind == "seeker":
            self.hp = 16
            self.points = 50
            self.w, self.h = 32, 36          # 2x bigger
            self.color = Config.LIME
            self.fire_dmg = 6
            self.fire_spd = 6.0
            side = random.choice([-1, 1])
            self.x = -30 if side < 0 else Config.WIDTH + 30
            self.y = random.uniform(90, Config.HEIGHT*0.5)
            self.vx = side * random.uniform(2.8, 4.2)
        else:  # elite
            self.hp = 59
            self.points = 110
            self.w, self.h = 48, 56          # 2x bigger
            self.color = Config.PURPLE
            self.fire_dmg = 9
            self.fire_spd = 5.8
            self.shoot_cd = 0.55

        # scale by difficulty level
        self.hp = int(self.hp * lv.hp)
        self.w, self.h = int(self.w * lv.size), int(self.h * lv.size)
        self.fire_dmg = int(round(self.fire_dmg * lv.power))
        self.fire_spd *= 1 + (lv.speed - 1) * 0.75
        self.points = int(self.points * (1 + lv.tier * 0.05))
        self.contact = int(14 * lv.power)
        self.speed_mult = lv.speed
        self.fire_rate = lv.fire
        if kind == "seeker":
            self.vx *= lv.speed
        self.max_hp = self.hp

    def update(self, dt, px, py, bullets, mult=1.0):
        if not self.alive: return False
        self.phase += dt * 3

        if self.kind == "seeker":
            dx, dy = px - self.x, py - self.y
            dist = length(dx, dy) + 0.01
            self.vx += (dx/dist) * 0.17
            self.vy += (dy/dist) * 0.17
            spd = length(self.vx, self.vy)
            maxs = 5.3 * self.speed_mult
            if spd > maxs:
                self.vx = self.vx/spd * maxs
                self.vy = self.vy/spd * maxs
        else:
            if abs(self.x - px) > 12:
                self.vx += 0.035 * (1 if px > self.x else -1)
                self.vx = clamp(self.vx, -2.6 * self.speed_mult, 2.6 * self.speed_mult)
            if self.x < 20 or self.x > Config.WIDTH-20:
                self.vx *= -1

        self.y += self.vy * mult * dt * 60
        self.x += self.vx * dt * 60

        self.shoot_cd -= dt
        if self.shoot_cd <= 0 and 25 < self.y < Config.HEIGHT - 90:
            ang = angle_to(self.x, self.y, px, py)
            bullets.append(Bullet(self.x, self.y + 8,
                                  math.cos(ang)*self.fire_spd, math.sin(ang)*self.fire_spd,
                                  self.fire_dmg, Config.ORANGE, 3, False, 2.3))
            if self.kind == "elite":
                for off in (-0.28, 0.28):
                    a2 = ang + off
                    bullets.append(Bullet(self.x, self.y + 6,
                                          math.cos(a2)*self.fire_spd*0.9, math.sin(a2)*self.fire_spd*0.9,
                                          self.fire_dmg-2, Config.PINK, 2, False, 2.1))
            self.shoot_cd = (random.uniform(0.9, 1.7) if self.kind != "elite" else random.uniform(0.5, 0.85)) / self.fire_rate

        return -50 < self.x < Config.WIDTH+50 and -50 < self.y < Config.HEIGHT+50

    def damage(self, d):
        self.hp -= d
        if self.hp <= 0:
            self.alive = False
            return True
        return False

    def draw(self, surf):
        if not self.alive: return
        x, y, w, h = self.x, self.y, self.w, self.h
        # Enemy ship pointing down (toward player) - proper fighter shape
        body = [
            (x, y + h//2),                     # nose down
            (x - w*0.45, y - h*0.15),
            (x - w*0.2, y - h*0.35),
            (x - w*0.12, y - h//2),             # left rear
            (x + w*0.12, y - h//2),             # right rear
            (x + w*0.2, y - h*0.35),
            (x + w*0.45, y - h*0.15),
        ]
        hull(surf, body, self.color)
        pygame.draw.polygon(surf, Config.WHITE, body, 2)
        # cockpit
        pygame.draw.circle(surf, Config.YELLOW, (int(x), int(y + 2)), max(3, w//8))
        # engines on top (rear)
        pygame.draw.circle(surf, soft(Config.ORANGE, 0.8), (int(x - w*0.12), int(y - h//2 - 2)), 4)
        pygame.draw.circle(surf, soft(Config.ORANGE, 0.8), (int(x + w*0.12), int(y - h//2 - 2)), 4)

    def rect(self):
        return pygame.Rect(self.x - self.w//2, self.y - self.h//2, self.w, self.h)


class Boss:
    def __init__(self, wave):
        self.x = Config.WIDTH // 2
        self.y = -90
        self.target_y = 150
        lv = Level(wave)
        self.lv = lv
        self.hp = min(160 + wave * 40, 8160 + max(0, wave - 200) * 15)
        self.max_hp = self.hp
        self.alive = True
        self.phase = 1
        self.timer = 0
        self.shoot_cd = 0
        self.points = 450 + wave * 90
        self.w, self.h = int(100 * lv.size), int(75 * lv.size)
        self.contact = int(22 * lv.power)
        self.entered = False
        self.color = Config.PURPLE

    def update(self, dt, px, py, bullets, mult=1.0):
        if not self.alive: return False
        self.timer += dt
        if not self.entered:
            self.y += 2.0 * dt * 60
            if self.y >= self.target_y:
                self.y = self.target_y
                self.entered = True
            return True
        self.x += math.sin(self.timer * 1.25) * 3.2 * self.lv.speed * dt * 60
        self.x = clamp(self.x, 70, Config.WIDTH-70)
        self.shoot_cd -= dt
        if self.shoot_cd <= 0:
            if self.phase == 1:
                for off in (-0.4, 0, 0.4):
                    a = math.pi/2 + off
                    bullets.append(Bullet(self.x, self.y+35, math.cos(a)*4.6*self.lv.speed, math.sin(a)*4.6*self.lv.speed,
                                          int(11 * self.lv.power), Config.MAGENTA, 4, False, 3.0))
                self.shoot_cd = 1.05 / self.lv.fire
            else:
                for i in range(5):
                    a = angle_to(self.x, self.y, px, py) + (i-2)*0.2
                    bullets.append(Bullet(self.x, self.y+28, math.cos(a)*5.4*self.lv.speed, math.sin(a)*5.4*self.lv.speed,
                                          int(9 * self.lv.power), Config.RED, 3, False, 2.7))
                self.shoot_cd = 0.7 / self.lv.fire
        if self.hp < self.max_hp * 0.4:
            self.phase = 2
        return True

    def damage(self, d):
        self.hp -= d
        if self.hp <= 0:
            self.alive = False
            return True
        return False

    def draw(self, surf):
        if not self.alive: return
        # Big ship shape
        pts = [
            (self.x, self.y + self.h//2),
            (self.x - self.w//2, self.y),
            (self.x - self.w//3, self.y - self.h//2),
            (self.x + self.w//3, self.y - self.h//2),
            (self.x + self.w//2, self.y),
        ]
        hull(surf, pts, self.color)
        pygame.draw.polygon(surf, Config.WHITE, pts, 2)
        core = Config.RED if self.phase == 2 else Config.CYAN
        pygame.draw.circle(surf, core, (int(self.x), int(self.y)), 18)
        pygame.draw.circle(surf, Config.WHITE, (int(self.x), int(self.y)), 7)
        # HP bar
        bw = 170
        ratio = max(0, self.hp / self.max_hp)
        pygame.draw.rect(surf, (40,20,40), (Config.WIDTH//2 - bw//2, 18, bw, 13), border_radius=3)
        pygame.draw.rect(surf, Config.MAGENTA if self.phase==1 else Config.RED,
                         (Config.WIDTH//2 - bw//2, 18, int(bw*ratio), 13), border_radius=3)

    def rect(self):
        return pygame.Rect(self.x - self.w//2 + 10, self.y - self.h//2 + 8, self.w-20, self.h-16)

# ==============================================================================
# PLAYER  (4x larger ship)
# ==============================================================================

class Player:
    def __init__(self, ship_data, upgrades):
        self.ship = ship_data
        self.upgrades = upgrades  # dict of 5 types
        self.x = Config.WIDTH // 2
        self.y = Config.HEIGHT - 180
        self.vx = 0.0
        self.vy = 0.0

        # Reasonable size for mobile (was too big before)
        self.w = 56
        self.h = 70

        # base from ship + upgrades
        eng = ship_data["engine"] + upgrades.get("engine", 0)
        wep = ship_data["weapon"] + upgrades.get("weapon", 0)
        arm = ship_data["armor"] + upgrades.get("armor", 0)
        ene = ship_data["energy"] + upgrades.get("energy", 0)
        spe = ship_data["special"] + upgrades.get("special", 0)

        self.speed_mult = 1.0 + eng * 0.11
        self.base_fire = max(0.06, 0.20 - wep * 0.015)
        self.bullet_dmg = 10 + wep * 3 + spe
        self.bullet_spd = 10.5 + wep * 0.4
        self.max_hp = 90 + arm * 18
        self.hp = self.max_hp
        self.max_energy = 90 + ene * 16
        self.energy = self.max_energy
        self.special_level = spe

        self.invuln = 0.0
        self.boosting = False
        self.fire_cd = 0.0
        self.shield_t = 0.0
        self.rapid_t = 0.0
        self.magnet_t = 0.0
        self.slowmo_t = 0.0
        self.surround_t = 0.0   # NEW powerup
        self.combo = 0
        self.combo_t = 0.0
        self.score_mult = 1.0
        self.color = ship_data["color"]

    def update(self, dt, keys, touch_x, particles, touch_y=None):
        # Horizontal
        target_x = 0.0
        if keys[pygame.K_LEFT] or keys[pygame.K_a]:
            target_x = -Config.SHIP_BASE_SPEED * self.speed_mult
        if keys[pygame.K_RIGHT] or keys[pygame.K_d]:
            target_x = Config.SHIP_BASE_SPEED * self.speed_mult

        # Vertical (forward / backward)
        target_y = 0.0
        if keys[pygame.K_UP] or keys[pygame.K_w]:
            target_y = -Config.SHIP_VERT_SPEED * self.speed_mult   # move up (forward)
        if keys[pygame.K_DOWN] or keys[pygame.K_s]:
            target_y = Config.SHIP_VERT_SPEED * self.speed_mult    # move down (backward)

        # Touch: horizontal follow + vertical follow
        if touch_x is not None:
            dx = touch_x - self.x
            target_x = clamp(dx * 0.22, -Config.SHIP_BASE_SPEED*1.35*self.speed_mult,
                             Config.SHIP_BASE_SPEED*1.35*self.speed_mult)
        if touch_y is not None:
            dy = touch_y - self.y
            target_y = clamp(dy * 0.18, -Config.SHIP_VERT_SPEED*1.3*self.speed_mult,
                             Config.SHIP_VERT_SPEED*1.3*self.speed_mult)

        # Boost (Space only now)
        self.boosting = keys[pygame.K_SPACE] and self.energy > 3
        if self.boosting:
            self.energy -= 24 * dt
            target_x *= Config.SHIP_BOOST_MULT
            target_y *= Config.SHIP_BOOST_MULT
            particles.trail(self.x, self.y + self.h//2 + 6, Config.YELLOW, True)
        else:
            self.energy = min(self.max_energy, self.energy + 13 * dt)
            if abs(self.vx) > 1.2 or abs(self.vy) > 1.2:
                particles.trail(self.x, self.y + self.h//2 + 6, self.color, False)

        # Apply horizontal
        self.vx += (target_x - self.vx) * Config.ACCEL
        self.vx *= Config.FRICTION if abs(target_x) < 0.1 else 0.95
        self.x += self.vx * dt * 60
        self.x = clamp(self.x, self.w//2 + 8, Config.WIDTH - self.w//2 - 8)

        # Apply vertical
        self.vy += (target_y - self.vy) * Config.ACCEL
        self.vy *= Config.FRICTION if abs(target_y) < 0.1 else 0.95
        self.y += self.vy * dt * 60
        # keep ship in playable area (not too high, not below bottom)
        self.y = clamp(self.y, self.h//2 + 40, Config.HEIGHT - self.h//2 - 20)

        for t in ("invuln", "shield_t", "rapid_t", "magnet_t", "slowmo_t", "surround_t", "fire_cd", "combo_t"):
            setattr(self, t, max(0.0, getattr(self, t) - dt))
        if self.combo_t <= 0:
            self.combo = 0
            self.score_mult = 1.0

    def try_shoot(self, bullets):
        rate = self.base_fire * (0.42 if self.rapid_t > 0 else 1.0)
        if self.fire_cd > 0:
            return
        self.fire_cd = rate
        dmg = self.bullet_dmg
        spd = self.bullet_spd
        col = self.color

        # main forward
        bullets.append(Bullet(self.x, self.y - self.h//2, 0, -spd, dmg, col, 4))

        # side shots based on weapon/special
        if self.ship["weapon"] + self.upgrades.get("weapon", 0) >= 2:
            bullets.append(Bullet(self.x-18, self.y - self.h//3, -1.5, -spd*0.95, dmg*0.7, col, 3))
            bullets.append(Bullet(self.x+18, self.y - self.h//3, 1.5, -spd*0.95, dmg*0.7, col, 3))

        # SURROUND powerup: fire in all directions
        if self.surround_t > 0:
            for i in range(8):
                a = i * math.tau / 8
                bullets.append(Bullet(self.x, self.y,
                                      math.cos(a)*spd*0.85, math.sin(a)*spd*0.85,
                                      dmg*0.65, (255,180,255), 3, True, 1.6))

        # high special ships get rear/diagonal shots
        if self.special_level >= 3 and self.surround_t <= 0:
            bullets.append(Bullet(self.x-22, self.y, -3.5, -spd*0.6, dmg*0.5, col, 2))
            bullets.append(Bullet(self.x+22, self.y, 3.5, -spd*0.6, dmg*0.5, col, 2))

    def hit(self, dmg, particles):
        if self.invuln > 0 or self.shield_t > 0:
            if self.shield_t > 0:
                particles.emit(self.x, self.y, Config.CYAN, 6, 4, 0.35, 2.5)
            return False
        self.hp -= dmg
        self.invuln = 1.0
        particles.explosion(self.x, self.y, Config.MAGENTA, 0.7)
        self.combo = 0
        self.score_mult = 1.0
        return self.hp <= 0

    def add_combo(self, pts):
        self.combo += 1
        self.combo_t = 2.1
        self.score_mult = 1.0 + min(2.8, self.combo * 0.09)
        return int(pts * self.score_mult)

    def power(self, ptype, particles):
        if ptype == "shield":
            self.shield_t = 6.5
            particles.emit(self.x, self.y, Config.CYAN, 14, 3.5, 0.45)
        elif ptype == "rapid":
            self.rapid_t = 7.0
        elif ptype == "magnet":
            self.magnet_t = 8.0
        elif ptype == "slowmo":
            self.slowmo_t = 5.0
        elif ptype == "heal":
            self.hp = min(self.max_hp, self.hp + 40)
            particles.emit(self.x, self.y, Config.LIME, 12, 3, 0.4)
        elif ptype == "bomb":
            return "bomb"
        elif ptype == "surround":
            self.surround_t = 8.5
            particles.emit(self.x, self.y, (255,180,255), 16, 4, 0.5)
        elif ptype == "coin":
            particles.emit(self.x, self.y, (255, 215, 60), 10, 3, 0.4)
            return "coin"
        return None

    def draw(self, surf):
        if self.invuln > 0 and int(self.invuln * 10) % 2 == 0:
            return
        col = bright(self.color, 35) if self.shield_t > 0 else self.color
        x, y, w, h = self.x, self.y, self.w, self.h

        # Main body (sleek fighter shape)
        body = [
            (x, y - h//2),                    # nose
            (x - w*0.18, y - h*0.15),
            (x - w*0.42, y + h*0.35),          # left wing tip
            (x - w*0.22, y + h*0.15),
            (x - w*0.12, y + h//2),            # left rear
            (x + w*0.12, y + h//2),            # right rear
            (x + w*0.22, y + h*0.15),
            (x + w*0.42, y + h*0.35),          # right wing tip
            (x + w*0.18, y - h*0.15),
        ]
        hull(surf, body, col)
        pygame.draw.polygon(surf, Config.WHITE, body, 2)

        # Inner body / fuselage
        inner = [
            (x, y - h*0.35),
            (x - w*0.12, y + h*0.25),
            (x + w*0.12, y + h*0.25),
        ]
        pygame.draw.polygon(surf, soft(col, 0.65), inner)

        # Cockpit glass
        pygame.draw.ellipse(surf, soft(Config.WHITE, 0.85),
                            (x - 8, y - h*0.28, 16, 18))
        pygame.draw.ellipse(surf, soft(col, 0.5),
                            (x - 5, y - h*0.24, 10, 12))

        # Wing stripes
        pygame.draw.line(surf, soft(Config.WHITE, 0.5),
                         (x - w*0.15, y - 5), (x - w*0.35, y + h*0.25), 2)
        pygame.draw.line(surf, soft(Config.WHITE, 0.5),
                         (x + w*0.15, y - 5), (x + w*0.35, y + h*0.25), 2)

        # Engine nozzles
        pygame.draw.rect(surf, soft(col, 0.4), (x - 14, y + h//2 - 4, 10, 8), border_radius=2)
        pygame.draw.rect(surf, soft(col, 0.4), (x + 4, y + h//2 - 4, 10, 8), border_radius=2)

        # Engine glow
        if self.boosting:
            pygame.draw.circle(surf, Config.YELLOW, (int(x - 9), int(y + h//2 + 8)), 7)
            pygame.draw.circle(surf, Config.ORANGE, (int(x + 9), int(y + h//2 + 8)), 7)
            pygame.draw.circle(surf, Config.WHITE, (int(x - 9), int(y + h//2 + 8)), 3)
            pygame.draw.circle(surf, Config.WHITE, (int(x + 9), int(y + h//2 + 8)), 3)
        else:
            pygame.draw.circle(surf, soft(Config.CYAN, 0.6), (int(x - 9), int(y + h//2 + 5)), 4)
            pygame.draw.circle(surf, soft(Config.CYAN, 0.6), (int(x + 9), int(y + h//2 + 5)), 4)

        # Shield ring
        if self.shield_t > 0:
            pulse = 0.75 + 0.25 * math.sin(pygame.time.get_ticks() * 0.012)
            pygame.draw.circle(surf, soft(Config.CYAN, 0.35), (int(x), int(y)), int(42 * pulse), 2)

        # Surround ring
        if self.surround_t > 0:
            pygame.draw.circle(surf, soft((255, 180, 255), 0.45), (int(x), int(y)), 38, 2)

    def rect(self):
        return pygame.Rect(self.x - self.w*0.3, self.y - self.h*0.32, self.w*0.6, self.h*0.68)

# ==============================================================================
# SAVE
# ==============================================================================

class Save:
    def __init__(self):
        self.path = Config.SAVE_FILE
        self.data = {
            "high_score": 0,
            "credits": 0,
            "owned_ships": [0],
            "selected_ship": 0,
            "upgrades": {"engine": 0, "weapon": 0, "armor": 0, "energy": 0, "special": 0},
            "total_kills": 0,
            "total_runs": 0,
            "sfx_vol": 0.7,
            "music_vol": 0.45,
        }
        self.load()

    def load(self):
        try:
            if os.path.exists(self.path):
                with open(self.path, "r") as f:
                    d = json.load(f)
                    self.data.update(d)
        except Exception:
            pass

    def save(self):
        try:
            with open(self.path, "w") as f:
                json.dump(self.data, f)
        except Exception:
            pass

    def add_run(self, score, kills):
        self.data["total_runs"] += 1
        self.data["total_kills"] += kills
        if score > self.data["high_score"]:
            self.data["high_score"] = score
        # More generous credit rewards so players can buy ships
        earned = score // 3 + kills * 2
        self.data["credits"] += earned
        self.save()
        return earned

# ==============================================================================
# UI
# ==============================================================================

class UI:
    def __init__(self):
        self.xl = pygame.font.SysFont("Arial", 48, bold=True)
        self.lg = pygame.font.SysFont("Arial", 36, bold=True)
        self.md = pygame.font.SysFont("Arial", 28, bold=True)
        self.sm = pygame.font.SysFont("Arial", 22)
        self.xs = pygame.font.SysFont("Arial", 18)

    def text(self, surf, t, font, col, x, y, center=False):
        img = font.render(str(t), True, col)
        r = img.get_rect()
        if center: r.center = (x, y)
        else: r.topleft = (x, y)
        surf.blit(img, r)
        return r

    def bar(self, surf, x, y, w, h, ratio, col, bg=(35,35,55)):
        ratio = clamp(ratio, 0, 1)
        pygame.draw.rect(surf, bg, (x, y, w, h), border_radius=4)
        if ratio > 0:
            pygame.draw.rect(surf, col, (x, y, int(w*ratio), h), border_radius=4)
        pygame.draw.rect(surf, soft(Config.WHITE, 0.25), (x, y, w, h), 1, border_radius=4)

    def button(self, surf, label, x, y, w, h, color=Config.CYAN, text_col=Config.WHITE):
        """Large touch-friendly button. Returns the rect for hit testing."""
        pygame.draw.rect(surf, soft(color, 0.22), (x, y, w, h), border_radius=14)
        pygame.draw.rect(surf, color, (x, y, w, h), 3, border_radius=14)
        self.text(surf, label, self.md, text_col, x + w // 2, y + h // 2, center=True)
        return pygame.Rect(x, y, w, h)

# ==============================================================================
# GAME
# ==============================================================================

class Game:
    def __init__(self):
        pygame.init()
        # FULLSCREEN vertical
        info = pygame.display.Info()
        # Prefer real fullscreen on mobile
        try:
            self.screen = pygame.display.set_mode((0, 0), pygame.FULLSCREEN | pygame.SCALED)
        except Exception:
            self.screen = pygame.display.set_mode((info.current_w, info.current_h), pygame.FULLSCREEN)
        Config.WIDTH, Config.HEIGHT = self.screen.get_size()
        # fallback safety
        if Config.WIDTH < 300 or Config.HEIGHT < 400:
            Config.WIDTH, Config.HEIGHT = 480, 800
            self.screen = pygame.display.set_mode((Config.WIDTH, Config.HEIGHT), pygame.SCALED | pygame.RESIZABLE)

        pygame.display.set_caption(Config.TITLE)
        self.clock = pygame.time.Clock()
        self.running = True
        self.ui = UI()
        self.save = Save()
        self.audio = AudioManager()
        try:
            self.audio.set_sfx_vol(float(self.save.data.get("sfx_vol", 0.7)))
            self.audio.set_music_vol(float(self.save.data.get("music_vol", 0.45)))
        except Exception:
            pass
        self.particles = ParticleSystem()
        self.stars = StarField()

        self.state = "menu"  # menu, shop, hangar, play, pause, over, settings
        self.player = None
        self.asteroids = []
        self.enemies = []
        self.bullets = []
        self.powerups = []
        self.boss = None
        self.score = 0
        self.kills = 0
        self.wave = 1
        self.lv = Level(1)
        self.diff = 1.0
        self.spawn_t = 0.4
        self.wave_t = 0.0
        self.touch_x = None
        self.touch_y = None
        self.shake = 0.0
        self.flash = 0.0
        self.msg = ""
        self.msg_t = 0.0
        self.credits_earned = 0
        self.run_credits = 0  # credits collected during this run (coins)
        self.event_t = 0.0
        self.event_name = ""
        self.shop_index = 0
        self.hangar_index = 0
        # small STOP button rect (set in draw_hud)
        self.stop_rect = pygame.Rect(0, 0, 1, 1)
        try:
            self.audio.play_music("menu_loop")
        except Exception:
            pass

    def current_ship(self):
        sid = self.save.data["selected_ship"]
        for s in SHIPS:
            if s["id"] == sid:
                return s
        return SHIPS[0]

    def reset_run(self):
        ship = self.current_ship()
        self.player = Player(ship, self.save.data["upgrades"].copy())
        self.asteroids.clear()
        self.enemies.clear()
        self.bullets.clear()
        self.powerups.clear()
        self.boss = None
        self.particles.clear()
        self.score = 0
        self.kills = 0
        self.wave = 1
        self.lv = Level(1)
        self.diff = 1.0
        self.spawn_t = 0.5
        self.wave_t = 0.0
        self.shake = self.flash = 0.0
        self.msg = ""
        self.msg_t = 0.0
        self.run_credits = 0
        self.event_t = 12.0
        self.event_name = ""

    def abandon_run(self):
        """Leave to menu without saving score or credits."""
        self.audio.play_music("menu_loop")
        self.state = "menu"
        self.score = 0
        self.kills = 0
        self.run_credits = 0
        self.credits_earned = 0
        self.boss = None
        self.asteroids.clear()
        self.enemies.clear()
        self.bullets.clear()
        self.powerups.clear()
        self.particles.clear()

    def trigger_event(self):
        """Random mid-run events for variety"""
        ev = random.choice([
            "meteor", "swarm", "treasure", "calm", "elite_rush"
        ])
        self.event_name = ev
        if ev == "meteor":
            self.show_msg("METEOR SHOWER!", 2.0)
            for _ in range(6):
                self.asteroids.append(Asteroid(self.lv))
        elif ev == "swarm":
            self.show_msg("ENEMY SWARM!", 2.0)
            for _ in range(4):
                self.enemies.append(MiniShip(self.lv, random.choice(["drone", "seeker"])))
        elif ev == "treasure":
            self.show_msg("TREASURE DROP!", 2.0)
            for _ in range(3):
                self.powerups.append(PowerUp(
                    random.uniform(40, Config.WIDTH-40),
                    random.uniform(-80, -20),
                    "coin"
                ))
        elif ev == "calm":
            self.show_msg("SAFE ZONE +HEAL", 2.0)
            if self.player:
                self.player.hp = min(self.player.max_hp, self.player.hp + 25)
                self.player.energy = min(self.player.max_energy, self.player.energy + 30)
        elif ev == "elite_rush":
            self.show_msg("ELITE RUSH!", 2.0)
            self.enemies.append(MiniShip(self.lv, "elite"))
            self.enemies.append(MiniShip(self.lv, "heavy"))

    def show_msg(self, t, d=1.8):
        self.msg = t
        self.msg_t = d

    def spawn(self):
        if self.boss: return
        for _ in range(self.lv.spawn_count):
            r = random.random()
            if r < 0.48:
                if len(self.asteroids) < self.lv.max_asteroids:
                    self.asteroids.append(Asteroid(self.lv))
            elif len(self.enemies) < self.lv.max_enemies:
                kind = ("drone" if r < 0.72 else "seeker" if r < 0.85
                        else "heavy" if r < 0.93 else "elite")
                self.enemies.append(MiniShip(self.lv, kind))

    def bomb(self):
        for a in self.asteroids:
            if a.alive:
                a.alive = False
                self.particles.explosion(a.x, a.y, Config.ORANGE, 0.75)
                self.score += self.player.add_combo(a.points)
                self.kills += 1
        for e in self.enemies:
            if e.alive:
                e.alive = False
                self.particles.explosion(e.x, e.y, Config.ORANGE, 0.85)
                self.score += self.player.add_combo(e.points)
                self.kills += 1
        self.asteroids = [a for a in self.asteroids if a.alive]
        self.enemies = [e for e in self.enemies if e.alive]
        self.flash = 0.3
        self.shake = 0.35
        self.show_msg("QUANTUM BOMB!", 1.4)

    def events(self):
        for e in pygame.event.get():
            if e.type == pygame.QUIT:
                self.running = False
            elif (e.type in (pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP, pygame.MOUSEMOTION)
                    and getattr(e, "touch", False)):
                continue  # touch is handled by FINGER events (avoid double taps)
            elif e.type == pygame.KEYDOWN:
                if e.key in (pygame.K_ESCAPE, getattr(pygame, "K_AC_BACK", pygame.K_ESCAPE)):
                    if self.state == "play": self.state = "pause"
                    elif self.state == "pause": self.state = "play"
                    elif self.state in ("shop", "hangar", "settings"): self.state = "menu"
                    else: self.running = False
                if self.state == "menu":
                    if e.key in (pygame.K_SPACE, pygame.K_RETURN):
                        self.reset_run(); self.state = "play"
                    elif e.key == pygame.K_s: self.state = "shop"
                    elif e.key == pygame.K_h: self.state = "hangar"
                elif self.state == "shop":
                    if e.key == pygame.K_LEFT: self.shop_index = (self.shop_index - 1) % 15
                    if e.key == pygame.K_RIGHT: self.shop_index = (self.shop_index + 1) % 15
                    if e.key in (pygame.K_SPACE, pygame.K_RETURN): self.buy_or_select_ship()
                elif self.state == "hangar":
                    if e.key == pygame.K_LEFT: self.hangar_index = (self.hangar_index - 1) % 5
                    if e.key == pygame.K_RIGHT: self.hangar_index = (self.hangar_index + 1) % 5
                    if e.key in (pygame.K_SPACE, pygame.K_RETURN): self.buy_upgrade()
                elif self.state == "over":
                    if e.key in (pygame.K_SPACE, pygame.K_RETURN): self.state = "menu"
                elif self.state == "pause":
                    if e.key == pygame.K_q: self.abandon_run()
            elif e.type in (pygame.MOUSEBUTTONDOWN, pygame.FINGERDOWN):
                pos = e.pos if hasattr(e, "pos") else (int(e.x * Config.WIDTH), int(e.y * Config.HEIGHT))
                self.tap(pos[0], pos[1])
            elif e.type in (pygame.MOUSEBUTTONUP, pygame.FINGERUP):
                self.touch_x = None
                self.touch_y = None
            elif e.type == pygame.MOUSEMOTION and self.touch_x is not None:
                self.touch_x = e.pos[0]
                self.touch_y = e.pos[1]
            elif e.type == pygame.FINGERMOTION:
                self.touch_x = int(e.x * Config.WIDTH)
                self.touch_y = int(e.y * Config.HEIGHT)

    def tap(self, x, y):
        # Large hit zones for mobile
        bw = min(340, Config.WIDTH - 40)
        bx = (Config.WIDTH - bw) // 2

        if self.state == "menu":
            if 340 <= y <= 340 + 68:
                self.audio.play_sfx("click")
                self.audio.play_music("play_loop")
                self.reset_run(); self.state = "play"
            elif 425 <= y <= 425 + 60:
                self.audio.play_sfx("click")
                self.state = "shop"
            elif 500 <= y <= 500 + 60:
                self.audio.play_sfx("click")
                self.state = "hangar"
            elif 575 <= y <= 575 + 60:
                self.audio.play_sfx("click")
                self.state = "settings"
        elif self.state == "settings":
            if y >= Config.HEIGHT - 100:
                self.audio.play_sfx("click")
                self.state = "menu"
                self.audio.play_music("menu_loop")
            elif 220 <= y <= 290:
                # SFX volume bar
                bar_x, bar_w = 60, Config.WIDTH - 120
                self.audio.set_sfx_vol((x - bar_x) / bar_w)
                self.save.data["sfx_vol"] = self.audio.sfx_vol
                self.save.save()
                self.audio.play_sfx("click")
            elif 340 <= y <= 410:
                # Music volume bar
                bar_x, bar_w = 60, Config.WIDTH - 120
                self.audio.set_music_vol((x - bar_x) / bar_w)
                self.save.data["music_vol"] = self.audio.music_vol
                self.save.save()
        elif self.state == "shop":
            # BACK button at bottom
            if y >= Config.HEIGHT - 100:
                self.state = "menu"
            # left / right arrows zones
            elif y > 430 and y < 510:
                if x < Config.WIDTH // 2:
                    self.shop_index = (self.shop_index - 1) % 15
                else:
                    self.shop_index = (self.shop_index + 1) % 15
            else:
                self.buy_or_select_ship()
        elif self.state == "hangar":
            if y >= Config.HEIGHT - 100:
                self.state = "menu"
            else:
                # select upgrade by Y position
                for i in range(5):
                    uy = 115 + i * 95
                    if uy <= y <= uy + 85:
                        self.hangar_index = i
                        self.buy_upgrade()
                        break
        elif self.state == "over":
            self.audio.play_music("menu_loop")
            self.state = "menu"
        elif self.state == "play":
            # STOP button -> abandon (no coins, no highscore)
            if self.stop_rect.collidepoint(x, y):
                self.audio.play_sfx("click")
                self.abandon_run()
            else:
                self.touch_x = x
                self.touch_y = y
        elif self.state == "pause":
            if y >= Config.HEIGHT // 2 + 60:
                self.abandon_run()  # leave without rewards
            else:
                self.state = "play"

    def buy_or_select_ship(self):
        s = SHIPS[self.shop_index]
        owned = self.save.data["owned_ships"]
        if s["id"] in owned:
            self.save.data["selected_ship"] = s["id"]
            self.save.save()
            self.show_msg(f"Selected {s['name']}", 1.2)
        else:
            if self.save.data["credits"] >= s["price"]:
                self.save.data["credits"] -= s["price"]
                owned.append(s["id"])
                self.save.data["selected_ship"] = s["id"]
                self.save.save()
                self.show_msg(f"Bought {s['name']}!", 1.5)
            else:
                self.show_msg("Not enough credits", 1.2)

    def buy_upgrade(self):
        names = ["engine", "weapon", "armor", "energy", "special"]
        key = names[self.hangar_index]
        lvl = self.save.data["upgrades"][key]
        cost = 400 + lvl * 250 + lvl * lvl * 55
        if lvl < 10 and self.save.data["credits"] >= cost:
            self.save.data["credits"] -= cost
            self.save.data["upgrades"][key] += 1
            self.save.save()
            self.show_msg(f"{key.upper()} +1", 1.1)
        elif lvl >= 10:
            self.show_msg("MAX LEVEL", 1.0)
        else:
            self.show_msg("Need more credits", 1.1)

    def update_play(self, dt):
        keys = pygame.key.get_pressed()
        slow = 0.42 if self.player.slowmo_t > 0 else 1.0
        rdt = dt * slow
        boost = 1.0 + (0.65 if self.player.boosting else 0)
        self.stars.update(rdt, boost)
        self.player.update(rdt, keys, self.touch_x, self.particles, self.touch_y)
        self.player.try_shoot(self.bullets)

        self.wave_t += rdt
        if self.wave_t > 20:
            self.wave_t = 0
            self.wave += 1
            self.diff = 1.0 + (self.wave-1) * 0.17
            self.lv = Level(self.wave)
            self.show_msg(f"WAVE {self.wave}", 1.6)
            if self.wave % 4 == 0 and not self.boss:
                self.boss = Boss(self.wave)
                self.show_msg("BOSS INCOMING", 2.0)
                self.audio.play_sfx("boss")
                self.audio.play_music("play_loop")
            elif self.wave % 3 == 0:
                # bonus powerup rain on some waves
                for _ in range(2):
                    self.powerups.append(PowerUp(
                        random.uniform(50, Config.WIDTH-50), -30,
                        random.choice(["heal", "shield", "coin", "rapid"])
                    ))

        # random events for variety
        self.event_t -= rdt
        if self.event_t <= 0 and not self.boss:
            self.trigger_event()
            self.event_t = random.uniform(14, 22)

        self.spawn_t -= rdt
        if self.spawn_t <= 0 and not self.boss:
            self.spawn()
            self.spawn_t = self.lv.spawn_delay

        # bullets
        self.bullets = [b for b in self.bullets if b.update(rdt)][-self.lv.max_bullets:]

        # asteroids
        alive_a = []
        for a in self.asteroids:
            if a.update(rdt, boost):
                alive_a.append(a)
                if a.alive and self.player.rect().colliderect(a.rect()):
                    if self.player.hit(int(16 * self.lv.power), self.particles):
                        self.end(); return
                    a.alive = False
                    self.particles.explosion(a.x, a.y, a.color, 0.6)
                    self.shake = 0.22
        self.asteroids = [a for a in alive_a if a.alive]

        # enemies
        alive_e = []
        for e in self.enemies:
            if e.update(rdt, self.player.x, self.player.y, self.bullets, boost):
                alive_e.append(e)
                if e.alive and self.player.rect().colliderect(e.rect()):
                    if self.player.hit(e.contact, self.particles):
                        self.end(); return
                    e.alive = False
                    self.particles.explosion(e.x, e.y, e.color, 0.7)
                    self.shake = 0.2
        self.enemies = [e for e in alive_e if e.alive]

        if self.boss:
            if not self.boss.update(rdt, self.player.x, self.player.y, self.bullets, boost):
                self.boss = None
            elif self.boss.alive and self.player.rect().colliderect(self.boss.rect()):
                if self.player.hit(self.boss.contact, self.particles):
                    self.end(); return

        # collisions bullets
        for b in self.bullets[:]:
            if not b.player:
                if self.player.rect().colliderect(b.rect()):
                    if self.player.hit(b.dmg, self.particles):
                        self.end(); return
                    if b in self.bullets: self.bullets.remove(b)
                continue
            hit = False
            for a in self.asteroids:
                if a.alive and a.rect().colliderect(b.rect()):
                    if a.damage(b.dmg):
                        self.particles.explosion(a.x, a.y, a.color, 0.8)
                        self.audio.play_sfx("rock")
                        self.score += self.player.add_combo(a.points)
                        self.kills += 1
                        if random.random() < 0.3:
                            self.powerups.append(PowerUp(a.x, a.y))
                    else:
                        self.particles.emit(b.x, b.y, Config.YELLOW, 4, 4, 0.3, 2)
                    hit = True
                    break
            if hit:
                if b in self.bullets: self.bullets.remove(b)
                continue
            for e in self.enemies:
                if e.alive and e.rect().colliderect(b.rect()):
                    if e.damage(b.dmg):
                        self.particles.explosion(e.x, e.y, e.color, 0.85)
                        self.audio.play_sfx("enemy")
                        self.score += self.player.add_combo(e.points)
                        self.kills += 1
                        if random.random() < 0.32:
                            self.powerups.append(PowerUp(e.x, e.y))
                    else:
                        self.particles.emit(b.x, b.y, Config.CYAN, 4, 4, 0.3, 2)
                    hit = True
                    break
            if hit:
                if b in self.bullets: self.bullets.remove(b)
                continue
            if self.boss and self.boss.alive and self.boss.rect().colliderect(b.rect()):
                if self.boss.damage(b.dmg):
                    self.particles.explosion(self.boss.x, self.boss.y, Config.PURPLE, 1.5)
                    self.audio.play_sfx("enemy")
                    self.audio.play_sfx("boss")
                    self.score += self.player.add_combo(self.boss.points)
                    self.kills += 1
                    self.shake = 0.5
                    self.flash = 0.35
                    self.show_msg("BOSS DESTROYED!", 2.3)
                    self.boss = None
                else:
                    self.particles.emit(b.x, b.y, Config.MAGENTA, 5, 4, 0.3, 2)
                if b in self.bullets: self.bullets.remove(b)

        # powerups
        alive_p = []
        for p in self.powerups:
            if self.player.magnet_t > 0:
                dx, dy = self.player.x - p.x, self.player.y - p.y
                dist = length(dx, dy) + 0.1
                if dist < 200:
                    p.x += (dx/dist) * 4.8 * rdt * 60
                    p.y += (dy/dist) * 4.8 * rdt * 60
            if p.update(rdt):
                if p.rect().colliderect(self.player.rect()):
                    res = self.player.power(p.type, self.particles)
                    if res == "bomb":
                        self.bomb()
                    elif res == "coin":
                        bonus = 40 + self.wave * 8
                        self.run_credits += bonus
                        self.score += 30
                        self.show_msg(f"+{bonus} COINS", 1.0)
                    else:
                        self.score += 20
                        self.show_msg(p.type.upper(), 0.9)
                    self.audio.play_sfx("power")
                else:
                    alive_p.append(p)
        self.powerups = alive_p

        self.particles.update(rdt)
        self.score += rdt * 7 * self.diff * self.player.score_mult
        self.msg_t = max(0, self.msg_t - dt)
        self.shake = max(0, self.shake - dt)
        self.flash = max(0, self.flash - dt)

    def end(self):
        # only award credits/score on death (not on abandon)
        base = self.save.add_run(int(self.score), self.kills)
        self.credits_earned = base + self.run_credits
        if self.run_credits > 0:
            self.save.data["credits"] += self.run_credits
            self.save.save()
        self.state = "over"

    def draw_hud(self):
        self.ui.text(self.screen, f"{int(self.score)}", self.ui.lg, Config.WHITE, 12, 8)
        self.ui.text(self.screen, f"W{self.wave}", self.ui.sm, Config.YELLOW, Config.WIDTH-48, 10)
        self.ui.bar(self.screen, 12, 48, 140, 13, self.player.hp/self.player.max_hp, Config.LIME)
        self.ui.bar(self.screen, 12, 66, 140, 11, self.player.energy/self.player.max_energy, Config.CYAN)
        if self.player.combo > 1:
            self.ui.text(self.screen, f"x{self.player.combo} COMBO", self.ui.sm, Config.YELLOW,
                         Config.WIDTH//2, 46, True)
        y = 90
        if self.player.shield_t > 0:
            self.ui.text(self.screen, f"SHIELD {self.player.shield_t:.1f}", self.ui.xs, Config.CYAN, 12, y); y += 16
        if self.player.rapid_t > 0:
            self.ui.text(self.screen, f"RAPID {self.player.rapid_t:.1f}", self.ui.xs, Config.YELLOW, 12, y); y += 16
        if self.player.surround_t > 0:
            self.ui.text(self.screen, f"SURROUND {self.player.surround_t:.1f}", self.ui.xs, (255,180,255), 12, y); y += 16
        if self.player.magnet_t > 0:
            self.ui.text(self.screen, f"MAGNET {self.player.magnet_t:.1f}", self.ui.xs, Config.MAGENTA, 12, y)
        if self.msg_t > 0:
            self.ui.text(self.screen, self.msg, self.ui.md, Config.WHITE, Config.WIDTH//2, Config.HEIGHT//3, True)
        if self.run_credits > 0:
            self.ui.text(self.screen, f"Coins +{self.run_credits}", self.ui.xs, (255, 215, 60),
                         Config.WIDTH - 12, 48)

        # Small STOP button bottom-center (leave without rewards)
        sw, sh = 100, 36
        sx = (Config.WIDTH - sw) // 2
        sy = Config.HEIGHT - 48
        self.stop_rect = pygame.Rect(sx, sy, sw, sh)
        pygame.draw.rect(self.screen, soft(Config.RED, 0.35), self.stop_rect, border_radius=10)
        pygame.draw.rect(self.screen, Config.RED, self.stop_rect, 2, border_radius=10)
        self.ui.text(self.screen, "STOP", self.ui.sm, Config.WHITE, sx + sw // 2, sy + sh // 2, True)

    def draw_menu(self):
        self.stars.update(0.016, 0.5)
        self.stars.draw(self.screen)
        self.ui.text(self.screen, "NEBULA RUNNER", self.ui.xl, Config.CYAN, Config.WIDTH//2, 110, True)
        self.ui.text(self.screen, "QUANTUM EDITION", self.ui.md, Config.MAGENTA, Config.WIDTH//2, 165, True)
        ship = self.current_ship()
        self.ui.text(self.screen, f"Ship: {ship['name']}", self.ui.sm, ship["color"], Config.WIDTH//2, 220, True)
        self.ui.text(self.screen, f"HIGH: {self.save.data['high_score']}", self.ui.sm, Config.YELLOW, Config.WIDTH//2, 255, True)
        self.ui.text(self.screen, f"CREDITS: {self.save.data['credits']}", self.ui.sm, Config.LIME, Config.WIDTH//2, 290, True)

        bw = min(340, Config.WIDTH - 40)
        bx = (Config.WIDTH - bw) // 2
        self.ui.button(self.screen, "PLAY", bx, 340, bw, 68, Config.CYAN)
        self.ui.button(self.screen, "SHIP SHOP (15)", bx, 425, bw, 60, Config.YELLOW)
        self.ui.button(self.screen, "UPGRADES (5)", bx, 500, bw, 60, Config.PURPLE)
        self.ui.button(self.screen, "SETTINGS", bx, 575, bw, 60, Config.BLUE)

        self.ui.text(self.screen, "Drag anywhere  |  Space = Boost", self.ui.xs, Config.GRAY, Config.WIDTH//2, Config.HEIGHT-40, True)

    def draw_settings(self):
        self.screen.fill(Config.DARK)
        self.ui.text(self.screen, "SETTINGS", self.ui.lg, Config.CYAN, Config.WIDTH//2, 50, True)

        # SFX volume
        self.ui.text(self.screen, "SFX VOLUME", self.ui.md, Config.WHITE, Config.WIDTH//2, 180, True)
        bar_x, bar_y, bar_w, bar_h = 60, 230, Config.WIDTH - 120, 36
        pygame.draw.rect(self.screen, (40, 40, 60), (bar_x, bar_y, bar_w, bar_h), border_radius=10)
        fill = int(bar_w * self.audio.sfx_vol)
        pygame.draw.rect(self.screen, Config.CYAN, (bar_x, bar_y, fill, bar_h), border_radius=10)
        pygame.draw.rect(self.screen, Config.WHITE, (bar_x, bar_y, bar_w, bar_h), 2, border_radius=10)
        self.ui.text(self.screen, f"{int(self.audio.sfx_vol*100)}%", self.ui.sm, Config.WHITE, Config.WIDTH//2, 288, True)

        # Music volume
        self.ui.text(self.screen, "MUSIC VOLUME", self.ui.md, Config.WHITE, Config.WIDTH//2, 340, True)
        bar_y2 = 390
        pygame.draw.rect(self.screen, (40, 40, 60), (bar_x, bar_y2, bar_w, bar_h), border_radius=10)
        fill2 = int(bar_w * self.audio.music_vol)
        pygame.draw.rect(self.screen, Config.MAGENTA, (bar_x, bar_y2, fill2, bar_h), border_radius=10)
        pygame.draw.rect(self.screen, Config.WHITE, (bar_x, bar_y2, bar_w, bar_h), 2, border_radius=10)
        self.ui.text(self.screen, f"{int(self.audio.music_vol*100)}%", self.ui.sm, Config.WHITE, Config.WIDTH//2, 448, True)

        status = "Audio OK" if self.audio.enabled else "Audio unavailable on this device"
        self.ui.text(self.screen, status, self.ui.xs, Config.GRAY, Config.WIDTH//2, 520, True)

        self.ui.button(self.screen, "BACK", (Config.WIDTH-280)//2, Config.HEIGHT-90, 280, 70, Config.RED)

    def draw_shop(self):
        self.screen.fill(Config.DARK)
        self.ui.text(self.screen, "SHIP SHOP", self.ui.lg, Config.CYAN, Config.WIDTH//2, 28, True)
        self.ui.text(self.screen, f"Credits: {self.save.data['credits']}", self.ui.md, Config.YELLOW, Config.WIDTH//2, 72, True)

        s = SHIPS[self.shop_index]
        owned = s["id"] in self.save.data["owned_ships"]
        selected = s["id"] == self.save.data["selected_ship"]

        # preview ship
        cx, cy = Config.WIDTH//2, 200
        pts = [(cx, cy-55), (cx-50, cy+55), (cx-12, cy+18), (cx+12, cy+18), (cx+50, cy+55)]
        hull(self.screen, pts, s["color"])
        pygame.draw.polygon(self.screen, Config.WHITE, pts, 3)
        pygame.draw.circle(self.screen, Config.WHITE, (cx, cy-18), 12)

        self.ui.text(self.screen, s["name"], self.ui.lg, s["color"], Config.WIDTH//2, 280, True)
        self.ui.text(self.screen, s["desc"], self.ui.sm, Config.GRAY, Config.WIDTH//2, 320, True)

        stats = f"ENG {s['engine']}  WEP {s['weapon']}  ARM {s['armor']}  ENE {s['energy']}  SPE {s['special']}"
        self.ui.text(self.screen, stats, self.ui.xs, Config.WHITE, Config.WIDTH//2, 355, True)

        if selected:
            self.ui.text(self.screen, "SELECTED", self.ui.md, Config.LIME, Config.WIDTH//2, 395, True)
        elif owned:
            self.ui.text(self.screen, "OWNED - TAP TO SELECT", self.ui.md, Config.CYAN, Config.WIDTH//2, 395, True)
        else:
            col = Config.LIME if self.save.data["credits"] >= s["price"] else Config.RED
            self.ui.text(self.screen, f"PRICE: {s['price']}", self.ui.md, col, Config.WIDTH//2, 395, True)

        # big prev / next buttons
        bw = min(140, Config.WIDTH // 3)
        self.ui.button(self.screen, "< PREV", 20, 440, bw, 60, Config.GRAY)
        self.ui.button(self.screen, "NEXT >", Config.WIDTH - 20 - bw, 440, bw, 60, Config.GRAY)
        self.ui.text(self.screen, f"{self.shop_index+1} / 15", self.ui.sm, Config.WHITE, Config.WIDTH//2, 470, True)

        # big action button
        action = "SELECT" if owned else "BUY"
        self.ui.button(self.screen, action, (Config.WIDTH-280)//2, 520, 280, 65, Config.CYAN)

        # BIG BACK button
        self.ui.button(self.screen, "BACK", (Config.WIDTH-280)//2, Config.HEIGHT-90, 280, 70, Config.RED)

        if self.msg_t > 0:
            self.ui.text(self.screen, self.msg, self.ui.md, Config.WHITE, Config.WIDTH//2, 600, True)

    def draw_hangar(self):
        self.screen.fill(Config.DARK)
        self.ui.text(self.screen, "UPGRADES", self.ui.lg, Config.CYAN, Config.WIDTH//2, 25, True)
        self.ui.text(self.screen, f"Credits: {self.save.data['credits']}", self.ui.md, Config.YELLOW, Config.WIDTH//2, 68, True)

        names = ["ENGINE", "WEAPON", "ARMOR", "ENERGY", "SPECIAL"]
        keys = ["engine", "weapon", "armor", "energy", "special"]
        descs = ["Speed & handling", "Damage & fire rate", "Max HP", "Boost capacity", "Extra abilities"]

        for i, name in enumerate(names):
            y = 110 + i * 95
            lvl = self.save.data["upgrades"][keys[i]]
            cost = 400 + lvl * 250 + lvl * lvl * 55
            sel = i == self.hangar_index
            col = Config.CYAN if sel else Config.GRAY
            pygame.draw.rect(self.screen, soft(col, 0.18), (25, y, Config.WIDTH-50, 85), border_radius=12)
            pygame.draw.rect(self.screen, col, (25, y, Config.WIDTH-50, 85), 3, border_radius=12)
            self.ui.text(self.screen, f"{name}  Lv.{lvl}", self.ui.md, Config.WHITE, 45, y+14)
            self.ui.text(self.screen, descs[i], self.ui.xs, Config.GRAY, 45, y+48)
            if lvl < 10:
                ccol = Config.LIME if self.save.data["credits"] >= cost else Config.RED
                self.ui.text(self.screen, f"{cost}", self.ui.md, ccol, Config.WIDTH-90, y+30)
            else:
                self.ui.text(self.screen, "MAX", self.ui.md, Config.YELLOW, Config.WIDTH-90, y+30)

        # BIG BACK button
        self.ui.button(self.screen, "BACK", (Config.WIDTH-280)//2, Config.HEIGHT-90, 280, 70, Config.RED)

        if self.msg_t > 0:
            self.ui.text(self.screen, self.msg, self.ui.md, Config.WHITE, Config.WIDTH//2, Config.HEIGHT-130, True)

    def draw_over(self):
        self.stars.draw(self.screen)
        self.particles.draw(self.screen)
        self.ui.text(self.screen, "GAME OVER", self.ui.xl, Config.MAGENTA, Config.WIDTH//2, 160, True)
        self.ui.text(self.screen, f"Score: {int(self.score)}", self.ui.lg, Config.WHITE, Config.WIDTH//2, 250, True)
        self.ui.text(self.screen, f"Wave {self.wave}  |  Kills {self.kills}", self.ui.md, Config.CYAN, Config.WIDTH//2, 310, True)
        self.ui.text(self.screen, f"+{self.credits_earned} Credits", self.ui.md, Config.LIME, Config.WIDTH//2, 360, True)
        self.ui.text(self.screen, f"Best: {self.save.data['high_score']}", self.ui.sm, Config.YELLOW, Config.WIDTH//2, 415, True)
        # Big BACK / MENU button
        self.ui.button(self.screen, "BACK TO MENU", (Config.WIDTH-300)//2, Config.HEIGHT-120, 300, 75, Config.CYAN)

    def draw_pause(self):
        overlay = pygame.Surface((Config.WIDTH, Config.HEIGHT), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 180))
        self.screen.blit(overlay, (0, 0))
        self.ui.text(self.screen, "PAUSED", self.ui.xl, Config.WHITE, Config.WIDTH//2, Config.HEIGHT//2 - 80, True)
        bw = min(300, Config.WIDTH - 60)
        bx = (Config.WIDTH - bw) // 2
        self.ui.button(self.screen, "RESUME", bx, Config.HEIGHT//2 - 10, bw, 70, Config.CYAN)
        self.ui.button(self.screen, "BACK TO MENU", bx, Config.HEIGHT//2 + 80, bw, 70, Config.RED)

    def draw(self):
        self.screen.fill(Config.BLACK)
        if self.state == "menu":
            self.draw_menu()
        elif self.state == "shop":
            self.draw_shop()
        elif self.state == "hangar":
            self.draw_hangar()
        elif self.state == "settings":
            self.draw_settings()
        elif self.state in ("play", "pause"):
            self.stars.draw(self.screen)
            for a in self.asteroids: a.draw(self.screen)
            for e in self.enemies: e.draw(self.screen)
            if self.boss: self.boss.draw(self.screen)
            for p in self.powerups: p.draw(self.screen)
            for b in self.bullets: b.draw(self.screen)
            self.particles.draw(self.screen)
            if self.player: self.player.draw(self.screen)
            self.draw_hud()
            if self.flash > 0:
                f = pygame.Surface((Config.WIDTH, Config.HEIGHT))
                f.fill(Config.WHITE)
                f.set_alpha(int(160 * self.flash / 0.35))
                self.screen.blit(f, (0, 0))
            if self.state == "pause":
                self.draw_pause()
        elif self.state == "over":
            self.draw_over()
        pygame.display.flip()

    def run(self):
        while self.running:
            dt = min(self.clock.tick(Config.FPS) / 1000.0, 0.05)
            self.events()
            if self.state == "play":
                self.update_play(dt)
            elif self.state == "menu":
                self.stars.update(dt, 0.45)
            self.draw()
        pygame.quit()
        sys.exit()

def main():
    Game().run()

if __name__ == "__main__":
    main()
