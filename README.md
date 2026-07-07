# Plane War

A vertical-scrolling arcade shooter built in Python with Pygame. Originally a Grade 10 CS project, rewritten with delta-time physics, sprite animations, and a proper game loop.

## Requirements

- Python 3.8+
- `pygame`

Install dependencies:

```
pip install pygame
```

## Run

From the project root:

```
python main.py
```

## Controls

| Key | Action |
| --- | --- |
| `W` / `A` / `S` / `D` or arrow keys | Move the plane |
| `Shift` (Left or Right) | Boost (consumes energy, regenerates when released) |
| `P` or `Esc` | Pause / resume |
| `S` | Open settings (while paused) |
| `M` | Toggle music (in settings) / main menu (while paused or game over) |
| `Left` / `Right` | Adjust music volume (in settings) |
| `R` | Restart (on the game-over screen) |
| Mouse | Click any menu, pause, or settings button |

Settings (from the main menu or the pause screen) let you toggle the music and adjust its volume. The pause menu options (RESUME / SETTINGS / MAIN MENU) are clickable as well as keyboard-driven.

Bullets fire automatically 10 times per second. Enemies spawn from the top and take 15 hits to destroy. Contact with an enemy costs 20 health.

## Project Layout

```
main.py        # Main loop, menu, UI, collision handling
sprites.py     # Player, Bullet, Enemy classes + asset loading helpers
resources/     # Images, fonts, sound
```
