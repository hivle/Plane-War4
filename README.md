# Plane War

A vertical-scrolling arcade shooter built in Python with Pygame. It started as
a Grade 10 CS project and has grown into a full arcade game: waves of enemies,
a three-phase boss, power-ups, combos, high scores and a complete menu system.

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
| `X` or `B` | Drop a bomb (clears enemy shots and damages everything on screen) |
| `P` or `Esc` | Pause |
| `F11` | Toggle fullscreen |
| Menus | Arrow keys or `W`/`S` to move, `Enter`/`Space` to choose, `Left`/`Right` to change a setting, `Esc` to go back. The mouse works too (hover and left-click; scroll over a slider). |

Firing is automatic. The game pauses by itself if the window loses focus.

## How the game plays

- **Waves**: each wave sends more and tougher enemies. Every 5th wave is a boss.
- **Enemies**: *Fighters* dive at you (and shoot back from wave 3), *Drones*
  weave in formations of five, *Gunships* hover and fire rockets, and the
  *Dreadnought* boss has three attack phases.
- **Power-ups** drop from destroyed enemies (gunships always drop one):

  | Pick-up | Effect |
  | --- | --- |
  | P - Power | Weapon level up: single, double, triple spread, five-way spread |
  | R - Rapid | Double fire rate for 8 s |
  | S - Shield | Blocks all damage for 10 s |
  | H - Repair | +30 health |
  | E - Overdrive | Full energy and free boosting for 6 s |
  | M - Missiles | Homing missiles for 10 s |
  | B - Bomb | One more bomb (up to 3) |

- **Combo**: kill again within 2 seconds to keep a combo going; every 5 chained
  kills raises the score multiplier (up to x5). Taking damage resets it.
- **Difficulty**: Easy, Normal or Hard (Hard scores x1.5).
- **High scores**: the top 10 are saved with your initials.

## Settings and saves

The Settings menu (main menu or pause menu) has music on/off, music and sound
effect volume, screen shake, an FPS counter, fullscreen, the default difficulty
and a high-score reset. Settings and high scores are saved to `save_data.json`
next to the game.

## Adding art and sound

Some sprites don't have art yet, so the game draws labelled placeholders and
synthesizes its sound effects. See [`resources/ASSETS.md`](resources/ASSETS.md)
for every file the game looks for. Dropping in a file with the right name
replaces its placeholder automatically.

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
resources/   # Images, font, music (see resources/ASSETS.md)
```
