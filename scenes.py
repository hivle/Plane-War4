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
    overlay = False     # True: the scene underneath stays visible (pause, dialogs)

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
            Button("QUIT", app.quit, "LEAVE THE GAME"),
        ]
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
    "easy": "FEWER HITS NEEDED - LESS DAMAGE - MORE DROPS",
    "normal": "THE INTENDED CHALLENGE",
    "hard": "TOUGHER FASTER ENEMIES - SCORE X1.5",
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
        from game import GameScene      # imported here to avoid a circular import
        self.app.settings["difficulty"] = difficulty
        self.app.reset(GameScene(self.app, difficulty))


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
            Toggle("FULLSCREEN", lambda: s["fullscreen"], lambda v: app.toggle_fullscreen(), "ALSO F11 ANY TIME"),
            Choice("DIFFICULTY", [(n, n.upper()) for n in C.DIFFICULTIES], lambda: s["difficulty"],
                   setter("difficulty"), "DEFAULT CHOICE ON THE PLAY SCREEN"),
            Button("RESET SCORES", self.confirm_reset, "ERASE THE HIGH SCORE TABLE"),
            Button("BACK", self.back, "SAVE AND RETURN"),
        ]
        super().__init__(app, items, top=215, spacing=40, size=C.TEXT_SMALL, width=340, overlay=overlay)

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
    """Three pages: controls, power-ups and enemies. Left/Right turns pages."""
    PAGES = ("CONTROLS", "POWER-UPS", "ENEMIES")

    def __init__(self, app, overlay=False):
        super().__init__(app, [Button("BACK", self.back)], top=C.HEIGHT - 70, overlay=overlay)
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
        self._rows(surface, box, [
            ("WASD", "FLY"), ("ARROWS", "ALSO FLY"), ("SHIFT", "BOOST - USES ENERGY"),
            ("X OR B", "DROP A BOMB"), ("P OR ESC", "PAUSE"), ("F11", "FULLSCREEN"),
            ("FIRE", "AUTOMATIC"), ("ENERGY", "REFILLS WHEN SHIFT IS UP"),
            ("COMBO", "QUICK KILLS RAISE THE MULTIPLIER"), ("BOSS", "EVERY 5TH WAVE"),
        ])

    def _page_1(self, surface, box):
        from sprites import POWERUPS
        y = box.top + 34
        for kind, (letter, color, name, desc, _) in POWERUPS.items():
            icon = IMG["powerup_" + kind]
            surface.blit(icon, icon.get_rect(center=(box.left + 34, y)))
            ui.draw_text(surface, name, C.TEXT_SMALL, color, (box.left + 62, y), "midleft")
            ui.draw_text(surface, desc, C.TEXT_TINY, C.WHITE, (box.right - 16, y), "midright")
            y += 52

    def _page_2(self, surface, box):
        rows = [
            (IMG["fighter"], "FIGHTER", "DIVES AT YOU - LATER WAVES SHOOT"),
            (IMG["drone"][0], "DRONE", "WEAVES IN FORMATIONS"),
            (IMG["gunship"][0], "GUNSHIP", "HOVERS AND FIRES ROCKETS"),
            (IMG["boss"][0], "DREADNOUGHT", "BOSS - THREE ATTACK PHASES"),
        ]
        y = box.top + 60
        for image, name, desc in rows:
            icon = self.icons.get(name)
            if icon is None:
                icon = self.icons[name] = assets.fit_box(image, (50, 70))
            surface.blit(icon, icon.get_rect(center=(box.left + 40, y)))
            ui.draw_text(surface, name, C.TEXT_SMALL, C.HIGHLIGHT, (box.left + 80, y - 10), "midleft")
            ui.draw_text(surface, desc, C.TEXT_TINY, C.WHITE, (box.left + 80, y + 12), "midleft")
            y += 95


# ------------------------------------------------------------------ credits ---

