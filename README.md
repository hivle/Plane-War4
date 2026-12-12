# Plane War

A vertical-scrolling arcade shooter that runs in the browser. It started as a
Grade 10 CS project in Python and has grown into a full arcade game: three
stages, waves of enemies, three-phase bosses, power-ups, score combos, high
scores and a complete menu system.

**Play it: https://hivle.github.io/plane-war/** (no download, nothing to install)

It is written in TypeScript, using [Phaser](https://phaser.io/) for drawing,
sound and input and [Vite](https://vite.dev/) to build.

## Run it on your own computer

You need [Node.js](https://nodejs.org/) 20 or newer.

```
npm install        # once
npm run dev        # play it at the address it prints; reloads as you edit
npm run build      # make the website in dist/
npm run check      # check the code for type errors
```

The website is rebuilt and published automatically on every update to `main`
(see `.github/workflows/web.yml`). `dist/` is a complete static site: it needs
no server beyond something that hosts files.

## Controls

| Key | Action |
| --- | --- |
| `W` `A` `S` `D` or arrow keys | Fly |
| `Shift` | Boost while moving (uses energy; energy refills once Shift is released) |
| `X` or `B` | Drop a bomb: a shockwave that erases enemy shots and hits every enemy on screen |
| `P` or `Esc` | Pause |
| Menus | Arrow keys or `W`/`S` to move, `Enter`/`Space` to choose, `Left`/`Right` to change a setting, `Esc` to go back. The mouse works too (hover and left-click; scroll over a slider). |

Firing is automatic. The game pauses by itself if the tab or window loses
focus. There are no touch controls yet, so it needs a keyboard to fly.

## How the game plays

- **Stages**: three stages, each with its own map and boss:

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
  | Power (orange) | Weapon level up. Each level adds streams without losing any, up to 6 streams at level 4 |
  | Rapid (yellow) | Fire 1.5x faster for 8 s (stacks to 16 s) |
  | Missiles (purple) | Homing missiles for 12 s (stacks to 24 s) |
  | Shield (cyan) | Blocks all damage for 8 s |
  | Repair (red) | +30 health |
  | Overdrive (blue) | Full energy and free boosting for 6 s |
  | Bomb (white) | One more bomb (up to 3) |

- **Difficulty**: Easy (3 bombs, weaker enemies), Normal (2 bombs) or Hard
  (1 bomb, tougher enemies, faster shots, scores x1.5).
- **High scores**: the top 10 are saved with your initials.

## Settings and saves

The Settings menu (main menu or pause menu) has music on/off, music and sound
effect volume, screen shake, an FPS counter, the default difficulty and a
high-score reset.

Settings, high scores and unlocked stages are kept in your browser's storage,
so they belong to that browser on that device. Clearing the site's data erases
them.

A run in progress is also saved about once a second. If the games site reopens
the game in a new tab, the run carries on there, paused.

## Art, sound and music

The pick-ups, shield, enemy bullets, stage 2 and 3 maps and bosses, music and
sound effects are free CC0 assets from Kenney and OpenGameArt; see
[`resources/CREDITS.md`](resources/CREDITS.md).
[`resources/ASSETS.md`](resources/ASSETS.md) lists every file the game loads.
To swap one, drop in a file with the same name.

## Project layout

```
index.html        # The web page the game runs in
src/
  main.ts         # Entry point: starts Phaser, loading bar, input, the game loop
  config.ts       # Every tuning number (speeds, hp, timers, difficulty) in one place
  app.ts          # The stack of screens; only the top one gets input and updates
  game.ts         # The game screen: waves, collisions, scoring, HUD
  entities.ts     # Player, shots, enemies, bosses, rings, power-ups, explosions
  screens.ts      # Menus: main menu, difficulty, stage select, settings, high scores,
                  # how to play, credits, pause, game over
  ui.ts           # The keyboard/mouse menu and its items
  painter.ts      # Drawing: images, text and shapes, redrawn every frame
  gfx.ts          # Preparing pictures (cut, scale, turn, tint) and pixel-perfect hit masks
  assets.ts       # The list of art and sound files, sound effects and music
  save.ts         # Settings and high scores (browser storage)
  live.ts         # Carries a run over when the games site opens it in a new tab
resources/        # Images, font, music and sound effects (see resources/ASSETS.md)
```

To rebalance the game, `src/config.ts` is the only file you need.

## History

The game was first written in Python with pygame. That version was retired
when the game moved to the browser; the TypeScript code is a straight port of
it, with sprites and hitboxes that match it pixel for pixel. The Python code is
still in this repository's history.
