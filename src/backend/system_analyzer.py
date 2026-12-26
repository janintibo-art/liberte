"""Ce que ce PC a dans le ventre : sa carte graphique et sa mémoire vive, pour choisir la taille de son cerveau."""

import platform
import subprocess
from functools import lru_cache
from typing import Dict, List, Optional, Tuple

import psutil


def _run(cmd: List[str]) -> str:
    """Lance une commande sans ouvrir de fenêtre, et rend '' si elle échoue."""
    try:
        flags = 0x08000000 if platform.system() == "Windows" else 0  # CREATE_NO_WINDOW
        out = subprocess.run(cmd, capture_output=True, text=True, timeout=10, creationflags=flags)
        return out.stdout.strip() if out.returncode == 0 else ""
    except Exception:
        return ""


@lru_cache(maxsize=1)
def detect_gpu() -> Dict:
    """La carte graphique et sa mémoire (NVIDIA par nvidia-smi, sinon ce que Windows en dit)."""
    out = _run(["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader,nounits"])
    if out:
        parts = [p.strip() for p in out.splitlines()[0].split(",")]
        if len(parts) >= 2:
            try:
                return {"name": parts[0], "vendor": "NVIDIA", "vram_gb": float(parts[1]) / 1024, "vram_exact": True}
            except ValueError:
                pass
    if platform.system() == "Windows":
        out = _run(["powershell", "-NoProfile", "-Command",
                    "Get-CimInstance Win32_VideoController | ForEach-Object { $_.Name + '|' + $_.AdapterRAM }"])
        best = None
        for line in out.splitlines():
            if "|" not in line:
                continue
            name, ram = line.split("|", 1)
            try:
                vram = int(ram) / (1024 ** 3)
            except ValueError:
                vram = 0.0
            if best is None or vram > best["vram_gb"]:
                lower = name.lower()
                vendor = ("AMD" if "amd" in lower or "radeon" in lower else "Intel" if "intel" in lower
                          else "NVIDIA" if "nvidia" in lower else "Autre")
                best = {"name": name.strip(), "vendor": vendor, "vram_gb": vram, "vram_exact": False}
        if best:
            return best
    return {"name": "Aucun GPU détecté", "vendor": "Aucun", "vram_gb": 0.0, "vram_exact": True}


class SystemAnalyzer:
    @staticmethod
    def get_system_info(refresh: bool = False) -> Dict:
        if refresh:
            detect_gpu.cache_clear()
        gpu = detect_gpu()
        mem = psutil.virtual_memory()
        return {"cpu": platform.processor() or platform.machine(), "cpu_count": psutil.cpu_count() or 1,
                "ram_gb": mem.total / (1024 ** 3), "ram_available_gb": mem.available / (1024 ** 3),
                "gpu_type": gpu["name"], "gpu_vendor": gpu["vendor"], "vram_gb": gpu["vram_gb"],
                "vram_exact": gpu["vram_exact"]}

    @staticmethod
    def libre() -> Tuple[Optional[float], float]:
        """Ce qui est libre en ce moment, en Go : (sur la carte graphique, ou None si elle ne le dit pas ; en mémoire vive)."""
        out = _run(["nvidia-smi", "--query-gpu=memory.free", "--format=csv,noheader,nounits"])
        try:
            carte = float(out.splitlines()[0]) / 1024
        except (IndexError, ValueError):
            carte = None
        return carte, psutil.virtual_memory().available / (1024 ** 3)
