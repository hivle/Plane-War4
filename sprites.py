"""Everything that moves: the player, shots, enemies, power-ups and effects.

Each sprite keeps a float position (self.pos = its centre) and copies it into
self.rect every frame. Masks give pixel-perfect collisions.
"""
import math
import random

import pygame

import assets
import config as C
from assets import IMG

# ------------------------------------------------------------------ helpers ---
_masks = {}
_rotations = {}
_flashes = {}


def flash_of(image):
    """White silhouette of an image, shown for a moment when an enemy is hit."""
    out = _flashes.get(image)
    if out is None:
        out = _flashes[image] = assets.tint(image, C.WHITE)
    return out


def mask_of(surface):
    """Collision mask for an image, built once and reused."""
    m = _masks.get(surface)
    if m is None:
        m = _masks[surface] = pygame.mask.from_surface(surface)
    return m


def rotated(image, degrees, step=10):
    """Rotated copy of an image (angles rounded to `step`, cached)."""
    angle = round(degrees / step) * step % 360
    key = (image, angle)
    out = _rotations.get(key)
    if out is None:
        out = _rotations[key] = pygame.transform.rotate(image, angle)
    return out


def heading_image(base, velocity):
    """Rotate an image that points right so it points along `velocity` (screen y is down)."""
    return rotated(base, -math.degrees(math.atan2(velocity.y, velocity.x)))


def touching(a, b):
    """Cheap rectangle test first, then a pixel-perfect mask test."""
    return a.rect.colliderect(b.rect) and pygame.sprite.collide_mask(a, b) is not None


class Anim:
    """Steps through animation frames at a fixed rate."""

    def __init__(self, frames, frame_time, loop=True):
        self.frames, self.frame_time, self.loop = frames, frame_time, loop
        self.index, self.timer, self.done = 0, 0.0, False

    def update(self, dt):
        self.timer += dt
        while self.timer >= self.frame_time and not self.done:
            self.timer -= self.frame_time
            self.index += 1
            if self.index >= len(self.frames):
                if self.loop:
                    self.index = 0
                else:
                    self.index, self.done = len(self.frames) - 1, True
        return self.frames[self.index]


class Entity(pygame.sprite.Sprite):
    """A sprite with a float centre position and a collision mask."""

    def __init__(self, image, pos):
        super().__init__()
        self.pos = pygame.Vector2(pos)
        self.image = image
        self.rect = image.get_rect(center=(round(self.pos.x), round(self.pos.y)))
        self.mask = mask_of(image)

    def set_image(self, image):
        if image is not self.image:
            self.image = image
            self.rect = image.get_rect()
            self.mask = mask_of(image)
        self.sync()

    def sync(self):
        self.rect.center = (round(self.pos.x), round(self.pos.y))

    def offscreen(self, margin=60):
        r = self.rect
        return (r.bottom < -margin or r.top > C.HEIGHT + margin
                or r.right < -margin or r.left > C.WIDTH + margin)


# ------------------------------------------------------------------- player ---

