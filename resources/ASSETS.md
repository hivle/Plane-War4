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
| `HENRY.png` | **Fighter** enemy, and the red-tinted **Ace** |
| `enemy.png` | Sprite sheet, every part is used: propeller pod = **Drone** enemy (2 frames), armoured airship = **Gunship** enemy and, until `sprites/boss.png` exists, the **Boss** (4 frames), rocket = enemy rockets and (tinted blue) the player's homing missiles, green ring = the spinning **score rings**, 13-frame fireball = big explosions and the bomb blast |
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
| `sprites/powerup_rapid.png` | 28 x 28 | Rapid fire pick-up (yellow "R") |
| `sprites/powerup_missile.png` | 28 x 28 | Homing missiles pick-up (purple "M") |
| `sprites/powerup_shield.png` | 28 x 28 | Shield pick-up (cyan "S") |
| `sprites/powerup_heal.png` | 28 x 28 | Repair / health pick-up (red "H") |
| `sprites/powerup_energy.png` | 28 x 28 | Energy / overdrive pick-up (blue "E") |
| `sprites/powerup_bomb.png` | 28 x 28 | Bomb pick-up (white "B") |
| `sprites/enemy_bullet.png` | 20 x 20 | Round glowing enemy shot (only its bright middle hurts, so a soft glow is fine) |
| `sprites/boss.png` | 110 px wide | Stage 1 boss (Dreadnought). Optional: the airship from `enemy.png` is used until then |
| `sprites/boss2.png` | 130 px wide | Stage 2 boss (Carrier), seen from above, **nose pointing down** |
| `sprites/boss3.png` | 120 px wide | Stage 3 boss (Warlord), seen from above, **nose pointing down** |
| `sprites/shield.png` | about 72 x 76 | A translucent bubble drawn around the player |
| `backgrounds/stage2.png` (or `.jpg`) | 450 wide, 700+ tall | Stage 2 map, Coastline (ocean/shore from above). A 450 x 1400 strip that loops top-to-bottom is ideal |
| `backgrounds/stage3.png` (or `.jpg`) | 450 wide, 700+ tall | Stage 3 map, Night Front (forest, snow or a night base from above) |

Pick-ups look best as round or capsule icons with a clear symbol, all in one
matching style. Keep the colours: green is reserved for score rings and
magenta/pink for enemy shots, so nothing good looks like something deadly.
Ships should be top-down pixel art like `plane.png`.

### Optional music

| File | When it plays |
| --- | --- |
| `sound/menu.ogg` (or `.mp3`) | Menus |
| `sound/stage2.ogg` (or `.mp3`) | Stage 2 |
| `sound/stage3.ogg` (or `.mp3`) | Stage 3 |
| `sound/boss.ogg` (or `.mp3`) | Boss fights |

Each falls back to the main track (stage 1's music) until its file exists.

If you add assets made by other people, list them in `CREDITS.md` (columns:
file, source, author, licence). The in-game Credits screen reads it.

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
| `phase` | The boss changes attack phase |
| `ring0` ... `ring7` | Collecting a score ring (8 rising pitches for quick pick-ups in a row) |
| `menu_move` / `menu_select` / `menu_back` | Menu navigation |

## Where to find free assets

- **Kenney** (kenney.nl): many free (CC0) space and shoot-'em-up packs, including power-ups and sound effects.
- **OpenGameArt** (opengameart.org) and **itch.io** (search "shmup assets"): check each pack's licence.
- **jsfxr** (sfxr.me): makes retro sound effects in the browser and exports `.wav`.
