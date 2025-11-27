"""Dataclasses describing memory samples and leak evaluation results."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from statistics import linear_regression
from typing import Iterable, Sequence


@dataclass(slots=True, frozen=True)
class MemorySample:
    """A single measurement of process memory in kibibytes."""

    timestamp: datetime
    pid: int
    rss_kib: int
    pss_kib: int
    swap_kib: int

    def delta(self, other: "MemorySample") -> "MemorySample":
        return MemorySample(
            timestamp=self.timestamp,
            pid=self.pid,
            rss_kib=self.rss_kib - other.rss_kib,
            pss_kib=self.pss_kib - other.pss_kib,
            swap_kib=self.swap_kib - other.swap_kib,
        )


@dataclass(slots=True, frozen=True)
class SampleWindow:
    """Ordered collection of samples taken at a fixed cadence."""

    samples: Sequence[MemorySample]
    interval_s: float

    def duration_s(self) -> float:
        if not self.samples:
            return 0.0
        return (len(self.samples) - 1) * self.interval_s

    def rss_growth_kib(self) -> int:
        if len(self.samples) < 2:
            return 0
        return self.samples[-1].rss_kib - self.samples[0].rss_kib

    def slope_kib_per_s(self) -> float:
        if len(self.samples) < 2:
            return 0.0
        x = [i * self.interval_s for i in range(len(self.samples))]
        y = [s.rss_kib for s in self.samples]
        slope, _ = linear_regression(x, y)
        return slope


@dataclass(slots=True, frozen=True)
class LeakReport:
    is_leak: bool
    score: float
    message: str
    window: SampleWindow

    @classmethod
    def from_window(
        cls,
        window: SampleWindow,
        rss_threshold_kib: int,
        slope_threshold: float,
        min_duration_s: float,
    ) -> "LeakReport":
        duration = window.duration_s()
        growth = window.rss_growth_kib()
        slope = window.slope_kib_per_s()

        growth_flag = growth >= rss_threshold_kib
        slope_flag = slope >= slope_threshold
        duration_flag = duration >= min_duration_s

        is_leak = growth_flag and slope_flag and duration_flag
        score = (
            0.0
            if not window.samples
            else max(0.0, min(1.0, (growth / (rss_threshold_kib or 1)) * 0.5 + (slope / (slope_threshold or 1)) * 0.5))
        )

        if not duration_flag:
            reason = f"Observation window too short ({duration:.1f}s < {min_duration_s}s)"
        elif not growth_flag:
            reason = f"RSS growth {growth} KiB below threshold {rss_threshold_kib} KiB"
        elif not slope_flag:
            reason = f"Growth slope {slope:.2f} KiB/s below threshold {slope_threshold:.2f} KiB/s"
        else:
            reason = f"Leak suspected: RSS grew {growth} KiB over {duration:.1f}s with slope {slope:.2f} KiB/s"

        return cls(is_leak=is_leak, score=score, message=reason, window=window)


def build_window(samples: Iterable[MemorySample], interval_s: float) -> SampleWindow:
    return SampleWindow(tuple(samples), interval_s)
