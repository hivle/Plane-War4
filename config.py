"""Every tuning number and shared constant lives here, so balancing the game
never means hunting through the code."""

# --- Window ----------------------------------------------------------------
WIDTH, HEIGHT = 450, 700
FPS = 60
MAX_DT = 1 / 30          # cap a frame's time step so a hitch can't teleport sprites
TITLE = "Plane War"

# --- Colours -----------------------------------------------------------------
WHITE = (255, 255, 255)
BLACK = (0, 0, 0)
GREY = (190, 190, 200)
DARK_GREY = (110, 110, 125)
HIGHLIGHT = (255, 220, 60)     # selected menu item
RED = (235, 60, 60)
GREEN = (90, 220, 110)
BLUE = (60, 120, 255)
CYAN = (80, 220, 240)
ORANGE = (255, 150, 40)
PURPLE = (175, 90, 230)
PANEL = (10, 14, 30)

# --- Text sizes (the pixel font is only crisp at these sizes) ----------------
TEXT_TINY = 10
TEXT_SMALL = 16
TEXT_MEDIUM = 20
TEXT_LARGE = 30
TEXT_TITLE = 40

# --- Player --------------------------------------------------------------------
PLAYER_WIDTH = 50
PLAYER_SPEED = 400           # px/s
BOOST_MULT = 1.5             # Shift speed multiplier (600 px/s)
ENERGY_MAX = 100
ENERGY_DRAIN = 30            # per second while boosting
ENERGY_REGEN = 10            # per second, only while Shift is released
LOW_ENERGY = 30              # "LOW ENERGY" flashes below this
PLAYER_HEALTH = 100
INVULN_TIME = 1.2            # seconds of blinking invulnerability after a hit
CONTACT_DAMAGE = 20          # flying into an enemy
START_BOMBS = 1
MAX_BOMBS = 3

# --- Player weapons ---------------------------------------------------------------
FIRE_INTERVAL = 0.1          # 10 shots per second
RAPID_FIRE_MULT = 0.5        # interval multiplier while RAPID is active (20/s)
BULLET_SPEED = 800           # clearly faster than the boosted plane (600)
BULLET_DAMAGE = 1
BULLET_SPIN_TIME = 0.08      # seconds per frame of the spinning fireball
MAX_WEAPON_LEVEL = 4         # 1 single, 2 double, 3 triple spread, 4 five-way spread
MISSILE_INTERVAL = 0.55      # seconds between homing-missile pairs
MISSILE_SPEED = 520
MISSILE_TURN = 5.0           # radians per second
MISSILE_DAMAGE = 3
BOMB_DAMAGE = 30             # to every enemy on screen

# --- Power-ups (seconds) -------------------------------------------------------
RAPID_TIME = 8
SHIELD_TIME = 10
MISSILE_TIME = 10
OVERDRIVE_TIME = 6           # ENERGY power-up: unlimited boost
HEAL_AMOUNT = 30
POWERUP_SPEED = 70           # falling speed
POWERUP_MAGNET = 90          # pulled toward the player within this distance

# --- Enemies ---------------------------------------------------------------------
# hp, speed (px/s), score, power-up drop chance
FIGHTER = dict(hp=6, speed=(170, 230), score=100, drop=0.08, width=56, fire_every=2.4)
DRONE = dict(hp=3, speed=160, score=60, drop=0.05, width=32, sway=60, sway_speed=2.6)
GUNSHIP = dict(hp=40, speed=90, score=600, drop=1.0, width=58, hover_y=130, hover_time=7.0,
               rocket_every=1.7, spread_every=2.6)
BOSS = dict(hp=450, score=5000, width=120, y=150)
ENEMY_BULLET_SPEED = 230
ROCKET_SPEED = 280
ORB_DAMAGE = 10
ROCKET_DAMAGE = 15

# --- Waves & difficulty -------------------------------------------------------------
BOSS_EVERY = 5               # a boss arrives on waves 5, 10, 15...
WAVE_BREAK = 2.5             # seconds of calm (with the WAVE banner) between waves
DIFFICULTIES = {
    # name: enemy hp, enemy shot speed, damage taken, drop chance, score multiplier
    "easy":   dict(hp=0.75, shot_speed=0.8, damage=0.6, drops=1.3, score=0.75),
    "normal": dict(hp=1.0, shot_speed=1.0, damage=1.0, drops=1.0, score=1.0),
    "hard":   dict(hp=1.3, shot_speed=1.2, damage=1.35, drops=0.8, score=1.5),
}

# --- Scoring -----------------------------------------------------------------------
COMBO_WINDOW = 2.0           # seconds to make the next kill to keep a combo going
COMBO_STEP = 5               # every 5 chained kills raises the multiplier by 1
MAX_MULTIPLIER = 5

# --- World & HUD -------------------------------------------------------------------
SCROLL_SPEED = 100           # background scroll, px/s
HUD_BAR_W, HUD_BAR_H = 100, 12   # health/energy bar fill size (bottom right)
HUD_FADE_SPEED = 1000        # alpha per second when the plane flies over the HUD
