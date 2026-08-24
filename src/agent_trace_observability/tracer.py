from __future__ import annotations

from collections.abc import Mapping
from types import TracebackType
from typing import Any

from agent_trace_observability.clock import Clock, SystemClock
from agent_trace_observability.ids import IdFactory, RandomIds
from agent_trace_observability.types import (
    TOKEN_INPUT,
    TOKEN_OUTPUT,
    TOKEN_TOTAL,
    Span,
    SpanKind,
    SpanStatus,
)


class SpanHandle:
    """Open span. Token helpers refuse anything that is not a model step."""

    def __init__(
        self,
        span: Span,
        *,
        clock: Clock,
        stack: list[Span],
        record: Any,
    ) -> None:
        self._span = span
        self._clock = clock
        self._stack = stack
        self._record = record
        self._entered = False

    @property
    def span(self) -> Span:
        return self._span

    def set(self, **attributes: Any) -> None:
        self._span.attributes.update(attributes)

    def set_tokens(self, *, input_tokens: int, output_tokens: int) -> None:
        if self._span.kind is not SpanKind.MODEL:
            raise TypeError("token counts are fields on model spans, not a global SLO")
        if input_tokens < 0 or output_tokens < 0:
            raise ValueError("token counts cannot be negative")
        self._span.attributes[TOKEN_INPUT] = input_tokens
        self._span.attributes[TOKEN_OUTPUT] = output_tokens
        self._span.attributes[TOKEN_TOTAL] = input_tokens + output_tokens

    def set_status(self, status: SpanStatus, message: str = "") -> None:
        self._span.status = status
        self._span.status_message = message

    def __enter__(self) -> SpanHandle:
        self._span.start_time_unix_nano = self._clock.now_ns()
        self._stack.append(self._span)
        self._entered = True
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> bool:
        if not self._entered:
            return False
        if exc is not None and self._span.status is not SpanStatus.ERROR:
            self._span.status = SpanStatus.ERROR
            self._span.status_message = str(exc)
        elif self._span.status is SpanStatus.UNSET:
            self._span.status = SpanStatus.OK
        self._span.end_time_unix_nano = self._clock.now_ns()
        self._stack.pop()
        self._record(self._span)
        return False


class AgentRun:
    """One agent invocation. Children share the root `trace_id`."""

    def __init__(
        self,
        *,
        trace_id: str,
        name: str,
        kind: SpanKind,
        attributes: Mapping[str, Any],
        clock: Clock,
        ids: IdFactory,
        record: Any,
    ) -> None:
        self.trace_id = trace_id
        self._clock = clock
        self._ids = ids
        self._record = record
        self._stack: list[Span] = []
        root = Span(
            trace_id=trace_id,
            span_id=ids.span_id(),
            parent_span_id=None,
            name=name,
            kind=kind,
            start_time_unix_nano=0,
            attributes=dict(attributes),
        )
        self._root = SpanHandle(root, clock=clock, stack=self._stack, record=record)

    @property
    def root_span_id(self) -> str:
        return self._root.span.span_id

    def span(
        self,
        name: str,
        *,
        kind: SpanKind,
        attributes: Mapping[str, Any] | None = None,
    ) -> SpanHandle:
        if not self._stack:
            raise RuntimeError("open the run with `with tracer.start_run(...)` first")
        parent = self._stack[-1]
        child = Span(
            trace_id=self.trace_id,
            span_id=self._ids.span_id(),
            parent_span_id=parent.span_id,
            name=name,
            kind=kind,
            start_time_unix_nano=0,
            attributes=dict(attributes or {}),
        )
        return SpanHandle(child, clock=self._clock, stack=self._stack, record=self._record)

    def __enter__(self) -> AgentRun:
        self._root.__enter__()
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> bool:
        return self._root.__exit__(exc_type, exc, tb)


class AgentTracer:
    """In-process tracer. No collector, no socket, no cost gate."""

    def __init__(
        self,
        *,
        service_name: str = "agent",
        clock: Clock | None = None,
        ids: IdFactory | None = None,
    ) -> None:
        self.service_name = service_name
        self._clock = clock or SystemClock()
        self._ids = ids or RandomIds()
        self._finished: list[Span] = []

    @property
    def finished_spans(self) -> tuple[Span, ...]:
        return tuple(self._finished)

    def start_run(
        self,
        prompt: str,
        *,
        name: str = "agent.run",
        attributes: Mapping[str, Any] | None = None,
    ) -> AgentRun:
        attrs = dict(attributes or {})
        attrs.setdefault("user.prompt", prompt)
        return AgentRun(
            trace_id=self._ids.trace_id(),
            name=name,
            kind=SpanKind.AGENT,
            attributes=attrs,
            clock=self._clock,
            ids=self._ids,
            record=self._finished.append,
        )
