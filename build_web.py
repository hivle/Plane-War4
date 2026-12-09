#!/usr/bin/env python3
"""Build the web version of Plane War with pygbag (pygame running in the browser).

    pip install pygbag
    python build_web.py           # build into build_web/site
    python build_web.py --serve   # build, then play it at http://localhost:8000

build_web/site is a complete website: upload it anywhere that hosts static
files (GitHub Pages does this automatically, see .github/workflows/web.yml).
build_web/web.zip is the same thing packed for itch.io.
"""
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
BUILD = os.path.join(HERE, 'build_web')


def version() -> str:
    """Short id of this build (the git commit), used in the game file's name.
    pygbag names the game package after its folder (plane_war_<version>.apk),
    so every update gets a new file name and browsers can't keep running a
    cached old copy after the site changes."""
    sha = os.environ.get('GITHUB_SHA')
    if not sha:
        try:
            sha = subprocess.run(['git', 'rev-parse', 'HEAD'], cwd=HERE, capture_output=True,
                                 text=True, check=True).stdout.strip()
        except (OSError, subprocess.CalledProcessError):
            import time
            sha = str(int(time.time()))
    return sha[:7]


OUT = os.path.join(BUILD, f'plane_war_{version()}')
# pygbag starts the game from main.py
CODE = ['main.py', 'assets.py', 'config.py', 'game.py', 'live.py', 'save.py', 'scenes.py', 'sprites.py', 'ui.py']
# Left out of the web version: browsers can't play .mp3 through pygame, and
# the Street Fighter track isn't ours to publish. Stage 1 uses stage2.ogg there.
SKIP = shutil.ignore_patterns('*.mp3', 'ASSETS.md')


def stage():
    """Copy just what the game needs into a clean folder for pygbag."""
    shutil.rmtree(BUILD, ignore_errors=True)
    os.makedirs(OUT)
    for name in CODE:
        shutil.copy(os.path.join(HERE, name), OUT)
    shutil.copytree(os.path.join(HERE, 'resources'), os.path.join(OUT, 'resources'), ignore=SKIP)


def build(serve: bool = False):
    stage()
    cmd = [sys.executable, '-m', 'pygbag',
           '--title', 'Plane War',
           '--width', '450', '--height', '700',
           '--no_opt',           # keep the images and sounds exactly as they are
           '--archive']          # also make build/web.zip for itch.io
    if not serve:
        cmd.append('--build')
    subprocess.run(cmd + [OUT], check=True)
    # Copy the results to fixed places, whatever this build's version is
    shutil.copytree(os.path.join(OUT, 'build', 'web'), os.path.join(BUILD, 'site'))
    shutil.copy(os.path.join(OUT, 'build', 'web.zip'), os.path.join(BUILD, 'web.zip'))
    print(f"\nWeb version: {os.path.join(BUILD, 'site')}")


if __name__ == '__main__':
    build(serve='--serve' in sys.argv)
