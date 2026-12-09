"""Carrying a run over to a new browser tab (web version only).

The games site can open this game in a new tab. That tab loads the game from
scratch, so about once a second the run in progress is written to the
browser's localStorage, and a game that starts just after the site left a
"resume" note picks the run up from there, paused.

A snapshot is plain JSON:
    {"v": 1, "screen": "menu" | "playing" | "paused" | "gameover",
     "run": {"difficulty", "start_stage", "game": {score, wave, timers...},
             "plan", "banner", "shockwave", "player": {...},
             "enemies" / "bullets" / "missiles" / "shots" / "rings" / "powerups":
                 [{"type": class name, ...the sprite's own numbers}]}}
"run" is only there during a run. Explosions, sparks and score pop-ups are
not saved: they are over in a moment.
"""
import json
import math

import pygame

import config as C
import save
import sprites
from assets import IMG
from game import GameScene
from scenes import GameOver, MainMenu

LIVE_KEY = "plane-war-live"
RESUME_KEY = "resume:"          # + the page's path; the site stores Date.now() there
RESUME_WINDOW_MS = 60_000       # a resume note older than this is ignored
SAVE_EVERY = 1.0                # seconds between snapshots (localStorage writes block)
VERSION = 1

# GameScene's own numbers. Sprites are saved separately, see _dump().
GAME_FIELDS = ("score", "kills", "rings_collected", "shots_fired", "shots_hit", "multiplier",
               "best_multiplier", "mult_hold", "ring_step", "ring_step_timer", "time_alive",
               "fire_timer", "missile_timer", "bomb_lockout", "bg_y", "bg_index", "fade", "wave",
               "wave_time", "break_timer", "since_drop", "boss_ghost", "dead_timer")
GROUPS = ("enemies", "bullets", "missiles", "shots", "rings", "powerups")

# How to make a blank sprite of each kind; _load() then fills in the saved values.
MAKE = {
    "Fighter": lambda d: sprites.Fighter(0, 1, False),
    "Ace": lambda d: sprites.Ace(1, True),
    "Drone": lambda d: sprites.Drone(0, 0, 1, 0),
    "Gunship": lambda d: sprites.Gunship(0, 1),
    "Dreadnought": lambda d: sprites.Dreadnought(1),
    "Carrier": lambda d: sprites.Carrier(1),
    "Warlord": lambda d: sprites.Warlord(1),
    # a bolt's picture is turned to its flight angle (0 = straight up)
    "Bullet": lambda d: sprites.Bullet(0, 0, round(math.degrees(math.atan2(d["vel"][0], -d["vel"][1])))),
    "Missile": lambda d: sprites.Missile((0, 0), 1),
    "EnemyShot": lambda d: sprites.EnemyShot((0, 0), (0, 0), 0),
    "Fireball": lambda d: sprites.Fireball((0, 0), (0, 0), 0),
    "Rocket": lambda d: sprites.Rocket((0, 0), d["vel"], 0),
    "Ring": lambda d: sprites.Ring((0, 0)),
    "PowerUp": lambda d: sprites.PowerUp(d["kind"], (0, 0)),
}


# ------------------------------------------------------------------ sprites ---

def _dump(obj):
    """A sprite's plain values: numbers, text, positions, animations and timer tables.
    Pictures, masks and links to other sprites are left out and rebuilt on loading."""
    out = {"type": type(obj).__name__}
    for name, value in vars(obj).items():
        if name.startswith("_"):
            continue
        if isinstance(value, pygame.Vector2):
            out[name] = [value.x, value.y]
        elif isinstance(value, sprites.Anim):
            out[name] = [value.index, value.timer, value.done, value.frame_time]
        elif value is None or isinstance(value, (bool, int, float, str)):
            out[name] = value
        elif isinstance(value, dict) and all(isinstance(v, (int, float)) for v in value.values()):
            out[name] = dict(value)
    return out


def _load(obj, data):
    """Put saved values back into a freshly made sprite and fix up its picture."""
    for name, value in data.items():
        old = getattr(obj, name, None)
        if isinstance(old, pygame.Vector2):
            old.update(value)
        elif isinstance(old, sprites.Anim):
            old.index, old.timer, old.done, old.frame_time = value
            old.index %= len(old.frames)
        elif isinstance(old, dict):
            old.update(value)
        elif name != "type" and hasattr(obj, name) and not isinstance(value, (list, dict)):
            setattr(obj, name, value)
    anim = getattr(obj, "anim", None) or getattr(obj, "spin", None)
    if anim is not None:
        obj.set_image(anim.frames[anim.index])
    elif isinstance(obj, sprites.Missile):
        obj.set_image(sprites.heading_image(IMG["missile"], obj.vel))
    else:
        obj.sync()
    return obj


