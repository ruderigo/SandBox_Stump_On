# What's frozen into a Stump image: MicroPython's own ESP32 modules and
# asyncio, then the Stump staged by image/stage.py (the folder in
# STUMP_FROZEN). Not the rest of the networking bundle, mqtt and the
# generic image: the Stump doesn't use them, and the room is for the Stump.
import os

freeze("$(PORT_DIR)/modules")
include("$(MPY_DIR)/extmod/asyncio")
# ssl from the networking bundle: HTTPS needs it (stump_tls, /admin, the
# voice recorder, 1.0.0-beta.128). The TLS engine is in the firmware; this
# is its Python face. Without it a Stump image couldn't serve HTTPS at all.
require("ssl")
freeze(os.environ["STUMP_FROZEN"])