class Player(Entity):
    def __init__(self):
        super().__init__(IMG["player"], (C.WIDTH / 2, C.HEIGHT - 110))
        self.health = C.PLAYER_HEALTH
        self.energy = C.ENERGY_MAX
        self.weapon = 1
        self.bombs = C.START_BOMBS
        # Seconds left on each timed power-up.
        self.rapid = self.shield = self.missiles = self.overdrive = 0.0
        self.invuln = 0.0
        self.boosting = False

    def update(self, dt, keys):
        dx = (keys[pygame.K_d] or keys[pygame.K_RIGHT]) - (keys[pygame.K_a] or keys[pygame.K_LEFT])
        dy = (keys[pygame.K_s] or keys[pygame.K_DOWN]) - (keys[pygame.K_w] or keys[pygame.K_UP])
        shift = keys[pygame.K_LSHIFT] or keys[pygame.K_RSHIFT]

        speed = C.PLAYER_SPEED
        self.boosting = bool(shift and (dx or dy) and (self.energy > 0 or self.overdrive > 0))
        if self.boosting:
            speed *= C.BOOST_MULT
            if self.overdrive <= 0:
                self.energy = max(0.0, self.energy - C.ENERGY_DRAIN * dt)
        elif not shift:
            # Recharge only once Shift is released. Recharging while it was held let an
            # empty bar alternate boost/recharge frames for a free ~1.25x boost.
            self.energy = min(C.ENERGY_MAX, self.energy + C.ENERGY_REGEN * dt)
        if dx and dy:
            speed *= 0.7071   # diagonal moves aren't faster than straight ones

        self.pos.x += dx * speed * dt
        self.pos.y += dy * speed * dt
        half_w, half_h = self.rect.width / 2, self.rect.height / 2
        self.pos.x = max(half_w, min(C.WIDTH - half_w, self.pos.x))
        self.pos.y = max(half_h, min(C.HEIGHT - half_h, self.pos.y))
        self.sync()

        self.rapid = max(0.0, self.rapid - dt)
        self.shield = max(0.0, self.shield - dt)
        self.missiles = max(0.0, self.missiles - dt)
        self.overdrive = max(0.0, self.overdrive - dt)
        self.invuln = max(0.0, self.invuln - dt)

    @property
    def visible(self):
        """Blink while invulnerable after a hit."""
        return self.invuln <= 0 or self.shield > 0 or int(self.invuln * 12) % 2 == 0

    def take_hit(self, amount):
        """Apply damage. Returns 'shield', 'hurt', 'dead', or None if it didn't land."""
        if self.invuln > 0:
            return None
        if self.shield > 0:
            self.invuln = 0.25
            return "shield"
        self.health = max(0, self.health - amount)
        self.invuln = C.INVULN_TIME
        return "dead" if self.health <= 0 else "hurt"

    def gun_pattern(self):
        """(x offset, angle in degrees) for each bullet at the current weapon level."""
        return {
            1: [(0, 0)],
            2: [(-8, 0), (8, 0)],
            3: [(0, 0), (-6, -8), (6, 8)],
            4: [(-6, 0), (6, 0), (-10, -9), (10, 9), (0, 0)],
        }[self.weapon]


# -------------------------------------------------------------- player shots ---

class Bullet(Entity):
    """The player's spinning fireball."""

    def __init__(self, x, y, angle=0):
        frames = IMG["bullet"]
        super().__init__(frames[0], (x, y))
        # Spawn with the bullet's bottom at the plane's nose (pos is the centre).
        self.rect.midbottom = (round(x), round(y))
        self.pos.update(self.rect.center)
        rad = math.radians(angle)
        self.vel = pygame.Vector2(math.sin(rad), -math.cos(rad)) * C.BULLET_SPEED
        self.anim = Anim(frames, C.BULLET_SPIN_TIME)
        self.damage = C.BULLET_DAMAGE
        self.exploding = False

    def explode(self):
        self.exploding = True
        self.anim = Anim(IMG["bullet_hit"], 0.05, loop=False)

    def update(self, dt):
        if not self.exploding:
            self.pos += self.vel * dt
        image = self.anim.update(dt)
        if self.exploding and self.anim.done:
            self.kill()
            return
        self.set_image(image)
        if self.offscreen(10):
            self.kill()


class Missile(Entity):
    """Homing rocket fired by the MISSILE power-up."""

    def __init__(self, pos, side):
        self.vel = pygame.Vector2(side * 0.5, -1).normalize() * C.MISSILE_SPEED
        super().__init__(heading_image(IMG["rocket"], self.vel), pos)
        self.life = 3.0
        self.target = None
        self.damage = C.MISSILE_DAMAGE

    def update(self, dt, enemies, particles):
        if self.target is None or not self.target.alive():
            self.target = min(enemies, key=lambda e: self.pos.distance_squared_to(e.pos), default=None)
        if self.target is not None:
            want = (self.target.pos - self.pos).as_polar()[1]
            have = self.vel.as_polar()[1]
            turn = (want - have + 180) % 360 - 180          # shortest way round
            limit = math.degrees(C.MISSILE_TURN) * dt
            self.vel.rotate_ip(max(-limit, min(limit, turn)))
        self.pos += self.vel * dt
        self.set_image(heading_image(IMG["rocket"], self.vel))
        particles.trail(self.pos - self.vel.normalize() * 10)
        self.life -= dt
        if self.life <= 0 or self.offscreen():
            self.kill()


