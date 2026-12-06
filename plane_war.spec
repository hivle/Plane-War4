# PyInstaller recipe for a double-clickable Plane War app on Windows, macOS and Linux.
# Build with:  pyinstaller plane_war.spec --noconfirm     (output goes in dist/)
# Needs: pip install pyinstaller pygame
import sys

a = Analysis(
    ['main.py'],
    datas=[('resources', 'resources')],  # images, sounds, music and font
)
pyz = PYZ(a.pure)

if sys.platform == 'darwin':
    # macOS: a normal PlaneWar.app bundle
    exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name='PlaneWar', console=False)
    coll = COLLECT(exe, a.binaries, a.datas, name='PlaneWar')
    app = BUNDLE(coll, name='PlaneWar.app', bundle_identifier='io.github.hivle.planewar')
else:
    # Windows / Linux: one self-contained file (PlaneWar.exe / PlaneWar)
    exe = EXE(pyz, a.scripts, a.binaries, a.datas, [], name='PlaneWar',
              console=False, upx=False)
