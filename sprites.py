"""Everything that moves: the player, shots, enemies, rings, power-ups and effects.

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


def mask_of(surface, threshold=127):
    """Collision mask for an image (pixels more opaque than threshold), built once."""
    key = (surface, threshold)
    m = _masks.get(key)
    if m is None:
        m = _masks[key] = pygame.mask.from_surface(surface, threshold)
    return m


def flash_of(image, boss=False):
    """Hit flash: a white silhouette for small enemies; bosses (hit constantly) just
    brighten, so they stay recognisable under heavy fire."""
    key = (image, boss)
    out = _flashes.get(key)
    if out is None:
        out = _flashes[key] = assets.add_color(image, (90, 90, 90)) if boss else assets.tint(image, C.WHITE)
    return out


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


def touching_core(player, shot):
    """Enemy shots only count when they reach the middle of the plane (fairer dodging)."""
    if not player.rect.colliderect(shot.rect):
        return False
    offset = (shot.rect.x - player.rect.x, shot.rect.y - player.rect.y)
    return player.core_mask.overlap(shot.mask, offset) is not None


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

def _core_mask(image):
    """Mask of a shrunken, centred copy of the plane: enemy shots must reach its middle."""
    core = pygame.Surface(image.get_size(), pygame.SRCALPHA)
    small = assets.scale(image, (image.get_width() * C.CORE_HITBOX, image.get_height() * C.CORE_HITBOX))
    core.blit(small, small.get_rect(center=core.get_rect().center))
    return pygame.mask.from_surface(core)


class Player(Entity):
    def __init__(self, bombs=2, invuln_time=1.0):
        super().__init__(IMG["player"], (C.WIDTH / 2, C.HEIGHT - 110))
        self.health = C.PLAYER_HEALTH
        self.energy = C.ENERGY_MAX
        self.weapon = 1
        self.bombs = bombs
        self.invuln_time = invuln_time
        # Seconds left on each timed power-up.
        self.rapid = self.shield = self.missiles = self.overdrive = 0.0
        self.invuln = 0.0
        self.boosting = False
        # Each pose (see assets: narrower when moving sideways, shorter when moving up or
        # down) with its "core" mask: enemy shots test against a shrunken, centred copy.
        self.poses = {key: (image, _core_mask(image)) for key, image in IMG["player_poses"].items()}
        self.core_mask = self.poses[(False, False)][1]

    def update(self, dt, keys):
        dx = (keys[pygame.K_d] or keys[pygame.K_RIGHT]) - (keys[pygame.K_a] or keys[pygame.K_LEFT])
        dy = (keys[pygame.K_s] or keys[pygame.K_DOWN]) - (keys[pygame.K_w] or keys[pygame.K_UP])
        image, core = self.poses[(dx != 0, dy != 0)]
        if image is not self.image:
            self.set_image(image)
            self.core_mask = core
        half_w, half_h = self.rect.width / 2, self.rect.height / 2
        # Pushing into a screen edge isn't movement: no diagonal slowdown while
        # sliding along an edge, and no boost drain while pinned against one.
        if (dx < 0 and self.pos.x <= half_w) or (dx > 0 and self.pos.x >= C.WIDTH - half_w):
            dx = 0
        if (dy < 0 and self.pos.y <= half_h) or (dy > 0 and self.pos.y >= C.HEIGHT - half_h):
            dy = 0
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

        self.pos.x = max(half_w, min(C.WIDTH - half_w, self.pos.x + dx * speed * dt))
        self.pos.y = max(half_h, min(C.HEIGHT - half_h, self.pos.y + dy * speed * dt))
        self.sync()

        self.rapid = max(0.0, self.rapid - dt)
        self.shield = max(0.0, self.shield - dt)
        self.missiles = max(0.0, self.missiles - dt)
        self.overdrive = max(0.0, self.overdrive - dt)
        self.invuln = max(0.0, self.invuln - dt)

    @property
    def magnet_boost(self):
        """Rings are pulled from twice as far while boosting or in overdrive."""
        return self.boosting or self.overdrive > 0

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
        self.invuln = self.invuln_time
        return "dead" if self.health <= 0 else "hurt"


# -------------------------------------------------------------- player shots ---

class Bullet(Entity):
    """The player's bolt: a fast streak that bursts into a small fireball where it lands."""

    def __init__(self, x, y, angle=0):
        rad = math.radians(angle)
        self.vel = pygame.Vector2(math.sin(rad), -math.cos(rad)) * C.BULLET_SPEED
        super().__init__(rotated(IMG["shot"], -angle, step=1), (x, y))   # art points up
        # Spawn with the bolt's bottom at the plane's nose (pos is the centre).
        self.rect.midbottom = (round(x), round(y))
        self.pos.update(self.rect.center)
        self.damage = C.BULLET_DAMAGE
        self.anim = None            # the impact burst, once it has hit something

    @property
    def exploding(self):
        return self.anim is not None

    def explode(self):
        self.anim = Anim(IMG["bullet_hit"], 0.05, loop=False)

    def update(self, dt):
        if self.exploding:
            image = self.anim.update(dt)
            if self.anim.done:
                self.kill()
            else:
                self.set_image(image)
            return
        self.pos += self.vel * dt
        self.sync()
        if self.offscreen(10):
            self.kill()


