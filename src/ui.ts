/** Menus: the items a menu can hold, and a keyboard + mouse (or touch) menu. */
import { GREY, HIGHLIGHT, WIDTH } from './config';
import * as assets from './assets';
import { Rect } from './gfx';
import type { Painter } from './painter';

// ------------------------------------------------------------------ input ---

/** Something the player did, handed to the screen on top. */
export type GameEvent =
  | { type: 'key'; code: string; char: string }       // a key went down
  | { type: 'move'; x: number; y: number }            // the pointer moved
  | { type: 'down'; x: number; y: number }            // left click or tap
  | { type: 'wheel'; dir: number; x: number; y: number };   // dir 1 = up, -1 = down

export const NAV_UP = ['ArrowUp', 'KeyW'];
export const NAV_DOWN = ['ArrowDown', 'KeyS'];
export const NAV_LEFT = ['ArrowLeft', 'KeyA'];
export const NAV_RIGHT = ['ArrowRight', 'KeyD'];
export const CONFIRM = ['Enter', 'NumpadEnter', 'Space'];
export const BACK = ['Escape', 'Backspace'];

// The game font only has letters, digits and ! " ' - . ? @ ^ _ ; everything else is blank.
const UNSUPPORTED = /[#$%&()*+,/:;<=>[\\\]`{|}~]/g;

/** Upper-case text with characters the game font can't draw turned into spaces. */
export function safe(text: string): string {
  return text.toUpperCase().replace(UNSUPPORTED, ' ').split(/\s+/).filter(Boolean).join(' ');
}

// ------------------------------------------------------------ menu items ---

/** A menu entry that runs an action when chosen. */
export class Button {
  constructor(public label: string, public action: (() => void) | null = null, public hint = '') {}
  /** What to show in the value column: nothing, text, or a 0-1 number drawn as a bar. */
  value(): string | number | null { return null; }
  activate(): void { this.action?.(); }
  /** Left/Right on this item. Returns true when something changed. */
  adjust(_step: number): boolean { return false; }
}

/** ON / OFF setting. */
export class Toggle extends Button {
  constructor(label: string, private get: () => boolean, private set: (v: boolean) => void, hint = '') {
    super(label, null, hint);
  }
  value(): string { return this.get() ? 'ON' : 'OFF'; }
  activate(): void { this.set(!this.get()); }
  adjust(): boolean { this.activate(); return true; }
}

/** A 0.0 - 1.0 value drawn as a bar; Left/Right move it in steps. */
export class Slider extends Button {
  constructor(label: string, private get: () => number, readonly set: (v: number) => void, hint = '', private step = 0.1) {
    super(label, null, hint);
  }
  value(): number { return this.get(); }
  activate(): void { /* Enter does nothing on a slider */ }
  adjust(step: number): boolean {
    const old = this.get();
    const next = Math.round(Math.min(1, Math.max(0, old + step * this.step)) * 100) / 100;
    if (next === old) return false;
    this.set(next);
    return true;
  }
}

/** Pick one of several options with Left/Right; options = [[value, text], ...]. */
export class Choice<T> extends Button {
  constructor(label: string, private options: [T, string][], private get: () => T, private set: (v: T) => void, hint = '') {
    super(label, null, hint);
  }
  value(): string {
    const current = this.get();
    return (this.options.find(([v]) => v === current) ?? this.options[0])[1];
  }
  activate(): void { this.adjust(1); }
  adjust(step: number): boolean {
    const values = this.options.map(([v]) => v);
    const i = Math.max(0, values.indexOf(this.get()));
    this.set(values[(i + step + values.length) % values.length]);
    return true;
  }
}

// ------------------------------------------------------------------ menu ---

const SLIDER_W = 90;

/** A vertical list of items.
 *
 *  Keyboard: Up/Down or W/S move, Enter/Space choose, Left/Right or A/D change values.
 *  Mouse or touch: hover to select, click to choose, click or scroll a slider/choice
 *  to change it. */
export class Menu {
  index = 0;
  rows: Rect[];
  private valueRects = new Map<number, Rect>();   // where each value was last drawn (for clicking a Choice)

  constructor(public items: Button[], top: number, spacing = 36, private size = 20, width = 300, centerX = WIDTH / 2) {
    this.rows = items.map((_, i) => Rect.centered(centerX, top + i * spacing, width, spacing - 6));
  }

  private select(i: number): void {
    if (i !== this.index) {
      this.index = i;
      assets.play('menu_move');
    }
  }

  private rowAt(x: number, y: number): number {
    return this.rows.findIndex((row) => row.contains(x, y));
  }

  private sliderRect(row: Rect): Rect {
    return new Rect(row.right - 10 - SLIDER_W, row.centery - 5, SLIDER_W, 10);
  }

  /** Returns true if the menu used the event. */
  handleEvent(ev: GameEvent): boolean {
    const item = this.items[this.index];
    if (ev.type === 'key') {
      const n = this.items.length;
      if (NAV_UP.includes(ev.code)) this.select((this.index - 1 + n) % n);
      else if (NAV_DOWN.includes(ev.code)) this.select((this.index + 1) % n);
      else if (NAV_LEFT.includes(ev.code) || NAV_RIGHT.includes(ev.code)) {
        if (item.adjust(NAV_LEFT.includes(ev.code) ? -1 : 1)) assets.play('menu_move');
      } else if (CONFIRM.includes(ev.code)) this.choose(item);
      else return false;
      return true;
    }
    const i = this.rowAt(ev.x, ev.y);
    if (i < 0) return false;
    if (ev.type === 'move') {
      this.select(i);
      return true;
    }
    const target = this.items[i];
    if (ev.type === 'wheel') {
      // Only sliders and choices scroll (never toggles).
      if (!(target instanceof Slider || target instanceof Choice)) return false;
      if (target.adjust(ev.dir)) assets.play('menu_move');
      return true;
    }
    this.select(i);
    const row = this.rows[i];
    if (target instanceof Slider) {
      const track = this.sliderRect(row);
      if (track.inflate(8, 16).contains(ev.x, ev.y)) {
        target.set(Math.round(Math.min(1, Math.max(0, (ev.x - track.x) / track.w)) * 100) / 100);
      } else {
        target.adjust(ev.x < row.centerx ? -1 : 1);
      }
      assets.play('menu_move');
    } else if (target instanceof Choice) {
      const middle = this.valueRects.get(i)?.centerx ?? row.centerx;
      target.adjust(ev.x < middle ? -1 : 1);
      assets.play('menu_move');
    } else {
      this.choose(target);
    }
    return true;
  }

  private choose(item: Button): void {
    assets.play('menu_select');
    item.activate();
  }

  get hint(): string {
    return this.items[this.index].hint;
  }

  /** `now` is the clock in milliseconds (the arrows beside the selected row pulse). */
  draw(p: Painter, now: number): void {
    const pulse = Math.round(3 * Math.sin(now / 1000 * 6));
    this.items.forEach((item, i) => {
      const row = this.rows[i];
      const selected = i === this.index;
      const color = selected ? HIGHLIGHT : GREY;
      if (selected) {
        p.fillRect([255, 255, 255], row.x, row.y, row.w, row.h, 38 / 255);
        p.arrow(HIGHLIGHT, row.left - 10 - pulse, row.centery, 1);
        p.arrow(HIGHLIGHT, row.right + 10 + pulse, row.centery, -1);
      }
      const value = item.value();
      if (value === null) {
        p.text(item.label, this.size, color, row.centerx, row.centery);
        return;
      }
      p.text(item.label, this.size, color, row.left + 10, row.centery, 'midleft');
      if (typeof value === 'number') {
        p.bar(this.sliderRect(row), value, color);
      } else {
        const vrect = p.text(value, this.size, color, row.right - 22, row.centery, 'midright');
        this.valueRects.set(i, vrect);
        if (item instanceof Choice && selected) {
          p.arrow(color, vrect.left - 9, row.centery, -1, 4);
          p.arrow(color, vrect.right + 9, row.centery, 1, 4);
        }
      }
    });
  }
}
