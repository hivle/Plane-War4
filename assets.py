"""Asset loading: images, sprite sheets, placeholder art, fonts and sounds.

Every asset has an expected file under resources/. When a file is missing the
game draws a labelled placeholder (or synthesizes a sound) instead, so real
art can be dropped in later without touching any code. resources/ASSETS.md
lists every file the game looks for.

Call load_all() once, right after pygame.display.set_mode().
"""
import array
import math
import os
import random

import pygame

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
RES_DIR = os.path.join(BASE_DIR, "resources")


def res(*parts):
    """Absolute path to a file under resources/, so the game runs from any folder."""
    return os.path.join(RES_DIR, *parts)


# ---------------------------------------------------------------- images ---

def load_image(path, alpha=True):
    """Load an image converted for fast blitting, or None if it's missing."""
    try:
        img = pygame.image.load(path)
    except (pygame.error, OSError):
        return None
    return img.convert_alpha() if alpha else img.convert()


def scale(img, size):
    """Nearest-neighbour scale: keeps pixel art crisp."""
    return pygame.transform.scale(img, (int(size[0]), int(size[1])))


def fit_width(img, width):
    """Scale to a width, keeping the aspect ratio."""
    w, h = img.get_size()
    return scale(img, (width, round(h * width / w)))


def fit_box(img, box):
    """Scale to fit inside a (w, h) box, keeping the aspect ratio."""
    w, h = img.get_size()
    k = min(box[0] / w, box[1] / h)
    return scale(img, (max(1, round(w * k)), max(1, round(h * k))))


def outlined(img, color=(0, 0, 0)):
    """Copy of img with a 1-pixel outline so it stays visible on any background."""
    w, h = img.get_size()
    out = pygame.Surface((w + 2, h + 2), pygame.SRCALPHA)
    edge = tint(img, color)
    for dx, dy in ((0, 1), (2, 1), (1, 0), (1, 2)):
        out.blit(edge, (dx, dy))
    out.blit(img, (1, 1))
    return out


