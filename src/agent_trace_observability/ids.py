from __future__ import annotations

import os
from typing import Protocol


class IdFactory(Protocol):
    def trace_id(self) -> str:
        """32-character lowercase hex (16 bytes)."""

    def span_id(self) -> str:
        """16-character lowercase hex (8 bytes)."""


class RandomIds:
    def trace_id(self) -> str:
        return os.urandom(16).hex()

    def span_id(self) -> str:
        return os.urandom(8).hex()


class SequentialIds:
    """Deterministic hex ids for tests and the CLI. Still OTLP-legal."""

    def __init__(self) -> None:
        self._traces = 0
        self._spans = 0

    def trace_id(self) -> str:
        self._traces += 1
        return f"{self._traces:032x}"

    def span_id(self) -> str:
        self._spans += 1
        return f"{self._spans:016x}"
