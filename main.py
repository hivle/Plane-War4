import pygame
import os
from sprites import Player, Bullet, Enemy, load_img, convert_assets, WIDTH, HEIGHT

# --- SETUP ---
pygame.init()

screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("Plane War Arcade")
clock = pygame.time.Clock()
convert_assets()

# Disable OS text-input/IME processing (e.g. Chinese input methods) so WASD
# reaches the game as raw key state instead of being captured for composition.
pygame.key.stop_text_input()

# --- LOAD BACKGROUNDS ---
bg_img = load_img(os.path.join('resources','background.jpg'), (WIDTH, HEIGHT))
menu_bg = load_img(os.path.join('resources','menupicture.jpg'), (WIDTH, HEIGHT))

# Fonts
try:
    # ka1 is a pixel font. Small HUD sizes look crispest with AA off (handled
    # where they're rendered). Larger title/button sizes look smoother with AA
    # on, which draw_text does by default.
    arcadefont = pygame.font.Font(os.path.join('resources','Fonts','ka1.ttf'), 16)
    barfont = pygame.font.Font(os.path.join('resources','Fonts','ka1.ttf'), 10)
    titlefont = pygame.font.Font(os.path.join('resources','Fonts','ka1.ttf'), 40)
    btnfont = pygame.font.Font(os.path.join('resources','Fonts','ka1.ttf'), 24)
    font_is_pixel = True
except (pygame.error, OSError):
    arcadefont = pygame.font.SysFont('arial', 16, bold=True)
    barfont = pygame.font.SysFont('arial', 10, bold=True)
    titlefont = pygame.font.SysFont('arial', 40, bold=True)
    btnfont = pygame.font.SysFont('arial', 24, bold=True)
    font_is_pixel = False

# Audio
music_loaded = False
music_on = True
music_volume = 0.3
try:
    pygame.mixer.music.load(os.path.join('resources','sound','Street Fighter - Guile Stage.mp3'))
    pygame.mixer.music.play(-1)
    pygame.mixer.music.set_volume(music_volume)
    music_loaded = True
except (pygame.error, OSError):
    pass

def set_music(on):
    global music_on
    music_on = on
    if music_loaded:
        if on:
            pygame.mixer.music.unpause()
        else:
            pygame.mixer.music.pause()

def change_volume(delta):
    global music_volume
    music_volume = max(0.0, min(1.0, round(music_volume + delta, 1)))
    if music_loaded:
        pygame.mixer.music.set_volume(music_volume)

def draw_text(text, font, color, surface, x, y, align="left", aa=True):
    textobj = font.render(text, aa, color)
    textrect = textobj.get_rect()
    if align == "center":
        textrect.center = (x, y)
    else:
        textrect.topleft = (x, y)
    surface.blit(textobj, textrect)

# --- INIT GROUPS ---
all_sprites = pygame.sprite.Group()
enemies = pygame.sprite.Group()
bullets = pygame.sprite.Group()

player = Player()
all_sprites.add(player)

running = True
in_menu = True
paused = False
game_over = False
in_settings = False
spawn_timer = 0
shoot_timer = 0
bg_y = 0

SHOOT_INTERVAL = 0.1   # seconds between shots
SPAWN_INTERVAL = 1.2   # seconds between enemy spawns

# Menu buttons: hitboxes derived from the rendered labels so clicks always
# line up with the text.
def label_rect(text, font, center, pad=(30, 16)):
    return font.render(text, True, (0,0,0)).get_rect(center=center).inflate(*pad)