def pad(img, size):
    """Centre an image on a transparent canvas so every animation frame is the same size."""
    canvas = pygame.Surface(size, pygame.SRCALPHA)
    canvas.blit(img, img.get_rect(center=(size[0] // 2, size[1] // 2)))
    return canvas


def grid_frames(sheet, cols, rows):
    """Slice a sheet laid out as an even grid, left-to-right then top-to-bottom."""
    fw, fh = sheet.get_width() // cols, sheet.get_height() // rows
    return [sheet.subsurface((c * fw, r * fh, fw, fh)) for r in range(rows) for c in range(cols)]


def tint(img, color):
    """Copy of img with every visible pixel recoloured (used for hit flashes)."""
    out = img.copy()
    out.fill((0, 0, 0, 255), special_flags=pygame.BLEND_RGBA_MULT)
    out.fill((*color, 0), special_flags=pygame.BLEND_RGBA_ADD)
    return out


def add_color(img, color):
    """Copy of img with a colour added to every pixel (a red ace, blue missiles...)."""
    out = img.copy()
    out.fill(color, special_flags=pygame.BLEND_RGB_ADD)
    return out


def multiply(img, color):
    """Copy of img with every pixel multiplied by a colour (darker / colour-shifted maps)."""
    out = img.copy()
    out.fill(color, special_flags=pygame.BLEND_RGB_MULT)
    return out


def cover(img, size):
    """Scale to fill a (w, h) area keeping the aspect ratio; a taller image keeps its
    extra height (handy for long scrolling strips), a wider one is cropped centrally."""
    w, h = img.get_size()
    k = max(size[0] / w, size[1] / h)
    out = scale(img, (max(size[0], round(w * k)), max(size[1], round(h * k))))
    if out.get_width() > size[0]:
        out = out.subsurface(((out.get_width() - size[0]) // 2, 0, size[0], out.get_height())).copy()
    return out


# ------------------------------------------------------------------- fonts ---
# ka1.ttf is built on a pixel grid. Rendered without antialiasing it is only
# crisp at certain sizes; others (12-14, 24-26, 34-36, ...) show grid lines.
# Measured clean sizes:
CLEAN_FONT_SIZES = (10, 16, 20, 30, 40)
# ka1 only has letters, digits and ! " ' - . ? @ ^ _  -- everything else is blank,
# so UI text avoids these characters and draws arrows/bars as shapes instead.
UNSUPPORTED_CHARS = set("#$%&()*+,/:;<=>[\\]`{|}~")

_fonts = {}
_warned = set()
pixel_font = True


def font(size):
    """Cached game font. Sizes snap to the nearest size that renders cleanly."""
    global pixel_font
    size = min(CLEAN_FONT_SIZES, key=lambda s: abs(s - size))
    if size not in _fonts:
        try:
            _fonts[size] = pygame.font.Font(res("Fonts", "ka1.ttf"), size)
        except (pygame.error, OSError):
            pixel_font = False
            _fonts[size] = pygame.font.SysFont("arial", size, bold=True)
    return _fonts[size]


def render(text, size, color):
    """Render text: crisp (no antialiasing) for the pixel font, smooth for the fallback."""
    f = font(size)  # may switch pixel_font off if ka1.ttf is missing
    if pixel_font:
        if text not in _warned and UNSUPPORTED_CHARS.intersection(text):
            _warned.add(text)
            print(f"[assets] the pixel font can't draw some characters in {text!r}")
        text = text.replace(" ", "  ")   # ka1's space is only a quarter of a letter wide
    return f.render(text, not pixel_font, color)


# ------------------------------------------------------------- placeholders ---
# Placeholders are drawn so that missing art still reads clearly in-game.

def placeholder_capsule(letter, color, size=28, ink=(255, 255, 255)):
    """A glossy power-up capsule with a letter in the middle."""
    s = pygame.Surface((size, size), pygame.SRCALPHA)
    r = size // 2
    dark = tuple(c // 2 for c in color)
    pygame.draw.circle(s, dark, (r, r), r)
    pygame.draw.circle(s, color, (r, r), r - 3)
    pygame.draw.circle(s, (255, 255, 255), (r, r), r, 2)
    pygame.draw.ellipse(s, (255, 255, 255, 110), (r // 2, max(2, size // 7), r, r // 2))  # shine
    text = render(letter, 16 if size >= 24 else 10, ink)
    s.blit(text, text.get_rect(center=(r, r + 1)))
    return s


def placeholder_bubble(size, color):
    """A translucent shield bubble."""
    s = pygame.Surface(size, pygame.SRCALPHA)
    rect = s.get_rect()
    pygame.draw.ellipse(s, (*color, 45), rect)
    pygame.draw.ellipse(s, (*color, 210), rect, 3)
    pygame.draw.ellipse(s, (255, 255, 255, 90), (rect.w // 5, rect.h // 8, rect.w // 3, rect.h // 6))
    return s


def placeholder_orb(color, radius=6):
    """A glowing round enemy bullet."""
    size = radius * 4
    s = pygame.Surface((size, size), pygame.SRCALPHA)
    c = size // 2
    pygame.draw.circle(s, (*color, 60), (c, c), radius * 2)
    pygame.draw.circle(s, (*color, 140), (c, c), int(radius * 1.4))
    pygame.draw.circle(s, color, (c, c), radius)
    pygame.draw.circle(s, (255, 255, 255), (c, c), max(1, radius // 2))
    return s


def placeholder_box(size, color, label):
    """A labelled box for any larger sprite that has no art yet."""
    s = pygame.Surface(size, pygame.SRCALPHA)
    pygame.draw.rect(s, (*color, 200), s.get_rect(), border_radius=6)
    pygame.draw.rect(s, (255, 255, 255), s.get_rect(), 2, border_radius=6)
    text = render(label, 10, (255, 255, 255))
    s.blit(text, text.get_rect(center=s.get_rect().center))
    return s


# ----------------------------------------------------------- sprite sheets ---
# resources/enemy.png is a sheet of several sprites. Rects are (x, y, w, h).
POD_RECTS = ((1, 6, 37, 24), (40, 6, 37, 24))          # propeller pod, faces right
ROCKET_RECT = (0, 39, 18, 8)                            # missile, nose right
RING_RECT = (0, 50, 9, 15)                              # green ring outline
AIRSHIP_RECTS = tuple((x, 78, 79, 39) for x in (0, 80, 160, 240))  # gunship, faces left
# 13-frame explosion along the bottom row (frames touch, so slice by column ranges).
BLAST_COLUMNS = ((9, 21), (43, 63), (81, 106), (119, 149), (156, 194), (197, 233), (236, 272),
                 (274, 308), (316, 348), (357, 387), (398, 426), (439, 464), (483, 503))
BLAST_TOP, BLAST_HEIGHT = 117, 40

IMG = {}            # name -> Surface, or a list of Surfaces for animations
MISSING = []        # expected files that weren't found (placeholders are used instead)


def _sheet_part(sheet, rect, label):
    if sheet is None:
        return placeholder_box((rect[2], rect[3]), (120, 120, 140), label)
    return sheet.subsurface(rect)


def _image_or_placeholder(rel_path, make_placeholder, alpha=True):
    """Load resources/<rel_path>; if it's missing, note it and use a placeholder."""
    img = load_image(res(*rel_path.split("/")), alpha)
    if img is None:
        MISSING.append(rel_path)
        img = make_placeholder()
    return img


def asset_credits():
    """Distinct 'author - licence' entries from resources/CREDITS.md (a markdown table
    with columns: file | source | author | licence). Empty if the file doesn't exist."""
    try:
        with open(res("CREDITS.md"), encoding="utf-8") as f:
            lines = f.read().splitlines()
    except OSError:
        return []
    entries = []
    for line in lines:
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) < 4 or not cells[0] or set(cells[0]) <= set("-: ") or cells[0].lower() == "file":
            continue
        entry = f"{cells[2]} - {cells[3]}"
        if entry not in entries:
            entries.append(entry)
    return entries


def optional_art(name, size, make_placeholder):
    """Art the owner hasn't found yet: resources/sprites/<name>.png scaled to size,
    or a placeholder. Dropping that file in replaces the placeholder automatically."""
    img = load_image(res("sprites", name + ".png"))
    if img is None:
        MISSING.append(f"sprites/{name}.png")
        return make_placeholder()
    return scale(img, size)


def _mirrored_strip(img):
    """Image stacked on a vertically flipped copy, so it scrolls with no visible seam."""
    w, h = img.get_size()
    strip = pygame.Surface((w, h * 2)).convert()
    strip.blit(img, (0, 0))
    strip.blit(pygame.transform.flip(img, False, True), (0, h))
    return strip


def load_all():
    """Load (or draw placeholders for) every image. Call after display.set_mode()."""
    import config as C
    from sprites import POWERUPS        # the power-up list lives with the gameplay code

    IMG.clear()
    MISSING.clear()
    W, H = C.WIDTH, C.HEIGHT

    # Backgrounds are opaque pictures: convert() (no alpha) blits fastest.
    # Each stage scrolls its own map. Until resources/backgrounds/stageN.png (or .jpg)
    # exists, a stage uses a colour-shifted copy of the desert.
    desert = _image_or_placeholder("background.jpg",
                                   lambda: placeholder_box((W, H), (150, 110, 70), "BACKGROUND"), False)
    IMG["backgrounds"] = []
    for stage in C.STAGES:
        img = desert
        if stage["tint"] is not None:
            img = None
            for ext in (".png", ".jpg"):
                img = load_image(res(*(stage["background"] + ext).split("/")), alpha=False)
                if img is not None:
                    break
            if img is None:
                MISSING.append(stage["background"] + ".png")
                img = multiply(desert, stage["tint"])
        IMG["backgrounds"].append(_mirrored_strip(cover(img, (W, H))))
    IMG["menu_bg"] = scale(_image_or_placeholder(
        "menupicture.jpg", lambda: placeholder_box((W, H), (40, 60, 110), "MENU PICTURE"), False), (W, H))

    IMG["player"] = fit_width(_image_or_placeholder(
        "plane.png", lambda: placeholder_box((50, 58), (60, 90, 200), "YOU")), C.PLAYER_WIDTH)
    # The plane's poses: (moving sideways, moving up/down) -> image. Sideways squeezes
    # it narrower and up/down shorter, like the original game.
    pw, ph = IMG["player"].get_size()
    IMG["player_poses"] = {
        (side, vert): IMG["player"] if not (side or vert) else
        scale(IMG["player"], (pw * (C.PLAYER_BANK if side else 1), ph * (C.PLAYER_PITCH if vert else 1)))
        for side in (False, True) for vert in (False, True)}
    IMG["fighter"] = fit_width(_image_or_placeholder(
        "HENRY.png", lambda: placeholder_box((56, 46), (90, 90, 120), "FIGHTER")), C.FIGHTER["width"])
    IMG["ace"] = add_color(fit_width(IMG["fighter"], C.ACE["width"]), (110, 0, 0))   # the red ace

    # Player shot: a fast bolt (nose up), so it reads at speed without any animation.
    IMG["shot"] = _image_or_placeholder("sprites/shot.png", lambda: placeholder_box((8, 26), (255, 170, 30), ""))
    # Fireball sheet: 7 frames in one row - 4 spinning frames (the Ace's and Gunship's shots,
    # slow enough to see the swirl), then 3 impact frames (where one of your bolts lands).
    row = _image_or_placeholder("sprites/bullet.png", lambda: placeholder_box((168, 20), (255, 140, 0), ""))
    fw = row.get_width() // 7
    cells = [row.subsurface((i * fw, 0, fw, row.get_height())) for i in range(7)]
    swirl = cells[0].get_bounding_rect().unionall([f.get_bounding_rect() for f in cells[1:4]])
    IMG["fireball"] = [fit_width(f.subsurface(swirl), 24) for f in cells[:4]]   # cropped to the flame
    IMG["bullet_hit"] = [scale(f, (30, 25)) for f in cells[4:]]

    IMG["explosion"] = [scale(f, (72, 72)) for f in grid_frames(_image_or_placeholder(
        "explosion.png", lambda: placeholder_box((256, 256), (255, 130, 30), "BOOM")), 4, 4)]

    # Everything cut from the enemy.png sheet.
    sheet = load_image(res("enemy.png"))
    if sheet is None:
        MISSING.append("enemy.png")
    IMG["drone"] = [fit_width(pygame.transform.rotate(_sheet_part(sheet, r, "D"), -90), C.DRONE["width"])
                    for r in POD_RECTS]
    airship = [pygame.transform.rotate(_sheet_part(sheet, r, "GUNSHIP"), 90) for r in AIRSHIP_RECTS]
    IMG["gunship"] = [fit_width(f, C.GUNSHIP["width"]) for f in airship]
    # One boss per stage: its own art if resources/sprites/<art>.png exists, otherwise a
    # giant (tinted) airship. art=None means "always the original airship".
    for key, boss in C.BOSSES.items():
        art = load_image(res("sprites", boss["art"] + ".png")) if boss["art"] else None
        if art is None:
            if boss["art"]:
                MISSING.append(f"sprites/{boss['art']}.png")
            frames = [fit_width(f, boss["width"]) for f in airship]
            if boss["tint"]:
                frames = [add_color(f, boss["tint"]) for f in frames]
        else:
            frames = [fit_width(art, boss["width"])]
        IMG["boss_" + key] = frames
    IMG["rocket"] = scale(_sheet_part(sheet, ROCKET_RECT, "R"), (27, 12))   # nose points right
    IMG["missile"] = add_color(IMG["rocket"], (0, 70, 130))     # your homing missiles: blue
    # Green score ring, spinning like a coin (the frames squeeze it sideways).
    ring = scale(_sheet_part(sheet, RING_RECT, "O"), (18, 30))
    IMG["ring"] = [outlined(pad(scale(ring, (w, 30)), (18, 30)), (15, 35, 15)) for w in (18, 14, 8, 2, 8, 14)]
    if sheet is None:
        blast = [placeholder_orb((255, 150, 40), 4 + 2 * i) for i in range(10)]
    else:
        blast = [pad(sheet.subsurface((a, BLAST_TOP, b - a + 1, BLAST_HEIGHT)), (40, 40))
                 for a, b in BLAST_COLUMNS]
    IMG["blast_s"] = blast
    IMG["blast_l"] = [scale(f, (110, 110)) for f in blast]
    IMG["blast_xl"] = [scale(f, (220, 220)) for f in blast]
    # Art the owner hasn't found yet: placeholders until resources/sprites/<name>.png exists.
    bubble = (IMG["player"].get_width() + 22, IMG["player"].get_height() + 18)
    IMG["shield"] = optional_art("shield", bubble, lambda: placeholder_bubble(bubble, C.CYAN))
    IMG["orb"] = optional_art("enemy_bullet", (20, 20), lambda: placeholder_orb(C.MAGENTA, 5))
    for kind, info in POWERUPS.items():
        letter, color, ink = info["letter"], info["color"], info.get("ink", C.WHITE)
        IMG["powerup_" + kind] = optional_art("powerup_" + kind, (28, 28),
                                              lambda l=letter, c=color, i=ink: placeholder_capsule(l, c, 28, i))
        IMG["powerup_small_" + kind] = placeholder_capsule(letter, color, 18, ink) \
            if f"sprites/powerup_{kind}.png" in MISSING else scale(IMG["powerup_" + kind], (18, 18))
    empty = pygame.Surface((18, 18), pygame.SRCALPHA)
    pygame.draw.circle(empty, (90, 90, 105), (9, 9), 8, 2)
    IMG["bomb_empty"] = empty

    # HUD labels never change, so render them once.
    IMG["hud_health"] = render("HEALTH", 10, C.WHITE)
    IMG["hud_energy"] = render("ENERGY", 10, C.WHITE)
    IMG["hud_low_energy"] = render("LOW ENERGY", 10, (255, 60, 60))
    IMG["hud_overdrive"] = render("OVERDRIVE", 10, C.WHITE)


# ------------------------------------------------------------------ sounds ---

class _Silent:
    """Stand-in used when audio is unavailable, so callers never need to check."""

    def play(self, *args, **kwargs):
        return None

    def set_volume(self, *args):
        pass

    def stop(self):
        pass


def _render_notes(notes, rate, rng):
    """Samples (-1..1) for notes played one after another."""
    samples = []
    for wave, f0, f1, dur, vol in notes:
        n = max(1, int(rate * dur))
        phase = 0.0
        low = 0.0
        attack = rate * 0.004
        for i in range(n):
            t = i / n
            f = f0 + (f1 - f0) * t
            if wave == "noise":
                low += f * (rng.uniform(-1.0, 1.0) - low)  # simple low-pass filter
                v = low * 1.8
            else:
                phase = (phase + f / rate) % 1.0
                if wave == "square":
                    v = 1.0 if phase < 0.5 else -1.0
                elif wave == "saw":
                    v = 2.0 * phase - 1.0
                elif wave == "tri":
                    v = 4.0 * abs(phase - 0.5) - 1.0
                else:
                    v = math.sin(2.0 * math.pi * phase)
            env = min(1.0, i / attack) * (1.0 - t) ** 1.5
            samples.append(v * env * vol)
    return samples


def synth(*layers, seed=1):
    """Build a Sound from note lists; each note is (wave, f_start, f_end, seconds, volume).

    wave is 'square', 'saw', 'tri', 'sine' or 'noise' (for noise the two
    "frequencies" are a 0-1 brightness at the start and end of the note).
    Notes in a layer play one after another, each with a quick attack and a
    falling decay; several layers play at the same time.
    """
    init = pygame.mixer.get_init()
    if not init:
        return _Silent()
    rate, fmt, channels = init
    rng = random.Random(seed)
    rendered = [_render_notes(layer, rate, rng) for layer in layers]
    samples = [0.0] * max(len(r) for r in rendered)
    for r in rendered:
        for i, v in enumerate(r):
            samples[i] += v

    if fmt == 32:  # 32-bit float output
        data = array.array("f", (max(-1.0, min(1.0, s)) for s in samples for _ in range(channels)))
    elif abs(fmt) == 16:
        peak = 32767
        data = array.array("h", (max(-peak, min(peak, int(s * peak))) for s in samples for _ in range(channels)))
    else:  # 8-bit mixers are rare; stay silent rather than sound wrong
        return _Silent()
    try:
        return pygame.mixer.Sound(buffer=data.tobytes())
    except Exception:  # some mixers (e.g. in a browser) can't play raw samples
        return _Silent()


def load_sound(name, layers):
    """resources/sound/sfx/<name>.wav or .ogg if present, otherwise a synthesized placeholder."""
    if not pygame.mixer.get_init():
        return _Silent()
    for ext in (".wav", ".ogg"):
        path = res("sound", "sfx", name + ext)
        if os.path.exists(path):
            try:
                return pygame.mixer.Sound(path)
            except pygame.error:
                break
    return synth(*layers)


# Placeholder sound effects: name -> layers of (wave, f_start, f_end, seconds, volume).
# Drop resources/sound/sfx/<name>.wav (or .ogg) in to replace any of them.
SFX = {
    "shoot":        [[("square", 1300, 650, 0.04, 0.10)]],
    "enemy_shoot":  [[("square", 520, 300, 0.07, 0.12)]],
    "rocket":       [[("noise", 0.7, 0.15, 0.30, 0.22)]],
    "hit":          [[("noise", 0.9, 0.5, 0.035, 0.16)]],
    "explode":      [[("noise", 0.5, 0.04, 0.45, 0.45)]],
    "explode_big":  [[("noise", 0.45, 0.02, 1.0, 0.6)], [("sine", 90, 35, 0.8, 0.45)]],
    "hurt":         [[("saw", 330, 110, 0.22, 0.32)]],
    "shield_hit":   [[("tri", 900, 1400, 0.09, 0.28)]],
    "powerup":      [[("square", 523, 523, 0.05, 0.16), ("square", 659, 659, 0.05, 0.16),
                      ("square", 784, 784, 0.05, 0.16), ("square", 1047, 1047, 0.09, 0.16)]],
    "bomb":         [[("noise", 0.35, 0.01, 1.3, 0.75)], [("sine", 70, 30, 1.1, 0.55)]],
    "wave":         [[("square", 440, 440, 0.08, 0.15), ("square", 660, 660, 0.08, 0.15),
                      ("square", 880, 880, 0.16, 0.15)]],
    "boss_warning": [[("saw", 440, 440, 0.22, 0.18), ("saw", 330, 330, 0.22, 0.18)] * 3],
    "game_over":    [[("square", 523, 523, 0.15, 0.2), ("square", 440, 440, 0.15, 0.2),
                      ("square", 349, 349, 0.15, 0.2), ("square", 262, 200, 0.45, 0.2)]],
    "menu_move":    [[("square", 700, 700, 0.025, 0.09)]],
    "menu_select":  [[("square", 660, 660, 0.04, 0.14), ("square", 990, 990, 0.07, 0.14)]],
    "menu_back":    [[("square", 990, 990, 0.04, 0.14), ("square", 660, 660, 0.07, 0.14)]],
    "phase":        [[("saw", 180, 620, 0.35, 0.22)]],
}
# Ring pick-ups climb a scale when collected in quick succession: ring0 ... ring7.
for _step in range(8):
    _f = 1046 * 2 ** (2 * _step / 12)
    SFX[f"ring{_step}"] = [[("tri", _f, _f * 1.5, 0.06, 0.16)]]

SOUNDS = {}


def load_sounds(volume):
    for name, layers in SFX.items():
        SOUNDS[name] = load_sound(name, layers)
    set_sfx_volume(volume)


def set_sfx_volume(volume):
    for sound in SOUNDS.values():
        sound.set_volume(volume)


def play(name):
    sound = SOUNDS.get(name)
    if sound:
        sound.play()


# ------------------------------------------------------------------- music ---
# Optional extra tracks fall back to the main theme when their file is missing.
MUSIC = {
    # Stage 1, and the fallback for all. The web version leaves the .mp3 out
    # (see build_web.py), so there stage 1 shares the stage 2 track.
    "game": ("Street Fighter - Guile Stage.mp3", "stage2.ogg"),
    "menu": ("menu.ogg", "menu.mp3"),
    "stage2": ("stage2.ogg", "stage2.mp3"),
    "stage3": ("stage3.ogg", "stage3.mp3"),
    "boss": ("boss.ogg", "boss.mp3"),
}
# The tracks were mastered at different loudness. These gains (measured RMS, scaled to
# the stage 1 track) make the volume setting sound the same on every track.
# If you swap in different music, change or remove its entry.
MUSIC_GAIN = {"menu.ogg": 0.38, "stage2.ogg": 0.34, "stage3.ogg": 0.34, "boss.ogg": 0.62}
_current_track = None


def _track_path(track):
    for name in MUSIC.get(track, ()):
        path = res("sound", name)
        if os.path.exists(path):
            return path
    return None if track == "game" else _track_path("game")


def play_music(track, volume, enabled):
    """Switch to a music track (no restart if that file is already playing)."""
    global _current_track
    if not pygame.mixer.get_init():
        return
    path = _track_path(track)
    if path is None:
        return
    if path != _current_track:
        try:
            pygame.mixer.music.load(path)
            pygame.mixer.music.play(-1)
        except pygame.error:
            return
        _current_track = path
    set_music(volume, enabled)


def set_music(volume, enabled):
    if not pygame.mixer.get_init() or _current_track is None:
        return
    pygame.mixer.music.set_volume(volume * MUSIC_GAIN.get(os.path.basename(_current_track), 1.0))
    if enabled:
        pygame.mixer.music.unpause()
    else:
        pygame.mixer.music.pause()
