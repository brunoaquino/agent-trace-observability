from __future__ import annotations

import pytest

from agent_trace_observability import (
    AgentTracer,
    FakeClock,
    SequentialIds,
    SpanKind,
    SpanStatus,
)
from agent_trace_observability.types import TOKEN_INPUT, TOKEN_OUTPUT, TOKEN_TOTAL


def _tracer() -> tuple[AgentTracer, FakeClock]:
    clock = FakeClock()
    tracer = AgentTracer(service_name="lab", clock=clock, ids=SequentialIds())
    return tracer, clock


def test_one_trace_id_covers_prompt_model_and_tool() -> None:
    tracer, clock = _tracer()
    with tracer.start_run("status of 42?") as run:
        with run.span("model.invoke", kind=SpanKind.MODEL) as model:
            clock.advance_ms(10)
            model.set_tokens(input_tokens=4, output_tokens=2)
        with run.span("tool.call", kind=SpanKind.TOOL, attributes={"tool.name": "get_order"}):
            clock.advance_ms(17)

    ids = {span.trace_id for span in tracer.finished_spans}
    assert ids == {run.trace_id}
    assert len(tracer.finished_spans) == 3
    root = tracer.finished_spans[-1]
    assert root.name == "agent.run"
    assert root.attributes["user.prompt"] == "status of 42?"
    tool = next(span for span in tracer.finished_spans if span.kind is SpanKind.TOOL)
    assert tool.parent_span_id == root.span_id
    assert tool.duration_ms == 17.0


def test_token_fields_live_on_model_spans_only() -> None:
    tracer, clock = _tracer()
    with tracer.start_run("hi") as run:
        with run.span("model.invoke", kind=SpanKind.MODEL) as model:
            clock.advance_ms(1)
            model.set_tokens(input_tokens=24, output_tokens=16)
        with run.span("tool.call", kind=SpanKind.TOOL) as tool:
            clock.advance_ms(1)
            with pytest.raises(TypeError, match="model spans"):
                tool.set_tokens(input_tokens=1, output_tokens=1)

    model = next(span for span in tracer.finished_spans if span.kind is SpanKind.MODEL)
    assert model.attributes[TOKEN_INPUT] == 24
    assert model.attributes[TOKEN_OUTPUT] == 16
    assert model.attributes[TOKEN_TOTAL] == 40


def test_nested_span_parents_to_the_open_model() -> None:
    tracer, clock = _tracer()
    with tracer.start_run("hi") as run:
        with run.span("model.invoke", kind=SpanKind.MODEL) as model:
            with run.span("tool.call", kind=SpanKind.TOOL):
                clock.advance_ms(5)

    tool = next(span for span in tracer.finished_spans if span.kind is SpanKind.TOOL)
    assert tool.parent_span_id == model.span.span_id
    assert tool.trace_id == run.trace_id


def test_exception_marks_the_span_error() -> None:
    tracer, clock = _tracer()
    with tracer.start_run("hi") as run:
        with pytest.raises(RuntimeError, match="boom"):
            with run.span("tool.call", kind=SpanKind.TOOL):
                clock.advance_ms(3)
                raise RuntimeError("boom")

    tool = next(span for span in tracer.finished_spans if span.kind is SpanKind.TOOL)
    assert tool.status is SpanStatus.ERROR
    assert tool.status_message == "boom"
    assert tool.duration_ms == 3.0


def test_span_outside_run_is_a_contract_error() -> None:
    tracer, _ = _tracer()
    run = tracer.start_run("hi")
    with pytest.raises(RuntimeError, match="start_run"):
        run.span("model.invoke", kind=SpanKind.MODEL)
