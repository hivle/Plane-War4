# Plane War

A vertical-scrolling arcade shooter built in Python with Pygame. It started as
a Grade 10 CS project and has grown into a full arcade game: waves of enemies,
a three-phase boss, power-ups, combos, high scores and a complete menu system.

## Play in your browser

**https://hivle.github.io/plane-war/** (no download). The same pygame game runs
in the browser using [pygbag](https://pygame-web.github.io/). The first visit
downloads about 15-25 MB; click the game once to start it and turn the sound on.

Differences from the desktop version: settings and high scores are kept in
your browser, there's no Quit or Fullscreen option (use the web page's own),
and stage 1 plays the stage 2 music.

To build the web version yourself: `pip install pygbag`, then
`python build_web.py --serve` and open http://localhost:8000. It is rebuilt
and published automatically on every update to `main`
(see `.github/workflows/web.yml`).

## New browser version (TypeScript + Phaser)

The game is being moved off Python so it runs at full speed in a browser. The
new version lives in `src/` and is a straight port of the Python game: same
stages, enemies, bosses, numbers and art, with sprites and hitboxes that match
the pygame version pixel for pixel. It uses [Phaser](https://phaser.io/) for
drawing, sound and input, and [Vite](https://vite.dev/) to build.

```
npm install        # once (needs Node.js 20 or newer)
npm run dev        # play it at the address it prints, reloads as you edit
npm run build      # make the website in dist/
```

Until the website is switched over, the address above still serves the pygame
build. Not done yet in the new version: touch controls for phones, and a
fullscreen option.

Where things are: `src/config.ts` holds every tuning number, `src/game.ts` the
waves, collisions and scoring, `src/entities.ts` the player, enemies and bosses,
`src/screens.ts` the menus, and `src/assets.ts` the list of art and sound files.

## Requirements

- Python 3.8+
- pygame 2 (tested with 2.6.1)

```
pip install pygame
```

## Run

```
python main.py
```

It works from any folder (asset paths are relative to the code, not the
current directory).

## Controls

| Key | Action |
| --- | --- |
| `W` `A` `S` `D` or arrow keys | Fly |
| `Shift` | Boost while moving (uses energy; energy refills once Shift is released) |
| `X` or `B` | Drop a bomb: a shockwave that erases enemy shots and hits every enemy on screen |
| `P` or `Esc` | Pause |
| `F11` | Toggle fullscreen |
| Menus | Arrow keys or `W`/`S` to move, `Enter`/`Space` to choose, `Left`/`Right` to change a setting, `Esc` to go back. The mouse works too (hover and left-click; scroll over a slider). |

Firing is automatic. The game pauses by itself if the window loses focus.

## How the game plays

- **Stages**: three stages, each with its own map, music and boss:

  | Stage | Map | Boss |
  | --- | --- | --- |
  | 1 | Desert Canyon | **Dreadnought**: rocket volleys and ring bursts |
  | 2 | Coastline | **Carrier**: launches drone squadrons |
  | 3 | Night Front | **Warlord**: spiral bullet storms and homing rockets |

  Every boss also breathes waves of slow, spinning fireballs from both wings. They
  hang in the air and the waves grow each phase, so the fight gets more crowded
  the longer it lasts.

  A stage is 4 waves and then its boss (the HUD shows e.g. STAGE 2-3). After
  stage 3 the run loops back to stage 1 with tougher enemies. Beating a boss
  unlocks its next stage on the SELECT STAGE screen, so you can start there.
- **Waves**: each wave sends more enemies, more formations and more of them
  shooting back.
- **Enemies**:
  - *Fighters* dive at you; from wave 3 some fire an aimed shot as they pass.
  - The red *Ace* sweeps across firing spreads and trailing slow fireballs. Catch it: it always drops a POWER upgrade.
  - *Drones* weave in formations of five.
  - *Gunships* hover and fire rockets and slow fireballs, then escape if you don't destroy them in time.
  - Every boss has three attack phases. It can't be hurt while it flies in or while it changes phase.
- **Score rings**: destroyed enemies burst into green rings. Each ring gives
  points, a little boost energy, and raises your score multiplier (up to X5.0).
  Rings fly to you when you're close, from twice as far while boosting. The
  multiplier drains if you go 3 seconds without a ring, and halves when you're
  hit (resets on Hard). Destroying a gunship, or the boss changing phase, turns
  every enemy shot on screen into rings.
- **Power-ups** drop from destroyed enemies. Gunships always drop one, your
  10th kill always drops POWER, and drops lean toward what you need (more
  POWER if your gun is behind, more REPAIR when you're hurt):

  | Pick-up | Effect |
  | --- | --- |
  | P - Power (orange) | Weapon level up. Each level adds streams without losing any, up to 6 streams at level 4 |
  | R - Rapid (yellow) | Fire 1.5x faster for 8 s (stacks to 16 s) |
  | M - Missiles (purple) | Homing missiles for 12 s (stacks to 24 s) |
  | S - Shield (cyan) | Blocks all damage for 8 s |
  | H - Repair (red) | +30 health |
  | E - Overdrive (blue) | Full energy and free boosting for 6 s |
  | B - Bomb (white) | One more bomb (up to 3) |

- **Difficulty**: Easy (3 bombs, weaker enemies), Normal (2 bombs) or Hard
  (1 bomb, tougher enemies, faster shots, scores x1.5).
- **High scores**: the top 10 are saved with your initials.

## Settings and saves

The Settings menu (main menu or pause menu) has music on/off, music and sound
effect volume, screen shake, an FPS counter, fullscreen, the default difficulty
and a high-score reset. Settings and high scores are saved to `save_data.json`
next to the game.

## Art, sound and music

The pick-ups, shield, enemy bullets, stage 2 and 3 maps and bosses, extra
music and sound effects are free CC0 assets from Kenney and OpenGameArt; see
[`resources/CREDITS.md`](resources/CREDITS.md).
[`resources/ASSETS.md`](resources/ASSETS.md) lists every file the game looks
for. To swap one, drop in a file with the same name. If a file is missing,
the game draws a labelled placeholder or synthesizes the sound instead, so it
always runs.

## Project layout

```
main.py      # Entry point: window, scene stack, main loop
config.py    # Every tuning number (speeds, hp, timers, difficulty) in one place
assets.py    # Loading images/sounds, sprite-sheet slicing, placeholders, synthesized sounds
sprites.py   # Player, shots, enemies, boss, power-ups, explosions, particles
game.py      # The game scene: waves, collisions, scoring, HUD
scenes.py    # Menus: main menu, difficulty, settings, high scores, how to play,
             # credits, pause, game over
ui.py        # Text drawing and the keyboard/mouse menu widgets
save.py      # Settings and high scores (JSON)
live.py      # Web only: carries a run over when the games site opens it in a new tab
resources/   # Images, font, music (see resources/ASSETS.md)
```
