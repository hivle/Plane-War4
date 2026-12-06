"""Reusable UI pieces: cached text, keyboard + mouse menus, panels and bars."""
import math

import pygame

import assets
from config import WIDTH, HEIGHT, WHITE, GREY, HIGHLIGHT, PANEL, BLACK

# ------------------------------------------------------------------- text ---
_text_cache = {}


def text_surface(text, size, color, shadow=True):
    """Rendered text with an optional drop shadow, cached so each string renders once."""
    key = (text, size, color, shadow)
    surf = _text_cache.get(key)
    if surf is None:
        if len(_text_cache) > 800:   # scores etc. keep changing; don't grow forever
            _text_cache.clear()
        main = assets.render(text, size, color)
        if shadow:
            off = 1 if size < 20 else 2
            surf = pygame.Surface((main.get_width() + off, main.get_height() + off), pygame.SRCALPHA)
            surf.blit(assets.render(text, size, BLACK), (off, off))
            surf.blit(main, (0, 0))
        else:
            surf = main
        _text_cache[key] = surf
    return surf


def safe(text):
    """Upper-case text with characters the pixel font can't draw turned into spaces."""
    cleaned = "".join(" " if c in assets.UNSUPPORTED_CHARS else c for c in text.upper())
    return " ".join(cleaned.split())


def draw_text(surface, text, size, color, pos, anchor="center", shadow=True):
    """Draw text with any Rect anchor ("center", "midleft", "topright", ...)."""
    surf = text_surface(text, size, color, shadow)
    rect = surf.get_rect(**{anchor: pos})
    surface.blit(surf, rect)
    return rect


# ------------------------------------------------------------- shapes ---
_panel_cache = {}


def panel(surface, rect, alpha=175, border=WHITE):
    """Translucent dark box (cached per size) with a border."""
    key = (rect.size, alpha)
    s = _panel_cache.get(key)
    if s is None:
        s = pygame.Surface(rect.size, pygame.SRCALPHA)
        s.fill((*PANEL, alpha))
        _panel_cache[key] = s
    surface.blit(s, rect)
    if border:
        pygame.draw.rect(surface, border, rect, 2)


def dim(surface, alpha):
    """Darken the whole screen (used behind overlays)."""
    panel(surface, pygame.Rect(0, 0, WIDTH, HEIGHT), alpha, border=None)


def arrow(surface, color, center, direction, size=6):
    """Solid triangle pointing left (-1), right (1), up (-2) or down (2)."""
    x, y = center
    if direction in (-1, 1):
        pts = [(x + direction * size, y), (x - direction * size, y - size), (x - direction * size, y + size)]
    else:
        d = 1 if direction > 0 else -1
        pts = [(x, y + d * size), (x - size, y - d * size), (x + size, y - d * size)]
    pygame.draw.polygon(surface, color, pts)


def bar(surface, rect, frac, color, back=(40, 40, 55)):
    """Horizontal meter: frac 0..1 of rect filled with color."""
    pygame.draw.rect(surface, back, rect)
    if frac > 0:
        pygame.draw.rect(surface, color, (rect.x, rect.y, round(rect.w * min(1.0, frac)), rect.h))
    pygame.draw.rect(surface, WHITE, rect, 1)


# ------------------------------------------------------------ menu items ---

class Button:
    """A menu entry that runs an action when chosen."""

    def __init__(self, label, action=None, hint=""):
        self.label, self.action, self.hint = label, action, hint

    def value(self):
        return None            # Buttons show no value column

    def activate(self):
        if self.action:
            self.action()

    def adjust(self, step):
        return False           # True when Left/Right changed something


class Toggle(Button):
    """ON / OFF setting."""

    def __init__(self, label, get, set, hint=""):
        super().__init__(label, hint=hint)
        self.get, self.set = get, set

    def value(self):
        return "ON" if self.get() else "OFF"

    def activate(self):
        self.set(not self.get())

    def adjust(self, step):
        self.activate()
        return True


class Slider(Button):
    """A 0.0 - 1.0 value drawn as a bar; Left/Right move it in steps."""

    def __init__(self, label, get, set, step=0.1, hint=""):
        super().__init__(label, hint=hint)
        self.get, self.set, self.step = get, set, step

    def value(self):
        return float(self.get())

    def activate(self):
        pass

    def adjust(self, step):
        old = self.get()
        new = round(min(1.0, max(0.0, old + step * self.step)), 2)
        if new != old:
            self.set(new)
            return True
        return False


class Choice(Button):
    """Pick one of several options with Left/Right; options = [(value, text), ...]."""

    def __init__(self, label, options, get, set, hint=""):
        super().__init__(label, hint=hint)
        self.options, self.get, self.set = options, get, set

    def value(self):
        current = self.get()
        return next((text for v, text in self.options if v == current), self.options[0][1])

    def activate(self):
        self.adjust(1)

    def adjust(self, step):
        values = [v for v, _ in self.options]
        i = values.index(self.get()) if self.get() in values else 0
        self.set(values[(i + step) % len(values)])
        return True


# ------------------------------------------------------------------ menu ---

