from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "src" / "agent_trace_observability"

FORBIDDEN_IMPORTS = (
    "token_cost_guard",
    "opentelemetry",
    "prometheus_client",
    "langgraph",
    "langchain",
    "openai",
    "anthropic",
    "httpx",
    "requests",
    "urllib.request",
)

FORBIDDEN_POLICY = (
    "TokenCeiling",
    "def p95",
    "error_budget",
)


def _iter_source() -> list[Path]:
    return [path for path in ROOT.rglob("*.py") if path.name != "__pycache__"]


def test_package_does_not_import_a_vendor_or_the_cost_guard() -> None:
    offenders: list[str] = []
    for path in _iter_source():
        text = path.read_text(encoding="utf-8")
        for needle in FORBIDDEN_IMPORTS:
            if f"import {needle}" in text or f"from {needle}" in text:
                offenders.append(f"{path.relative_to(ROOT)}:{needle}")
    assert offenders == []


def test_package_is_not_a_cost_gate() -> None:
    offenders: list[str] = []
    for path in _iter_source():
        text = path.read_text(encoding="utf-8")
        for needle in FORBIDDEN_POLICY:
            if needle in text:
                offenders.append(f"{path.relative_to(ROOT)}:{needle}")
        if "429" in text:
            offenders.append(f"{path.relative_to(ROOT)}:429")
    assert offenders == []
