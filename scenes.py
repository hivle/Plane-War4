"""Menus and overlay screens. Each screen is a Scene on the App's scene stack."""
import math
import random

import pygame

import assets
import config as C
import save
import ui
from assets import IMG
from ui import Button, Toggle, Slider, Choice


class Scene:
    """Base class for every screen."""
    overlay = False         # True: the scene underneath stays visible (pause, dialogs)
    hides_overlays = False  # True: other overlays underneath are hidden (only the base shows)

    def __init__(self, app):
        self.app = app

    def enter(self):            # pushed onto the stack
        pass

    def resume(self):           # the scene above was closed
        pass

    def focus_lost(self):       # window lost focus
        pass

    def handle_event(self, event):
        pass

    def update(self, dt):
        pass

    def draw(self, surface):
        pass


# ----------------------------------------------------------------- backdrop ---

class Backdrop:
    """Menu background: the F-16 photo with enemy planes drifting past."""

    def __init__(self):
        self.flyers = []
        self.timer = 0.5

    def update(self, dt):
        self.timer -= dt
        if self.timer <= 0:
            self.timer = random.uniform(1.8, 3.5)
            image = random.choice([IMG["fighter"], IMG["drone"][0]])
            x = random.uniform(30, C.WIDTH - 30)
            self.flyers.append([x, -60.0, random.uniform(-20, 20), random.uniform(70, 120), image])
        for f in self.flyers:
            f[0] += f[2] * dt
            f[1] += f[3] * dt
        self.flyers = [f for f in self.flyers if f[1] < C.HEIGHT + 60]

    def draw(self, surface):
        surface.blit(IMG["menu_bg"], (0, 0))
        for x, y, _, _, image in self.flyers:
            surface.blit(image, image.get_rect(center=(round(x), round(y))))
        ui.dim(surface, 90)


_backdrop = None


def backdrop():
    global _backdrop
    if _backdrop is None:
        _backdrop = Backdrop()
    return _backdrop


# --------------------------------------------------------------- menu scene ---

