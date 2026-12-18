"""A Stump (or any process) for the computer tests, its output in a file.

Not a pipe read only at the end: on Windows a pipe holds about 4 KB, and
once it's full the process's next print waits for a reader that never
comes. The computer Stump froze that way and its pages timed out, in a
different test from run to run (1.0.0-beta.124, its road to the boards
added a few lines to its log). communicate() works as before: it waits for
the process and returns (everything it printed, None)."""
import os
import subprocess
import tempfile


class Popen(subprocess.Popen):
    def __init__(self, args, **kw):
        kw.pop("stdout", None)
        kw.setdefault("stderr", subprocess.STDOUT)
        fd, self.log_path = tempfile.mkstemp(prefix="stump-", suffix=".log")
        self._log = os.fdopen(fd, "w", encoding="utf-8")
        super().__init__(args, stdout=self._log, **kw)

    def output(self):
        """Everything printed so far."""
        self._log.flush()
        with open(self.log_path, encoding="utf-8", errors="replace") as f:
            return f.read()

    def communicate(self, input=None, timeout=None):
        self.wait(timeout=timeout)          # raises TimeoutExpired, as before
        out = self.output()
        try:
            self._log.close()
            os.remove(self.log_path)
        except OSError:
            pass
        return out, None