# --------------------------------------------------------------- enemy shots ---

class EnemyShot(Entity):
    """A glowing orb fired by enemies."""

    def __init__(self, pos, vel, damage, image=None):
        super().__init__(image or IMG["orb"], pos)
        self.vel = pygame.Vector2(vel)
        self.damage = damage

    def update(self, dt, particles=None):
        self.pos += self.vel * dt
        self.sync()
        if self.offscreen(20):
            self.kill()


class Rocket(EnemyShot):
    """Enemy missile: slower and harder-hitting than an orb, leaves a smoke trail."""

    def __init__(self, pos, vel, damage):
        super().__init__(pos, vel, damage, heading_image(IMG["rocket"], pygame.Vector2(vel)))

    def update(self, dt, particles=None):
        super().update(dt)
        if particles is not None:
            particles.trail(self.pos - self.vel.normalize() * 12)


# ------------------------------------------------------------------ enemies ---

class Enemy(Entity):
    """Base class: hit points, a white hit-flash and score/drop values."""
    score = 0
    drop = 0.0
    size = "small"          # explosion size when destroyed

    def __init__(self, image, pos, hp):
        super().__init__(image, pos)
        self.hp = self.max_hp = hp
        self.flash = 0.0            # >0 while the white hit-flash shows
        self.flash_cooldown = 0.0   # so constant fire flickers instead of staying white

    def damage(self, amount):
        """Returns True when this hit destroys the enemy."""
        self.hp -= amount
        if self.flash_cooldown <= 0:
            self.flash = 0.05
            self.flash_cooldown = 0.14
        return self.hp <= 0

    def tick_flash(self, dt):
        self.flash = max(0.0, self.flash - dt)
        self.flash_cooldown = max(0.0, self.flash_cooldown - dt)


class Fighter(Enemy):
    """HENRY.png - dives straight down, drifting a little; later waves shoot back."""
    score = C.FIGHTER["score"]
    drop = C.FIGHTER["drop"]

    def __init__(self, x, hp, shoots):
        super().__init__(IMG["fighter"], (x, -30), hp)
        lo, hi = C.FIGHTER["speed"]
        self.vel = pygame.Vector2(random.uniform(-30, 30), random.uniform(lo, hi))
        self.fire_timer = random.uniform(0.6, 1.4) * C.FIGHTER["fire_every"] if shoots else None

    def update(self, dt, game):
        self.tick_flash(dt)
        self.pos += self.vel * dt
        if not 20 < self.pos.x < C.WIDTH - 20:
            self.vel.x = -self.vel.x
            self.pos.x = max(20, min(C.WIDTH - 20, self.pos.x))
        if self.fire_timer is not None:
            self.fire_timer -= dt
            if self.fire_timer <= 0 and self.pos.y < C.HEIGHT * 0.6:
                self.fire_timer = C.FIGHTER["fire_every"]
                game.fire_orbs(self.pos + (0, 20), aimed=True)
        self.sync()
        if self.rect.top > C.HEIGHT:
            self.kill()


class Drone(Enemy):
    """Propeller pod from enemy.png - weaves side to side in formations."""
    score = C.DRONE["score"]
    drop = C.DRONE["drop"]

    def __init__(self, x, y, hp, phase):
        super().__init__(IMG["drone"][0], (x, y), hp)
        self.base_x = x
        self.phase = phase
        self.time = 0.0
        self.anim = Anim(IMG["drone"], 0.06)

    def update(self, dt, game):
        self.tick_flash(dt)
        self.time += dt
        self.pos.y += C.DRONE["speed"] * dt
        self.pos.x = self.base_x + C.DRONE["sway"] * math.sin(self.time * C.DRONE["sway_speed"] + self.phase)
        self.set_image(self.anim.update(dt))
        if self.rect.top > C.HEIGHT:
            self.kill()