class Missile(Entity):
    """Homing rocket fired by the MISSILE power-up (a blue-tinted copy of the enemy rocket)."""

    def __init__(self, pos, side):
        self.vel = pygame.Vector2(side * 0.5, -1).normalize() * C.MISSILE_SPEED
        super().__init__(heading_image(IMG["missile"], self.vel), pos)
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
        self.set_image(heading_image(IMG["missile"], self.vel))
        particles.trail(self.pos - self.vel.normalize() * 10)
        self.life -= dt
        if self.life <= 0 or self.offscreen():
            self.kill()


# --------------------------------------------------------------- enemy shots ---

class EnemyShot(Entity):
    """A glowing orb fired by enemies. Only its bright core can hit you, not the glow."""

    def __init__(self, pos, vel, damage, image=None):
        super().__init__(image or IMG["orb"], pos)
        if image is None:
            self.mask = mask_of(self.image, 200)
        self.vel = pygame.Vector2(vel)
        self.damage = damage

    def update(self, dt, particles=None, target=None):
        self.pos += self.vel * dt
        self.sync()
        if self.offscreen(20):
            self.kill()


class Fireball(EnemyShot):
    """The slow, spinning fireball that bosses, Gunships and the Ace leave drifting. Each one starts at its own point in the swirl
    and spins at its own pace, so a wave of them doesn't turn in step."""

    def __init__(self, pos, vel, damage):
        self.spin = Anim(IMG["fireball"], C.FIREBALL_SPIN_TIME * random.uniform(0.75, 1.3))
        self.spin.index = random.randrange(len(self.spin.frames))
        super().__init__(pos, vel, damage, self.spin.frames[self.spin.index])

    def update(self, dt, particles=None, target=None):
        self.set_image(self.spin.update(dt))
        super().update(dt)


class Rocket(EnemyShot):
    """Enemy missile: slower and harder-hitting than an orb, leaves a smoke trail.
    With `homing` > 0 it steers toward the player for that many seconds."""

    def __init__(self, pos, vel, damage, homing=0.0):
        super().__init__(pos, vel, damage, heading_image(IMG["rocket"], pygame.Vector2(vel)))
        self.homing = homing

    def update(self, dt, particles=None, target=None):
        if self.homing > 0 and target is not None:
            self.homing -= dt
            want = (target.pos - self.pos).as_polar()[1]
            turn = (want - self.vel.as_polar()[1] + 180) % 360 - 180
            limit = 90 * dt                                   # degrees per second
            self.vel.rotate_ip(max(-limit, min(limit, turn)))
            self.set_image(heading_image(IMG["rocket"], self.vel))
        super().update(dt)
        if particles is not None:
            particles.trail(self.pos - self.vel.normalize() * 12)


# ------------------------------------------------------------------ enemies ---

class Enemy(Entity):
    """Base class: hit points, a white hit-flash, score, rings and drops."""
    score = 0
    rings = 0
    drop = 0.0              # chance of a random power-up (1.0 = always)
    guaranteed = None       # a power-up kind this enemy always drops
    size = "small"          # explosion size when destroyed

    def __init__(self, image, pos, hp):
        super().__init__(image, pos)
        self.hp = self.max_hp = hp
        self.flash = 0.0            # >0 while the white hit-flash shows
        self.flash_cooldown = 0.0   # so constant fire flickers instead of staying white
        self.escaped = False        # left the screen without being destroyed

    @property
    def invulnerable(self):
        return False

    def damage(self, amount):
        """Returns True when this hit destroys the enemy."""
        if self.invulnerable:
            return False
        self.hp -= amount
        if self.flash_cooldown <= 0:
            self.flash = 0.05
            self.flash_cooldown = 0.14
        return self.hp <= 0

    def tick_flash(self, dt):
        self.flash = max(0.0, self.flash - dt)
        self.flash_cooldown = max(0.0, self.flash_cooldown - dt)

    def leave(self):
        """Gone off-screen: no score, rings or drops."""
        self.escaped = True
        self.kill()


