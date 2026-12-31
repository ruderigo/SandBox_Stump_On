"""A test that needs port 443, in a network of its own (1.0.0-beta.168).

On some of GitHub's machines a program that isn't ours holds 127.0.0.2:443, so
a Stump can't open HTTPS there: `test`, `frozen` and `release` all failed on it,
about ten times in December 2026. A Linux network namespace has its own ports:
nobody else is in it. The test starts again inside one, as the same user, with
the same environment.

Call own_network() first thing in the test. Elsewhere than on a CI (or where a
namespace can't be made) nothing changes: the test's own check of the port says
what's wrong."""
import os
import shutil
import subprocess
import sys

INSIDE = "STUMP_OWN_NETWORK"


def own_network(force=False):
    if os.environ.get(INSIDE) or not sys.platform.startswith("linux") or not (force or os.environ.get("CI")):
        return
    root = [] if os.geteuid() == 0 else ["sudo", "-n"]
    if not shutil.which("unshare") or (root and not shutil.which("sudo")):
        return
    # Its loopback up (no `ip` command needed), 443 for everyone, then back to
    # who started it.
    up = ("import fcntl, socket, struct; "
          "fcntl.ioctl(socket.socket(), 0x8914, struct.pack('16sh', b'lo', 0x49))")
    inside = ('"$PY" -c "$UP" && echo 443 > /proc/sys/net/ipv4/ip_unprivileged_port_start && '
              'exec setpriv --reuid=%d --regid=%d --init-groups "$@"' % (os.getuid(), os.getgid()))
    cmd = root + ["env", "PY=" + sys.executable, "UP=" + up, "unshare", "--net", "sh", "-c", inside, "sh"]
    if subprocess.run(cmd + ["true"], capture_output=True).returncode != 0:
        print("(no network of its own here: this machine's ports)", flush=True)
        return
    env = ["env", "-i"] + ["%s=%s" % kv for kv in os.environ.items()] + [INSIDE + "=1"]
    sys.stdout.flush()
    sys.exit(subprocess.run(cmd + env + [sys.executable, os.path.abspath(sys.argv[0])] + sys.argv[1:]).returncode)
