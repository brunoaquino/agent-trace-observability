from __future__ import annotations

import time
from typing import Protocol


class Clock(Protocol):
    def now_ns(self) -> int:
        """Unix time in nanoseconds. Injected so tests do not sleep."""


class SystemClock:
    def now_ns(self) -> int:
        return time.time_ns()


class FakeClock:
    """Monotonic lab clock. Advance explicitly; never sleeps."""

    def __init__(self, start_ns: int = 1_700_000_000_000_000_000) -> None:
        self._now = start_ns

    def now_ns(self) -> int:
        return self._now

    def advance_ms(self, milliseconds: float) -> None:
        if milliseconds < 0:
            raise ValueError("clock cannot move backwards")
        self._now += int(milliseconds * 1_000_000)
