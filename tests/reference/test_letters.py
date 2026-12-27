"""Sealed DMs between a browser and an app on LoRa (letters.py, 1.0.0-beta.156), with the real
Reticulum and LXMF as the app.

What a browser sealed reaches the app as an ordinary LXMF message from the writer's own address,
its signature checked by LXMF itself; the app's proof is taken; its answer to that address opens
with the writer's key, and LXMF calls it delivered from the proof the writer signed.
"""
import os
import shutil
import subprocess
import sys

import pytest

from test_door import HERE, ROOT, _lines, _stop, _wait


@pytest.mark.skipif(sys.platform != "linux", reason="uses 127.0.21.1, a second loopback address")
def test_a_browsers_sealed_dm_and_an_apps_answer(tmp_path):
    fw = tmp_path / "fw"
    shutil.copytree(os.path.join(ROOT, "final_firmware"), fw)
    shutil.copytree(os.path.join(ROOT, "pc", "pc_compat"), fw / "pc_compat")
    shutil.copy(os.path.join(ROOT, "tests", "config.py"), fw / "config.py")
    work = tmp_path / "apps"
    work.mkdir()
    procs, logs = [], {}

    def start(name, *args):
        logs[name] = str(tmp_path / (name + ".log"))
        procs.append(subprocess.Popen([sys.executable, "-u", *args], stdout=open(logs[name], "w"),
                                      stderr=subprocess.STDOUT, cwd=str(tmp_path), start_new_session=True))

    try:
        start("stump", os.path.join(HERE, "letters_stump.py"), str(fw))
        up = _wait(logs["stump"], "ALICE ", 60)
        assert up, _lines(logs["stump"])[-30:]
        alice = up[0].split()[1]
        start("app", os.path.join(HERE, "letters_app.py"), str(work))
        done = _wait(logs["app"], "DELIVERED", 120)
        tail = (_lines(logs["app"])[-20:], _lines(logs["stump"])[-40:])
        assert done, tail
        assert [l for l in _lines(logs["app"]) if l.startswith("GOT")] == [
            "GOT %s 287 True" % alice, "GOT %s deux True" % alice], tail
        assert _wait(logs["stump"], "ALL PROVED", 20), tail
        assert any(l.startswith("ALICE OPENED bien recu True") for l in _lines(logs["stump"])), tail
    finally:
        _stop(procs)
