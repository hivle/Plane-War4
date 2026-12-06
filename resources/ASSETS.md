# Game assets

Every file the game looks for is listed here. When a file is missing, the game
draws a placeholder (or synthesizes a sound) and prints the missing names when
it starts, so you can add real art one file at a time. Just drop the file in
with the exact name shown. You don't need to change any code.

Images can be any size; the game scales them to the size shown. PNG with a
transparent background works best for sprites.

## Already in the game

| File | Used for |
| --- | --- |
| `plane.png` | The player's ship |
| `HENRY.png` | **Fighter** enemy (dives straight down, later waves shoot back) |
| `enemy.png` | Sprite sheet, every part is used: propeller pod = **Drone** enemy (2 frames), armoured airship = **Gunship** enemy and, until `sprites/boss.png` exists, the **Boss** (4 frames), rocket = enemy rockets and the player's homing missiles, green ring = the shield, 13-frame fireball = big explosions |
| `explosion.png` | Standard explosion (4x4 frames) |
| `sprites/bullet.png` | Player shot: 4 spinning frames, then 3 impact frames |
| `background.jpg` | Scrolling ground (mirrored so it loops with no seam) |
| `menupicture.jpg` | Menu background |
| `Fonts/ka1.ttf` | Pixel font |
| `sound/Street Fighter - Guile Stage.mp3` | Music |

## Wanted: placeholders are used until these exist

Listed most-visible first.

| File | Size in game | What to look for |
| --- | --- | --- |
| `sprites/powerup_power.png` | 28 x 28 | Weapon upgrade pick-up (orange "P") |
| `sprites/powerup_rapid.png` | 28 x 28 | Rapid fire pick-up (red "R") |
| `sprites/powerup_shield.png` | 28 x 28 | Shield pick-up (green "S") |
| `sprites/powerup_heal.png` | 28 x 28 | Repair / health pick-up (pink "H") |
| `sprites/powerup_energy.png` | 28 x 28 | Energy / overdrive pick-up (blue "E") |
| `sprites/powerup_missile.png` | 28 x 28 | Homing missiles pick-up (purple "M") |
| `sprites/powerup_bomb.png` | 28 x 28 | Bomb pick-up (yellow "B") |
| `sprites/enemy_bullet.png` | 20 x 20 | Round glowing enemy shot |
| `sprites/boss.png` | 110 px wide | A big boss ship seen from above, **nose pointing down** |
| `sprites/shield.png` | about 70 x 78 | A bubble or ring drawn around the player |

Pick-ups look best as round or capsule icons with a clear symbol, all in one
matching style. Ships should be top-down pixel art like `plane.png`.

### Optional music

| File | When it plays |
| --- | --- |
| `sound/menu.ogg` (or `.mp3`) | Menus (falls back to the main track) |
| `sound/boss.ogg` (or `.mp3`) | Boss fights (falls back to the main track) |

### Optional sound effects

Put these in `sound/sfx/` as `.wav` or `.ogg`. Until then each one is
synthesized in code (see `SFX` in `assets.py`).

| File name | Plays when |
| --- | --- |
| `shoot` | You fire (plays about 10 times a second, so keep it short and quiet) |
| `enemy_shoot` | An enemy fires an orb |
| `rocket` | A rocket or homing missile launches |
| `hit` | Your shot hits an enemy |
| `explode` | A small enemy is destroyed |
| `explode_big` | A gunship, the boss or you are destroyed |
| `hurt` | You take damage |
| `shield_hit` | Your shield blocks a hit |
| `powerup` | You collect a pick-up |
| `bomb` | You drop a bomb |
| `wave` | A new wave starts |
| `boss_warning` | The boss is coming |
| `game_over` | Game over |
| `menu_move` / `menu_select` / `menu_back` | Menu navigation |

## Where to find free assets

- **Kenney** (kenney.nl): many free (CC0) space and shoot-'em-up packs, including power-ups and sound effects.
- **OpenGameArt** (opengameart.org) and **itch.io** (search "shmup assets"): check each pack's licence.
- **jsfxr** (sfxr.me): makes retro sound effects in the browser and exports `.wav`.