PLAY_BTN = label_rect("PLAY", btnfont, (WIDTH//2, 415))
MENU_SETTINGS_BTN = label_rect("SETTINGS", btnfont, (WIDTH//2, 515))
EXIT_BTN = label_rect("EXIT", btnfont, (WIDTH//2, 615))

# Settings screen buttons
MUSIC_BTN = label_rect("MUSIC: OFF", btnfont, (WIDTH//2, HEIGHT//2 - 10))
VOL_DOWN_BTN = label_rect("-", btnfont, (WIDTH//2 - 100, HEIGHT//2 + 55), pad=(36, 24))
VOL_UP_BTN = label_rect("+", btnfont, (WIDTH//2 + 100, HEIGHT//2 + 55), pad=(36, 24))
BACK_BTN = label_rect("BACK", btnfont, (WIDTH//2, HEIGHT//2 + 120))

# Pause menu buttons (clickable, same spots the labels are drawn)
PAUSE_RESUME_BTN = label_rect("RESUME", arcadefont, (WIDTH//2, HEIGHT//2 + 20), pad=(20, 10))
PAUSE_SETTINGS_BTN = label_rect("SETTINGS", arcadefont, (WIDTH//2, HEIGHT//2 + 50), pad=(20, 10))
PAUSE_MENU_BTN = label_rect("MAIN MENU", arcadefont, (WIDTH//2, HEIGHT//2 + 80), pad=(20, 10))

# Shared full-screen dim layer for the pause/settings/game-over overlays,
# created once instead of per frame.
dim_overlay = pygame.Surface((WIDTH, HEIGHT))
dim_overlay.fill((0, 0, 0))

def dim(alpha):
    dim_overlay.set_alpha(alpha)
    screen.blit(dim_overlay, (0, 0))

def draw_settings():
    dim(200)
    draw_text("SETTINGS", titlefont, (255,255,255), screen, WIDTH//2, HEIGHT//2 - 100, "center")
    music_label = "MUSIC: ON" if music_on else "MUSIC: OFF"
    music_color = (120, 255, 120) if music_on else (255, 120, 120)
    draw_text(music_label, btnfont, music_color, screen, WIDTH//2, HEIGHT//2 - 10, "center")
    draw_text("-", btnfont, (200,200,200), screen, WIDTH//2 - 100, HEIGHT//2 + 55, "center")
    draw_text(f"VOLUME {int(music_volume * 100)}%", arcadefont, (255,255,255),
              screen, WIDTH//2, HEIGHT//2 + 55, "center")
    draw_text("+", btnfont, (200,200,200), screen, WIDTH//2 + 100, HEIGHT//2 + 55, "center")
    draw_text("BACK", btnfont, (200,200,200), screen, WIDTH//2, HEIGHT//2 + 120, "center")
    draw_text("M toggles music, Left/Right set volume, Esc goes back",
              barfont, (160,160,160), screen, WIDTH//2, HEIGHT//2 + 170, "center")

def settings_handle_event(event):
    """Handles input while the settings screen is open. Closes on BACK/Esc."""
    global in_settings
    if event.type == pygame.KEYDOWN:
        if event.key == pygame.K_m:
            set_music(not music_on)
        elif event.key in (pygame.K_LEFT, pygame.K_MINUS):
            change_volume(-0.1)
        elif event.key in (pygame.K_RIGHT, pygame.K_EQUALS, pygame.K_PLUS):
            change_volume(0.1)
        elif event.key in (pygame.K_ESCAPE, pygame.K_b):
            in_settings = False
    elif event.type == pygame.MOUSEBUTTONDOWN:
        if MUSIC_BTN.collidepoint(event.pos):
            set_music(not music_on)
        elif VOL_DOWN_BTN.collidepoint(event.pos):
            change_volume(-0.1)
        elif VOL_UP_BTN.collidepoint(event.pos):
            change_volume(0.1)
        elif BACK_BTN.collidepoint(event.pos):
            in_settings = False

# HUD: both bars stacked on the right, identical size, health on top, energy below
BAR_FILL_W = 100
BAR_FILL_H = 12
BOX_W = BAR_FILL_W + 4
BOX_H = BAR_FILL_H + 4
HUD_X = WIDTH - BOX_W - 16
ENERGY_BOX_Y = HEIGHT - BOX_H - 8
HEALTH_BOX_Y = ENERGY_BOX_Y - BOX_H - 4
HEALTH_BOX = pygame.Rect(HUD_X, HEALTH_BOX_Y, BOX_W, BOX_H)
ENERGY_BOX = pygame.Rect(HUD_X, ENERGY_BOX_Y, BOX_W, BOX_H)
HUD_FADE_SPEED = 1000  # alpha units per second
energy_alpha = 255.0
health_alpha = 255.0

# HUD labels never change, so render them once (AA off keeps the pixel font crisp)
_hud_aa = not font_is_pixel
ENERGY_LBL = barfont.render("ENERGY", _hud_aa, (255,255,255))
LOW_ENERGY_LBL = barfont.render("LOW ENERGY", _hud_aa, (255, 60, 60))
HEALTH_LBL = barfont.render("HEALTH", _hud_aa, (255,255,255))

def draw_bar(box, frac, color, label, alpha):
    bar = pygame.Surface((BOX_W, BOX_H), pygame.SRCALPHA)
    pygame.draw.rect(bar, color, (2, 2, int(frac * BAR_FILL_W), BAR_FILL_H))
    pygame.draw.rect(bar, (255,255,255), (0, 0, BOX_W, BOX_H), 2)
    bar.blit(label, label.get_rect(center=(BOX_W // 2, BOX_H // 2)))
    bar.set_alpha(int(alpha))
    screen.blit(bar, box.topleft)

def approach(value, target, step):
    if value < target:
        return min(value + step, target)
    return max(value - step, target)

def reset_game():
    global player, spawn_timer, shoot_timer, bg_y, game_over, paused, in_settings
    global energy_alpha, health_alpha
    all_sprites.empty()
    enemies.empty()
    bullets.empty()
    player = Player()
    all_sprites.add(player)
    spawn_timer = 0
    shoot_timer = 0
    bg_y = 0
    energy_alpha = 255.0
    health_alpha = 255.0
    game_over = False
    paused = False
    in_settings = False

# --- MAIN LOOP ---
while running:
    # Cap dt so a long pause (window drag, GC) can't teleport sprites through each other.
    dt = min(clock.tick(60) / 1000.0, 1 / 30.0)

    # --- MENU LOOP ---
    if in_menu:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif in_settings:
                settings_handle_event(event)
            elif event.type == pygame.MOUSEBUTTONDOWN:
                if PLAY_BTN.collidepoint(event.pos): in_menu = False
                elif MENU_SETTINGS_BTN.collidepoint(event.pos): in_settings = True
                elif EXIT_BTN.collidepoint(event.pos): running = False

        screen.blit(menu_bg, (0,0))
        draw_text("PLANE WAR", titlefont, (255,255,255), screen, WIDTH//2, 100, "center")
        draw_text("PLAY", btnfont, (200,200,200), screen, WIDTH//2, 415, "center")
        draw_text("SETTINGS", btnfont, (200,200,200), screen, WIDTH//2, 515, "center")
        draw_text("EXIT", btnfont, (200,200,200), screen, WIDTH//2, 615, "center")
        if in_settings:
            draw_settings()
        pygame.display.flip()
        continue

    # --- GAME LOOP ---
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False
        elif in_settings:
            settings_handle_event(event)
        elif event.type == pygame.KEYDOWN:
            if game_over:
                if event.key == pygame.K_r:
                    reset_game()
                elif event.key == pygame.K_m:
                    reset_game()
                    in_menu = True
            elif paused:
                if event.key in (pygame.K_p, pygame.K_ESCAPE):
                    paused = False
                elif event.key == pygame.K_s:
                    in_settings = True
                elif event.key == pygame.K_m:
                    reset_game()
                    in_menu = True
            elif event.key in (pygame.K_p, pygame.K_ESCAPE):
                paused = True
        elif event.type == pygame.MOUSEBUTTONDOWN and paused and not game_over:
            if PAUSE_RESUME_BTN.collidepoint(event.pos):
                paused = False
            elif PAUSE_SETTINGS_BTN.collidepoint(event.pos):
                in_settings = True
            elif PAUSE_MENU_BTN.collidepoint(event.pos):
                reset_game()
                in_menu = True

    if not paused and not game_over:
        # Shoot
        shoot_timer += dt
        if shoot_timer > SHOOT_INTERVAL:
            b = Bullet(player.rect.centerx, player.rect.top)
            all_sprites.add(b)
            bullets.add(b)
            shoot_timer -= SHOOT_INTERVAL

        # Spawn
        spawn_timer += dt
        if spawn_timer > SPAWN_INTERVAL:
            e = Enemy()
            all_sprites.add(e)
            enemies.add(e)
            spawn_timer -= SPAWN_INTERVAL

        all_sprites.update(dt)

        # --- COLLISION: BULLETS vs ENEMIES ---
        hits = pygame.sprite.groupcollide(enemies, bullets, False, False)
        for enemy, bullet_list in hits.items():
            if enemy.dying:
                continue
            for b in bullet_list:
                if not b.exploding:
                    b.explode()
                    enemy.hp -= 1
                    if enemy.hp <= 0:
                        enemy.die()

        # --- COLLISION: PLAYER vs ENEMIES ---
        # Enemies stay in the group while dying so the explosion can play.
        for e in pygame.sprite.spritecollide(player, enemies, False):
            if not e.dying:
                player.health -= 20
                e.die()

        if player.health <= 0:
            player.health = 0
            game_over = True

        # Scroll background
        bg_y += 100 * dt
        if bg_y >= HEIGHT: bg_y = 0

    screen.blit(bg_img, (0, int(bg_y)))
    screen.blit(bg_img, (0, int(bg_y) - HEIGHT))

    all_sprites.draw(screen)

    # UI: fade each HUD box out when the plane flies over it
    step = HUD_FADE_SPEED * dt
    energy_alpha = approach(energy_alpha, 0 if player.rect.colliderect(ENERGY_BOX) else 255, step)
    health_alpha = approach(health_alpha, 0 if player.rect.colliderect(HEALTH_BOX) else 255, step)

    low_energy = player.energy < 30 and (pygame.time.get_ticks() // 300) % 2 == 0
    draw_bar(ENERGY_BOX, player.energy / 100, (0,0,255),
             LOW_ENERGY_LBL if low_energy else ENERGY_LBL, energy_alpha)
    draw_bar(HEALTH_BOX, max(0, player.health) / 100, (255,0,0), HEALTH_LBL, health_alpha)

    if paused and not in_settings:
        dim(128)
        draw_text("PAUSED", titlefont, (255,255,255), screen, WIDTH//2, HEIGHT//2 - 40, "center")
        draw_text("RESUME", arcadefont, (255,255,255), screen, WIDTH//2, HEIGHT//2 + 20, "center")
        draw_text("SETTINGS", arcadefont, (255,255,255), screen, WIDTH//2, HEIGHT//2 + 50, "center")
        draw_text("MAIN MENU", arcadefont, (255,255,255), screen, WIDTH//2, HEIGHT//2 + 80, "center")
        draw_text("Click or press P / S / M", barfont, (160,160,160),
                  screen, WIDTH//2, HEIGHT//2 + 120, "center")

    if in_settings:
        draw_settings()

    if game_over:
        dim(180)
        draw_text("GAME OVER", titlefont, (255, 60, 60), screen, WIDTH//2, HEIGHT//2 - 40, "center")
        draw_text("R - RESTART", arcadefont, (255,255,255), screen, WIDTH//2, HEIGHT//2 + 20, "center")
        draw_text("M - MAIN MENU", arcadefont, (255,255,255), screen, WIDTH//2, HEIGHT//2 + 50, "center")

    pygame.display.flip()

pygame.quit()
