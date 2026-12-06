"""Settings and high scores, saved as JSON in save_data.json next to the game
(the downloadable app keeps it in a .plane-war folder in your home folder).

In a web browser files vanish when the tab closes, so there the same JSON is
kept in the browser's localStorage instead.
"""
import json
import os
import sys

import config
from assets import BASE_DIR

if getattr(sys, "frozen", False):
    # The downloadable app unpacks itself into a temporary folder each time it
    # runs, so its save goes in the user's home folder instead.
    SAVE_DIR = os.path.join(os.path.expanduser("~"), ".plane-war")
else:
    SAVE_DIR = BASE_DIR
SAVE_PATH = os.path.join(SAVE_DIR, "save_data.json")
STORAGE_KEY = "plane-war-save"
MAX_SCORES = 10


def _storage():
    """The browser's localStorage, or None outside a browser."""
    if not config.WEB:
        return None
    try:
        import platform as browser  # pygbag's bridge to JavaScript
        return browser.window.localStorage
    except Exception:
        return None

DEFAULT_SETTINGS = {
    "music_on": True,
    "music_volume": 0.3,
    "sfx_volume": 0.5,
    "screen_shake": True,
    "show_fps": False,
    "fullscreen": False,
    "difficulty": "normal",
    "unlocked_stage": 1,        # highest stage you can start from (beat a boss to unlock the next)
}


def _clean_settings(raw):
    """Keep only known keys whose values have the right type; clamp volumes."""
    settings = dict(DEFAULT_SETTINGS)
    if isinstance(raw, dict):
        for key, default in DEFAULT_SETTINGS.items():
            value = raw.get(key, default)
            if isinstance(default, bool):
                ok = isinstance(value, bool)
            elif isinstance(default, float):
                ok = isinstance(value, (int, float)) and not isinstance(value, bool)
            else:
                ok = isinstance(value, type(default))
            if ok:
                settings[key] = value
    for key in ("music_volume", "sfx_volume"):
        settings[key] = round(min(1.0, max(0.0, float(settings[key]))), 2)
    if settings["difficulty"] not in config.DIFFICULTIES:
        settings["difficulty"] = "normal"
    settings["unlocked_stage"] = min(len(config.STAGES), max(1, settings["unlocked_stage"]))
    return settings


def _clean_scores(raw):
    scores = []
    if isinstance(raw, list):
        for entry in raw:
            if not isinstance(entry, dict):
                continue
            name, score = entry.get("name"), entry.get("score")
            if isinstance(name, str) and isinstance(score, int) and not isinstance(score, bool):
                scores.append({
                    "name": name[:3].upper() or "???",
                    "score": max(0, score),
                    "wave": entry.get("wave", 1) if isinstance(entry.get("wave"), int) else 1,
                    "difficulty": entry.get("difficulty", "normal") if isinstance(entry.get("difficulty"), str) else "normal",
                })
    scores.sort(key=lambda e: e["score"], reverse=True)
    return scores[:MAX_SCORES]


def load():
    """Return (settings, high_scores). A missing or corrupt file gives the defaults."""
    store = _storage()
    try:
        if store is not None:
            data = json.loads(str(store.getItem(STORAGE_KEY) or "{}"))
        else:
            with open(SAVE_PATH, encoding="utf-8") as f:
                data = json.load(f)
    except Exception:
        data = {}
    if not isinstance(data, dict):
        data = {}
    return _clean_settings(data.get("settings")), _clean_scores(data.get("high_scores"))


def save(settings, scores):
    """Write atomically (temp file + rename) so a crash can't corrupt the save."""
    store = _storage()
    if store is not None:
        try:
            store.setItem(STORAGE_KEY, json.dumps({"settings": settings, "high_scores": scores}))
        except Exception:
            pass  # storage blocked or full: the game still works
        return
    tmp = SAVE_PATH + ".tmp"
    try:
        os.makedirs(SAVE_DIR, exist_ok=True)
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump({"settings": settings, "high_scores": scores}, f, indent=2)
        os.replace(tmp, SAVE_PATH)
    except OSError:
        pass  # read-only folder: the game still works, it just can't remember


def qualifies(scores, score):
    """True if this score earns a place on the high-score table."""
    return score > 0 and (len(scores) < MAX_SCORES or score > scores[-1]["score"])


def insert(scores, name, score, wave, difficulty):
    """Add an entry, keep the table sorted and trimmed; returns the entry's rank (0-based)."""
    entry = {"name": name[:3].upper() or "???", "score": score, "wave": wave, "difficulty": difficulty}
    scores.append(entry)
    scores.sort(key=lambda e: e["score"], reverse=True)
    del scores[MAX_SCORES:]
    return scores.index(entry) if entry in scores else -1
