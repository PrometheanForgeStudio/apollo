"""Game engines and their build tools."""

from hephaestus.components import system

TOOLS = {
    "godot": (1101, "Godot", "checks that a model imports in the game engine", "https://godotengine.org/download/", "MIT"),
    "go": (1107, "Go", "tests and builds Ebitengine games", "https://go.dev/dl/", "BSD-3-Clause"),
    "cargo": (1108, "Rust (Cargo)", "tests and builds Bevy games", "https://rustup.rs", "Apache-2.0 or MIT"),
    "love": (1109, "LÖVE", "tests LÖVE games", "https://love2d.org", "zlib"),
    "rojo": (1110, "Rojo", "builds Roblox place files", "https://rojo.space/docs/v7/getting-started/installation/", "MPL-2.0"),
    "bob": (1111, "Defold's bob.jar", "builds Defold games (set APOLLO_BOB to the file)", "https://defold.com/manuals/bob/", "Defold License"),
    "java": (1112, "Java", "runs Defold's bob.jar", "https://adoptium.net", "GPL-2.0 with Classpath Exception"),
}
ROWS = system.rows(TOOLS)
