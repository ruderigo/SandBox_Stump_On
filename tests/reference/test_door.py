"""The door (urns/interfaces/door.py, 1.0.0-beta.90), with the real Reticulum and LXMF.

The case it is for: a phone in the park on LoRa writes to a handheld that is on the same
Wi-Fi as a Stump with a radio. Before the door the Stump had no Reticulum link to that
handheld, so the message waited at the propagation node for the handheld's next sync, up
to half an hour. Now the Stump relays it at once.

Three processes on this machine: the Stump's own Reticulum (urns) relaying between a
stand-in for its radio and its door; a standard app at the door (the handheld), which
announces once and then only listens; a standard app on the radio side (the phone).
"""
import os
import shutil
import subprocess
import sys
import time

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
QUIET_S = 90          # longer than the 75 s after which a chain link forgets a silent peer


def _lines(path):
    try:
        return open(path, errors="replace").read().splitlines()
    except OSError:
        return []


def _stop(procs):
    """Each program and everything it started: Reticulum forks its stamp
    workers, and one left over keeps the app's port (4243, 5001) taken,
    so the next app at that port can't open its interface."""
    import signal
    for p in procs:
        try:
            os.killpg(p.pid, signal.SIGKILL)
        except Exception:
            p.kill()
    for p in procs:
        try:
            p.wait(5)
        except Exception:
            pass


def _wait(path, prefix, timeout):
    end = time.time() + timeout
    while time.time() < end:
        hit = [l for l in _lines(path) if l.startswith(prefix)]
        if hit:
            return hit
        time.sleep(0.3)
    return []


@pytest.mark.skipif(sys.platform != "linux", reason="uses 127.0.21.1, a second loopback address")
def test_a_message_from_the_radio_reaches_an_app_at_the_door_at_once_and_after_a_quiet_spell(tmp_path):
    fw = tmp_path / "fw"
    shutil.copytree(os.path.join(ROOT, "final_firmware"), fw)
    shutil.copytree(os.path.join(ROOT, "pc", "pc_compat"), fw / "pc_compat")
    shutil.copy(os.path.join(ROOT, "tests", "config.py"), fw / "config.py")
    work = tmp_path / "apps"
    work.mkdir()
    procs, logs = [], {}

    def start(name, *args):
        logs[name] = str(tmp_path / (name + ".log"))
        # -u: the test reads these logs while the programs run.
        procs.append(subprocess.Popen([sys.executable, "-u", *args], stdout=open(logs[name], "w"),
                                      stderr=subprocess.STDOUT, cwd=str(tmp_path), start_new_session=True))

    try:
        start("stump", os.path.join(HERE, "door_stump.py"), str(fw))
        assert _wait(logs["stump"], "STUMP UP", 60), _lines(logs["stump"])[-20:]
        start("H", os.path.join(HERE, "door_app.py"), "H", str(work))
        assert _wait(logs["H"], "H UP", 90), _lines(logs["H"])[-20:]
        # The handheld is at the door from its announce on.
        assert _wait(logs["stump"], "[", 1) is not None
        end = time.time() + 60
        while time.time() < end and not any("is at the door" in l for l in _lines(logs["stump"])):
            time.sleep(0.3)
        assert any("is at the door" in l for l in _lines(logs["stump"])), _lines(logs["stump"])[-20:]
        time.sleep(3)

        start("P", os.path.join(HERE, "door_app.py"), "P", str(work), str(QUIET_S))
        assert _wait(logs["P"], "P DONE", 150 + QUIET_S), (_lines(logs["P"])[-20:], _lines(logs["stump"])[-30:])
        phone, handheld = _lines(logs["P"]), _lines(logs["H"])
        tail = (phone[-10:], handheld[-10:], _lines(logs["stump"])[-30:])

        assert any(l.startswith("P DELIVERED right-away") for l in phone), tail
        assert "H GOT right-away" in handheld, tail
        # The handheld has said nothing for QUIET_S: it is still at the door.
        assert any(l.startswith("P DELIVERED after-quiet") for l in phone), tail
        assert "H GOT after-quiet" in handheld, tail
        took = [float(l.split()[-1]) for l in phone if l.startswith("P DELIVERED")]
        assert max(took) < 30, took        # seconds, not a propagation node's half hour
    finally:
        _stop(procs)


@pytest.mark.skipif(sys.platform != "linux", reason="uses 127.0.21.1, a second loopback address")
def test_a_closed_stump_relays_between_two_reticulum_apps_that_stamp(tmp_path):
    """Stamps (1.0.0-beta.92): closed, the Stump refuses announces and
    path requests without a stamp. Two apps on the real Reticulum, their
    stamps on as Reticulum has them (made by Reticulum, at its real
    costs): the Stump takes the handheld's announce, answers the phone's
    stamped path request, and the message goes through."""
    import RNS
    if not hasattr(RNS.Transport, "STAMPS_ENFORCED"):
        pytest.skip("Reticulum before 1.6.1 has no stamps: a closed Stump doesn't hear it")
    fw = tmp_path / "fw"
    shutil.copytree(os.path.join(ROOT, "final_firmware"), fw)
    shutil.copytree(os.path.join(ROOT, "pc", "pc_compat"), fw / "pc_compat")
    shutil.copy(os.path.join(ROOT, "tests", "config.py"), fw / "config.py")
    work = tmp_path / "apps"
    work.mkdir()
    procs, logs = [], {}
    env = dict(os.environ, DOOR_STAMPS="on")

    def start(name, *args):
        logs[name] = str(tmp_path / (name + ".log"))
        procs.append(subprocess.Popen([sys.executable, "-u", *args], stdout=open(logs[name], "w"),
                                      stderr=subprocess.STDOUT, cwd=str(tmp_path), env=env, start_new_session=True))

    def heard():
        return [l for l in _lines(logs["stump"]) if "Valid announce from" in l]

    try:
        start("stump", os.path.join(HERE, "door_stump.py"), str(fw), "closed")
        assert _wait(logs["stump"], "STUMP UP", 60), _lines(logs["stump"])[-20:]
        start("H", os.path.join(HERE, "door_app.py"), "H", str(work))
        assert _wait(logs["H"], "H UP", 90), _lines(logs["H"])[-20:]
        # The handheld's first announce waits for its stamp (worth 25: a minute or two on a small machine).
        end = time.time() + 400
        while time.time() < end and not heard():
            time.sleep(0.5)
        assert heard(), (_lines(logs["stump"])[-20:], _lines(logs["H"])[-10:])
        time.sleep(2)
        start("P", os.path.join(HERE, "door_app.py"), "P", str(work), "0")
        # (up to 300 s for the route: the phone's path-request stamp may wait
        # behind its own first announce stamp, in Reticulum's one stamp worker)
        assert _wait(logs["P"], "P DONE", 420), (_lines(logs["P"])[-20:], _lines(logs["stump"])[-30:])
        phone, handheld = _lines(logs["P"]), _lines(logs["H"])
        tail = (phone[-10:], handheld[-10:], _lines(logs["stump"])[-30:])
        assert any(l.startswith("P DELIVERED right-away") for l in phone), tail
        assert "H GOT right-away" in handheld, tail
    finally:
        _stop(procs)
