import pygame
import os
from sprites import Player, Bullet, Enemy, load_img, WIDTH, HEIGHT

# --- SETUP ---
pygame.init()
pygame.font.init()
pygame.mixer.init()

screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("Plane War Arcade")
clock = pygame.time.Clock()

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
try:
    pygame.mixer.music.load(os.path.join('resources','sound','Street Fighter - Guile Stage.mp3'))
    pygame.mixer.music.play(-1)
    pygame.mixer.music.set_volume(0.3)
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

def draw_text(text, font, color, surface, x, y, align="left", aa=True):
    # Large pixel-font sizes (title, buttons) look best with AA on. HUD text
    # renders inline with AA off where pixel-perfect crispness matters.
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

# Menu buttons: hitboxes derived from the rendered labels so clicks always
# line up with the text (the old hardcoded rects were offset from the labels).
def label_rect(text, font, center, pad=(30, 16)):
    return font.render(text, True, (0,0,0)).get_rect(center=center).inflate(*pad)

PLAY_BTN = label_rect("PLAY", btnfont, (WIDTH//2, 415))
MENU_SETTINGS_BTN = label_rect("SETTINGS", btnfont, (WIDTH//2, 515))
EXIT_BTN = label_rect("EXIT", btnfont, (WIDTH//2, 615))

# Settings screen buttons
MUSIC_BTN = label_rect("MUSIC: OFF", btnfont, (WIDTH//2, HEIGHT//2))
BACK_BTN = label_rect("BACK", btnfont, (WIDTH//2, HEIGHT//2 + 70))

def draw_settings(surface):
    overlay = pygame.Surface((WIDTH, HEIGHT))
    overlay.set_alpha(200)
    overlay.fill((0, 0, 0))
    surface.blit(overlay, (0, 0))
    draw_text("SETTINGS", titlefont, (255,255,255), surface, WIDTH//2, HEIGHT//2 - 100, "center")
    music_label = "MUSIC: ON" if music_on else "MUSIC: OFF"
    music_color = (120, 255, 120) if music_on else (255, 120, 120)
    draw_text(music_label, btnfont, music_color, surface, WIDTH//2, HEIGHT//2, "center")
    draw_text("BACK", btnfont, (200,200,200), surface, WIDTH//2, HEIGHT//2 + 70, "center")
    draw_text("Click or press M to toggle, Esc to go back",
              barfont, (160,160,160), surface, WIDTH//2, HEIGHT//2 + 130, "center")

def settings_handle_event(event):
    """Returns True if settings consumed the event. Closes itself on BACK/Esc."""
    global in_settings
    if event.type == pygame.KEYDOWN:
        if event.key == pygame.K_m:
            set_music(not music_on)
        elif event.key in (pygame.K_ESCAPE, pygame.K_b):
            in_settings = False
        return True
    if event.type == pygame.MOUSEBUTTONDOWN:
        if MUSIC_BTN.collidepoint(event.pos):
            set_music(not music_on)
        elif BACK_BTN.collidepoint(event.pos):
            in_settings = False
        return True
    return False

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
            draw_settings(screen)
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

    if not paused and not game_over:
        # Shoot
        shoot_timer += dt
        if shoot_timer > 0.6:
            b = Bullet(player.rect.centerx, player.rect.top)
            all_sprites.add(b)
            bullets.add(b)
            shoot_timer -= 0.6

        # Spawn
        spawn_timer += dt
        if spawn_timer > 1.2:
            e = Enemy()
            all_sprites.add(e)
            enemies.add(e)
            spawn_timer -= 1.2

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

        # --- COLLISION: PLAYER vs ENEMIES (UPDATED) ---
        # Change True to False so the enemy stays alive to play animation
        hit_player = pygame.sprite.spritecollide(player, enemies, False)

        if hit_player:
            for e in hit_player:
                # Only trigger damage if the enemy isn't ALREADY exploding
                if not e.dying:
                    player.health -= 20
                    e.die() # Trigger the explosion animation

            if player.health <= 0:
                player.health = 0
                game_over = True

        # Draw Background
        bg_y += 100 * dt
        if bg_y >= HEIGHT: bg_y = 0

    screen.blit(bg_img, (0, int(bg_y)))
    screen.blit(bg_img, (0, int(bg_y) - HEIGHT))

    all_sprites.draw(screen)

    # UI: fade each HUD box out when the plane flies over it
    energy_target = 0 if player.rect.colliderect(ENERGY_BOX) else 255
    health_target = 0 if player.rect.colliderect(HEALTH_BOX) else 255
    step = HUD_FADE_SPEED * dt
    if energy_alpha < energy_target:
        energy_alpha = min(energy_alpha + step, energy_target)
    elif energy_alpha > energy_target:
        energy_alpha = max(energy_alpha - step, energy_target)
    if health_alpha < health_target:
        health_alpha = min(health_alpha + step, health_target)
    elif health_alpha > health_target:
        health_alpha = max(health_alpha - step, health_target)

    aa = not font_is_pixel

    # Energy bar (bottom)
    energy_fill = int(max(0, min(player.energy, 100)) / 100 * BAR_FILL_W)
    energy_surf = pygame.Surface((BOX_W, BOX_H), pygame.SRCALPHA)
    pygame.draw.rect(energy_surf, (0,0,255), (2, 2, energy_fill, BAR_FILL_H))
    pygame.draw.rect(energy_surf, (255,255,255), (0, 0, BOX_W, BOX_H), 2)
    if player.energy < 30 and (pygame.time.get_ticks() // 300) % 2 == 0:
        label = barfont.render("LOW ENERGY", aa, (255, 60, 60))
    else:
        label = barfont.render("ENERGY", aa, (255,255,255))
    energy_surf.blit(label, label.get_rect(center=(BOX_W // 2, BOX_H // 2)))
    energy_surf.set_alpha(int(energy_alpha))
    screen.blit(energy_surf, ENERGY_BOX.topleft)

    # Health bar (top, same size as energy bar)
    health_fill = int(max(0, min(player.health, 100)) / 100 * BAR_FILL_W)
    health_surf = pygame.Surface((BOX_W, BOX_H), pygame.SRCALPHA)
    pygame.draw.rect(health_surf, (255,0,0), (2, 2, health_fill, BAR_FILL_H))
    pygame.draw.rect(health_surf, (255,255,255), (0, 0, BOX_W, BOX_H), 2)
    label = barfont.render("HEALTH", aa, (255,255,255))
    health_surf.blit(label, label.get_rect(center=(BOX_W // 2, BOX_H // 2)))
    health_surf.set_alpha(int(health_alpha))
    screen.blit(health_surf, HEALTH_BOX.topleft)

    if paused and not in_settings:
        overlay = pygame.Surface((WIDTH, HEIGHT))
        overlay.set_alpha(128)
        overlay.fill((0, 0, 0))
        screen.blit(overlay, (0, 0))
        draw_text("PAUSED", titlefont, (255,255,255), screen, WIDTH//2, HEIGHT//2 - 40, "center")
        draw_text("P - RESUME", arcadefont, (255,255,255), screen, WIDTH//2, HEIGHT//2 + 20, "center")
        draw_text("S - SETTINGS", arcadefont, (255,255,255), screen, WIDTH//2, HEIGHT//2 + 50, "center")
        draw_text("M - MAIN MENU", arcadefont, (255,255,255), screen, WIDTH//2, HEIGHT//2 + 80, "center")

    if in_settings:
        draw_settings(screen)

    if game_over:
        overlay = pygame.Surface((WIDTH, HEIGHT))
        overlay.set_alpha(180)
        overlay.fill((0, 0, 0))
        screen.blit(overlay, (0, 0))
        draw_text("GAME OVER", titlefont, (255, 60, 60), screen, WIDTH//2, HEIGHT//2 - 40, "center")
        draw_text("R - RESTART", arcadefont, (255,255,255), screen, WIDTH//2, HEIGHT//2 + 20, "center")
        draw_text("M - MAIN MENU", arcadefont, (255,255,255), screen, WIDTH//2, HEIGHT//2 + 50, "center")

    pygame.display.flip()

pygame.quit()
