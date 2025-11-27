from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator

from leakwatch.collector import ProcessMemorySampler, SampleCollector
from leakwatch.profiles import LeakReport, MemorySample, build_window


def _write_proc_file(tmp_path: Path, pid: int, filename: str, content: str) -> Path:
    proc_dir = tmp_path / str(pid)
    proc_dir.mkdir(parents=True, exist_ok=True)
    file_path = proc_dir / filename
    file_path.write_text(content)
    return file_path


def test_sampler_reads_smaps_rollup(tmp_path):
    pid = 4242
    _write_proc_file(
        tmp_path,
        pid,
        "smaps_rollup",
        """Rss: 2048 kB\nPss: 1024 kB\nSwap: 0 kB\n""",
    )
    sampler = ProcessMemorySampler(pid=pid, proc_root=tmp_path)
    sample = sampler.snapshot()
    assert sample.rss_kib == 2048
    assert sample.pss_kib == 1024
    assert sample.swap_kib == 0


def test_sampler_falls_back_to_status(tmp_path):
    pid = 99
    _write_proc_file(
        tmp_path,
        pid,
        "status",
        """Pid:\t99\nVmRSS:\t4096 kB\nVmSwap:\t512 kB\n""",
    )
    sampler = ProcessMemorySampler(pid=pid, proc_root=tmp_path)
    sample = sampler.snapshot()
    assert sample.rss_kib == 4096
    assert sample.pss_kib == 4096
    assert sample.swap_kib == 512


class DummySampler:
    def __init__(self, rss_values: Iterator[int]):
        self._values = iter(rss_values)

    def snapshot(self):
        try:
            rss = next(self._values)
        except StopIteration as exc:
            raise ProcessLookupError from exc
        return MemorySample(
            timestamp=datetime.now(timezone.utc),
            pid=1,
            rss_kib=rss,
            pss_kib=rss,
            swap_kib=0,
        )


def test_sample_collector_gracefully_handles_process_exit():
    sampler = DummySampler([1000, 2000])
    collector = SampleCollector(sampler, interval_s=0.001)
    window = collector.collect(duration_s=1)
    assert len(window.samples) == 2
    assert window.rss_growth_kib() == 1000


def test_leak_report_detects_growth():
    samples = [
        MemorySample(datetime.fromtimestamp(i, tz=timezone.utc), 1, rss, rss, 0)
        for i, rss in enumerate((1000, 2000, 4000, 7000, 11000))
    ]
    window = build_window(samples, interval_s=5.0)
    report = LeakReport.from_window(window, rss_threshold_kib=2048, slope_threshold=50, min_duration_s=10)
    assert report.is_leak
    assert "Leak suspected" in report.message


def test_leak_report_respects_duration():
    samples = [
        MemorySample(datetime.fromtimestamp(i, tz=timezone.utc), 1, rss, rss, 0)
        for i, rss in enumerate((1000, 2000))
    ]
    window = build_window(samples, interval_s=1.0)
    report = LeakReport.from_window(window, rss_threshold_kib=256, slope_threshold=5, min_duration_s=10)
    assert not report.is_leak
    assert "Observation window too short" in report.message