class MenuScene(Scene):
    """A titled screen with a keyboard/mouse menu. Esc/Backspace goes back."""
    title = ""

    def __init__(self, app, items, top=250, spacing=42, size=C.TEXT_MEDIUM, width=280, overlay=False):
        super().__init__(app)
        self.overlay = overlay
        self.menu = ui.Menu(items, top, spacing, size, width)
        self.time = 0.0

    def handle_event(self, event):
        if event.type == pygame.KEYDOWN and event.key in ui.BACK:
            self.back()
        else:
            self.menu.handle_event(event)

    def back(self):
        assets.play("menu_back")
        self.app.pop()

    def update(self, dt):
        self.time += dt
        if not self.overlay:
            backdrop().update(dt)

    def draw_background(self, surface):
        if self.overlay:
            ui.dim(surface, 170)
        else:
            backdrop().draw(surface)

    def draw(self, surface):
        self.draw_background(surface)
        if self.title:
            ui.draw_text(surface, self.title, C.TEXT_LARGE, C.WHITE, (C.WIDTH // 2, 150))
        self.menu.draw(surface)
        self.draw_hint(surface)

    def draw_hint(self, surface):
        """Help text for the selected item: under the menu on overlays (the game's HUD
        is at the bottom of the screen there), at the bottom otherwise."""
        if self.menu.hint:
            y = self.menu.rows[-1].bottom + 28 if self.overlay else C.HEIGHT - 40
            ui.draw_text(surface, self.menu.hint, C.TEXT_TINY, C.GREY, (C.WIDTH // 2, y))


# ---------------------------------------------------------------- main menu ---

class MainMenu(MenuScene):
    def __init__(self, app):
        items = [
            Button("PLAY", lambda: app.push(DifficultyMenu(app)), "START A NEW GAME"),
            Button("HIGH SCORES", lambda: app.push(HighScores(app)), "THE TOP 10 PILOTS"),
            Button("HOW TO PLAY", lambda: app.push(HowToPlay(app)), "CONTROLS - POWER-UPS - ENEMIES"),
            Button("SETTINGS", lambda: app.push(SettingsMenu(app)), "SOUND - DISPLAY - DIFFICULTY"),
            Button("CREDITS", lambda: app.push(Credits(app)), "WHO MADE WHAT"),
        ]
        if not C.WEB:       # in a browser tab there is nothing to quit to
            items.append(Button("QUIT", app.quit, "LEAVE THE GAME"))
        super().__init__(app, items, top=330, spacing=44)

    def enter(self):
        self.app.play_music("menu")

    def resume(self):
        self.app.play_music("menu")

    def back(self):
        pass    # Esc on the main menu does nothing (use QUIT)

    def draw(self, surface):
        self.draw_background(surface)
        bob = round(4 * math.sin(self.time * 2))
        ui.draw_text(surface, "PLANE WAR", C.TEXT_TITLE, C.HIGHLIGHT, (C.WIDTH // 2, 120 + bob))
        ui.draw_text(surface, "ARCADE EDITION", C.TEXT_SMALL, C.WHITE, (C.WIDTH // 2, 168 + bob))
        if self.app.scores:
            best = self.app.scores[0]
            ui.draw_text(surface, f"HI-SCORE {best['score']}  {best['name']}", C.TEXT_SMALL, C.GREY,
                         (C.WIDTH // 2, 235))
        self.menu.draw(surface)
        ui.draw_text(surface, self.menu.hint, C.TEXT_TINY, C.GREY, (C.WIDTH // 2, C.HEIGHT - 52))
        ui.draw_text(surface, "ARROWS OR MOUSE TO CHOOSE  -  ENTER TO SELECT", C.TEXT_TINY, C.DARK_GREY,
                     (C.WIDTH // 2, C.HEIGHT - 30))


DIFFICULTY_TEXT = {
    "easy": "WEAKER ENEMIES - LESS DAMAGE - 3 BOMBS",
    "normal": "THE INTENDED CHALLENGE - 2 BOMBS",
    "hard": "TOUGHER ENEMIES - FASTER SHOTS - SCORE X1.5",
}


class DifficultyMenu(MenuScene):
    title = "DIFFICULTY"

    def __init__(self, app):
        items = [Button(name.upper(), lambda n=name: self.start(n), DIFFICULTY_TEXT[name])
                 for name in C.DIFFICULTIES]
        items.append(Button("BACK", self.back, "RETURN TO THE MAIN MENU"))
        super().__init__(app, items, top=270)
        names = list(C.DIFFICULTIES)
        if app.settings["difficulty"] in names:
            self.menu.index = names.index(app.settings["difficulty"])

    def start(self, difficulty):
        self.app.settings["difficulty"] = difficulty
        if self.app.settings["unlocked_stage"] > 1:
            self.app.push(StageSelect(self.app, difficulty))
        else:
            start_game(self.app, difficulty, 0)


def start_game(app, difficulty, stage):
    from game import GameScene      # imported here to avoid a circular import
    app.reset(GameScene(app, difficulty, stage))


class StageSelect(MenuScene):
    """Pick a starting stage. Beating a stage's boss unlocks the next one."""
    title = "SELECT STAGE"

    def __init__(self, app, difficulty):
        self.difficulty = difficulty
        unlocked = app.settings["unlocked_stage"]
        items = []
        for i, stage in enumerate(C.STAGES):
            boss = C.BOSSES[stage["boss"]]["name"]
            if i < unlocked:
                items.append(Button(f"STAGE {i + 1}", lambda i=i: start_game(app, difficulty, i),
                                    f"{stage['name']} - BOSS {boss}"))
            else:
                beat = C.BOSSES[C.STAGES[i - 1]["boss"]]["name"]
                items.append(Button(f"STAGE {i + 1} LOCKED", lambda: assets.play("menu_back"),
                                    f"BEAT THE {beat} TO UNLOCK"))
        items.append(Button("BACK", self.back, "CHOOSE ANOTHER DIFFICULTY"))
        super().__init__(app, items, top=440, spacing=42)
        self.unlocked = unlocked
        # A landscape slice of each stage's map, made once.
        self.previews = [assets.scale(strip.subsurface((0, 180, C.WIDTH, 255)), (300, 170))
                         for strip in IMG["backgrounds"]]

    def draw(self, surface):
        self.draw_background(surface)
        ui.draw_text(surface, self.title, C.TEXT_LARGE, C.WHITE, (C.WIDTH // 2, 110))
        i = min(self.menu.index, len(C.STAGES) - 1)
        frame = pygame.Rect(0, 0, 300, 170)
        frame.center = (C.WIDTH // 2, 250)
        surface.blit(self.previews[i], frame)
        stage = C.STAGES[i]
        if i >= self.unlocked:
            ui.panel(surface, frame, 200, None)
            ui.draw_text(surface, "LOCKED", C.TEXT_MEDIUM, C.GREY, frame.center)
        pygame.draw.rect(surface, C.WHITE, frame, 2)
        ui.draw_text(surface, stage["name"], C.TEXT_SMALL, C.HIGHLIGHT, (C.WIDTH // 2, 358))
        ui.draw_text(surface, "BOSS " + C.BOSSES[stage["boss"]]["name"], C.TEXT_TINY, C.GREY, (C.WIDTH // 2, 382))
        self.menu.draw(surface)
        self.draw_hint(surface)


# ----------------------------------------------------------------- settings ---

class SettingsMenu(MenuScene):
    title = "SETTINGS"

    def __init__(self, app, overlay=False):
        s = app.settings

        def setter(key, after=None):
            def set_value(value):
                s[key] = value
                if after:
                    after()
            return set_value

        def sfx_changed():
            app.apply_audio()
            assets.play("hit")      # let the player hear the new volume

        items = [
            Toggle("MUSIC", lambda: s["music_on"], setter("music_on", app.apply_audio), "TURN THE SOUNDTRACK ON OR OFF"),
            Slider("MUSIC VOL", lambda: s["music_volume"], setter("music_volume", app.apply_audio),
                   hint="LEFT AND RIGHT CHANGE THE VOLUME"),
            Slider("SOUND FX", lambda: s["sfx_volume"], setter("sfx_volume", sfx_changed),
                   hint="LEFT AND RIGHT CHANGE THE VOLUME"),
            Toggle("SHAKE", lambda: s["screen_shake"], setter("screen_shake"), "SCREEN SHAKE ON BIG EXPLOSIONS"),
            Toggle("SHOW FPS", lambda: s["show_fps"], setter("show_fps"), "FRAME COUNTER IN THE CORNER"),
            None if C.WEB else
            Toggle("FULLSCREEN", lambda: s["fullscreen"], lambda v: app.toggle_fullscreen(), "ALSO F11 ANY TIME"),
            Choice("DIFFICULTY", [(n, n.upper()) for n in C.DIFFICULTIES], lambda: s["difficulty"],
                   setter("difficulty"), "DEFAULT CHOICE ON THE PLAY SCREEN"),
            Button("RESET SCORES", self.confirm_reset, "ERASE THE HIGH SCORE TABLE"),
            Button("BACK", self.back, "SAVE AND RETURN"),
        ]
        items = [item for item in items if item is not None]
        super().__init__(app, items, top=215, spacing=40, size=C.TEXT_SMALL, width=340, overlay=overlay)
        self.hides_overlays = overlay       # opened from pause: hide the pause menu behind it

    def confirm_reset(self):
        def reset():
            self.app.scores.clear()
            self.app.save()
        self.app.push(Confirm(self.app, "ERASE ALL HIGH SCORES?", reset))

    def back(self):
        self.app.save()
        super().back()


class Confirm(MenuScene):
    """Yes/No dialog drawn over the current screen."""

    def __init__(self, app, question, on_yes):
        self.question = question
        self.on_yes = on_yes
        items = [Button("NO", self.back), Button("YES", self.yes)]
        super().__init__(app, items, top=C.HEIGHT // 2 + 20, spacing=42, width=160, overlay=True)

    def yes(self):
        self.app.pop()
        self.on_yes()

    def draw(self, surface):
        ui.dim(surface, 140)
        box = pygame.Rect(0, 0, 380, 180)
        box.center = (C.WIDTH // 2, C.HEIGHT // 2)
        ui.panel(surface, box, 230)
        ui.draw_text(surface, self.question, C.TEXT_SMALL, C.WHITE, (C.WIDTH // 2, box.top + 35))
        self.menu.draw(surface)


# -------------------------------------------------------------- high scores ---

class HighScores(MenuScene):
    title = "HIGH SCORES"

    def __init__(self, app, highlight=-1):
        super().__init__(app, [Button("BACK", self.back)], top=C.HEIGHT - 90)
        self.highlight = highlight

    def draw(self, surface):
        self.draw_background(surface)
        ui.draw_text(surface, self.title, C.TEXT_LARGE, C.WHITE, (C.WIDTH // 2, 110))
        box = pygame.Rect(25, 150, C.WIDTH - 50, 420)
        ui.panel(surface, box, 190)
        y = box.top + 22
        for label, x, anchor in (("RANK", 45, "midleft"), ("NAME", 125, "midleft"),
                                 ("SCORE", 300, "midright"), ("WAVE", 370, "midright"), ("MODE", 412, "midright")):
            ui.draw_text(surface, label, C.TEXT_TINY, C.GREY, (x, y), anchor)
        scores = self.app.scores
        if not scores:
            ui.draw_text(surface, "NO SCORES YET", C.TEXT_SMALL, C.GREY, box.center)
        for i, e in enumerate(scores):
            y = box.top + 60 + i * 36
            color = C.HIGHLIGHT if i == self.highlight else (C.WHITE if i else C.ORANGE)
            ui.draw_text(surface, str(i + 1), C.TEXT_SMALL, color, (45, y), "midleft")
            ui.draw_text(surface, e["name"], C.TEXT_SMALL, color, (125, y), "midleft")
            ui.draw_text(surface, str(e["score"]), C.TEXT_SMALL, color, (300, y), "midright")
            ui.draw_text(surface, str(e["wave"]), C.TEXT_SMALL, color, (370, y), "midright")
            ui.draw_text(surface, e["difficulty"][:1].upper(), C.TEXT_SMALL, color, (412, y), "midright")
        self.menu.draw(surface)


# -------------------------------------------------------------- how to play ---

class HowToPlay(MenuScene):
    """Pages: controls, power-ups, enemies and bosses. Left/Right turns pages."""
    PAGES = ("CONTROLS", "POWER-UPS", "ENEMIES", "BOSSES")

    def __init__(self, app, overlay=False):
        super().__init__(app, [Button("BACK", self.back)], top=C.HEIGHT - 70, overlay=overlay)
        self.hides_overlays = overlay
        self.page = 0
        self.icons = {}     # scaled enemy pictures, made once

    def handle_event(self, event):
        if event.type == pygame.KEYDOWN and event.key in ui.NAV_LEFT + ui.NAV_RIGHT:
            step = -1 if event.key in ui.NAV_LEFT else 1
            self.page = (self.page + step) % len(self.PAGES)
            assets.play("menu_move")
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1 and event.pos[1] < 160:
            self.page = (self.page + (1 if event.pos[0] > C.WIDTH // 2 else -1)) % len(self.PAGES)
            assets.play("menu_move")
        else:
            super().handle_event(event)

    def draw(self, surface):
        self.draw_background(surface)
        ui.draw_text(surface, "HOW TO PLAY", C.TEXT_LARGE, C.WHITE, (C.WIDTH // 2, 80))
        title = ui.draw_text(surface, self.PAGES[self.page], C.TEXT_MEDIUM, C.HIGHLIGHT, (C.WIDTH // 2, 130))
        ui.arrow(surface, C.HIGHLIGHT, (title.left - 22, 130), -1, 7)
        ui.arrow(surface, C.HIGHLIGHT, (title.right + 22, 130), 1, 7)
        box = pygame.Rect(20, 160, C.WIDTH - 40, 440)
        ui.panel(surface, box, 190)
        getattr(self, "_page_" + str(self.page))(surface, box)
        ui.draw_text(surface, f"PAGE {self.page + 1} OF {len(self.PAGES)} - LEFT AND RIGHT TO TURN",
                     C.TEXT_TINY, C.GREY, (C.WIDTH // 2, box.bottom - 16))
        self.menu.draw(surface)

    def _rows(self, surface, box, rows, size=C.TEXT_SMALL):
        y = box.top + 30
        for key, what in rows:
            ui.draw_text(surface, key, size, C.HIGHLIGHT, (box.left + 18, y), "midleft")
            ui.draw_text(surface, what, C.TEXT_TINY, C.WHITE, (box.right - 18, y), "midright")
            y += 38

    def _page_0(self, surface, box):
        rows = [
            ("WASD", "FLY"), ("ARROWS", "ALSO FLY"), ("SHIFT", "BOOST WHILE MOVING"),
            ("X OR B", "DROP A BOMB"), ("P OR ESC", "PAUSE"), ("F11", "FULLSCREEN"),
            ("FIRE", "AUTOMATIC"), ("ENERGY", "REFILLS WHEN SHIFT IS UP"),
            ("RINGS", "RAISE THE SCORE MULTIPLIER"), ("BOSS", "EVERY 5TH WAVE"),
        ]
        if C.WEB:
            rows.remove(("F11", "FULLSCREEN"))
        self._rows(surface, box, rows)

    def _page_1(self, surface, box):
        from sprites import POWERUPS
        y = box.top + 30
        for kind, info in POWERUPS.items():
            icon = IMG["powerup_" + kind]
            surface.blit(icon, icon.get_rect(center=(box.left + 34, y)))
            ui.draw_text(surface, info["name"], C.TEXT_SMALL, info["color"], (box.left + 62, y), "midleft")
            ui.draw_text(surface, info["desc"], C.TEXT_TINY, C.WHITE, (box.right - 16, y), "midright")
            y += 46
        ring = IMG["ring"][0]
        surface.blit(ring, ring.get_rect(center=(box.left + 34, y)))
        ui.draw_text(surface, "RING", C.TEXT_SMALL, C.GREEN, (box.left + 62, y), "midleft")
        ui.draw_text(surface, "POINTS - ENERGY - MULTIPLIER", C.TEXT_TINY, C.WHITE, (box.right - 16, y), "midright")

    def _page_2(self, surface, box):
        rows = [
            (IMG["fighter"], "FIGHTER", "DIVES AT YOU - LATER WAVES SHOOT"),
            (IMG["ace"], "ACE", "FAST SPREAD SHOTS - DROPS POWER"),
            (IMG["drone"][0], "DRONE", "WEAVES IN FORMATIONS"),
            (IMG["gunship"][0], "GUNSHIP", "FIRES ROCKETS - ESCAPES IF IGNORED"),
        ]
        y = box.top + 56
        for image, name, desc in rows:
            surface.blit(self._icon(name, image), self._icon(name, image).get_rect(center=(box.left + 40, y)))
            ui.draw_text(surface, name, C.TEXT_SMALL, C.HIGHLIGHT, (box.left + 80, y - 10), "midleft")
            ui.draw_text(surface, desc, C.TEXT_TINY, C.WHITE, (box.left + 80, y + 12), "midleft")
            y += 92

    def _page_3(self, surface, box):
        y = box.top + 70
        for i, stage in enumerate(C.STAGES):
            boss = C.BOSSES[stage["boss"]]
            icon = self._icon(boss["name"], IMG["boss_" + stage["boss"]][0], (60, 100))
            surface.blit(icon, icon.get_rect(center=(box.left + 46, y)))
            ui.draw_text(surface, boss["name"], C.TEXT_SMALL, C.HIGHLIGHT, (box.left + 92, y - 18), "midleft")
            ui.draw_text(surface, f"STAGE {i + 1} - {stage['name']}", C.TEXT_TINY, C.GREY,
                         (box.left + 92, y + 4), "midleft")
            ui.draw_text(surface, boss["about"], C.TEXT_TINY, C.WHITE, (box.left + 92, y + 22), "midleft")
            y += 128

    def _icon(self, name, image, box=(50, 66)):
        """Scaled picture for a help page, made once."""
        icon = self.icons.get(name)
        if icon is None:
            icon = self.icons[name] = assets.fit_box(image, box)
        return icon


# ------------------------------------------------------------------ credits ---

class Credits(MenuScene):
    title = "CREDITS"
    LINES = [
        ("ORIGINAL GAME", "GRADE 10 CS PROJECT"),
        ("ENGINE", "PYGAME"),
        ("FONT", "KARMATIC ARCADE"),
        ("STAGE 1 MUSIC", "GUILE THEME - STREET FIGHTER II"),
    ]

    def __init__(self, app):
        super().__init__(app, [Button("BACK", self.back)], top=C.HEIGHT - 70)
        # Authors of the free assets, read from resources/CREDITS.md.
        self.assets = [ui.safe(entry)[:44] for entry in assets.asset_credits()][:8]

    def draw(self, surface):
        self.draw_background(surface)
        ui.draw_text(surface, self.title, C.TEXT_LARGE, C.WHITE, (C.WIDTH // 2, 90))
        y = 150
        for heading, text in self.LINES:
            ui.draw_text(surface, heading, C.TEXT_TINY, C.GREY, (C.WIDTH // 2, y))
            ui.draw_text(surface, text, C.TEXT_SMALL, C.WHITE, (C.WIDTH // 2, y + 20))
            y += 52
        ui.draw_text(surface, "FREE ART SOUND AND MUSIC" if self.assets else "PLACEHOLDER ART AND SOUND",
                     C.TEXT_TINY, C.GREY, (C.WIDTH // 2, y))
        y += 22
        for entry in self.assets or ["DRAWN AND SYNTHESIZED IN CODE"]:
            ui.draw_text(surface, entry, C.TEXT_TINY, C.WHITE, (C.WIDTH // 2, y))
            y += 18
        if self.assets:
            ui.draw_text(surface, "FULL LIST IN RESOURCES - CREDITS.MD", C.TEXT_TINY, C.DARK_GREY,
                         (C.WIDTH // 2, y + 8))
        self.menu.draw(surface)


# -------------------------------------------------------------------- pause ---

class PauseMenu(MenuScene):
    title = "PAUSED"

    def __init__(self, app, game):
        self.game = game
        items = [
            Button("RESUME", self.back, "BACK TO THE FIGHT - P OR ESC"),
            Button("RESTART", self.restart, "START THIS DIFFICULTY OVER"),
            Button("SETTINGS", lambda: app.push(SettingsMenu(app, overlay=True)), "SOUND AND DISPLAY"),
            Button("HOW TO PLAY", lambda: app.push(HowToPlay(app, overlay=True)), "CONTROLS AND POWER-UPS"),
            Button("MAIN MENU", self.to_menu, "ABANDON THIS RUN"),
        ]
        if not C.WEB:
            items.append(Button("QUIT GAME", self.quit_game, "CLOSE PLANE WAR"))
        super().__init__(app, items, top=250, spacing=42, overlay=True)

    def handle_event(self, event):
        if event.type == pygame.KEYDOWN and event.key == pygame.K_p:
            self.back()
        else:
            super().handle_event(event)

    def restart(self):
        g = self.game
        self.app.push(Confirm(self.app, "RESTART THIS RUN?", lambda: start_game(self.app, g.difficulty, g.start_stage)))

    def to_menu(self):
        self.app.push(Confirm(self.app, "ABANDON THIS RUN?", lambda: self.app.reset(MainMenu(self.app))))

    def quit_game(self):
        self.app.push(Confirm(self.app, "QUIT PLANE WAR?", self.app.quit))

    def draw(self, surface):
        super().draw(surface)
        g = self.game
        ui.draw_text(surface, f"{g.stage_label}  {C.STAGES[g.stage]['name']}", C.TEXT_TINY, C.GREY,
                     (C.WIDTH // 2, 185))
        ui.draw_text(surface, f"SCORE {g.score}", C.TEXT_SMALL, C.GREY, (C.WIDTH // 2, 205))


# ---------------------------------------------------------------- game over ---

LETTERS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-"
SLOT_X = [C.WIDTH // 2 + (i - 1) * 46 for i in range(3)]     # the three initials
SLOT_Y = 430
SAVE_BUTTON = pygame.Rect(0, 0, 150, 34)
SAVE_BUTTON.center = (C.WIDTH // 2, 512)


class GameOver(MenuScene):
    """Final score and stats, arcade-style initials for a high score, then retry or leave.

    Initials: type letters, or use Up/Down to change the selected letter and
    Left/Right to move. Backspace steps back. Enter (or the SAVE button) saves.
    The mouse can click a letter, its arrows, or SAVE; the wheel changes a letter.
    """

    def __init__(self, app, game):
        self.game = game
        self.entering = save.qualifies(app.scores, game.score)
        self.name = list("AAA")
        self.cursor = 0             # 0-2 = a letter, 3 = the SAVE button
        self.rank = -1
        items = [
            Button("RETRY", self.retry, "SAME DIFFICULTY - R ALSO WORKS"),
            Button("HIGH SCORES", lambda: app.push(HighScores(app, self.rank)), "SEE THE TABLE"),
            Button("MAIN MENU", lambda: app.reset(MainMenu(app)), "BACK TO THE TITLE SCREEN"),
        ]
        super().__init__(app, items, top=470, spacing=42, overlay=True)
        assets.play("game_over")

    def retry(self):
        start_game(self.app, self.game.difficulty, self.game.start_stage)

    # -- initials --
    def _cycle(self, slot, step):
        letter = LETTERS.index(self.name[slot])
        self.name[slot] = LETTERS[(letter + step) % len(LETTERS)]
        self.cursor = slot
        assets.play("menu_move")

    @staticmethod
    def _slot_rects(i):
        """(letter, up arrow, down arrow) click areas for initial i."""
        x = SLOT_X[i]
        return (pygame.Rect(x - 20, SLOT_Y - 20, 40, 40),
                pygame.Rect(x - 16, SLOT_Y - 46, 32, 24),
                pygame.Rect(x - 16, SLOT_Y + 22, 32, 24))

    def handle_event(self, event):
        if not self.entering:
            if event.type == pygame.KEYDOWN and event.key == pygame.K_r:
                self.retry()
            elif not (event.type == pygame.KEYDOWN and event.key in ui.BACK):
                self.menu.handle_event(event)
            return
        if event.type == pygame.KEYDOWN:
            self._key(event.key)
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if SAVE_BUTTON.collidepoint(event.pos):
                self.submit()
                return
            for i in range(3):
                letter, up, down = self._slot_rects(i)
                if up.collidepoint(event.pos):
                    self._cycle(i, 1)
                elif down.collidepoint(event.pos):
                    self._cycle(i, -1)
                elif letter.collidepoint(event.pos):
                    self.cursor = i
        elif event.type == pygame.MOUSEWHEEL and event.y != 0 and self.cursor < 3:
            self._cycle(self.cursor, 1 if event.y > 0 else -1)

    def _key(self, key):
        if key in ui.CONFIRM:
            self.submit()
        elif key == pygame.K_BACKSPACE:
            self.cursor = max(0, self.cursor - 1)     # the next letter typed replaces this one
        elif key == pygame.K_LEFT:
            self.cursor = max(0, self.cursor - 1)
        elif key == pygame.K_RIGHT:
            self.cursor = min(3, self.cursor + 1)
        elif key in (pygame.K_UP, pygame.K_DOWN):
            if self.cursor < 3:
                self._cycle(self.cursor, 1 if key == pygame.K_UP else -1)
        else:
            char = pygame.key.name(key).upper()
            if len(char) == 1 and char in LETTERS and self.cursor < 3:
                self.name[self.cursor] = char
                self.cursor += 1                      # after the third letter: SAVE
                assets.play("menu_move")

    def submit(self):
        g = self.game
        self.rank = save.insert(self.app.scores, "".join(self.name), g.score, g.wave, g.difficulty)
        self.app.save()
        self.entering = False
        assets.play("menu_select")

    # -- drawing --
    def draw(self, surface):
        ui.dim(surface, 175)
        g = self.game
        ui.draw_text(surface, "GAME OVER", C.TEXT_TITLE, C.RED, (C.WIDTH // 2, 110))
        ui.draw_text(surface, f"SCORE {g.score}", C.TEXT_MEDIUM, C.WHITE, (C.WIDTH // 2, 170))
        best = self.app.scores[0]["score"] if self.app.scores else 0
        ui.draw_text(surface, f"BEST {max(best, g.score)}", C.TEXT_SMALL, C.GREY, (C.WIDTH // 2, 198))
        minutes, seconds = divmod(int(g.time_alive), 60)
        stats = (("REACHED", f"{g.stage_label} WAVE {g.wave}"), ("KILLS", g.kills), ("RINGS", g.rings_collected),
                 ("BEST MULTIPLIER", f"X{g.best_multiplier:.1f}"), ("ACCURACY", f"{g.accuracy} PCT"),
                 ("TIME", f"{minutes}M {seconds}S"))
        y = 232
        for label, value in stats:
            ui.draw_text(surface, label, C.TEXT_TINY, C.GREY, (110, y), "midleft")
            ui.draw_text(surface, str(value), C.TEXT_TINY, C.WHITE, (340, y), "midright")
            y += 19
        if not self.entering:
            self.menu.draw(surface)
            self.draw_hint(surface)
            return
        ui.draw_text(surface, "NEW HIGH SCORE", C.TEXT_MEDIUM, C.HIGHLIGHT, (C.WIDTH // 2, 365))
        blink = int(self.time * 3) % 2 == 0
        for i, ch in enumerate(self.name):
            selected = i == self.cursor
            color = C.HIGHLIGHT if selected else C.WHITE
            ui.draw_text(surface, ch, C.TEXT_LARGE, color, (SLOT_X[i], SLOT_Y))
            arrow_color = C.HIGHLIGHT if selected and blink else C.DARK_GREY
            ui.arrow(surface, arrow_color, (SLOT_X[i], SLOT_Y - 34), -2, 6)
            ui.arrow(surface, arrow_color, (SLOT_X[i], SLOT_Y + 34), 2, 6)
        on_save = self.cursor == 3
        ui.panel(surface, SAVE_BUTTON, 200, C.HIGHLIGHT if on_save else C.GREY)
        ui.draw_text(surface, "SAVE", C.TEXT_SMALL, C.HIGHLIGHT if on_save else C.WHITE, SAVE_BUTTON.center)
        ui.draw_text(surface, "TYPE YOUR INITIALS OR USE THE ARROW KEYS", C.TEXT_TINY, C.GREY, (C.WIDTH // 2, 556))
        ui.draw_text(surface, "BACKSPACE FIXES A LETTER - ENTER SAVES", C.TEXT_TINY, C.GREY, (C.WIDTH // 2, 574))
