"""Builds the game for handing out: `python tools/release.py`.

Writes `target/dist/Tanks-v<version>-windows.zip` and the same as a folder. The sounds are inside
the program (feature `sealed`), because their licence forbids handing them out as files.
"""

import pathlib
import shutil
import subprocess
import tomllib
import zipfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
# Not needed for playing.
LEAVE = {".ogg"}
SHEETS = {"contact-sheet.png", "armour-sheet.png"}

README = """TANKS v{version}

Extract the whole folder first, then run tanks.exe.

Play with bots:  choose a tank along the bottom and press Battle.
Play on a LAN:   one player opens Play, presses Host a game and allows the
                 game in the Windows firewall (UDP port 27020). The others
                 type the address shown there and press Join.
All players need this same version.

W A S D drive    mouse aim    left button fire    Space machine guns
Shift sight      1 2 3 shell  R reload  Tab names           Esc menu
Win by destroying the enemy team or by standing in its base.

Credits are in the CREDITS.md files under assets.
"""


def main():
    version = tomllib.loads((ROOT / "Cargo.toml").read_text("utf8"))["package"]["version"]
    # With the C runtime inside, it needs no other DLL files.
    static = 'target.x86_64-pc-windows-msvc.rustflags=["-Ctarget-feature=+crt-static"]'
    subprocess.run(
        ["cargo", "build", "--release", "--no-default-features", "--features", "sealed"]
        + ["--config", static, "--target", "x86_64-pc-windows-msvc"],
        cwd=ROOT,
        check=True,
    )
    dist = ROOT / "target/dist"
    folder = dist / "Tanks"
    if folder.exists():
        shutil.rmtree(folder)
    folder.mkdir(parents=True)
    shutil.copy(ROOT / "target/x86_64-pc-windows-msvc/release/tanks.exe", folder)
    shutil.copy(ROOT / "LICENSE", folder / "LICENSE.txt")
    (folder / "README.txt").write_text(README.format(version=version), "utf8")
    for file in (ROOT / "assets").rglob("*"):
        if file.is_file() and file.suffix not in LEAVE and file.name not in SHEETS:
            to = folder / file.relative_to(ROOT)
            to.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(file, to)
    pack = dist / f"Tanks-v{version}-windows.zip"
    with zipfile.ZipFile(pack, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for file in sorted(folder.rglob("*")):
            if file.is_file():
                z.write(file, file.relative_to(dist))
    print(f"{pack} ({pack.stat().st_size / 1e6:.0f} MB)")


if __name__ == "__main__":
    main()
