"""Plane War - entry point.  Run with:  python main.py

The game is a stack of scenes (menus, the game itself, overlays like pause).
Only the top scene gets input and updates; overlay scenes are drawn on top of
the scene underneath them.
"""
import asyncio

import pygame

import assets
import save
from config import WIDTH, HEIGHT, FPS, MAX_DT, TITLE, WHITE, TEXT_TINY, CLICK_GUARD_MS, WEB
import ui


class App:
    def __init__(self):
        pygame.mixer.pre_init(44100, -16, 2, 512)   # small buffer = snappy sound effects
        pygame.init()
        if pygame.mixer.get_init():                 # no audio device -> play silently
            pygame.mixer.set_num_channels(16)
        self.settings, self.scores = save.load()
        # SCALED lets fullscreen (and big monitors) enlarge the 450x700 game crisply.
        # In a browser the web page sizes the game instead.
        if WEB:
            self.settings["fullscreen"] = False
            flags = 0
        else:
            flags = pygame.SCALED | (pygame.FULLSCREEN if self.settings["fullscreen"] else 0)
        try:
            self.screen = pygame.display.set_mode((WIDTH, HEIGHT), flags)
        except pygame.error:
            self.settings["fullscreen"] = False
            self.screen = pygame.display.set_mode((WIDTH, HEIGHT))
        pygame.display.set_caption(TITLE)
        # Turn off OS text input / IME (e.g. Chinese input methods) so WASD and the
        # arrow keys reach the game instead of an input-method composition window.
        pygame.key.stop_text_input()

        assets.load_all()
        assets.load_sounds(self.settings["sfx_volume"])
        if assets.MISSING:
            print("[assets] using placeholders for:", ", ".join(assets.MISSING))
        self.clock = pygame.time.Clock()
        self.scenes = []
        self.running = True
        self.click_guard = 0    # ignore mouse clicks until this time (ms)

        from scenes import MainMenu   # imported here: scenes need assets loaded first
        import live
        self.live = live
        if not live.resume(self):     # web only: carry on a run from another tab
            self.push(MainMenu(self))

    # -- scene stack --
    @property
    def top(self):
        return self.scenes[-1] if self.scenes else None

    def guard_clicks(self):
        """After a screen change, ignore clicks briefly so the second click of a
        double-click can't land on whatever is under the cursor on the new screen."""
        self.click_guard = pygame.time.get_ticks() + CLICK_GUARD_MS

    def push(self, scene):
        self.scenes.append(scene)
        self.guard_clicks()
        scene.enter()

    def pop(self):
        if self.scenes:
            self.scenes.pop()
        self.guard_clicks()
        if self.top:
            self.top.resume()

    def switch(self, scene):
        """Replace the top scene."""
        if self.scenes:
            self.scenes.pop()
        self.push(scene)

    def reset(self, scene):
        """Clear every scene (e.g. back to the main menu) and start fresh."""
        self.scenes.clear()
        self.push(scene)

    def quit(self):
        self.running = False

    # -- settings --
    def apply_audio(self):
        assets.set_sfx_volume(self.settings["sfx_volume"])
        assets.set_music(self.settings["music_volume"], self.settings["music_on"])

    def play_music(self, track):
        assets.play_music(track, self.settings["music_volume"], self.settings["music_on"])

    def toggle_fullscreen(self):
        if WEB:
            return  # the web page has its own fullscreen button
        try:
            pygame.display.toggle_fullscreen()
        except pygame.error:
            return  # not supported on this system; leave the setting unchanged
        self.settings["fullscreen"] = not self.settings["fullscreen"]

    def save(self):
        save.save(self.settings, self.scores)

    # -- main loop --
    def handle_global(self, event):
        """Events that mean the same thing in every scene. Returns True if used."""
        if event.type == pygame.QUIT:
            self.running = False
        elif event.type == pygame.MOUSEBUTTONDOWN and pygame.time.get_ticks() < self.click_guard:
            pass    # swallowed: see guard_clicks()
        elif event.type in (pygame.WINDOWFOCUSGAINED, pygame.TEXTEDITING, pygame.TEXTINPUT):
            # SDL can switch text input back on when the window regains focus.
            pygame.key.stop_text_input()
            if event.type == pygame.WINDOWFOCUSGAINED:
                self.guard_clicks()     # the click that refocuses the window isn't for us
        elif event.type == pygame.WINDOWFOCUSLOST:
            if self.top:
                self.top.focus_lost()
        elif event.type == pygame.KEYDOWN and event.key == pygame.K_F11:
            self.toggle_fullscreen()
        else:
            return False
        return True

    def draw(self):
        # Walk down from the top: an overlay shows the scene beneath it. A full-screen
        # overlay (settings or help opened from pause) hides other overlays under it,
        # so the pause menu doesn't show through.
        visible = [self.top]
        for scene in reversed(self.scenes[:-1]):
            above = visible[-1]
            if not above.overlay:
                break
            if above.hides_overlays and scene.overlay:
                continue
            visible.append(scene)
        for scene in reversed(visible):
            scene.draw(self.screen)
        if self.settings["show_fps"]:
            ui.draw_text(self.screen, f"FPS {self.clock.get_fps():.0f}", TEXT_TINY, WHITE,
                         (WIDTH // 2, HEIGHT - 4), "midbottom")

    def frame(self, dt):
        """One step of the game: input, update the top scene, draw everything."""
        for event in pygame.event.get():
            if not self.handle_global(event) and self.top:
                self.top.handle_event(event)
        if not self.top:
            self.running = False
            return
        self.top.update(dt)
        self.live.autosave(self, dt)
        self.draw()
        pygame.display.flip()

    async def run(self):
        """The game loop. It's async so the web version can hand control back to
        the browser every frame (await asyncio.sleep(0)); on the desktop that
        costs nothing."""
        while self.running:
            self.frame(min(self.clock.tick(FPS) / 1000, MAX_DT))
            await asyncio.sleep(0)
        self.save()
        if not WEB:
            pygame.quit()


async def main():
    await App().run()


if __name__ == "__main__":
    asyncio.run(main())
