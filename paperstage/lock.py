"""One heavy job at a time. The lock is a file holding "<pid> <name>"; everyone who points at the same file takes turns.

The file is PAPERSTAGE_LOCK, or paperstage.lock in the system's temporary folder.
"""
import contextlib
import os
from pathlib import Path
import tempfile
import threading
import time

STALE_S = 1800                       # a lock nobody has touched for this long is abandoned, whatever its pid says
WAIT_S = 5


def lock_file():
    return Path(os.environ.get("PAPERSTAGE_LOCK") or Path(tempfile.gettempdir()) / "paperstage.lock")


def running(pid):
    """Is there a process with this id?"""
    if os.name != "nt":
        try: os.kill(pid, 0)
        except ProcessLookupError: return False
        except PermissionError: return True
        return True
    import ctypes                    # os.kill(pid, 0) would send Ctrl+C on Windows
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.OpenProcess.restype = ctypes.c_void_p
    k.GetExitCodeProcess.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_ulong)]; k.CloseHandle.argtypes = [ctypes.c_void_p]
    h = k.OpenProcess(0x1000, False, pid)
    if not h: return ctypes.get_last_error() == 5                      # access denied: it exists
    code = ctypes.c_ulong(); ok = k.GetExitCodeProcess(h, ctypes.byref(code)); k.CloseHandle(h)
    return not ok or code.value == 259


def _abandoned(path):
    try:
        words, age = path.read_text().split(), time.time() - path.stat().st_mtime
    except OSError:
        return False                 # released a moment ago
    pid = int(words[0]) if words and words[0].isdigit() else 0
    return age > STALE_S or (not running(pid) if pid else age > 60)


@contextlib.contextmanager
def gpu_lock(name="render"):
    """Hold the lock for the length of a `with` block; waits while someone else has it."""
    path, told = lock_file(), False
    while True:
        try:
            with open(path, "x") as f: f.write(f"{os.getpid()} {name}")
            break
        except FileExistsError:
            if _abandoned(path): path.unlink(missing_ok=True); continue
            if not told: print(f"waiting for {path} ...", flush=True); told = True
            time.sleep(WAIT_S)
    done = threading.Event()

    def keep_fresh():
        while not done.wait(60):
            with contextlib.suppress(OSError): os.utime(path)

    threading.Thread(target=keep_fresh, daemon=True).start()
    try: yield
    finally:
        done.set()
        with contextlib.suppress(OSError):
            if path.read_text().split()[0] == str(os.getpid()): path.unlink()
