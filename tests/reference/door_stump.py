"""The Stump's own Reticulum (urns), relaying between a stand-in for its radio and the door.
Run by test_door.py:  python door_stump.py FOLDER [closed]   (a copy of final_firmware with pc_compat in it)"""
import os, sys
HERE = sys.argv[1]
os.chdir(HERE)
sys.path[:0] = [os.path.join(HERE, "pc_compat"), HERE]
import stump_host
stump_host.install(HERE)
import uasyncio as asyncio
from urns.reticulum import Reticulum

rns = Reticulum()
# "air": the phone's side, standing in for the radio. The door itself, on the Stump's address.
rns.config = {"enable_transport": True, "interfaces": [
    {"type": "DoorInterface", "name": "air", "enabled": True, "listen_ip": "127.0.21.1", "listen_port": 5001},
    {"type": "DoorInterface", "enabled": True, "listen_ip": "127.0.21.1", "gravity": 10}]}
if len(sys.argv) > 2 and sys.argv[2] == "closed":
    from urns import stamps
    stamps.set_mode("closed")       # refuses announces and path requests without a stamp
rns.setup_interfaces()
print("STUMP UP", flush=True)
asyncio.run(rns.run())
