"""Runs external programs so a cancel request stops them at once."""

import subprocess
import tempfile
from collections.abc import Callable
from pathlib import Path

from app.shared.errors import Cancelled, StepFailed, TimedOut


def run(
    cmd: list[str],
    *,
    cwd: Path,
    timeout: float,
    should_stop: Callable[[], bool] = lambda: False,
    text: str = "",
    env: dict[str, str] | None = None,
    may_fail: bool = False,
) -> str:
    """`text` goes to the program's input. With `may_fail` its output is returned whatever its exit code."""
    with (
        tempfile.TemporaryFile("w+") as given,
        tempfile.TemporaryFile("w+") as out,
        tempfile.TemporaryFile("w+") as err,
    ):
        given.write(text)
        given.seek(0)
        try:
            proc = subprocess.Popen(cmd, cwd=cwd, env=env, stdin=given, stdout=out, stderr=err, text=True)
        except FileNotFoundError as e:
            raise StepFailed(f"{cmd[0]} is not installed") from e
        waited = 0.0
        while True:
            try:
                proc.wait(timeout=0.5)
                break
            except subprocess.TimeoutExpired:
                waited += 0.5
                stop = should_stop()
                if stop or waited > timeout:
                    proc.kill()
                    proc.wait()
                    if stop:
                        raise Cancelled from None
                    raise TimedOut(f"{cmd[0]} took longer than {timeout:.0f}s") from None
        out.seek(0)
        err.seek(0)
        if proc.returncode != 0 and not may_fail:
            raise StepFailed(f"{cmd[0]} failed: {err.read()[-600:].strip()}")
        return out.read() or err.read()