class Fighter(Enemy):
    """HENRY.png - dives straight down; later waves fire one aimed shot per pass."""
    score = C.FIGHTER["score"]
    rings = C.FIGHTER["rings"]
    drop = C.FIGHTER["drop"]

    def __init__(self, x, hp, shoots):
        super().__init__(IMG["fighter"], (x, -30), hp)
        lo, hi = C.FIGHTER["speed"]
        self.vel = pygame.Vector2(random.uniform(-30, 30), random.uniform(lo, hi))
        self.fire_y = random.uniform(100, 320) if shoots else None

    def update(self, dt, game):
        self.tick_flash(dt)
        self.pos += self.vel * dt
        if not 20 < self.pos.x < C.WIDTH - 20:
            self.vel.x = -self.vel.x
            self.pos.x = max(20, min(C.WIDTH - 20, self.pos.x))
        if self.fire_y is not None and self.pos.y >= self.fire_y:
            self.fire_y = None
            game.fire_orbs(self.pos + (0, 20), aimed=True)
        self.sync()
        if self.rect.top > C.HEIGHT:
            self.leave()


class Ace(Enemy):
    """A red HENRY that sweeps across the screen firing spreads. Always drops POWER."""
    score = C.ACE["score"]
    rings = C.ACE["rings"]
    guaranteed = "power"

    def __init__(self, hp, from_left):
        self.direction = 1 if from_left else -1
        super().__init__(IMG["ace"], (-40 if from_left else C.WIDTH + 40, 60), hp)
        self.time = 0.0
        self.fire_timer = 0.8

    def update(self, dt, game):
        self.tick_flash(dt)
        self.time += dt
        t = min(1.0, self.time / C.ACE["cross_time"])
        travel = (C.WIDTH + 80) * t
        self.pos.x = -40 + travel if self.direction > 0 else C.WIDTH + 40 - travel
        self.pos.y = 60 + 180 * math.sin(math.pi * t)
        self.fire_timer -= dt
        if self.fire_timer <= 0 and 0 < self.pos.x < C.WIDTH:
            self.fire_timer = C.ACE["fire_every"]
            game.fire_orbs(self.pos + (0, 22), count=3, spread=15, aimed=True)
            game.fire_fireballs(self, 1)       # and leaves a slow fireball drifting off each wing
        self.sync()
        if t >= 1.0:
            self.leave()


class Drone(Enemy):
    """Propeller pod from enemy.png - weaves side to side in formations."""
    score = C.DRONE["score"]
    rings = C.DRONE["rings"]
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
            self.leave()


class Gunship(Enemy):
    """Armoured airship from enemy.png - hovers, fires rockets, then escapes upward
    if it isn't destroyed in time. Always drops a power-up."""
    score = C.GUNSHIP["score"]
    rings = C.GUNSHIP["rings"]
    drop = 1.0
    size = "large"

    def __init__(self, x, hp):
        super().__init__(IMG["gunship"][0], (x, -70), hp)
        self.anim = Anim(IMG["gunship"], 0.1)
        self.state = "enter"
        self.time = 0.0
        self.rocket_timer = 1.2
        self.spread_timer = 2.0
        self.fireball_timer = 3.0
        self.smoke_timer = 0.0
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
            self.pos.x = max(40, min(C.WIDTH - 40, self.start_x + 70 * math.sin(self.time * 0.9)))
            self.rocket_timer -= dt
            self.spread_timer -= dt
            if self.rocket_timer <= 0:
                self.rocket_timer = g["rocket_every"]
                game.fire_rocket(self.pos + (0, 55))
            if self.spread_timer <= 0:
                self.spread_timer = g["spread_every"]
                game.fire_orbs(self.pos + (0, 50), count=3, spread=24)
            self.fireball_timer -= dt
            if self.fireball_timer <= 0:
                self.fireball_timer = g["fireball_every"]
                game.fire_fireballs(self, 2)
            if self.time >= g["hover_time"]:
                self.state = "leave"
        else:
            self.pos.y -= 120 * dt
        self.set_image(self.anim.update(dt))
        if self.hp < self.max_hp / 2:
            self.smoke_timer -= dt
            if self.smoke_timer <= 0:
                self.smoke_timer = 0.4
                game.smoke(self)
        if self.state == "leave" and self.rect.bottom < 0:
            self.leave()


