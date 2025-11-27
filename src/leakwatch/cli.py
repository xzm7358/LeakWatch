"""Command line interface for LeakWatch."""

from __future__ import annotations

import argparse
import shlex
import subprocess
import sys
from typing import Sequence

from .analyzer import LeakDetector, LeakDetectorConfig
from .collector import ProcessMemorySampler
from .reporters import ConsoleReporter, JsonReporter


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Monitor Linux processes for RSS leaks")
    target = parser.add_mutually_exclusive_group(required=True)
    target.add_argument("--pid", type=int, help="Existing PID to observe")
    target.add_argument("--spawn", type=str, help="Command to spawn and monitor")
    parser.add_argument("--interval", type=float, default=5.0, help="Sampling interval in seconds")
    parser.add_argument("--duration", type=float, default=60.0, help="Total observation duration in seconds")
    parser.add_argument("--rss-threshold-mib", type=float, default=20.0, help="RSS growth threshold in MiB")
    parser.add_argument(
        "--slope-threshold", type=float, default=128.0, help="Minimum RSS slope in KiB/s to flag a leak"
    )
    parser.add_argument("--min-duration", type=float, default=30.0, help="Minimum observation window in seconds")
    parser.add_argument("--json", action="store_true", help="Emit JSON instead of text")
    parser.add_argument("--no-color", action="store_true", help="Disable ANSI colors in console output")
    parser.add_argument(
        "--kill-child",
        action="store_true",
        help="Terminate spawned command after sampling (default waits for natural exit)",
    )
    return parser


def _spawn_command(command: str) -> subprocess.Popen:
    args = shlex.split(command)
    if not args:
        raise ValueError("--spawn command cannot be empty")
    return subprocess.Popen(args)


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    child: subprocess.Popen | None = None
    try:
        if args.spawn:
            child = _spawn_command(args.spawn)
            pid = child.pid
        else:
            pid = args.pid

        sampler = ProcessMemorySampler(pid)
        config = LeakDetectorConfig(
            interval_s=args.interval,
            duration_s=args.duration,
            rss_growth_threshold_kib=int(args.rss_threshold_mib * 1024),
            slope_threshold_kib_per_s=args.slope_threshold,
            min_duration_s=args.min_duration,
        )
        detector = LeakDetector(sampler, config)
        report = detector.evaluate()
        reporter = JsonReporter() if args.json else ConsoleReporter(use_color=not args.no_color)
        reporter.emit(report)
        return 2 if report.is_leak else 0
    except (ValueError, ProcessLookupError, PermissionError, OSError) as exc:
        parser.error(str(exc))
        return 1
    finally:
        if child:
            if args.kill_child and child.poll() is None:
                child.terminate()
            try:
                child.wait(timeout=5)
            except subprocess.TimeoutExpired:
                child.kill()


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
