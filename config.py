"""Every tuning number and shared constant lives here, so balancing the game
never means hunting through the code."""
import sys

# True when the game runs in a web browser (built with pygbag, see build_web.py)
WEB = sys.platform == "emscripten"

# --- Window ----------------------------------------------------------------
WIDTH, HEIGHT = 450, 700
FPS = 60
MAX_DT = 1 / 30          # cap a frame's time step so a hitch can't teleport sprites
TITLE = "Plane War"
CLICK_GUARD_MS = 300     # ignore clicks this long after a screen changes (no double-click fall-through)

# --- Colours -----------------------------------------------------------------
WHITE = (255, 255, 255)
BLACK = (0, 0, 0)
GREY = (190, 190, 200)
DARK_GREY = (110, 110, 125)
HIGHLIGHT = (255, 220, 60)     # selected menu item
RED = (235, 60, 60)
GREEN = (90, 220, 110)         # reserved for score rings
BLUE = (60, 120, 255)
CYAN = (80, 220, 240)
ORANGE = (255, 150, 40)
PURPLE = (175, 90, 230)
MAGENTA = (255, 70, 140)       # reserved for enemy orbs
PANEL = (10, 14, 30)

# --- Text sizes (the pixel font is only crisp at these sizes) ----------------
TEXT_TINY = 10
TEXT_SMALL = 16
TEXT_MEDIUM = 20
TEXT_LARGE = 30
TEXT_TITLE = 40

# --- Player --------------------------------------------------------------------
PLAYER_WIDTH = 50
# From the original game: the plane narrows while moving left/right (banking) and
# shortens while moving up/down. Same proportions as the original 43 and 45 out of 50.
PLAYER_BANK = 43 / 50
PLAYER_PITCH = 45 / 50
PLAYER_SPEED = 400           # px/s
BOOST_MULT = 1.5             # Shift speed multiplier (600 px/s)
ENERGY_MAX = 100
ENERGY_DRAIN = 30            # per second while boosting
ENERGY_REGEN = 10            # per second, only while Shift is released
LOW_ENERGY = 30              # "LOW ENERGY" flashes below this
PLAYER_HEALTH = 100
CONTACT_DAMAGE = 20          # flying into an enemy
CORE_HITBOX = 0.6            # enemy shots only hit the middle 60% of the plane
MAX_BOMBS = 3

# --- Player weapons ---------------------------------------------------------------
FIRE_INTERVAL = 0.1          # 10 volleys per second
RAPID_FIRE_MULT = 0.67       # interval multiplier while RAPID is active (x1.5 fire rate)
BULLET_SPEED = 800           # clearly faster than the boosted plane (600)
BULLET_DAMAGE = 1
FIREBALL_EVERY = 12          # every 12th volley (1.2 s) a wave of spinning fireballs leaves both wings
FIREBALL_COUNT = {1: 2, 2: 3, 3: 4, 4: 5}   # fireballs per wing in each wave, by weapon level
FIREBALL_FAN = (15, 75)      # each wing's fan: degrees away from straight up, inner to outer
FIREBALL_SPEED = 55          # they float away very slowly (a bolt does 800), so you can watch them spin
FIREBALL_DAMAGE = 0.5        # there are a lot of them, so each does half a bolt's damage
FIREBALL_SPIN_TIME = 0.09    # seconds per frame of the fireball's swirl
# (x offset from the nose, angle in degrees) for each stream. Every level fires
# everything the level before it did, so damage never goes down when you level up.
WEAPON_PATTERNS = {
    1: [(0, 0)],
    2: [(-8, 0), (8, 0)],
    3: [(-8, 0), (8, 0), (-16, -6), (16, 6)],
    4: [(-5, 0), (5, 0), (-15, 0), (15, 0), (-20, -7), (20, 7)],
}
MAX_WEAPON_LEVEL = 4
MISSILE_INTERVAL = 0.55      # seconds between homing-missile pairs
MISSILE_SPEED = 520
MISSILE_TURN = 5.0           # radians per second
MISSILE_DAMAGE = 3

# --- Bombs -------------------------------------------------------------------------
BOMB_DAMAGE = 30             # to every enemy on screen the shockwave reaches
BOMB_INVULN = 1.5
BOMB_LOCKOUT = 1.0           # seconds before another bomb can be dropped
SHOCKWAVE_TIME = 0.45        # seconds for the shockwave to reach full size
SHOCKWAVE_RADIUS = 520

# --- Power-ups (seconds) -------------------------------------------------------
RAPID_TIME, RAPID_CAP = 8, 16          # each pick-up adds time, up to the cap
MISSILE_TIME, MISSILE_CAP = 12, 24
SHIELD_TIME = 8                        # a pick-up resets the timer
OVERDRIVE_TIME = 6                     # ENERGY pick-up: free boosting
HEAL_AMOUNT = 30
MAX_POWER_BONUS = 2000                 # POWER at max level
FULL_HEALTH_BONUS = 500                # REPAIR at full health
FULL_BOMBS_BONUS = 1000                # BOMB with 3 bombs held
POWERUP_SPEED = 70           # falling speed
POWERUP_MAGNET = 90          # pulled toward the player within this distance
PITY_TIME = 40               # if nothing has dropped for this long, the next kill drops
TUTORIAL_KILL = 10           # this kill of the run always drops POWER
# Weapon level a player "should" have on each wave; POWER drops more often when behind.
EXPECTED_LEVEL = {1: 1, 2: 2, 3: 2, 4: 3, 5: 3, 6: 3, 7: 3, 8: 4}

