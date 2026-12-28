"""A stand-in for Godot, so games run, test and export without the engine or a screen.

The same idea as the one in apps/server/tests/test_play.py. What it does is read from the
game's own files, so a test steers it by what it commits:

    tests/checks.txt   what the game's tests print (APOLLO-CHECK lines)
    broken             the exported build prints an error
"""

import os
import plistlib
import shutil
import struct
import sys
import time
import zlib


def png(width: int = 320, height: int = 180) -> bytes:
    """A real picture, so the page can draw it and take a click on it."""

    def part(kind: bytes, data: bytes) -> bytes:
        crc = zlib.crc32(kind + data)
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", crc)

    row = b"\0" + bytes((40, 90, 140)) * width
    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + part(b"IHDR", header)
        + part(b"IDAT", zlib.compress(row * height))
        + part(b"IEND", b"")
    )


def picture(path: str) -> None:
    with open(path, "wb") as file:
        file.write(png())


def main(args: list[str]) -> int:
    if "--version" in args:
        print("4.7.stable")
        return 0
    # With no arguments it is the program of an exported build.
    folder = args[args.index("--path") + 1] if "--path" in args else "build"
    if not args:
        print("playing the build", flush=True)
        if os.path.exists(__file__ + ".broken"):
            print("ERROR: the build is broken", flush=True)
        picture(os.environ["APOLLO_FIRST_SHOT"])
    if "--import" in args:
        print("imported")
        return 0
    if "--export-release" in args:
        name, target = args[args.index("--export-release") + 1 :][:2]
        # The export is this program again, so the build can be played.
        program = target
        if target.endswith(".app"):
            program = os.path.join(target, "Contents", "MacOS", "game")
            os.makedirs(os.path.dirname(program), exist_ok=True)
            with open(os.path.join(target, "Contents", "Info.plist"), "wb") as file:
                plistlib.dump({"CFBundleExecutable": "game"}, file)
        shutil.copy(__file__, program)
        if os.path.exists(os.path.join(folder, "broken")):
            open(program + ".broken", "w").close()
        print(f"exported {name}")
        return 0
    if args and args[-1].endswith("script.gd"):
        print("scripted")
        return 0
    if "res://tests/simulate.gd" in args:
        print("runs " + os.environ.get("APOLLO_SIM_RUNS", ""))
        return 0
    if "res://tests/run_tests.gd" in args:
        said = os.path.join(folder, "tests", "checks.txt")
        if os.path.exists(said):
            with open(said, encoding="utf-8") as file:
                print(file.read())
        print("tests finished")
        return 0

    # A normal run has a script too (Apollo's capture), but it isn't headless.
    if "--headless" in args and ("-s" in args or "--script" in args):
        # Such as the engine check of an asset: only Godot can say, so don't pretend.
        print("ERROR: the stand-in can't run this script")
        return 1

    print("running " + folder, flush=True)
    request = os.environ.get("APOLLO_SHOT_REQUEST", "")
    inputs = os.environ.get("APOLLO_INPUT_REQUEST", "")
    stop = time.monotonic() + 120
    while time.monotonic() < stop:
        if inputs and os.path.exists(inputs):
            with open(inputs, encoding="utf-8") as file:
                print("input " + file.read(), flush=True)
            os.remove(inputs)
        if request and os.path.exists(request):
            with open(request, encoding="utf-8") as file:
                target = file.read()
            os.remove(request)
            with open(target + ".json", "w", encoding="utf-8") as file:
                file.write('{"fps": 60, "sounds": []}')
            picture(target)
        time.sleep(0.05)
    return 0


sys.exit(main(sys.argv[1:]))
