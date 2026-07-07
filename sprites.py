import pygame
import os
import random

pygame.init()

# --- CONSTANTS ---
WIDTH, HEIGHT = 450, 700

# --- ASSET LOADING HELPER ---
def load_img(path, size=None):
    try:
        if not os.path.exists(path):
            surf = pygame.Surface(size if size else (50,50))
            surf.fill((255, 0, 255))
            return surf
        img = pygame.image.load(path)
        if size: img = pygame.transform.scale(img, size)
        # Converting to the display format makes every subsequent blit cheaper.
        if pygame.display.get_surface():
            img = img.convert_alpha()
        return img
    except (pygame.error, OSError):
        surf = pygame.Surface(size if size else (50,50))
        surf.fill((255, 0, 255))
        return surf

# --- SLICING HELPERS ---
def slice_4x4(sheet):
    """Slices a 4x4 sheet (like the explosion)"""
    frames = []
    sheet_w, sheet_h = sheet.get_size()
    frame_w = sheet_w // 4
    frame_h = sheet_h // 4

    for row in range(4):
        for col in range(4):
            rect = pygame.Rect(col * frame_w, row * frame_h, frame_w, frame_h)
            try:
                image = pygame.transform.scale(sheet.subsurface(rect), (60, 60))
                frames.append(image)
            except (pygame.error, ValueError):
                pass
    return frames

def slice_row(sheet, total_frames):
    """Slices a single row sheet (like the bullet)"""
    frames = []
    sheet_w, sheet_h = sheet.get_size()
    frame_w = sheet_w // total_frames

    for i in range(total_frames):
        rect = pygame.Rect(i * frame_w, 0, frame_w, sheet_h)
        try:
            image = pygame.transform.scale(sheet.subsurface(rect), (30, 30))
            frames.append(image)
        except (pygame.error, ValueError):
            pass
    return frames

# --- LOAD SPRITE ASSETS ---
plane_img = load_img(os.path.join('resources','plane.png'), (50, 50))
enemy_img = load_img(os.path.join('resources','HENRY.png'), (50, 50))

# Explosion sheet (4x4)
explosion_anim = slice_4x4(load_img(os.path.join('resources','explosion.png')))

# Bullet sheet (1 row, 7 frames): first 4 = travel spin, last 3 = hit
all_bullet_frames = slice_row(load_img(os.path.join('resources','sprites','bullet.png')), 7)
travel_frames = all_bullet_frames[:4]
hit_frames = all_bullet_frames[4:]

def convert_assets():
    """Convert module-level assets to the display format for faster blitting.

    These load at import time, before the window exists, so main.py calls
    this once right after pygame.display.set_mode().
    """
    global plane_img, enemy_img, explosion_anim, travel_frames, hit_frames
    plane_img = plane_img.convert_alpha()
    enemy_img = enemy_img.convert_alpha()
    explosion_anim = [f.convert_alpha() for f in explosion_anim]
    travel_frames = [f.convert_alpha() for f in travel_frames]
    hit_frames = [f.convert_alpha() for f in hit_frames]


# --- CLASSES ---

class Player(pygame.sprite.Sprite):
    def __init__(self):
        super().__init__()
        self.image = plane_img
        self.rect = self.image.get_rect()
        self.pos_x = WIDTH // 2
        self.pos_y = HEIGHT - 100
        self.rect.center = (self.pos_x, self.pos_y)
        self.speed = 400
        self.energy = 100
        self.health = 100

    def update(self, dt):
        keys = pygame.key.get_pressed()
        move = self.speed * dt

        if (keys[pygame.K_LSHIFT] or keys[pygame.K_RSHIFT]) and self.energy > 0:
            move *= 1.5
            self.energy -= 30 * dt
        elif self.energy < 100:
            self.energy += 10 * dt
        self.energy = max(0, min(self.energy, 100))

        dx = dy = 0
        if keys[pygame.K_w] or keys[pygame.K_UP]: dy -= 1
        if keys[pygame.K_s] or keys[pygame.K_DOWN]: dy += 1
        if keys[pygame.K_a] or keys[pygame.K_LEFT]: dx -= 1
        if keys[pygame.K_d] or keys[pygame.K_RIGHT]: dx += 1

        # Normalize so diagonal movement isn't faster than straight movement.
        if dx and dy:
            move *= 0.7071
        self.pos_x += dx * move
        self.pos_y += dy * move

        half_w = self.rect.width / 2
        half_h = self.rect.height / 2
        self.pos_x = max(half_w, min(self.pos_x, WIDTH - half_w))
        self.pos_y = max(half_h, min(self.pos_y, HEIGHT - half_h))
        self.rect.center = (int(self.pos_x), int(self.pos_y))

class Bullet(pygame.sprite.Sprite):
    TRAVEL_FRAME_TIME = 0.08  # spin speed while flying
    HIT_FRAME_TIME = 0.05

    def __init__(self, x, y):
        super().__init__()
        self.frames = travel_frames
        self.current_frame = 0
        self.anim_timer = 0
        self.image = self.frames[0]
        self.rect = self.image.get_rect()

        self.pos_y = y
        self.rect.centerx = x
        self.rect.bottom = y
        # Faster than the player's boosted speed (600) so shots pull
        # ahead of the plane, but slow enough that the spin reads.
        self.speed = -800
        self.exploding = False

    def explode(self):
        if not self.exploding:
            self.exploding = True
            self.frames = hit_frames
            self.current_frame = 0
            self.image = self.frames[0]
            self.anim_timer = 0
            self.speed = 0

    def update(self, dt):
        if not self.exploding:
            self.pos_y += self.speed * dt
            self.rect.centery = int(self.pos_y)

        self.anim_timer += dt
        threshold = self.HIT_FRAME_TIME if self.exploding else self.TRAVEL_FRAME_TIME

        while self.anim_timer >= threshold:
            self.anim_timer -= threshold
            self.current_frame += 1
            if self.current_frame >= len(self.frames):
                if self.exploding:
                    self.kill()
                    return
                self.current_frame = 0
            self.image = self.frames[self.current_frame]

        if self.rect.bottom < 0: self.kill()

class Enemy(pygame.sprite.Sprite):
    def __init__(self):
        super().__init__()
        self.image = enemy_img
        self.rect = self.image.get_rect()
        self.pos_y = -self.rect.height
        self.rect.x = random.randint(0, WIDTH - self.rect.width)
        self.rect.y = self.pos_y
        self.speed = random.randint(200, 300)
        self.hp = 8

        self.dying = False
        self.current_frame = 0
        self.anim_timer = 0

    def die(self):
        if not self.dying:
            self.dying = True
            self.current_frame = 0
            self.anim_timer = 0
            self.speed = 0
            if explosion_anim:
                center = self.rect.center
                self.image = explosion_anim[0]
                self.rect = self.image.get_rect(center=center)

    def update(self, dt):
        if not self.dying:
            self.pos_y += self.speed * dt
            self.rect.y = int(self.pos_y)
        else:
            self.anim_timer += dt
            while self.anim_timer >= 0.05:
                self.anim_timer -= 0.05
                self.current_frame += 1

                if self.current_frame >= len(explosion_anim):
                    self.kill()
                    return

                center = self.rect.center
                self.image = explosion_anim[self.current_frame]
                self.rect = self.image.get_rect(center=center)

        if self.rect.top > HEIGHT: self.kill()
