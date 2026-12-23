"""Runs a Linux build of a modding tool: the 4GB patcher and the .mpi installer both have one.

Better than their Windows builds here, since no Wine prefix is involved. The
tool's own output goes to the log and to a file.
"""

from __future__ import annotations

import os
import shlex
import stat
import subprocess
from pathlib import Path

from flm_manager.appimage_env import clean_environment


def is_elf(path: Path) -> bool:
    try:
        with open(path, "rb") as f:
            return f.read(4) == b"\x7fELF"
    except OSError:
        return False


def find_programs(folder: Path) -> list[Path]:
    """Linux programs in an unpacked download, shared libraries left out."""
    return sorted(p for p in folder.rglob("*") if p.is_file() and ".so" not in p.suffixes and is_elf(p))


def run(program: Path, args: list[str], cwd: Path, log, log_file: Path | None = None) -> int:
    """Runs program and returns its exit code. Archives drop the executable bit, so it is set first."""
    program.chmod(program.stat().st_mode | stat.S_IXUSR)
    cmd = [str(program), *args]
    log(f"Running {program.name}")
    # No terminal: a tool that ends with "press Enter to close" reads end of file and closes
    proc = subprocess.Popen(cmd, cwd=str(cwd), env=clean_environment(), stdin=subprocess.DEVNULL,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
    assert proc.stdout
    sink = open(log_file, "a", encoding="utf-8", errors="replace") if log_file else open(os.devnull, "w")
    with sink:
        sink.write(f"\n===== {shlex.join(cmd)}\n")
        for line in proc.stdout:
            line = line.rstrip()
            sink.write(line + "\n")
            if line.strip():
                log(f"  {line}")
    code = proc.wait()
    log(f"{program.name} finished with code {code}")
    return code
