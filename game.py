"""The game itself: waves, collisions, scoring, the HUD and screen effects."""
import random

import pygame

import assets
import config as C
import ui
from assets import IMG
from scenes import Scene, PauseMenu, GameOver
from sprites import (Player, Bullet, Missile, EnemyShot, Fireball, Rocket, Fighter, Ace, Drone, Gunship, Boss,
                     BOSS_TYPES, Ring, PowerUp, POWERUPS, Effect, Particles, touching, touching_core, flash_of)

SCREEN = pygame.Rect(0, 0, C.WIDTH, C.HEIGHT)


class HudBox:
    """A HUD area that fades out while the plane flies over it."""

    def __init__(self, rect):
        self.rect = pygame.Rect(rect)
        self.alpha = 255.0
        self.surface = pygame.Surface(self.rect.size, pygame.SRCALPHA)   # reused every frame

    def update(self, dt, player_rect):
        target = 0 if self.rect.colliderect(player_rect) else 255
        step = C.HUD_FADE_SPEED * dt
        self.alpha = min(self.alpha + step, target) if self.alpha < target else max(self.alpha - step, target)

    def begin(self):
        self.surface.fill((0, 0, 0, 0))
        return self.surface

    def end(self, screen):
        if self.alpha >= 1:
            self.surface.set_alpha(int(self.alpha))
            screen.blit(self.surface, self.rect)


def _ring_pickup(player, ring):
    """Rings are easy to grab: the plane's rectangle plus a margin."""
    return player.rect.inflate(16, 16).colliderect(ring.rect)


