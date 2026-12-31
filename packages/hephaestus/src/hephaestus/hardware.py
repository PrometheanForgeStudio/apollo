"""What machine this is: OS, CPU, memory, accelerators, disk. Windows, Linux and macOS, stdlib only.

Every probe is best-effort and says how it knows (`source`), so the UI can show a guess as a guess.
Nothing here is cached across processes; `probe()` takes well under a second on all three OSes.
"""

from __future__ import annotations

import ctypes
import os
import platform
import re
import shutil
import subprocess
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path

GIB = 1024 ** 3


@dataclass
class Accelerator:
    kind: str            # "cuda" | "rocm" | "metal" | "directml" | "vulkan"
    name: str
    memory_gb: float | None   # dedicated VRAM; None for unified memory (see Hardware.unified_memory)
    source: str          # how we found it, e.g. "nvidia-smi"


@dataclass
class Hardware:
    os: str              # "macos" | "windows" | "linux"
    os_version: str
    arch: str            # "arm64" | "x86_64"
    cpu: str
    cpu_count: int
    memory_gb: float | None
    unified_memory: bool
    accelerators: list[Accelerator] = field(default_factory=list)
    disk_free_gb: float | None = None
    python: str = sys.version.split()[0]
    notes: list[str] = field(default_factory=list)

    @property
    def accelerator_kinds(self) -> set[str]:
        kinds = {a.kind for a in self.accelerators}
        kinds.add("cpu")
        return kinds

    def best_gpu_memory_gb(self) -> float | None:
        """Memory a GPU workload can use: VRAM, or unified memory (minus a conservative OS share)."""
        vram = [a.memory_gb for a in self.accelerators if a.memory_gb]
        if vram:
            return max(vram)
        if self.unified_memory and self.memory_gb:
            # macOS lets the GPU wire ~65-75% of RAM by default; use the low end.
            return round(self.memory_gb * 0.65, 1)
        return None

    def to_dict(self) -> dict:
        d = asdict(self)
        d["accelerator_kinds"] = sorted(self.accelerator_kinds)
        d["gpu_memory_gb"] = self.best_gpu_memory_gb()
        return d


def _os_name() -> str:
    s = sys.platform
    if s == "darwin":
        return "macos"
    if s.startswith("win"):
        return "windows"
    return "linux"


def _arch() -> str:
    m = platform.machine().lower()
    if m in ("arm64", "aarch64"):
        return "arm64"
    if m in ("amd64", "x86_64", "x64"):
        return "x86_64"
    return m or "unknown"


def _run(cmd: list[str], timeout: float = 5.0) -> str | None:
    exe = shutil.which(cmd[0])
    if not exe:
        return None
    try:
        out = subprocess.run([exe, *cmd[1:]], capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.SubprocessError):
        return None
    return out.stdout if out.returncode == 0 else None


def _memory_gb(os_name: str) -> float | None:
    try:
        if os_name == "macos":
            out = _run(["sysctl", "-n", "hw.memsize"])
            return round(int(out.strip()) / GIB, 1) if out else None
        if os_name == "linux":
            text = Path("/proc/meminfo").read_text()
            m = re.search(r"MemTotal:\s+(\d+) kB", text)
            return round(int(m.group(1)) * 1024 / GIB, 1) if m else None
        if os_name == "windows":
            class MEMORYSTATUSEX(ctypes.Structure):
                _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                            ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                            ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                            ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                            ("sullAvailExtendedVirtual", ctypes.c_ulonglong)]
            stat = MEMORYSTATUSEX()
            stat.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
            ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat))  # type: ignore[attr-defined]
            return round(stat.ullTotalPhys / GIB, 1)
    except (OSError, ValueError, AttributeError):
        return None
    return None


def _cpu_name(os_name: str) -> str:
    if os_name == "macos":
        out = _run(["sysctl", "-n", "machdep.cpu.brand_string"])
        if out:
            return out.strip()
    if os_name == "linux":
        try:
            for line in Path("/proc/cpuinfo").read_text().splitlines():
                if line.lower().startswith("model name"):
                    return line.split(":", 1)[1].strip()
        except OSError:
            pass
    return platform.processor() or platform.machine()


def _nvidia() -> list[Accelerator]:
    out = _run(["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader,nounits"])
    found = []
    for line in (out or "").splitlines():
        parts = [p.strip() for p in line.split(",")]
        if len(parts) == 2:
            try:
                found.append(Accelerator("cuda", parts[0], round(float(parts[1]) / 1024, 1), "nvidia-smi"))
            except ValueError:
                pass
    return found


def _rocm() -> list[Accelerator]:
    out = _run(["rocm-smi", "--showproductname", "--showmeminfo", "vram", "--csv"])
    if not out:
        return []
    found = []
    for line in out.splitlines()[1:]:
        cells = line.split(",")
        nums = [c for c in cells if c.strip().isdigit()]
        mem = round(int(nums[0]) / GIB, 1) if nums else None
        found.append(Accelerator("rocm", cells[1].strip() if len(cells) > 1 else "AMD GPU", mem, "rocm-smi"))
    return found


def _windows_gpus() -> list[Accelerator]:
    # DirectML runs on any DX12 GPU; the adapter RAM WMI reports is capped at 4 GB, so leave it unknown.
    out = _run(["powershell", "-NoProfile", "-Command",
                "Get-CimInstance Win32_VideoController | Select-Object -ExpandProperty Name"], timeout=10)
    return [Accelerator("directml", n.strip(), None, "Win32_VideoController") for n in (out or "").splitlines() if n.strip()]


def probe(disk_path: Path | None = None) -> Hardware:
    os_name = _os_name()
    arch = _arch()
    hw = Hardware(
        os=os_name,
        os_version=platform.mac_ver()[0] if os_name == "macos" else platform.release(),
        arch=arch,
        cpu=_cpu_name(os_name),
        cpu_count=os.cpu_count() or 1,
        memory_gb=_memory_gb(os_name),
        unified_memory=os_name == "macos" and arch == "arm64",
    )
    if hw.unified_memory:
        hw.accelerators.append(Accelerator("metal", "Apple Silicon GPU", None, "platform"))
    hw.accelerators += _nvidia()
    hw.accelerators += _rocm()
    if os_name == "windows":
        known = {a.name for a in hw.accelerators}
        hw.accelerators += [a for a in _windows_gpus() if a.name not in known]
    if hw.memory_gb is None:
        hw.notes.append("Could not read total memory; memory checks are skipped")
    try:
        hw.disk_free_gb = round(shutil.disk_usage(disk_path or Path.home()).free / GIB, 1)
    except OSError:
        pass
    return hw
