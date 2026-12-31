"""The programs media and 3D work needs."""

from hephaestus.components import system

TOOLS = {
    "blender": (1100, "Blender", "processes, rigs and renders every model", "https://www.blender.org/download/", "GPL"),
    "ffmpeg": (1102, "FFmpeg", "converts and measures audio", "https://ffmpeg.org/download.html", "LGPL or GPL"),
}
ROWS = system.rows(TOOLS)