class Boss(Enemy):
    """What every stage boss shares: it flies in (can't be hurt yet), has three phases
    separated by short invulnerable breaks, drops a ring for every 2% of health lost
    (in game.py), smokes when badly damaged and breathes waves of slow fireballs from
    both wings. Subclasses add move() and attack()."""
    key = "dreadnought"
    score = C.BOSS["score"]
    rings = C.BOSS["death_rings"]
    size = "boss"

    def __init__(self, hp):
        frames = IMG["boss_" + self.key]
        super().__init__(frames[0], (C.WIDTH / 2, -frames[0].get_height() / 2 - 10), hp)
        self.name = C.BOSSES[self.key]["name"]
        self.anim = Anim(frames, 0.09)
        self.entering = True
        self.angle = 0.0          # sweep position; integrated so speed changes don't jump
        self.break_timer = 0.0
        self.last_phase = 1
        self.ring_damage = 0.0    # damage dealt since the last HP ring dropped
        self.smoke_timer = 0.0
        self.fireball_timer = C.BOSS_FIREBALLS["first"]
        self.timers = {}

    @property
    def invulnerable(self):
        return self.entering or self.break_timer > 0

    @property
    def phase(self):
        frac = self.hp / self.max_hp
        return 1 if frac > 0.6 else 2 if frac > 0.3 else 3

    @property
    def muzzle(self):
        return self.pos + (0, self.rect.height / 2 - 10)

    @property
    def sweep(self):
        """How far it can move left/right of centre without leaving the screen."""
        return C.WIDTH / 2 - self.rect.width / 2 - 15

    def update(self, dt, game):
        self.tick_flash(dt)
        self.set_image(self.anim.update(dt))
        if self.entering:
            self.pos.y += 60 * dt
            if self.pos.y >= C.BOSS["y"]:
                self.pos.y = C.BOSS["y"]
                self.entering = False
            self.sync()
            return
        if self.phase > self.last_phase:
            self.last_phase = self.phase
            self.break_timer = C.BOSS["break_time"]
            game.boss_phase_break(self)
        if self.hp < self.max_hp / 2:
            self.smoke_timer -= dt
            if self.smoke_timer <= 0:
                self.smoke_timer = 0.3
                game.smoke(self)
        if self.break_timer > 0:
            self.break_timer -= dt          # holds still and doesn't attack
            return
        self.move(dt)
        self.sync()
        for key in self.timers:
            self.timers[key] -= dt
        self.attack(dt, game)
        # Every boss: a wave of slow fireballs from both wings, bigger and more often each phase.
        self.fireball_timer -= dt
        if self.fireball_timer <= 0:
            self.fireball_timer = C.BOSS_FIREBALLS["every"][self.phase - 1]
            game.fire_fireballs(self, C.BOSS_FIREBALLS["count"][self.phase - 1])

    def move(self, dt):
        self.angle += (0.6, 0.85, 1.15)[self.phase - 1] * dt
        self.pos.x = C.WIDTH / 2 + self.sweep * math.sin(self.angle)

    def attack(self, dt, game):
        pass


class Dreadnought(Boss):
    """Stage 1: rocket volleys and fanned shots, then ring bursts, then aimed streams."""
    key = "dreadnought"

    def __init__(self, hp):
        super().__init__(hp)
        self.timers = {"rockets": 2.0, "spread": 1.2, "ring": 3.0, "stream": 2.5}
        self.stream_left = 0.0
        self.stream_timer = 0.0

    def attack(self, dt, game):
        t, p = self.timers, self.phase
        if t["rockets"] <= 0:
            t["rockets"] = (2.4, 2.0, 1.6)[p - 1]
            for dx in (-36, 0, 36):
                game.fire_rocket(self.pos + (dx, self.rect.height / 2 - 30))
        if t["spread"] <= 0:
            t["spread"] = (1.8, 1.5, 1.3)[p - 1]
            game.fire_orbs(self.muzzle, count=5, spread=16)
        if p >= 2 and t["ring"] <= 0:
            t["ring"] = 3.2 if p == 2 else 2.4
            game.fire_ring(self.pos, 14)
        if p == 3:
            if t["stream"] <= 0 and self.stream_left <= 0:
                t["stream"] = 3.0
                self.stream_left = 1.2
            if self.stream_left > 0:
                self.stream_left -= dt
                self.stream_timer -= dt
                if self.stream_timer <= 0:
                    self.stream_timer = 0.12
                    game.fire_orbs(self.muzzle, aimed=True)


