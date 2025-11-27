"""Sampling helpers that read process memory metrics from /proc."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from time import monotonic, sleep
from typing import Dict, Iterable, List, Sequence

from .profiles import MemorySample, build_window


def _parse_kib(lines: Iterable[str], keys: Sequence[str]) -> Dict[str, int]:
    results: Dict[str, int] = {key: 0 for key in keys}
    for line in lines:
        clean = line.strip()
        for key in keys:
            if clean.startswith(key):
                parts = clean.split()
                if len(parts) >= 2 and parts[1].isdigit():
                    results[key] = int(parts[1])
    return results


def _read_file(path: Path) -> Sequence[str]:
    try:
        return path.read_text().splitlines()
    except FileNotFoundError as exc:
        raise ProcessLookupError(f"Process file {path} missing") from exc
    except PermissionError as exc:
        raise PermissionError(f"Permission denied reading {path}") from exc


@dataclass(slots=True)
class ProcessMemorySampler:
    pid: int
    proc_root: Path = Path("/proc")

    def _proc_path(self, filename: str) -> Path:
        return self.proc_root / str(self.pid) / filename

    def snapshot(self) -> MemorySample:
        rss, pss, swap = self._read_memory_stats()
        return MemorySample(
            timestamp=datetime.now(timezone.utc),
            pid=self.pid,
            rss_kib=rss,
            pss_kib=pss,
            swap_kib=swap,
        )

    def _read_memory_stats(self) -> tuple[int, int, int]:
        try:
            lines = _read_file(self._proc_path("smaps_rollup"))
            values = _parse_kib(lines, ("Rss:", "Pss:", "Swap:"))
            return values["Rss:"], values["Pss:"], values["Swap:"]
        except (ProcessLookupError, PermissionError):
            lines = _read_file(self._proc_path("status"))
            values = _parse_kib(lines, ("VmRSS:", "VmSwap:"))
            rss = values["VmRSS:"]
            swap = values["VmSwap:"]
            return rss, rss, swap


@dataclass(slots=True)
class SampleCollector:
    sampler: ProcessMemorySampler
    interval_s: float = 5.0

    def collect(self, duration_s: float | None = None, max_samples: int | None = None):
        collected: List[MemorySample] = []
        start = monotonic()
        while True:
            try:
                collected.append(self.sampler.snapshot())
            except ProcessLookupError:
                break
            if max_samples and len(collected) >= max_samples:
                break
            if duration_s and (monotonic() - start) + 1e-9 >= duration_s:
                break
            sleep(self.interval_s)
        return build_window(collected, self.interval_s)
