"""Sample system-wide pressure for opted-in H3 jobs, starting at first progress."""
import logging
import sqlite3
import sys
import time
from contextlib import closing
from importlib.metadata import PackageNotFoundError, version
from threading import Event, Lock, Thread

import psutil

log = logging.getLogger(__name__)


def swap_mib():
    try:
        return psutil.swap_memory().used >> 20
    except (RuntimeError, OSError, psutil.Error):
        # Windows PDH can be disabled. Read actual page file usage, not system commit.
        if sys.platform != "win32":
            return None
        import ctypes as c
        from ctypes import wintypes as w

        class PageFile(c.Structure):
            _fields_ = [("size", w.DWORD), ("reserved", w.DWORD), ("total", c.c_size_t),
                        ("used", c.c_size_t), ("peak", c.c_size_t)]

        pages = []

        @c.WINFUNCTYPE(w.BOOL, c.c_void_p, c.POINTER(PageFile), w.LPCWSTR)
        def collect(_, info, name):
            pages.append(info.contents.used)
            return True

        if c.windll.psapi.EnumPageFilesW(collect, None):
            import mmap
            return sum(pages) * mmap.PAGESIZE >> 20
        return None


def memory(telemetry):
    gpu = telemetry._gpu()
    ram = psutil.virtual_memory()
    return dict(ram_free=ram.available >> 20, ram_total=ram.total >> 20,
                swap=swap_mib(), rss=psutil.Process().memory_info().rss >> 20,
                gpu=gpu.get("name"), vram_total=gpu.get("vram_total_mb", 0),
                vram_used=gpu.get("vram_used_mb", 0))


def hardware(telemetry):
    result = memory(telemetry)
    for package in ("torch", "wgpkernels", "sagegp", "triton-windows"):
        try:
            result[package] = version(package)
        except PackageNotFoundError:
            result[package] = None
    nvml = telemetry._nvml
    if nvml:
        try:
            major, minor = nvml["pynvml"].nvmlDeviceGetCudaComputeCapability(nvml["handle"])
            result["sm"] = major * 10 + minor
        except Exception:
            pass
    return result


def database(directory, key, row=None):
    path = directory / "h3.sqlite3"
    if not path.exists() and row is None:
        return []
    directory.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(path, timeout=2)) as db, db:
        db.row_factory = sqlite3.Row
        db.execute("""CREATE TABLE IF NOT EXISTS samples (
            id INTEGER PRIMARY KEY, workload TEXT, stamp INTEGER, profile REAL, status TEXT,
            seconds REAL, ram_peak INTEGER, vram_peak INTEGER, rss_peak INTEGER,
            swap_growth INTEGER, samples INTEGER, oom INTEGER)""")
        if row is not None:
            db.execute("INSERT INTO samples VALUES(NULL,?,?,?,?,?,?,?,?,?,?,?)", (key, int(time.time()), *row))
            db.execute("DELETE FROM samples WHERE id <= (SELECT MAX(id)-2000 FROM samples)")
        return [dict(r) for r in db.execute(
            "SELECT * FROM samples WHERE workload=? ORDER BY id DESC LIMIT 20", (key,))]


class Monitor:
    def __init__(self, rt, plan):
        self.rt = rt
        self.plan = plan
        self.lock = Lock()
        self.stop = Event()
        self.thread = None
        self.started = None
        self.peaks = [0] * 4
        self.samples = 0

    def start(self):
        with self.lock:
            if self.started is None and not self.stop.is_set():
                self.started = time.monotonic()
                self.thread = Thread(target=self._sample, daemon=True, name="Cockpit-H3")
                self.thread.start()

    def _sample(self):
        try:
            while True:
                data = memory(self.rt.telemetry)
                self.observe(data)
                if self.samples == 0:
                    self.initial_swap = data["swap"]
                values = (data["ram_total"] - data["ram_free"], data["vram_used"],
                          data["rss"], (data["swap"] or 0) - (self.initial_swap or 0))
                self.peaks = list(map(max, self.peaks, values))
                self.samples += 1
                if self.stop.wait(1):
                    break
        except Exception:
            log.warning("H3 sampling unavailable", exc_info=True)

    def observe(self, data):
        pass

    def finish(self, status, errors):
        try:
            with self.lock:
                self.stop.set()
                thread = self.thread
            if thread:
                thread.join(timeout=2)
            elapsed = round(time.monotonic() - self.started, 2) if self.started else None
            oom = any(word in str(errors).lower() for word in ("out of memory", "outofmemory", "bad_alloc"))
            database(self.rt.history.state_dir(), self.plan["workload"],
                     (self.plan["profile"], status, elapsed, *self.peaks, self.samples, int(oom)))
        except Exception:
            log.warning("H3 history unavailable", exc_info=True)