class Gunship(Enemy):
    """Armoured airship from enemy.png - hovers, strafes and fires rockets."""
    score = C.GUNSHIP["score"]
    drop = C.GUNSHIP["drop"]
    size = "large"

    def __init__(self, x, hp):
        super().__init__(IMG["gunship"][0], (x, -70), hp)
        self.anim = Anim(IMG["gunship"], 0.1)
        self.state = "enter"
        self.time = 0.0
        self.rocket_timer = 1.0
        self.spread_timer = 1.8
        self.start_x = x

    def update(self, dt, game):
        self.tick_flash(dt)
        g = C.GUNSHIP
        if self.state == "enter":
            self.pos.y += g["speed"] * dt
            if self.pos.y >= g["hover_y"]:
                self.state = "hover"
        elif self.state == "hover":
            self.time += dt
            self.pos.x = self.start_x + 70 * math.sin(self.time * 0.9)
            self.pos.x = max(40, min(C.WIDTH - 40, self.pos.x))
            self.rocket_timer -= dt
            self.spread_timer -= dt
            if self.rocket_timer <= 0:
                self.rocket_timer = g["rocket_every"]
                game.fire_rocket(self.pos + (0, 55))
            if self.spread_timer <= 0:
                self.spread_timer = g["spread_every"]
                game.fire_orbs(self.pos + (0, 50), count=3, spread=24)
            if self.time >= g["hover_time"]:
                self.state = "leave"
        else:
            self.pos.y += g["speed"] * 1.6 * dt
        self.set_image(self.anim.update(dt))
        if self.rect.top > C.HEIGHT:
            self.kill()


class Boss(Enemy):
    """The Dreadnought: a giant airship with three attack phases."""
    score = C.BOSS["score"]
    drop = 1.0
    size = "boss"

    def __init__(self, hp):
        super().__init__(IMG["boss"][0], (C.WIDTH / 2, -140), hp)
        self.anim = Anim(IMG["boss"], 0.09)
        self.entering = True
        self.time = 0.0
        self.timers = {"rockets": 2.0, "spread": 1.2, "ring": 3.0, "stream": 2.5}
        self.stream_left = 0.0
        self.stream_timer = 0.0

    @property
    def phase(self):
        frac = self.hp / self.max_hp
        return 1 if frac > 0.6 else 2 if frac > 0.3 else 3

    def update(self, dt, game):
        self.tick_flash(dt)
        self.set_image(self.anim.update(dt))
        if self.entering:
            self.pos.y += 60 * dt
            if self.pos.y >= C.BOSS["y"]:
                self.entering = False
            self.sync()
            return
        self.time += dt
        sweep = (0.6, 0.85, 1.15)[self.phase - 1]
        self.pos.x = C.WIDTH / 2 + (C.WIDTH / 2 - 70) * math.sin(self.time * sweep)
        self.sync()

        t = self.timers
        for key in t:
            t[key] -= dt
        muzzle = self.pos + (0, self.rect.height / 2 - 10)
        if t["rockets"] <= 0:
            t["rockets"] = (2.4, 2.0, 1.6)[self.phase - 1]
            for dx in (-36, 0, 36):
                game.fire_rocket(self.pos + (dx, self.rect.height / 2 - 30))
        if t["spread"] <= 0:
            t["spread"] = (1.8, 1.5, 1.3)[self.phase - 1]
            game.fire_orbs(muzzle, count=5, spread=16)
        if self.phase >= 2 and t["ring"] <= 0:
            t["ring"] = 3.2 if self.phase == 2 else 2.4
            game.fire_ring(self.pos, 14)
        if self.phase == 3:
            if t["stream"] <= 0 and self.stream_left <= 0:
                t["stream"] = 3.0
                self.stream_left = 1.2
            if self.stream_left > 0:
                self.stream_left -= dt
                self.stream_timer -= dt
                if self.stream_timer <= 0:
                    self.stream_timer = 0.12
                    game.fire_orbs(muzzle, aimed=True)