# ----------------------------------------------------------------- snapshot ---

def snapshot(app):
    """What is on screen now, as a dict ready for json.dumps."""
    game = next((s for s in app.scenes if isinstance(s, GameScene)), None)
    over = next((s for s in app.scenes if isinstance(s, GameOver)), None)
    if game is None:
        return {"v": VERSION, "screen": "menu"}
    if over is not None:
        snap = {"v": VERSION, "screen": "gameover"}
        if not over.entering:           # score already dealt with: nothing left to carry over
            return snap
    else:
        snap = {"v": VERSION, "screen": "playing" if app.top is game else "paused"}
    snap["run"] = dump_run(game)
    return snap


def dump_run(game):
    enemies = game.enemies.sprites()
    run = {
        "difficulty": game.difficulty,
        "start_stage": game.start_stage,
        "game": {name: getattr(game, name) for name in GAME_FIELDS},
        "plan": [list(entry) for entry in game.plan],
        "banner": list(game.banner) if game.banner else None,
        "shockwave": None,
        "player": _dump(game.player),
    }
    if game.shockwave:                  # a bomb's ring that is still spreading
        centre, radius, hit = game.shockwave
        run["shockwave"] = [centre.x, centre.y, radius, [i for i, e in enumerate(enemies) if e in hit]]
    for group in GROUPS:
        # a bolt that has already hit is only an impact flash by now
        run[group] = [_dump(s) for s in getattr(game, group) if not getattr(s, "exploding", False)]
    return run


def load_run(app, run):
    """A new GameScene that continues the saved run."""
    game = GameScene(app, run["difficulty"], int(run["start_stage"]))
    for name in GAME_FIELDS:
        setattr(game, name, run["game"][name])
    game.plan = [(when, kind) for when, kind in run["plan"]]
    if run["banner"]:
        title, sub, color, left = run["banner"]
        game.banner = (title, sub, tuple(color), left)
    else:
        game.banner = None
    _load(game.player, run["player"])
    for group in GROUPS:
        for data in run[group]:
            getattr(game, group).add(_load(MAKE[data["type"]](data), data))
    enemies = game.enemies.sprites()
    game.boss = next((e for e in enemies if isinstance(e, sprites.Boss)), None)
    if run["shockwave"]:
        x, y, radius, hit = run["shockwave"]
        game.shockwave = [pygame.Vector2(x, y), radius, {enemies[i] for i in hit}]
    return game


# ---------------------------------------------------------- browser storage ---

_timer = 0.0
_last_screen = None


def autosave(app, dt):
    """Called every frame: writes a snapshot about once a second, and at once when
    the screen changes (so a pause is saved the moment it happens)."""
    global _timer, _last_screen
    store = save._storage()
    if store is None:                   # not in a browser
        return
    try:
        _timer -= dt
        snap = snapshot(app)
        if _timer > 0 and snap["screen"] == _last_screen:
            return
        _timer, _last_screen = SAVE_EVERY, snap["screen"]
        store.setItem(LIVE_KEY, json.dumps(snap))
    except Exception:
        pass    # storage blocked or full: the game still works


def resume(app):
    """At startup: if the site has just asked for the game to carry on in this tab,
    restore the saved run (paused) and return True. Otherwise, or if anything at
    all goes wrong, return False and the game starts as usual."""
    store = save._storage()
    if store is None:
        return False
    try:
        import platform as browser      # pygbag's bridge to JavaScript
        key = RESUME_KEY + str(browser.window.location.pathname)
        asked = float(str(store.getItem(key)))      # no note -> not a number -> ValueError
        if not 0 <= float(browser.window.Date.now()) - asked < RESUME_WINDOW_MS:
            return False
        store.removeItem(key)
        snap = json.loads(str(store.getItem(LIVE_KEY)))
        if snap["v"] != VERSION or "run" not in snap:
            return False
        game = load_run(app, snap["run"])
        game.draw(pygame.Surface((C.WIDTH, C.HEIGHT)))      # anything unusable shows up here, not later
    except Exception:
        return False
    app.reset(game)
    if snap["screen"] == "gameover":
        game.dead_timer = 0.0
        app.push(GameOver(app, game))
    else:
        game.pause()    # (a plane that is already exploding can't pause: that plays out)
    return True