class Credits(MenuScene):
    title = "CREDITS"
    LINES = [
        ("ORIGINAL GAME", "GRADE 10 CS PROJECT"),
        ("ENGINE", "PYGAME"),
        ("MUSIC", "GUILE THEME - STREET FIGHTER II"),
        ("FONT", "KARMATIC ARCADE"),
        ("PLACEHOLDER ART", "DRAWN IN CODE"),
        ("SOUND EFFECTS", "SYNTHESIZED IN CODE"),
    ]

    def __init__(self, app):
        super().__init__(app, [Button("BACK", self.back)], top=C.HEIGHT - 90)

    def draw(self, surface):
        self.draw_background(surface)
        ui.draw_text(surface, self.title, C.TEXT_LARGE, C.WHITE, (C.WIDTH // 2, 120))
        y = 200
        for heading, text in self.LINES:
            ui.draw_text(surface, heading, C.TEXT_TINY, C.GREY, (C.WIDTH // 2, y))
            ui.draw_text(surface, text, C.TEXT_SMALL, C.WHITE, (C.WIDTH // 2, y + 20))
            y += 62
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
            Button("QUIT GAME", app.quit, "CLOSE PLANE WAR"),
        ]
        super().__init__(app, items, top=250, spacing=42, overlay=True)

    def handle_event(self, event):
        if event.type == pygame.KEYDOWN and event.key == pygame.K_p:
            self.back()
        else:
            super().handle_event(event)

    def restart(self):
        from game import GameScene
        self.app.reset(GameScene(self.app, self.game.difficulty))

    def to_menu(self):
        self.app.push(Confirm(self.app, "ABANDON THIS RUN?", lambda: self.app.reset(MainMenu(self.app))))

    def draw(self, surface):
        super().draw(surface)
        ui.draw_text(surface, f"SCORE {self.game.score}    WAVE {self.game.wave}", C.TEXT_SMALL, C.GREY,
                     (C.WIDTH // 2, 195))


# ---------------------------------------------------------------- game over ---

LETTERS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-"


class GameOver(MenuScene):
    """Final score, arcade-style initials for a high score, then retry or leave."""

    def __init__(self, app, game):
        self.game = game
        self.entering = save.qualifies(app.scores, game.score)
        self.name = list("AAA")
        self.cursor = 0
        self.rank = -1
        items = [
            Button("RETRY", self.retry, "SAME DIFFICULTY - R ALSO WORKS"),
            Button("HIGH SCORES", lambda: app.push(HighScores(app, self.rank)), "SEE THE TABLE"),
            Button("MAIN MENU", lambda: app.reset(MainMenu(app)), "BACK TO THE TITLE SCREEN"),
        ]
        super().__init__(app, items, top=470, spacing=42, overlay=True)
        assets.play("game_over")

    def retry(self):
        from game import GameScene
        self.app.reset(GameScene(self.app, self.game.difficulty))

    def handle_event(self, event):
        if not self.entering:
            if event.type == pygame.KEYDOWN and event.key == pygame.K_r:
                self.retry()
            elif not (event.type == pygame.KEYDOWN and event.key in ui.BACK):
                self.menu.handle_event(event)
            return
        if event.type != pygame.KEYDOWN:
            return
        key = event.key
        letter = LETTERS.index(self.name[self.cursor])
        if key in (pygame.K_UP, pygame.K_DOWN):
            step = 1 if key == pygame.K_UP else -1
            self.name[self.cursor] = LETTERS[(letter + step) % len(LETTERS)]
            assets.play("menu_move")
        elif key == pygame.K_LEFT:
            self.cursor = max(0, self.cursor - 1)
        elif key == pygame.K_RIGHT:
            self.cursor = min(2, self.cursor + 1)
        elif key == pygame.K_BACKSPACE:
            self.cursor = max(0, self.cursor - 1)
        elif key in ui.CONFIRM:
            self.submit()
        else:
            char = pygame.key.name(key).upper()
            if len(char) == 1 and char in LETTERS:
                self.name[self.cursor] = char
                assets.play("menu_move")
                if self.cursor < 2:
                    self.cursor += 1

    def submit(self):
        g = self.game
        self.rank = save.insert(self.app.scores, "".join(self.name), g.score, g.wave, g.difficulty)
        self.app.save()
        self.entering = False
        assets.play("menu_select")

    def draw(self, surface):
        ui.dim(surface, 175)
        g = self.game
        ui.draw_text(surface, "GAME OVER", C.TEXT_TITLE, C.RED, (C.WIDTH // 2, 120))
        ui.draw_text(surface, f"SCORE {g.score}", C.TEXT_MEDIUM, C.WHITE, (C.WIDTH // 2, 185))
        best = self.app.scores[0]["score"] if self.app.scores else 0
        ui.draw_text(surface, f"BEST {max(best, g.score)}", C.TEXT_SMALL, C.GREY, (C.WIDTH // 2, 215))
        stats = (("WAVE", g.wave), ("KILLS", g.kills), ("BEST COMBO", g.best_combo),
                 ("ACCURACY", f"{g.accuracy} PCT"), ("TIME", f"{int(g.time_alive) // 60}M {int(g.time_alive) % 60}S"))
        y = 255
        for label, value in stats:
            ui.draw_text(surface, label, C.TEXT_TINY, C.GREY, (110, y), "midleft")
            ui.draw_text(surface, str(value), C.TEXT_TINY, C.WHITE, (340, y), "midright")
            y += 20
        if self.entering:
            ui.draw_text(surface, "NEW HIGH SCORE", C.TEXT_MEDIUM, C.HIGHLIGHT, (C.WIDTH // 2, 380))
            for i, ch in enumerate(self.name):
                x = C.WIDTH // 2 + (i - 1) * 46
                color = C.HIGHLIGHT if i == self.cursor else C.WHITE
                ui.draw_text(surface, ch, C.TEXT_LARGE, color, (x, 430))
                if i == self.cursor and int(self.time * 3) % 2 == 0:
                    ui.arrow(surface, color, (x, 405), -2, 6)
                    ui.arrow(surface, color, (x, 457), 2, 6)
            ui.draw_text(surface, "TYPE OR UP DOWN - ENTER TO SAVE", C.TEXT_TINY, C.GREY, (C.WIDTH // 2, 490))
        else:
            self.menu.draw(surface)
            self.draw_hint(surface)