# ---------------------------------------------------------------- power-ups ---
# kind: (letter, colour, name shown in HUD/menus, description, drop weight)
POWERUPS = {
    "power":   ("P", C.ORANGE, "POWER", "WEAPON LEVEL UP", 26),
    "rapid":   ("R", C.RED, "RAPID", "DOUBLE FIRE RATE", 15),
    "shield":  ("S", C.GREEN, "SHIELD", "BLOCKS ALL DAMAGE", 13),
    "heal":    ("H", (240, 90, 160), "REPAIR", "RESTORES HEALTH", 16),
    "energy":  ("E", C.BLUE, "OVERDRIVE", "REFILL AND FREE BOOST", 10),
    "missile": ("M", C.PURPLE, "MISSILES", "HOMING ROCKETS", 12),
    "bomb":    ("B", C.HIGHLIGHT, "BOMB", "PRESS X TO DETONATE", 8),
}


def random_powerup():
    kinds = list(POWERUPS)
    return random.choices(kinds, weights=[POWERUPS[k][4] for k in kinds])[0]


class PowerUp(Entity):
    def __init__(self, kind, pos):
        super().__init__(IMG["powerup_" + kind], pos)
        self.kind = kind
        self.time = random.uniform(0, 6)
        self.base_x = self.pos.x

    def update(self, dt, player):
        self.time += dt
        to_player = player.pos - self.pos
        if to_player.length_squared() < C.POWERUP_MAGNET ** 2:
            self.pos += to_player.normalize() * 320 * dt if to_player.length_squared() > 1 else to_player
            self.base_x = self.pos.x
        else:
            self.pos.y += C.POWERUP_SPEED * dt
            self.pos.x = self.base_x + 14 * math.sin(self.time * 2.5)
        self.sync()
        if self.rect.top > C.HEIGHT:
            self.kill()


# ------------------------------------------------------------------ effects ---

class Effect(pygame.sprite.Sprite):
    """A one-shot animation (explosions). Optional delay for chained blasts."""

    def __init__(self, frames, pos, frame_time=0.045, delay=0.0):
        super().__init__()
        self.anim = Anim(frames, frame_time, loop=False)
        self.pos = pygame.Vector2(pos)
        self.image = frames[0]
        self.rect = self.image.get_rect(center=(round(self.pos.x), round(self.pos.y)))
        self.delay = delay

    def update(self, dt):
        if self.delay > 0:
            self.delay -= dt
            return
        self.image = self.anim.update(dt)
        self.rect = self.image.get_rect(center=(round(self.pos.x), round(self.pos.y)))
        if self.anim.done:
            self.kill()


class Particles:
    """Cheap sparks and smoke: plain lists instead of sprites."""

    def __init__(self):
        self.items = []     # [x, y, vx, vy, life, max_life, colour, size]

    def burst(self, pos, color, count=12, speed=160, life=0.45, size=3):
        for _ in range(count):
            angle = random.uniform(0, math.tau)
            s = random.uniform(0.3, 1.0) * speed
            t = random.uniform(0.5, 1.0) * life
            self.items.append([pos[0], pos[1], math.cos(angle) * s, math.sin(angle) * s, t, t, color, size])

    def trail(self, pos):
        if len(self.items) < 400:
            self.items.append([pos[0], pos[1], random.uniform(-15, 15), random.uniform(20, 50),
                               0.35, 0.35, (170, 170, 170), 3])

    def update(self, dt):
        for p in self.items:
            p[0] += p[2] * dt
            p[1] += p[3] * dt
            p[4] -= dt
        self.items = [p for p in self.items if p[4] > 0]

    def draw(self, surface):
        for x, y, _, _, life, max_life, color, size in self.items:
            s = max(1, round(size * life / max_life))
            surface.fill(color, (round(x) - s // 2, round(y) - s // 2, s, s))