NAV_UP = (pygame.K_UP, pygame.K_w)
NAV_DOWN = (pygame.K_DOWN, pygame.K_s)
NAV_LEFT = (pygame.K_LEFT, pygame.K_a)
NAV_RIGHT = (pygame.K_RIGHT, pygame.K_d)
CONFIRM = (pygame.K_RETURN, pygame.K_KP_ENTER, pygame.K_SPACE)
BACK = (pygame.K_ESCAPE, pygame.K_BACKSPACE)


class Menu:
    """A vertical list of items.

    Keyboard: Up/Down or W/S move, Enter/Space choose, Left/Right or A/D change
    values. Mouse: hover to select, left-click to choose, click or scroll a
    slider/choice to change it.
    """

    SLIDER_W = 90

    def __init__(self, items, top, spacing=36, size=20, width=300, center_x=WIDTH // 2):
        self.items = items
        self.index = 0
        self.size = size
        self.rows = [pygame.Rect(0, 0, width, spacing - 6) for _ in items]
        for i, row in enumerate(self.rows):
            row.center = (center_x, top + i * spacing)
        self.value_rects = {}   # where each value was last drawn (for clicking a Choice's arrows)
        self._highlight = pygame.Surface((width, spacing - 6), pygame.SRCALPHA)
        self._highlight.fill((255, 255, 255, 38))

    # -- input --
    def _select(self, i):
        if i != self.index:
            self.index = i
            assets.play("menu_move")

    def _row_at(self, pos):
        for i, row in enumerate(self.rows):
            if row.collidepoint(pos):
                return i
        return None

    def _slider_rect(self, row):
        return pygame.Rect(row.right - 10 - self.SLIDER_W, row.centery - 5, self.SLIDER_W, 10)

    def handle_event(self, event):
        """Returns True if the menu used the event."""
        item = self.items[self.index]
        if event.type == pygame.KEYDOWN:
            if event.key in NAV_UP:
                self._select((self.index - 1) % len(self.items))
            elif event.key in NAV_DOWN:
                self._select((self.index + 1) % len(self.items))
            elif event.key in NAV_LEFT or event.key in NAV_RIGHT:
                if item.adjust(-1 if event.key in NAV_LEFT else 1):
                    assets.play("menu_move")
            elif event.key in CONFIRM:
                self._choose(item)
            else:
                return False
            return True
        if event.type == pygame.MOUSEMOTION:
            i = self._row_at(event.pos)
            if i is not None:
                self._select(i)
            return i is not None
        if event.type == pygame.MOUSEWHEEL:
            # Only sliders and choices scroll (never toggles like FULLSCREEN). Trackpads
            # send many events with y == 0 until a whole notch builds up: ignore those.
            i = self._row_at(pygame.mouse.get_pos())
            if i is None or event.y == 0 or not isinstance(self.items[i], (Slider, Choice)):
                return False
            if self.items[i].adjust(1 if event.y > 0 else -1):
                assets.play("menu_move")
            return True
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            i = self._row_at(event.pos)
            if i is None:
                return False
            self._select(i)
            item = self.items[i]
            row = self.rows[i]
            if isinstance(item, Slider):
                track = self._slider_rect(row)
                if track.inflate(8, 16).collidepoint(event.pos):
                    item.set(round(min(1.0, max(0.0, (event.pos[0] - track.x) / track.w)), 2))
                else:
                    item.adjust(-1 if event.pos[0] < row.centerx else 1)
                assets.play("menu_move")
            elif isinstance(item, Choice):
                middle = self.value_rects[i].centerx if i in self.value_rects else row.centerx
                item.adjust(-1 if event.pos[0] < middle else 1)
                assets.play("menu_move")
            else:
                self._choose(item)
            return True
        return False

    def _choose(self, item):
        assets.play("menu_select")
        item.activate()

    @property
    def hint(self):
        return self.items[self.index].hint

    # -- drawing --
    def draw(self, surface):
        pulse = round(3 * math.sin(pygame.time.get_ticks() / 1000 * 6))
        for i, (item, row) in enumerate(zip(self.items, self.rows)):
            selected = i == self.index
            color = HIGHLIGHT if selected else GREY
            if selected:
                surface.blit(self._highlight, row)
                arrow(surface, HIGHLIGHT, (row.left - 10 - pulse, row.centery), 1)
                arrow(surface, HIGHLIGHT, (row.right + 10 + pulse, row.centery), -1)
            value = item.value()
            if value is None:
                draw_text(surface, item.label, self.size, color, row.center)
                continue
            draw_text(surface, item.label, self.size, color, (row.left + 10, row.centery), "midleft")
            if isinstance(value, float):
                track = self._slider_rect(row)
                bar(surface, track, value, color)
            else:
                vrect = draw_text(surface, value, self.size, color, (row.right - 22, row.centery), "midright")
                self.value_rects[i] = vrect
                if isinstance(item, Choice) and selected:
                    arrow(surface, color, (vrect.left - 9, row.centery), -1, 4)
                    arrow(surface, color, (vrect.right + 9, row.centery), 1, 4)