class Carrier(Boss):
    """Stage 2: launches squadrons of drones from its deck between rocket pairs and
    aimed fans; adds ring bursts when it's nearly beaten."""
    key = "carrier"

    def __init__(self, hp):
        super().__init__(hp)
        self.timers = {"launch": 2.0, "rockets": 3.0, "fan": 1.5, "ring": 3.0}

    def move(self, dt):
        self.angle += (0.45, 0.6, 0.8)[self.phase - 1] * dt
        self.pos.x = C.WIDTH / 2 + self.sweep * math.sin(self.angle)
        self.pos.y = C.BOSS["y"] + 12 * math.sin(self.angle * 2)

    def attack(self, dt, game):
        t, p = self.timers, self.phase
        if t["launch"] <= 0:
            t["launch"] = (5.0, 4.2, 3.4)[p - 1]
            game.launch_drones(self, 2 + p)
        if t["rockets"] <= 0:
            t["rockets"] = (3.0, 2.6, 2.2)[p - 1]
            for side in (-1, 1):
                game.fire_rocket(self.pos + (side * self.rect.width * 0.35, self.rect.height * 0.3))
        if t["fan"] <= 0:
            t["fan"] = (2.2, 1.8, 1.5)[p - 1]
            game.fire_orbs(self.muzzle, count=3 if p == 1 else 5, spread=14, aimed=True)
        if p == 3 and t["ring"] <= 0:
            t["ring"] = 2.8
            game.fire_ring(self.pos, 16)


class Warlord(Boss):
    """Stage 3: sweeping spiral bullet storms in bursts, aimed fans, and homing rockets
    from phase 2. Flies a figure of eight."""
    key = "warlord"

    def __init__(self, hp):
        super().__init__(hp)
        self.timers = {"fan": 1.6, "rockets": 3.0}
        self.spiral_angle = 0.0
        self.spiral_left = 2.5       # seconds left in this spiral burst (negative = resting)
        self.spiral_timer = 0.0

    def move(self, dt):
        self.angle += (0.55, 0.7, 0.85)[self.phase - 1] * dt
        self.pos.x = C.WIDTH / 2 + self.sweep * math.sin(self.angle)
        self.pos.y = C.BOSS["y"] + 30 * math.sin(self.angle * 2)

    def attack(self, dt, game):
        t, p = self.timers, self.phase
        self.spiral_left -= dt
        if self.spiral_left < -1.5:                      # 2.5 s storm, 1.5 s rest
            self.spiral_left = 2.5
        if self.spiral_left > 0:
            self.spiral_angle += (110, -140, 170)[p - 1] * dt   # phase 2 spins the other way
            self.spiral_timer -= dt
            if self.spiral_timer <= 0:
                self.spiral_timer = 0.14
                game.fire_spiral(self.pos + (0, 10), self.spiral_angle, p + 1)
        if t["fan"] <= 0:
            t["fan"] = (2.0, 1.7, 1.4)[p - 1]
            game.fire_orbs(self.muzzle, count=5, spread=12, aimed=True)
        if p >= 2 and t["rockets"] <= 0:
            t["rockets"] = 3.0 if p == 2 else 2.4
            for dx in (-30, 30):
                game.fire_rocket(self.pos + (dx, self.rect.height / 2 - 20), homing=1.5)


BOSS_TYPES = {"dreadnought": Dreadnought, "carrier": Carrier, "warlord": Warlord}


# -------------------------------------------------------------- score rings ---

