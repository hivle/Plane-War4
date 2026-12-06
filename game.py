"""The game itself: waves, collisions, scoring, the HUD and screen effects."""
import random

import pygame

import assets
import config as C
import ui
from assets import IMG
from scenes import Scene, PauseMenu, GameOver
from sprites import (Player, Bullet, Missile, EnemyShot, Rocket, Fighter, Drone, Gunship, Boss,
                     PowerUp, POWERUPS, random_powerup, Effect, Particles, touching, flash_of)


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


class GameScene(Scene):
    def __init__(self, app, difficulty):
        super().__init__(app)
        self.difficulty = difficulty if difficulty in C.DIFFICULTIES else "normal"
        self.mods = C.DIFFICULTIES[self.difficulty]
        self.player = Player()
        self.bullets = pygame.sprite.Group()
        self.missiles = pygame.sprite.Group()
        self.enemies = pygame.sprite.Group()
        self.shots = pygame.sprite.Group()        # enemy orbs and rockets
        self.powerups = pygame.sprite.Group()
        self.effects = pygame.sprite.Group()
        self.particles = Particles()
        self.popups = []                          # [text surface, x, y, seconds left]

        self.score = self.kills = self.combo = self.best_combo = 0
        self.shots_fired = self.shots_hit = 0
        self.combo_timer = self.time_alive = 0.0
        self.fire_timer = self.missile_timer = self.hit_sound_timer = 0.0
        self.shake = self.flash = self.bg_y = 0.0
        self.wave = 0
        self.plan = []                            # [(seconds into the wave, enemy kind)]
        self.wave_time = self.break_timer = 0.0
        self.banner = None                        # (title, subtitle, colour, seconds left)
        self.boss = None
        self.dead_timer = None                    # counts down after the player explodes

        bar_x = C.WIDTH - C.HUD_BAR_W - 20
        self.health_box = HudBox((bar_x, C.HEIGHT - 2 * C.HUD_BAR_H - 20, C.HUD_BAR_W + 4, C.HUD_BAR_H + 4))
        self.energy_box = HudBox((bar_x, C.HEIGHT - C.HUD_BAR_H - 12, C.HUD_BAR_W + 4, C.HUD_BAR_H + 4))
        self.status_box = HudBox((8, C.HEIGHT - 72, 170, 66))
        self.white = pygame.Surface((C.WIDTH, C.HEIGHT))
        self.white.fill(C.WHITE)
        self.next_wave()

    # ---------------------------------------------------------- scene hooks ---
    def enter(self):
        self.app.play_music("game")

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
    def multiplier(self):
        return min(C.MAX_MULTIPLIER, 1 + self.combo // C.COMBO_STEP)

    @property
    def accuracy(self):
        return round(100 * self.shots_hit / max(1, self.shots_fired))

    # --------------------------------------------------------------- waves ---
    def next_wave(self):
        self.wave += 1
        self.wave_time = 0.0
        self.plan = self.build_wave(self.wave)
        if self.wave % C.BOSS_EVERY == 0:
            self.banner = ("WARNING", "DREADNOUGHT APPROACHING", C.RED, 3.0)
            assets.play("boss_warning")
            self.app.play_music("boss")
        else:
            self.banner = (f"WAVE {self.wave}", "GET READY", C.WHITE, 2.0)
            assets.play("wave")

    def build_wave(self, n):
        """The enemies of wave n and when they appear."""
        if n % C.BOSS_EVERY == 0:
            return [(2.5, "boss")]
        plan = []
        t = 1.0
        gap = max(0.45, 1.15 - 0.06 * n)
        for _ in range(min(6 + 2 * n, 30)):
            plan.append((t, "fighter"))
            t += gap * random.uniform(0.7, 1.3)
        if n >= 2:
            plan += [(random.uniform(2.0, t), "drones") for _ in range((n + 1) // 2)]
        if n >= 3:
            plan += [(random.uniform(3.0, max(3.5, t * 0.8)), "gunship") for _ in range(1 + (n - 3) // 4)]
        return sorted(plan)

    def spawn(self, kind):
        hp_scale = self.mods["hp"] * (1 + 0.1 * (self.wave - 1))
        if kind == "fighter":
            shoots = self.wave >= 3 and random.random() < min(0.7, 0.15 * (self.wave - 2))
            self.enemies.add(Fighter(random.uniform(40, C.WIDTH - 40), round(C.FIGHTER["hp"] * hp_scale), shoots))
        elif kind == "drones":
            x = random.uniform(90, C.WIDTH - 90)
            hp = round(C.DRONE["hp"] * hp_scale)
            v_shape = random.random() < 0.5
            for i in range(5):
                offset = (i - 2) * 26 if v_shape else 0
                self.enemies.add(Drone(x + offset, -40 - (abs(i - 2) if v_shape else i) * 38, hp, i * 0.6))
        elif kind == "gunship":
            self.enemies.add(Gunship(random.uniform(80, C.WIDTH - 80), round(C.GUNSHIP["hp"] * hp_scale)))
        elif kind == "boss":
            level = self.wave // C.BOSS_EVERY
            self.boss = Boss(round(C.BOSS["hp"] * self.mods["hp"] * (1 + 0.5 * (level - 1))))
            self.enemies.add(self.boss)

    def run_director(self, dt):
        if self.dead_timer is not None:
            return
        if self.break_timer > 0:
            self.break_timer -= dt
            if self.break_timer <= 0:
                self.next_wave()
            return
        self.wave_time += dt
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
            for dx, angle in p.gun_pattern():
                self.bullets.add(Bullet(p.pos.x + dx, p.rect.top + 8, angle))
                self.shots_fired += 1
            assets.play("shoot")
        if p.missiles > 0:
            self.missile_timer -= dt
            if self.missile_timer <= 0:
                self.missile_timer = C.MISSILE_INTERVAL
                for side in (-1, 1):
                    self.missiles.add(Missile(p.pos + (side * 14, 0), side))
                assets.play("rocket")

    def fire_orbs(self, pos, count=1, spread=0, aimed=False):
        """Enemy orbs: straight down, or aimed at the player, fanned by `spread` degrees."""
        if self.dead_timer is not None:
            return
        angle = 90.0                            # straight down (screen y points down)
        if aimed:
            to_player = self.player.pos - pos
            if to_player.length_squared() > 0:
                angle = to_player.as_polar()[1]
        speed = C.ENEMY_BULLET_SPEED * self.mods["shot_speed"]
        for i in range(count):
            vel = pygame.Vector2(speed, 0).rotate(angle + (i - (count - 1) / 2) * spread)
            self.shots.add(EnemyShot(pos, vel, C.ORB_DAMAGE))
        assets.play("enemy_shoot")

    def fire_ring(self, pos, count):
        speed = C.ENEMY_BULLET_SPEED * 0.8 * self.mods["shot_speed"]
        start = random.uniform(0, 360)
        for i in range(count):
            self.shots.add(EnemyShot(pos, pygame.Vector2(speed, 0).rotate(start + i * 360 / count), C.ORB_DAMAGE))
        assets.play("enemy_shoot")

    def fire_rocket(self, pos):
        if self.dead_timer is not None:
            return
        direction = self.player.pos - pos
        if direction.length_squared() == 0:
            direction = pygame.Vector2(0, 1)
        vel = direction.normalize() * C.ROCKET_SPEED * self.mods["shot_speed"]
        self.shots.add(Rocket(pos, vel, C.ROCKET_DAMAGE))
        assets.play("rocket")

    def bomb(self):
        p = self.player
        if p.bombs <= 0:
            assets.play("menu_back")
            return
        p.bombs -= 1
        self.flash = 0.35
        self.add_shake(14)
        assets.play("bomb")
        for shot in self.shots:
            self.particles.burst(shot.pos, C.HIGHLIGHT, 3, 80, 0.3)
        self.shots.empty()
        self.effects.add(Effect(IMG["blast_xl"], p.pos, 0.04))
        for enemy in list(self.enemies):
            self.hurt_enemy(enemy, C.BOMB_DAMAGE)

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
        for shot in pygame.sprite.spritecollide(p, self.shots, False, touching):
            if self.hit_player(shot.damage):
                shot.kill()
                self.effects.add(Effect(IMG["blast_s"], shot.pos, 0.03))
        for enemy in pygame.sprite.spritecollide(p, self.enemies, False, touching):
            if self.hit_player(C.CONTACT_DAMAGE):
                if isinstance(enemy, (Fighter, Drone)):
                    self.destroy(enemy)
                else:
                    self.hurt_enemy(enemy, 10)
        for powerup in pygame.sprite.spritecollide(p, self.powerups, True, touching):
            self.collect(powerup.kind)

    def hit_player(self, amount):
        """Damage the player (unless invulnerable). Returns True if the hit landed."""
        result = self.player.take_hit(round(amount * self.mods["damage"]))
        if result is None:
            return False
        if result == "shield":
            assets.play("shield_hit")
            self.particles.burst(self.player.pos, C.GREEN, 10, 140, 0.3)
            return True
        assets.play("hurt")
        self.combo = 0
        self.combo_timer = 0.0
        self.add_shake(8)
        self.particles.burst(self.player.pos, C.RED, 14, 170, 0.4)
        if result == "dead":
            self.dead_timer = 2.2
            assets.play("explode_big")
            self.add_shake(18)
            self.effects.add(Effect(IMG["blast_l"], self.player.pos, 0.05))
            self.effects.add(Effect(IMG["explosion"], self.player.pos, 0.04, delay=0.2))
        return True

    def hurt_enemy(self, enemy, amount):
        if not enemy.alive():
            return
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
            assets.play("explode_big")
        else:   # the boss goes up in a chain of blasts
            for i in range(9):
                offset = (random.uniform(-50, 50), random.uniform(-90, 90))
                self.effects.add(Effect(IMG["explosion"], pos + offset, 0.04, delay=i * 0.15))
            self.effects.add(Effect(IMG["blast_xl"], pos, 0.06, delay=1.3))
            self.add_shake(20)
            self.flash = 0.3
            self.boss = None
            assets.play("explode_big")
            self.app.play_music("game")
        self.particles.burst(pos, C.ORANGE, 16 if enemy.size == "small" else 40, 220, 0.5)

        self.combo = self.combo + 1 if self.combo_timer > 0 else 1
        self.combo_timer = C.COMBO_WINDOW
        self.best_combo = max(self.best_combo, self.combo)
        points = round(enemy.score * self.multiplier * self.mods["score"])
        self.score += points
        self.popup(str(points), C.WHITE if self.multiplier == 1 else C.HIGHLIGHT, pos)

        if enemy.size == "boss":
            for i, kind in enumerate(("heal", random_powerup(), random_powerup())):
                self.powerups.add(PowerUp(kind, pos + ((i - 1) * 50, 0)))
        elif random.random() < enemy.drop * self.mods["drops"]:
            self.powerups.add(PowerUp(random_powerup(), pos))

    def collect(self, kind):
        p = self.player
        letter, color, name, _, _ = POWERUPS[kind]
        text = name
        if kind == "power":
            if p.weapon < C.MAX_WEAPON_LEVEL:
                p.weapon += 1
                text = f"POWER {p.weapon}"
            else:
                self.score += 1000
                text = "MAX POWER 1000"
        elif kind == "rapid":
            p.rapid = C.RAPID_TIME
        elif kind == "shield":
            p.shield = C.SHIELD_TIME
        elif kind == "heal":
            p.health = min(C.PLAYER_HEALTH, p.health + C.HEAL_AMOUNT)
        elif kind == "energy":
            p.energy = C.ENERGY_MAX
            p.overdrive = C.OVERDRIVE_TIME
        elif kind == "missile":
            p.missiles = C.MISSILE_TIME
        elif kind == "bomb":
            if p.bombs < C.MAX_BOMBS:
                p.bombs += 1
            else:
                self.score += 500
                text = "BOMB 500"
        assets.play("powerup")
        self.particles.burst(p.pos, color, 12, 150, 0.4)
        self.popup(text, color, p.pos - (0, 40))

    # ----------------------------------------------------------- feedback ---
    def add_shake(self, amount):
        if self.app.settings["screen_shake"]:
            self.shake = max(self.shake, amount)

    def popup(self, text, color, pos):
        self.popups.append([ui.text_surface(text, C.TEXT_TINY, color), pos[0], pos[1], 0.8])

    # -------------------------------------------------------------- update ---
    def update(self, dt):
        p = self.player
        if self.dead_timer is None:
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
        self.bullets.update(dt)
        self.missiles.update(dt, self.enemies, self.particles)
        self.enemies.update(dt, self)
        self.shots.update(dt, self.particles)
        self.powerups.update(dt, p)
        self.effects.update(dt)
        self.particles.update(dt)
        self.collide()

        self.combo_timer = max(0.0, self.combo_timer - dt)
        if self.combo_timer == 0:
            self.combo = 0
        self.hit_sound_timer -= dt
        self.shake = max(0.0, self.shake - 40 * dt)
        self.flash = max(0.0, self.flash - dt)
        self.bg_y = (self.bg_y + C.SCROLL_SPEED * dt) % IMG["background"].get_height()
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
        s = round(self.shake)
        ox, oy = (random.randint(-s, s), random.randint(-s, s)) if s else (0, 0)

        strip = IMG["background"]
        h = strip.get_height()
        y = round(self.bg_y)
        surface.blit(strip, (ox, y - h + oy))
        surface.blit(strip, (ox, y + oy))

        for sprite in self.powerups:
            surface.blit(sprite.image, sprite.rect.move(ox, oy))
        for enemy in self.enemies:
            image = flash_of(enemy.image) if enemy.flash > 0 else enemy.image
            surface.blit(image, enemy.rect.move(ox, oy))
        for group in (self.shots, self.bullets, self.missiles):
            for sprite in group:
                surface.blit(sprite.image, sprite.rect.move(ox, oy))

        p = self.player
        if self.dead_timer is None and p.visible:
            surface.blit(p.image, p.rect.move(ox, oy))
            if p.shield > 0 and (p.shield > 2 or int(p.shield * 8) % 2 == 0):
                ring = IMG["shield"]
                surface.blit(ring, ring.get_rect(center=p.rect.move(ox, oy).center))

        for effect in self.effects:
            if effect.delay <= 0:
                surface.blit(effect.image, effect.rect.move(ox, oy))
        self.particles.draw(surface)
        for image, x, y, _ in self.popups:
            surface.blit(image, image.get_rect(center=(round(x), round(y))))

        self.draw_hud(surface)
        if self.banner:
            title, sub, color, left = self.banner
            if title != "WARNING" or int(left * 4) % 2 == 0:
                ui.draw_text(surface, title, C.TEXT_LARGE, color, (C.WIDTH // 2, C.HEIGHT // 2 - 60))
            ui.draw_text(surface, sub, C.TEXT_TINY, C.WHITE, (C.WIDTH // 2, C.HEIGHT // 2 - 28))
        if self.flash > 0:
            self.white.set_alpha(min(255, int(self.flash * 600)))
            surface.blit(self.white, (0, 0))

    def draw_hud(self, surface):
        p = self.player
        ui.draw_text(surface, f"SCORE {self.score}", C.TEXT_SMALL, C.WHITE, (10, 10), "topleft")
        if self.combo > 1:
            ui.draw_text(surface, f"X{self.multiplier}", C.TEXT_SMALL, C.HIGHLIGHT, (10, 32), "topleft")
            ui.bar(surface, pygame.Rect(46, 37, 60, 6), self.combo_timer / C.COMBO_WINDOW, C.HIGHLIGHT)
            ui.draw_text(surface, f"COMBO {self.combo}", C.TEXT_TINY, C.GREY, (112, 34), "topleft")
        ui.draw_text(surface, f"WAVE {self.wave}", C.TEXT_SMALL, C.WHITE, (C.WIDTH - 10, 10), "topright")
        best = max(self.score, self.app.scores[0]["score"] if self.app.scores else 0)
        ui.draw_text(surface, f"HI {best}", C.TEXT_TINY, C.GREY, (C.WIDTH - 10, 32), "topright")

        if self.boss and self.boss.alive() and not self.boss.entering:
            ui.draw_text(surface, "DREADNOUGHT", C.TEXT_TINY, C.RED, (C.WIDTH // 2, 58))
            ui.bar(surface, pygame.Rect(75, 68, 300, 8), self.boss.hp / self.boss.max_hp, C.RED)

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
        for kind, left, total in (("rapid", p.rapid, C.RAPID_TIME), ("shield", p.shield, C.SHIELD_TIME),
                                  ("missile", p.missiles, C.MISSILE_TIME), ("energy", p.overdrive, C.OVERDRIVE_TIME)):
            if left > 0:
                s.blit(IMG["powerup_small_" + kind], (x, 44))
                ui.bar(s, pygame.Rect(x + 19, 52, 18, 4), left / total, POWERUPS[kind][1])
                x += 42
        box.end(surface)
