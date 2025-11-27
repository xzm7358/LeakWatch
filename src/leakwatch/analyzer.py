"""Leak detection logic built on top of collectors."""

from __future__ import annotations

from dataclasses import dataclass

from .collector import ProcessMemorySampler, SampleCollector
from .profiles import LeakReport


@dataclass(slots=True)
class LeakDetectorConfig:
    interval_s: float = 5.0
    duration_s: float = 60.0
    rss_growth_threshold_kib: int = 20_480  # 20 MiB
    slope_threshold_kib_per_s: float = 256.0
    min_duration_s: float = 30.0


class LeakDetector:
    def __init__(self, sampler: ProcessMemorySampler, config: LeakDetectorConfig | None = None):
        self.config = config or LeakDetectorConfig()
        self.collector = SampleCollector(sampler, interval_s=self.config.interval_s)

    def evaluate(self) -> LeakReport:
        window = self.collector.collect(duration_s=self.config.duration_s)
        return LeakReport.from_window(
            window,
            rss_threshold_kib=self.config.rss_growth_threshold_kib,
            slope_threshold=self.config.slope_threshold_kib_per_s,
            min_duration_s=self.config.min_duration_s,
        )