class Ring(Entity):
    """Green score ring (from enemy.png). Pops out of kills and flies to you when close."""

    def __init__(self, pos, burst=True):
        frames = IMG["ring"]
        super().__init__(frames[0], pos)
        self.anim = Anim(frames, 0.08)
        self.anim.index = random.randrange(len(frames))
        angle = random.uniform(0, math.tau)
        speed = random.uniform(40, 130) if burst else random.uniform(0, 30)
        self.vel = pygame.Vector2(math.cos(angle) * speed, math.sin(angle) * speed - 60)

    def update(self, dt, player):
        pulled = False
        if player is not None:
            to_player = player.pos - self.pos
            reach = C.RING_MAGNET * (2 if player.magnet_boost else 1)
            if 1 < to_player.length_squared() < reach * reach:
                self.vel = to_player.normalize() * 520
                pulled = True
        if not pulled:
            self.vel.x *= max(0.0, 1 - 2 * dt)                   # drag
            self.vel.y = min(120.0, self.vel.y + 300 * dt)       # gravity, capped fall speed
        self.pos += self.vel * dt
        self.pos.x = max(10, min(C.WIDTH - 10, self.pos.x))
        self.set_image(self.anim.update(dt))
        if self.rect.top > C.HEIGHT:
            self.kill()


# ---------------------------------------------------------------- power-ups ---
# Colour rule: a capsule is the colour of the HUD bar or timer it fills.
# Green is kept for score rings and magenta for enemy shots.
POWERUPS = {
    "power":   dict(letter="P", color=C.ORANGE, name="POWER", desc="WEAPON LEVEL UP", weight=20),
    "rapid":   dict(letter="R", color=C.HIGHLIGHT, name="RAPID", desc="FASTER FIRE FOR 8S", weight=14),
    "missile": dict(letter="M", color=C.PURPLE, name="MISSILES", desc="HOMING ROCKETS FOR 12S", weight=12),
    "shield":  dict(letter="S", color=C.CYAN, name="SHIELD", desc="BLOCKS ALL DAMAGE FOR 8S", weight=12),
    "heal":    dict(letter="H", color=C.RED, name="REPAIR", desc="RESTORES 30 HEALTH", weight=16),
    "energy":  dict(letter="E", color=C.BLUE, name="OVERDRIVE", desc="FREE BOOST FOR 6S", weight=8),
    "bomb":    dict(letter="B", color=(235, 235, 245), ink=(40, 40, 60), name="BOMB",
                    desc="X TO DETONATE", weight=10),
}


class PowerUp(Entity):
    def __init__(self, kind, pos):
        super().__init__(IMG["powerup_" + kind], pos)
        self.kind = kind
        self.time = random.uniform(0, 6)
        self.base_x = self.pos.x

    def update(self, dt, player):
        self.time += dt
        to_player = player.pos - self.pos if player is not None else None
        if to_player is not None and 1 < to_player.length_squared() < C.POWERUP_MAGNET ** 2:
            self.pos += to_player.normalize() * min(320 * dt, to_player.length())
            self.base_x = self.pos.x
        else:
            self.pos.y += C.POWERUP_SPEED * dt
            self.pos.x = max(20, min(C.WIDTH - 20, self.base_x + 12 * math.sin(self.time * 3)))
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
    LIMIT = 400

    def __init__(self):
        self.items = []     # [x, y, vx, vy, life, max_life, colour, size]

    def burst(self, pos, color, count=12, speed=160, life=0.45, size=3):
        count = min(count, self.LIMIT - len(self.items))
        for _ in range(count):
            angle = random.uniform(0, math.tau)
            s = random.uniform(0.3, 1.0) * speed
            t = random.uniform(0.5, 1.0) * life
            self.items.append([pos[0], pos[1], math.cos(angle) * s, math.sin(angle) * s, t, t, color, size])

    def trail(self, pos):
        if len(self.items) < self.LIMIT:
            self.items.append([pos[0], pos[1], random.uniform(-15, 15), random.uniform(20, 50),
                               0.35, 0.35, (170, 170, 170), 3])

    def update(self, dt):
        for p in self.items:
            p[0] += p[2] * dt
            p[1] += p[3] * dt
            p[4] -= dt
        self.items = [p for p in self.items if p[4] > 0]

    def draw(self, surface, offset=(0, 0)):
        ox, oy = offset
        for x, y, _, _, life, max_life, color, size in self.items:
            s = max(1, round(size * life / max_life))
            surface.fill(color, (round(x) + ox - s // 2, round(y) + oy - s // 2, s, s))