class GameScene(Scene):
    def __init__(self, app, difficulty, start_stage=0):
        super().__init__(app)
        self.difficulty = difficulty if difficulty in C.DIFFICULTIES else "normal"
        self.mods = C.DIFFICULTIES[self.difficulty]
        self.start_stage = start_stage
        self.player = Player(self.mods["bombs"], self.mods["invuln"])
        self.bullets = pygame.sprite.Group()
        self.missiles = pygame.sprite.Group()
        self.enemies = pygame.sprite.Group()
        self.shots = pygame.sprite.Group()        # enemy orbs and rockets
        self.rings = pygame.sprite.Group()
        self.powerups = pygame.sprite.Group()
        self.effects = pygame.sprite.Group()
        self.particles = Particles()
        self.popups = []                          # [text surface, x, y, seconds left]

        self.score = self.kills = self.rings_collected = 0
        self.shots_fired = self.shots_hit = 0
        self.multiplier = self.best_multiplier = 1.0
        self.mult_hold = 0.0                      # seconds before the multiplier starts to fall
        self.ring_step = 0                        # pitch of the next ring sound
        self.ring_step_timer = 0.0
        self.time_alive = 0.0
        self.fire_timer = self.missile_timer = self.hit_sound_timer = self.bomb_lockout = 0.0
        self.hitstop = self.shake = self.flash = self.hurt_flash = self.muzzle = 0.0
        self.shockwave = None                     # [centre, radius, enemies already hit]
        self.bg_y = 0.0
        self.bg_index = start_stage               # which stage's map is scrolling
        self.fade = 0.0                           # black overlay while changing stage (0-1)
        self.enemy_sound_timer = 0.0
        # Starting on a later stage: begin at its first wave with the gun you'd have by then.
        self.wave = start_stage * C.BOSS_EVERY
        self.player.weapon = C.EXPECTED_LEVEL.get(self.wave + 1, C.MAX_WEAPON_LEVEL)
        self.plan = []                            # [(seconds into the wave, enemy kind)]
        self.wave_time = self.break_timer = 0.0
        self.since_drop = 0.0                     # for the pity timer
        self.banner = None                        # (title, subtitle, colour, seconds left)
        self.boss = None
        self.boss_ghost = 0.0                     # boss bar's lagging "damage" segment
        self.dead_timer = None                    # counts down after the player explodes

        bar_x = C.WIDTH - C.HUD_BAR_W - 20
        self.health_box = HudBox((bar_x, C.HEIGHT - 2 * C.HUD_BAR_H - 20, C.HUD_BAR_W + 4, C.HUD_BAR_H + 4))
        self.energy_box = HudBox((bar_x, C.HEIGHT - C.HUD_BAR_H - 12, C.HUD_BAR_W + 4, C.HUD_BAR_H + 4))
        self.status_box = HudBox((8, C.HEIGHT - 72, 170, 66))
        self.white = pygame.Surface((C.WIDTH, C.HEIGHT))
        self.white.fill(C.WHITE)
        self.red = pygame.Surface((C.WIDTH, C.HEIGHT))
        self.red.fill(C.RED)
        self.black = pygame.Surface((C.WIDTH, C.HEIGHT))     # stage-change fade
        self.next_wave()

    # ---------------------------------------------------------- scene hooks ---
    def enter(self):
        self.app.play_music("boss" if self.boss else C.STAGES[self.stage]["music"])

    def focus_lost(self):
        self.pause()

    def pause(self):
        if self.dead_timer is None:
            self.app.push(PauseMenu(self.app, self))

    def handle_event(self, event):
        if event.type == pygame.KEYDOWN and self.dead_timer is None:
            if event.key in (pygame.K_p, pygame.K_ESCAPE):
                self.pause()
            elif event.key in (pygame.K_x, pygame.K_b):
                self.bomb()

    @property
    def accuracy(self):
        return round(100 * self.shots_hit / max(1, self.shots_fired))

    @property
    def stage(self):
        """Index into C.STAGES for the current wave (stages repeat after the last one)."""
        return (max(1, self.wave) - 1) // C.BOSS_EVERY % len(C.STAGES)

    @property
    def loop(self):
        """How many times the run has already gone through every stage."""
        return (max(1, self.wave) - 1) // (C.BOSS_EVERY * len(C.STAGES))

    @property
    def stage_label(self):
        return f"STAGE {self.stage + 1}-{(max(1, self.wave) - 1) % C.BOSS_EVERY + 1}"

    @property
    def enemy_hp(self):
        return self.mods["hp"] * (1 + C.LOOP_HP * self.loop)

    @property
    def shot_speed(self):
        return self.mods["shot_speed"] * (1 + C.LOOP_SHOT_SPEED * self.loop)

    def points(self, base):
        """Score for something worth `base`, after the multiplier and difficulty."""
        return round(base * self.multiplier * self.mods["score"])

    # --------------------------------------------------------------- waves ---
    def next_wave(self):
        self.wave += 1
        self.wave_time = 0.0
        self.plan = self.build_wave(self.wave)
        stage = C.STAGES[self.stage]
        if self.bg_index != self.stage:                  # entering a new stage: its map
            self.bg_index = self.stage
            self.bg_y %= IMG["backgrounds"][self.bg_index].get_height()
        if (self.wave - 1) % C.BOSS_EVERY == 0:          # first wave of a stage
            loop = f" - LOOP {self.loop + 1}" if self.loop else ""
            self.banner = (f"STAGE {self.stage + 1}", stage["name"] + loop, C.HIGHLIGHT, 3.0)
            self.app.play_music(stage["music"])
            assets.play("wave")
        elif self.wave % C.BOSS_EVERY == 0:
            self.banner = ("WARNING", C.BOSSES[stage["boss"]]["name"] + " APPROACHING", C.RED, 3.0)
            assets.play("boss_warning")
            self.app.play_music("boss")
        else:
            self.banner = (f"WAVE {self.wave}", "GET READY", C.WHITE, 2.0)
            assets.play("wave")

    def build_wave(self, n):
        """The enemies of wave n and when they appear. Pressure grows through numbers,
        formations and how many enemies shoot - small enemies never get tougher.
        Each stage leans on a different enemy: drones on the coast, gunships at night."""
        if n % C.BOSS_EVERY == 0:
            return [(2.5, "boss")]
        stage = (n - 1) // C.BOSS_EVERY % len(C.STAGES)
        plan = []
        t = 1.0
        gap = max(0.45, 1.15 - 0.06 * n)
        for _ in range(min(6 + 2 * n, 30)):
            plan.append((t, "fighter"))
            t += gap * random.uniform(0.7, 1.3)
        if n >= 2:
            plan += [(random.uniform(2.0, t), "drones") for _ in range((n + 1) // 2 + (stage == 1))]
        if n >= 3:
            plan += [(random.uniform(3.0, max(3.5, t * 0.8)), "gunship")
                     for _ in range(1 + (n - 3) // 4 + (stage == 2))]
        if n >= 4:
            plan += [(random.uniform(2.0, max(2.5, t * 0.7)), "ace") for _ in range(1 + n // 9 + (stage == 1))]
        return sorted(plan)

    def spawn(self, kind):
        hp = self.enemy_hp
        if kind == "fighter":
            shoots = self.wave >= 3 and random.random() < min(0.7, 0.15 * (self.wave - 2))
            self.enemies.add(Fighter(random.uniform(40, C.WIDTH - 40), round(C.FIGHTER["hp"] * hp), shoots))
        elif kind == "ace":
            self.enemies.add(Ace(round(C.ACE["hp"] * hp), random.random() < 0.5))
        elif kind == "drones":
            x = random.uniform(90, C.WIDTH - 90)
            drone_hp = max(1, round(C.DRONE["hp"] * hp))
            v_shape = random.random() < 0.5
            for i in range(5):
                offset = (i - 2) * 26 if v_shape else 0
                self.enemies.add(Drone(x + offset, -40 - (abs(i - 2) if v_shape else i) * 38, drone_hp, i * 0.6))
        elif kind == "gunship":
            growth = min(1.5, 1 + 0.05 * (self.wave - 3))
            self.enemies.add(Gunship(random.uniform(80, C.WIDTH - 80), round(C.GUNSHIP["hp"] * hp * growth)))
        elif kind == "boss":
            key = C.STAGES[self.stage]["boss"]
            self.boss = BOSS_TYPES[key](round(C.BOSSES[key]["hp"] * hp))
            self.boss_ghost = self.boss.max_hp
            self.enemies.add(self.boss)

    def launch_drones(self, carrier, count):
        """The Carrier boss sends out a squadron from its deck."""
        hp = max(1, round(C.DRONE["hp"] * self.enemy_hp))
        deck = carrier.pos + (0, carrier.rect.height / 2 - 10)
        for i in range(count):
            x = max(40, min(C.WIDTH - 40, deck.x + (i - (count - 1) / 2) * 30))
            self.enemies.add(Drone(x, deck.y + i * 8, hp, i * 0.6))

    def run_director(self, dt):
        if self.dead_timer is not None:
            return
        if self.break_timer > 0:
            self.break_timer -= dt
            if self.wave % C.BOSS_EVERY == 0 and self.break_timer < 0.6:
                self.fade = 1 - max(0.0, self.break_timer) / 0.6    # fade out before the next stage
            if self.break_timer <= 0:
                self.next_wave()
            return
        self.wave_time += dt
        self.since_drop += dt
        while self.plan and self.plan[0][0] <= self.wave_time:
            self.spawn(self.plan.pop(0)[1])
        if not self.plan and not self.enemies:
            bonus = round(250 * self.wave * self.mods["score"])
            self.score += bonus
            boss_wave = self.wave % C.BOSS_EVERY == 0
            self.banner = ("BOSS DOWN" if boss_wave else "WAVE CLEAR", f"BONUS {bonus}",
                           C.HIGHLIGHT if boss_wave else C.GREEN, C.WAVE_BREAK + (1.5 if boss_wave else 0))
            self.break_timer = self.banner[3]

    # -------------------------------------------------------------- firing ---
    def fire_player(self, dt):
        p = self.player
        interval = C.FIRE_INTERVAL * (C.RAPID_FIRE_MULT if p.rapid > 0 else 1)
        self.fire_timer -= dt
        if self.fire_timer <= 0:
            self.fire_timer = max(0.0, self.fire_timer + interval)
            for dx, angle in C.WEAPON_PATTERNS[p.weapon]:
                self.bullets.add(Bullet(p.pos.x + dx, p.rect.top + 8, angle))
                self.shots_fired += 1
            self.muzzle = 0.04
            assets.play("shoot")
        if p.missiles > 0:
            self.missile_timer -= dt
            if self.missile_timer <= 0:
                self.missile_timer = C.MISSILE_INTERVAL
                for side in (-1, 1):
                    self.missiles.add(Missile(p.pos + (side * 14, 0), side))
                assets.play("rocket")

    def enemy_sound(self, name):
        """Enemy fire sounds at most ~16 times a second, however many guns are firing."""
        if self.enemy_sound_timer <= 0:
            self.enemy_sound_timer = 0.06
            assets.play(name)

    def fire_orbs(self, pos, count=1, spread=0, aimed=False):
        """Enemy orbs: straight down, or aimed at the player, fanned by `spread` degrees."""
        if self.dead_timer is not None:
            return
        angle = 90.0                            # straight down (screen y points down)
        if aimed:
            to_player = self.player.pos - pos
            if to_player.length_squared() > 0:
                angle = to_player.as_polar()[1]
        speed = C.ENEMY_BULLET_SPEED * self.shot_speed
        for i in range(count):
            vel = pygame.Vector2(speed, 0).rotate(angle + (i - (count - 1) / 2) * spread)
            self.shots.add(EnemyShot(pos, vel, C.ORB_DAMAGE))
        self.enemy_sound("enemy_shoot")

    def fire_ring(self, pos, count):
        if self.dead_timer is not None:
            return
        speed = C.ENEMY_BULLET_SPEED * 0.8 * self.shot_speed
        start = random.uniform(0, 360)
        for i in range(count):
            self.shots.add(EnemyShot(pos, pygame.Vector2(speed, 0).rotate(start + i * 360 / count), C.ORB_DAMAGE))
        self.enemy_sound("enemy_shoot")

    def fire_spiral(self, pos, angle, arms):
        """One step of a spiral: `arms` orbs evenly spaced, starting at `angle`."""
        if self.dead_timer is not None:
            return
        speed = C.ENEMY_BULLET_SPEED * 0.75 * self.shot_speed
        for i in range(arms):
            self.shots.add(EnemyShot(pos, pygame.Vector2(speed, 0).rotate(angle + i * 360 / arms), C.ORB_DAMAGE))
        self.enemy_sound("enemy_shoot")

    def fire_fireballs(self, unit, count):
        """A wave of slow fireballs: `count` fanning down and outward from each wing of `unit`."""
        if self.dead_timer is not None:
            return
        f = C.BOSS_FIREBALLS
        speed = f["speed"] * self.shot_speed
        inner, outer = f["fan"]
        for side in (-1, 1):
            wing = unit.pos + (side * unit.rect.width * 0.4, unit.rect.height * 0.15)
            for i in range(count):
                off = inner + (outer - inner) * (i / (count - 1) if count > 1 else 0.5)
                # 90 degrees is straight down; a positive offset swings toward that wing's side
                self.shots.add(Fireball(wing, pygame.Vector2(speed, 0).rotate(90 - side * off), C.ORB_DAMAGE))
        self.enemy_sound("enemy_shoot")

    def fire_rocket(self, pos, homing=0.0):
        if self.dead_timer is not None:
            return
        direction = self.player.pos - pos
        if direction.length_squared() == 0:
            direction = pygame.Vector2(0, 1)
        vel = direction.normalize() * C.ROCKET_SPEED * self.shot_speed
        self.shots.add(Rocket(pos, vel, C.ROCKET_DAMAGE, homing))
        self.enemy_sound("rocket")

    # ---------------------------------------------------------------- bomb ---
    def bomb(self):
        p = self.player
        if self.bomb_lockout > 0:
            return
        if p.bombs <= 0:
            assets.play("menu_back")
            return
        p.bombs -= 1
        p.invuln = max(p.invuln, C.BOMB_INVULN)
        self.bomb_lockout = C.BOMB_LOCKOUT
        self.flash = 0.25
        self.add_shake(14)
        assets.play("bomb")
        self.shockwave = [pygame.Vector2(p.pos), 0.0, set()]
        self.effects.add(Effect(IMG["blast_xl"], p.pos, 0.04))

    def update_shockwave(self, dt):
        """The bomb's ring grows from the plane; shots vanish and on-screen enemies
        are hit (once each) the moment it reaches them."""
        if not self.shockwave:
            return
        centre, radius, hit = self.shockwave
        radius += C.SHOCKWAVE_RADIUS / C.SHOCKWAVE_TIME * dt
        self.shockwave[1] = radius
        r2 = radius * radius
        for shot in list(self.shots):
            if shot.pos.distance_squared_to(centre) <= r2:
                self.particles.burst(shot.pos, C.HIGHLIGHT, 3, 80, 0.3)
                shot.kill()
        for enemy in list(self.enemies):
            r = enemy.rect
            if enemy in hit or not r.colliderect(SCREEN):
                continue
            nearest = pygame.Vector2(max(r.left, min(centre.x, r.right)), max(r.top, min(centre.y, r.bottom)))
            if nearest.distance_squared_to(centre) <= r2:
                hit.add(enemy)
                self.hurt_enemy(enemy, C.BOMB_DAMAGE)
        if radius >= C.SHOCKWAVE_RADIUS:
            self.shockwave = None

    # ---------------------------------------------------------- collisions ---
    def collide(self):
        hits = pygame.sprite.groupcollide(self.bullets, self.enemies, False, False, touching)
        for bullet, enemies in hits.items():
            target = next((e for e in enemies if e.alive()), None)
            if target is not None and not bullet.exploding:
                bullet.explode()
                self.shots_hit += 1
                self.hurt_enemy(target, bullet.damage)

        hits = pygame.sprite.groupcollide(self.missiles, self.enemies, True, False, touching)
        for missile, enemies in hits.items():
            self.effects.add(Effect(IMG["blast_s"], missile.pos, 0.03))
            target = next((e for e in enemies if e.alive()), None)
            if target is not None:
                self.hurt_enemy(target, missile.damage)

        if self.dead_timer is not None:
            return
        p = self.player
        for shot in pygame.sprite.spritecollide(p, self.shots, False, touching_core):
            if self.hit_player(shot.damage):
                shot.kill()
                self.effects.add(Effect(IMG["blast_s"], shot.pos, 0.03))
        for enemy in pygame.sprite.spritecollide(p, self.enemies, False, touching):
            result = self.hit_player(C.CONTACT_DAMAGE)
            if result is None:
                continue
            if isinstance(enemy, (Fighter, Drone)):
                self.destroy(enemy)                 # small planes don't survive a collision
            elif result != "shield":
                self.hurt_enemy(enemy, 10)          # shielded rams don't hurt big ships
        for _ in pygame.sprite.spritecollide(p, self.rings, True, _ring_pickup):
            self.collect_ring()
        for powerup in pygame.sprite.spritecollide(p, self.powerups, True, touching):
            self.collect(powerup.kind)

    def hit_player(self, amount):
        """Damage the player unless invulnerable. Returns take_hit's result (None = missed)."""
        result = self.player.take_hit(round(amount * self.mods["damage"]))
        if result is None:
            return None
        if result == "shield":
            assets.play("shield_hit")
            self.particles.burst(self.player.pos, C.CYAN, 10, 140, 0.3)
            return result
        assets.play("hurt")
        self.multiplier = 1.0 if self.mods["harsh"] else max(1.0, self.multiplier / 2)
        self.add_shake(8)
        self.hurt_flash = 0.2
        self.hitstop = max(self.hitstop, C.HITSTOP["hurt"])
        self.particles.burst(self.player.pos, C.RED, 14, 170, 0.4)
        if result == "dead":
            self.dead_timer = 2.2
            self.hitstop = C.HITSTOP["dead"]
            assets.play("explode_big")
            self.add_shake(18)
            self.effects.add(Effect(IMG["blast_l"], self.player.pos, 0.05))
            self.effects.add(Effect(IMG["explosion"], self.player.pos, 0.04, delay=0.2))
        return result

    def hurt_enemy(self, enemy, amount):
        if not enemy.alive() or enemy.invulnerable:
            return
        if isinstance(enemy, Boss):
            # The boss sheds a ring for every 2% of its health you knock off.
            enemy.ring_damage += amount
            step = enemy.max_hp * 0.02
            while enemy.ring_damage >= step:
                enemy.ring_damage -= step
                self.spawn_rings(enemy.pos + (random.uniform(-40, 40), enemy.rect.height / 2 - 20), 1)
        if enemy.damage(amount):
            self.destroy(enemy)
        elif self.hit_sound_timer <= 0:
            self.hit_sound_timer = 0.07       # bullets hit 10+ times a second; don't spam the sound
            assets.play("hit")

    def destroy(self, enemy):
        enemy.kill()
        self.kills += 1
        pos = pygame.Vector2(enemy.pos)
        if enemy.size == "small":
            self.effects.add(Effect(IMG["explosion"], pos, 0.035))
            self.add_shake(2)
            assets.play("explode")
        elif enemy.size == "large":
            self.effects.add(Effect(IMG["blast_l"], pos, 0.045))
            self.effects.add(Effect(IMG["explosion"], pos + (0, 30), 0.04, delay=0.15))
            self.add_shake(8)
            self.hitstop = max(self.hitstop, C.HITSTOP["gunship"])
            self.cancel_shots(into_rings=True)
            assets.play("explode_big")
        else:   # the boss goes up in a chain of blasts
            for i in range(9):
                offset = (random.uniform(-50, 50), random.uniform(-90, 90))
                self.effects.add(Effect(IMG["explosion"], pos + offset, 0.04, delay=i * 0.15))
            self.effects.add(Effect(IMG["blast_xl"], pos, 0.06, delay=1.3))
            self.add_shake(20)
            self.flash = 0.3
            self.hitstop = C.HITSTOP["boss"]
            self.cancel_shots(into_rings=True)
            self.boss = None
            assets.play("explode_big")
            self.app.play_music(C.STAGES[self.stage]["music"])
            # Beating a stage's boss unlocks the next stage on the stage-select screen.
            settings = self.app.settings
            settings["unlocked_stage"] = max(settings["unlocked_stage"], min(len(C.STAGES), self.stage + 2))
            self.app.save()
        self.particles.burst(pos, C.ORANGE, 16 if enemy.size == "small" else 40, 220, 0.5)

        points = self.points(enemy.score)
        self.score += points
        self.popup(str(points), C.WHITE if self.multiplier < 2 else C.HIGHLIGHT, pos)
        self.spawn_rings(pos, enemy.rings)

        if enemy.size == "boss":
            self.drop("heal", pos + (-40, 0))
            self.drop(self.choose_powerup(), pos + (40, 0))
        elif self.kills == C.TUTORIAL_KILL:
            self.drop("power", pos)             # the run's 10th kill always upgrades the gun
        elif enemy.guaranteed:
            self.drop(enemy.guaranteed, pos)
        elif enemy.drop >= 1 or self.since_drop >= C.PITY_TIME or \
                random.random() < enemy.drop * self.mods["drops"]:
            self.drop(self.choose_powerup(), pos)

    def boss_phase_break(self, boss):
        """The boss changed phase: its shots turn into rings and it drops a power-up."""
        self.cancel_shots(into_rings=True)
        self.spawn_rings(boss.pos, C.BOSS["phase_rings"])
        for i in range(4):
            offset = (random.uniform(-45, 45), random.uniform(-80, 80))
            self.effects.add(Effect(IMG["explosion"], boss.pos + offset, 0.04, delay=i * 0.12))
        self.hitstop = max(self.hitstop, C.HITSTOP["phase"])
        self.add_shake(10)
        self.flash = 0.2
        p = self.player
        behind = p.weapon < C.EXPECTED_LEVEL.get(self.wave, C.MAX_WEAPON_LEVEL)
        self.drop("power" if behind else self.choose_powerup(), boss.pos + (0, boss.rect.height / 2))
        self.banner = (f"PHASE {boss.phase}", "THE DREADNOUGHT FIGHTS HARDER", C.ORANGE, 1.6)
        assets.play("phase")

    # ------------------------------------------------------- rings & drops ---
    def spawn_rings(self, pos, count, burst=True):
        for _ in range(count):
            if len(self.rings) >= C.MAX_RINGS:
                self.score += round(C.RING_POINTS * self.mods["score"])   # too many: pay out now
            else:
                self.rings.add(Ring(pos, burst))

    def cancel_shots(self, into_rings):
        for shot in self.shots:
            if into_rings:
                self.spawn_rings(shot.pos, 1, burst=False)
            self.particles.burst(shot.pos, C.GREEN if into_rings else C.HIGHLIGHT, 3, 80, 0.3)
        self.shots.empty()

    def collect_ring(self):
        p = self.player
        self.rings_collected += 1
        self.multiplier = min(C.MAX_MULTIPLIER, self.multiplier + C.RING_MULT_STEP)
        self.best_multiplier = max(self.best_multiplier, self.multiplier)
        self.mult_hold = C.MULT_HOLD
        self.score += self.points(C.RING_POINTS)
        p.energy = min(C.ENERGY_MAX, p.energy + C.RING_ENERGY)
        self.ring_step = min(7, self.ring_step + 1) if self.ring_step_timer > 0 else 0
        self.ring_step_timer = 0.4
        assets.play(f"ring{self.ring_step}")

    def choose_powerup(self):
        """Weighted random kind, nudged toward what the player needs right now."""
        p = self.player
        expected = C.EXPECTED_LEVEL.get(self.wave, C.MAX_WEAPON_LEVEL)
        weights = {}
        for kind, info in POWERUPS.items():
            w = info["weight"]
            if kind == "power":
                w = 5 if p.weapon >= C.MAX_WEAPON_LEVEL else 60 if p.weapon < expected else 20
            elif kind == "heal":
                w *= 2 if p.health < 50 else 0.25 if p.health >= 90 else 1
            elif kind == "shield" and p.shield > 4:
                w = 0
            elif (kind == "rapid" and p.rapid > 0) or (kind == "missile" and p.missiles > 0):
                w *= 0.5
            elif kind == "bomb" and p.bombs >= C.MAX_BOMBS:
                w *= 0.3
            weights[kind] = w
        kinds = list(weights)
        return random.choices(kinds, weights=[weights[k] for k in kinds])[0]

    def drop(self, kind, pos):
        self.powerups.add(PowerUp(kind, pos))
        self.since_drop = 0.0

    def collect(self, kind):
        p = self.player
        info = POWERUPS[kind]
        text = info["name"]
        if kind == "power":
            if p.weapon < C.MAX_WEAPON_LEVEL:
                p.weapon += 1
                text = f"POWER {p.weapon}"
            else:
                bonus = self.points(C.MAX_POWER_BONUS)
                self.score += bonus
                text = f"MAX POWER {bonus}"
        elif kind == "rapid":
            p.rapid = min(C.RAPID_CAP, p.rapid + C.RAPID_TIME)
        elif kind == "missile":
            p.missiles = min(C.MISSILE_CAP, p.missiles + C.MISSILE_TIME)
        elif kind == "shield":
            p.shield = C.SHIELD_TIME
        elif kind == "heal":
            if p.health >= C.PLAYER_HEALTH:
                bonus = self.points(C.FULL_HEALTH_BONUS)
                self.score += bonus
                text = f"REPAIR {bonus}"
            p.health = min(C.PLAYER_HEALTH, p.health + C.HEAL_AMOUNT)
        elif kind == "energy":
            p.energy = C.ENERGY_MAX
            p.overdrive = C.OVERDRIVE_TIME
        elif kind == "bomb":
            if p.bombs < C.MAX_BOMBS:
                p.bombs += 1
            else:
                bonus = self.points(C.FULL_BOMBS_BONUS)
                self.score += bonus
                text = f"BOMB {bonus}"
        assets.play("powerup")
        self.particles.burst(p.pos, info["color"], 12, 150, 0.4)
        self.popup(text, info["color"], p.pos - (0, 40))

    # ----------------------------------------------------------- feedback ---
    def add_shake(self, amount):
        if self.app.settings["screen_shake"]:
            self.shake = max(self.shake, amount)

    def smoke(self, enemy):
        """Small blasts on a badly damaged big ship."""
        r = enemy.rect
        pos = (random.uniform(r.left + r.w * 0.2, r.right - r.w * 0.2), random.uniform(r.top + r.h * 0.2, r.bottom - r.h * 0.2))
        self.effects.add(Effect(IMG["blast_s"], pos, 0.04))

    def popup(self, text, color, pos):
        self.popups.append([ui.text_surface(text, C.TEXT_TINY, color), pos[0], pos[1], 0.8])

    # -------------------------------------------------------------- update ---
    def update(self, dt):
        if self.hitstop > 0:                      # freeze-frame on big hits
            self.hitstop = max(0.0, self.hitstop - dt)
            return
        p = self.player
        alive = self.dead_timer is None
        if alive:
            self.time_alive += dt
            p.update(dt, pygame.key.get_pressed())
            self.fire_player(dt)
            if p.boosting:
                self.particles.burst(p.pos + (0, 26), C.CYAN, 1, 40, 0.25, 2)
        else:
            self.dead_timer -= dt
            if self.dead_timer <= 0:
                self.dead_timer = 0.0
                self.app.push(GameOver(self.app, self))
                return

        self.run_director(dt)
        target = p if alive else None             # nothing is pulled toward a wreck
        self.bullets.update(dt)
        self.missiles.update(dt, self.enemies, self.particles)
        self.enemies.update(dt, self)
        self.shots.update(dt, self.particles, target)
        self.rings.update(dt, target)
        self.powerups.update(dt, target)
        self.effects.update(dt)
        self.particles.update(dt)
        self.update_shockwave(dt)
        self.collide()

        # The multiplier holds for a moment after each ring, then drains (not between waves).
        if self.mult_hold > 0:
            self.mult_hold -= dt
        elif self.break_timer <= 0 and not (self.boss and self.boss.entering):
            self.multiplier = max(1.0, self.multiplier - C.MULT_DECAY * dt)
        self.ring_step_timer -= dt
        self.hit_sound_timer -= dt
        self.enemy_sound_timer -= dt
        self.bomb_lockout -= dt
        if not (self.break_timer > 0 and self.wave % C.BOSS_EVERY == 0):
            self.fade = max(0.0, self.fade - 1.5 * dt)          # fade the new stage in
        self.shake = max(0.0, self.shake - 40 * dt)
        self.flash = max(0.0, self.flash - dt)
        self.hurt_flash = max(0.0, self.hurt_flash - dt)
        self.muzzle = max(0.0, self.muzzle - dt)
        self.bg_y = (self.bg_y + C.SCROLL_SPEED * dt) % IMG["backgrounds"][self.bg_index].get_height()
        if self.boss:
            self.boss_ghost = max(self.boss.hp, self.boss_ghost - self.boss.max_hp * 0.35 * dt)
        if self.banner:
            title, sub, color, left = self.banner
            self.banner = (title, sub, color, left - dt) if left > dt else None
        for popup in self.popups:
            popup[2] -= 40 * dt
            popup[3] -= dt
        self.popups = [pp for pp in self.popups if pp[3] > 0]
        for box in (self.health_box, self.energy_box, self.status_box):
            box.update(dt, p.rect)

    # ---------------------------------------------------------------- draw ---
    def draw(self, surface):
        # Under a menu (pause, game over) the world is frozen: no shake, flashes or banners.
        active = self.app.top is self
        s = round(self.shake) if active and self.app.settings["screen_shake"] else 0
        ox, oy = (random.randint(-s, s), random.randint(-s, s)) if s else (0, 0)

        strip = IMG["backgrounds"][self.bg_index]
        h = strip.get_height()
        y = round(self.bg_y)
        surface.blit(strip, (ox, y - h + oy))
        surface.blit(strip, (ox, y + oy))

        for group in (self.rings, self.powerups):
            for sprite in group:
                surface.blit(sprite.image, sprite.rect.move(ox, oy))
        for enemy in self.enemies:
            image = flash_of(enemy.image, enemy.size == "boss") if enemy.flash > 0 else enemy.image
            surface.blit(image, enemy.rect.move(ox, oy))
        for group in (self.bullets, self.missiles, self.shots):
            for sprite in group:
                surface.blit(sprite.image, sprite.rect.move(ox, oy))

        p = self.player
        if self.dead_timer is None and p.visible:
            surface.blit(p.image, p.rect.move(ox, oy))
            if self.muzzle > 0:
                nose = (p.rect.centerx + ox, p.rect.top + 6 + oy)
                pygame.draw.circle(surface, C.HIGHLIGHT, nose, 6)
                pygame.draw.circle(surface, C.WHITE, nose, 3)
            if p.shield > 0 and (p.shield > 2 or int(p.shield * 8) % 2 == 0):
                bubble = IMG["shield"]
                surface.blit(bubble, bubble.get_rect(center=p.rect.move(ox, oy).center))

        for effect in self.effects:
            if effect.delay <= 0:
                surface.blit(effect.image, effect.rect.move(ox, oy))
        if self.shockwave:
            centre, radius, _ = self.shockwave
            pygame.draw.circle(surface, C.WHITE, (round(centre.x) + ox, round(centre.y) + oy), round(radius), 6)
        self.particles.draw(surface, (ox, oy))
        for image, x, y, _ in self.popups:
            surface.blit(image, image.get_rect(center=(round(x), round(y))))
        if self.fade > 0:                         # stage change: fade through black
            self.black.set_alpha(int(255 * min(1.0, self.fade)))
            surface.blit(self.black, (0, 0))

        self.draw_hud(surface)
        if not active:
            return
        if self.banner:
            title, sub, color, left = self.banner
            if title != "WARNING" or int(left * 4) % 2 == 0:
                ui.draw_text(surface, title, C.TEXT_LARGE, color, (C.WIDTH // 2, C.HEIGHT // 2 - 60))
            ui.draw_text(surface, sub, C.TEXT_TINY, C.WHITE, (C.WIDTH // 2, C.HEIGHT // 2 - 28))
        if self.hurt_flash > 0:
            self.red.set_alpha(int(self.hurt_flash / 0.2 * 90))
            surface.blit(self.red, (0, 0))
        if self.flash > 0:
            self.white.set_alpha(min(255, int(self.flash * 600)))
            surface.blit(self.white, (0, 0))

    def draw_hud(self, surface):
        p = self.player
        ui.draw_text(surface, f"SCORE {self.score}", C.TEXT_SMALL, C.WHITE, (10, 10), "topleft")
        m = self.multiplier
        if m >= C.MAX_MULTIPLIER:
            color = C.HIGHLIGHT if (pygame.time.get_ticks() // 150) % 2 else C.ORANGE
            label = "X5.0 MAX"
        else:
            color = C.WHITE if m < 2 else C.HIGHLIGHT if m < 3.5 else C.ORANGE
            label = f"X{m:.1f}"
        rect = ui.draw_text(surface, label, C.TEXT_SMALL, color, (10, 32), "topleft")
        if m > 1:
            ui.bar(surface, pygame.Rect(rect.right + 8, 38, 40, 5), self.mult_hold / C.MULT_HOLD, C.GREEN)
        ui.draw_text(surface, self.stage_label, C.TEXT_SMALL, C.WHITE, (C.WIDTH - 10, 10), "topright")
        best = max(self.score, self.app.scores[0]["score"] if self.app.scores else 0)
        ui.draw_text(surface, f"HI {best}", C.TEXT_TINY, C.GREY, (C.WIDTH - 10, 32), "topright")

        boss = self.boss
        if boss and boss.alive():
            armoured = boss.invulnerable
            ui.draw_text(surface, boss.name, C.TEXT_TINY, C.GREY if armoured else C.RED, (C.WIDTH // 2, 58))
            bar = pygame.Rect(75, 68, 300, 8)
            pygame.draw.rect(surface, (40, 40, 55), bar)
            pygame.draw.rect(surface, C.WHITE, (bar.x, bar.y, round(bar.w * self.boss_ghost / boss.max_hp), bar.h))
            pygame.draw.rect(surface, C.DARK_GREY if armoured else C.RED,
                             (bar.x, bar.y, round(bar.w * max(0, boss.hp) / boss.max_hp), bar.h))
            pygame.draw.rect(surface, C.WHITE, bar, 1)

        self.draw_bar(surface, self.health_box, p.health / C.PLAYER_HEALTH, C.RED, IMG["hud_health"])
        if p.overdrive > 0:
            label = IMG["hud_overdrive"]
        elif p.energy < C.LOW_ENERGY and (pygame.time.get_ticks() // 300) % 2 == 0:
            label = IMG["hud_low_energy"]
        else:
            label = IMG["hud_energy"]
        self.draw_bar(surface, self.energy_box, p.energy / C.ENERGY_MAX, C.CYAN if p.overdrive > 0 else C.BLUE, label)
        self.draw_status(surface)

    @staticmethod
    def draw_bar(surface, box, frac, color, label):
        """The health/energy bars: fill, white frame and a label inside."""
        bar = box.begin()
        pygame.draw.rect(bar, color, (2, 2, round(max(0.0, min(1.0, frac)) * C.HUD_BAR_W), C.HUD_BAR_H))
        pygame.draw.rect(bar, C.WHITE, bar.get_rect(), 2)
        bar.blit(label, label.get_rect(center=bar.get_rect().center))
        box.end(surface)

    def draw_status(self, surface):
        """Bottom-left panel: weapon level, bombs and running power-up timers."""
        p = self.player
        box = self.status_box
        s = box.begin()
        ui.draw_text(s, "PWR", C.TEXT_TINY, C.GREY, (2, 10), "midleft")
        for i in range(C.MAX_WEAPON_LEVEL):
            color = C.ORANGE if i < p.weapon else (60, 60, 75)
            pygame.draw.rect(s, color, (40 + i * 16, 5, 12, 10))
        ui.draw_text(s, "BMB", C.TEXT_TINY, C.GREY, (2, 30), "midleft")
        for i in range(C.MAX_BOMBS):
            icon = IMG["powerup_small_bomb"] if i < p.bombs else IMG["bomb_empty"]
            s.blit(icon, (40 + i * 20, 22))
        x = 2
        for kind, left, total in (("rapid", p.rapid, C.RAPID_CAP), ("shield", p.shield, C.SHIELD_TIME),
                                  ("missile", p.missiles, C.MISSILE_CAP), ("energy", p.overdrive, C.OVERDRIVE_TIME)):
            if left > 0:
                s.blit(IMG["powerup_small_" + kind], (x, 44))
                ui.bar(s, pygame.Rect(x + 19, 52, 18, 4), left / total, POWERUPS[kind]["color"])
                x += 42
        box.end(surface)
