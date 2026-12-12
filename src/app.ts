/** The app: a stack of screens (menus, the game itself, overlays like pause).
 *  Only the top screen gets input and updates; an overlay is drawn on top of the
 *  screen underneath it. */
import type Phaser from 'phaser';
import * as assets from './assets';
import { CLICK_GUARD_MS, HEIGHT, TEXT_TINY, WHITE, WIDTH, type MusicTrack } from './config';
import type { Painter } from './painter';
import * as save from './save';
import type { GameEvent } from './ui';

/** Base class for every screen. */
export class Screen {
  overlay = false;          // true: the screen underneath stays visible (pause, dialogs)
  hidesOverlays = false;    // true: other overlays underneath are hidden (only the base shows)
  constructor(public app: App) {}
  enter(): void {}                          // put on top of the stack
  resume(): void {}                         // the screen above was closed
  focusLost(): void {}                      // the tab or window lost focus
  handleEvent(_ev: GameEvent): void {}
  update(_dt: number): void {}
  draw(_p: Painter): void {}
}

export class App {
  settings: save.Settings;
  scores: save.ScoreEntry[];
  screens: Screen[] = [];
  /** Keys held down right now, by code ("KeyW", "ArrowLeft", "ShiftLeft"...). */
  keys = new Set<string>();
  /** The clock, in milliseconds since the game started. */
  now = 0;
  fps = 0;
  private clickGuard = 0;     // ignore clicks until this time (ms)

  constructor(public scene: Phaser.Scene) {
    ({ settings: this.settings, scores: this.scores } = save.load());
  }

  // -- screen stack --
  get top(): Screen | undefined {
    return this.screens[this.screens.length - 1];
  }

  /** After a screen change, ignore clicks briefly so the second click of a
   *  double-click can't land on whatever is under the cursor on the new screen. */
  guardClicks(): void {
    this.clickGuard = this.now + CLICK_GUARD_MS;
  }

  push(screen: Screen): void {
    this.screens.push(screen);
    this.guardClicks();
    screen.enter();
  }

  pop(): void {
    this.screens.pop();
    this.guardClicks();
    this.top?.resume();
  }

  /** Clear every screen (e.g. back to the main menu) and start fresh. */
  reset(screen: Screen): void {
    this.screens.length = 0;
    this.push(screen);
  }

  // -- settings --
  applyAudio(): void {
    assets.setSfxVolume(this.settings.sfx_volume);
    assets.setMusic(this.settings.music_volume, this.settings.music_on);
  }

  playMusic(track: MusicTrack): void {
    assets.playMusic(track, this.settings.music_volume, this.settings.music_on);
  }

  save(): void {
    save.save(this.settings, this.scores);
  }

  // -- one frame --
  handle(ev: GameEvent): void {
    if (ev.type === 'down' && this.now < this.clickGuard) return;    // swallowed: see guardClicks()
    this.top?.handleEvent(ev);
  }

  focusLost(): void {
    this.keys.clear();
    this.top?.focusLost();
  }

  draw(p: Painter): void {
    // Walk down from the top: an overlay shows the screen beneath it. A full-screen
    // overlay (settings or help opened from pause) hides other overlays under it,
    // so the pause menu doesn't show through.
    const visible = [this.top!];
    for (let i = this.screens.length - 2; i >= 0; i--) {
      const above = visible[visible.length - 1];
      if (!above.overlay) break;
      if (above.hidesOverlays && this.screens[i].overlay) continue;
      visible.push(this.screens[i]);
    }
    p.begin();
    for (let i = visible.length - 1; i >= 0; i--) visible[i].draw(p);
    if (this.settings.show_fps) {
      p.text(`FPS ${Math.round(this.fps)}`, TEXT_TINY, WHITE, WIDTH / 2, HEIGHT - 4, 'midbottom');
    }
    p.end();
  }
}
