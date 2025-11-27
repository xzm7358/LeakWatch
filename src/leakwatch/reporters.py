"""Reporters turn leak detection results into user-facing output."""

from __future__ import annotations

import json
from dataclasses import asdict
from typing import Protocol

from .profiles import LeakReport


class Reporter(Protocol):
    def emit(self, report: LeakReport) -> str:  # pragma: no cover - protocol definition
        ...


class ConsoleReporter:
    def __init__(self, use_color: bool = True):
        self.use_color = use_color

    def emit(self, report: LeakReport) -> str:
        label = "LEAK" if report.is_leak else "OK"
        color_start = "\033[91m" if report.is_leak and self.use_color else "\033[92m" if self.use_color else ""
        color_end = "\033[0m" if self.use_color else ""
        summary = f"[{label}] score={report.score:.2f} - {report.message}"
        text = f"{color_start}{summary}{color_end}" if self.use_color else summary
        print(text)
        return summary


class JsonReporter:
    def emit(self, report: LeakReport) -> str:
        payload = {
            "is_leak": report.is_leak,
            "score": report.score,
            "message": report.message,
            "samples": [asdict(sample) for sample in report.window.samples],
        }
        text = json.dumps(payload, default=str)
        print(text)
        return text
