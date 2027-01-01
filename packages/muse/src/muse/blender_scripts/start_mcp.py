"""Run in a Blender with a window: blender --online-mode --python start_mcp.py.

Turns the Blender Lab MCP add-on on for this session and starts its server. The person's preferences
are not saved by this script.
"""

import socket

import addon_utils
import bpy

bpy.context.preferences.use_preferences_save = False
addon_utils.enable("bl_ext.user_default.mcp", default_set=True, persistent=True)


def _start() -> None:
    with socket.socket() as s:
        s.settimeout(0.5)
        if s.connect_ex(("127.0.0.1", 9876)) == 0:
            return
    bpy.ops.blmcp.server_start()


bpy.app.timers.register(_start, first_interval=3.0)