# --- Score rings ----------------------------------------------------------------------
RING_POINTS = 10             # per ring, times the multiplier
RING_ENERGY = 3              # boost energy per ring
RING_MULT_STEP = 0.05        # multiplier gained per ring
MAX_MULTIPLIER = 5.0
MULT_HOLD = 3.0              # seconds without a ring before the multiplier starts to fall
MULT_DECAY = 0.25            # per second, down to x1.0
RING_MAGNET = 90             # px; doubled while boosting or in overdrive
MAX_RINGS = 150              # beyond this, rings pay out instantly

# --- Enemies ---------------------------------------------------------------------
# hp, speed (px/s), score, rings dropped, power-up drop chance
FIGHTER = dict(hp=8, speed=(170, 230), score=100, rings=2, drop=0.03, width=56)
ACE = dict(hp=14, score=500, rings=3, width=56, cross_time=4.5, fire_every=1.4)
DRONE = dict(hp=3, speed=160, score=60, rings=1, drop=0.03, width=32, sway=60, sway_speed=2.6)
GUNSHIP = dict(hp=60, speed=90, score=1500, rings=6, width=58, hover_y=130, hover_time=10.0,
               rocket_every=2.2, spread_every=2.6)
# Shared by every boss: where it stops after flying in, the invulnerable pause
# between phases, and the rings it drops.
BOSS = dict(y=150, break_time=1.5, phase_rings=8, death_rings=20, score=20000)
# One boss per stage. The Dreadnought is always the original airship from
# enemy.png (art=None). The others use resources/sprites/boss2.png and boss3.png,
# or a tinted airship if those files are missing.
BOSSES = {
    "dreadnought": dict(name="DREADNOUGHT", hp=800, width=110, art=None, tint=None,
                        about="ROCKET VOLLEYS AND RING BURSTS"),
    "carrier": dict(name="CARRIER", hp=1200, width=130, art="boss2", tint=(0, 35, 95),
                    about="LAUNCHES DRONE SQUADRONS"),
    "warlord": dict(name="WARLORD", hp=1600, width=130, art="boss3", tint=(95, 0, 55),
                    about="SPIRAL STORMS AND HOMING ROCKETS"),
}

# --- Stages ------------------------------------------------------------------------
# Each stage is 4 waves and a boss (BOSS_EVERY waves). After the last stage the run
# loops back to stage 1 with tougher enemies. Backgrounds and music fall back to
# stage 1's (tinted for the background) until their files exist.
STAGES = [
    dict(name="DESERT CANYON", background="background.jpg", tint=None, music="game", boss="dreadnought"),
    dict(name="COASTLINE", background="backgrounds/stage2", tint=(120, 175, 255), music="stage2", boss="carrier"),
    dict(name="NIGHT FRONT", background="backgrounds/stage3", tint=(85, 85, 150), music="stage3", boss="warlord"),
]
LOOP_HP = 0.25               # each loop through all stages adds 25% enemy hp...
LOOP_SHOT_SPEED = 0.1        # ...and 10% enemy shot speed
ENEMY_BULLET_SPEED = 230
ROCKET_SPEED = 280
ORB_DAMAGE = 10
ROCKET_DAMAGE = 15

# --- Waves & difficulty -------------------------------------------------------------
BOSS_EVERY = 5               # a boss arrives on waves 5, 10, 15... (so a stage is 5 waves)
WAVE_BREAK = 2.5             # seconds of calm (with the WAVE banner) between waves
DIFFICULTIES = {
    # enemy hp, enemy shot speed, damage taken, drop chance, score multiplier,
    # starting bombs, invulnerability after a hit (s), multiplier reset (not halved) when hit
    "easy":   dict(hp=0.75, shot_speed=0.8, damage=0.6, drops=1.33, score=0.75, bombs=3, invuln=1.5, harsh=False),
    "normal": dict(hp=1.0, shot_speed=1.0, damage=1.0, drops=1.0, score=1.0, bombs=2, invuln=1.0, harsh=False),
    "hard":   dict(hp=1.3, shot_speed=1.2, damage=1.35, drops=0.67, score=1.5, bombs=1, invuln=0.8, harsh=True),
}

# --- Feedback ---------------------------------------------------------------------
HITSTOP = dict(hurt=0.05, gunship=0.06, phase=0.08, dead=0.12, boss=0.15)   # freeze-frame lengths

# --- World & HUD -------------------------------------------------------------------
SCROLL_SPEED = 100           # background scroll, px/s
HUD_BAR_W, HUD_BAR_H = 100, 12   # health/energy bar fill size (bottom right)
HUD_FADE_SPEED = 1000        # alpha per second when the plane flies over the HUD
