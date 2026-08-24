from __future__ import annotations

from agent_trace_observability import SpanKind, SpanStatus, run_fake_loop
from agent_trace_observability.types import TOKEN_INPUT, TOKEN_TOTAL


def test_fake_loop_shares_one_trace_from_prompt_to_tool() -> None:
    result = run_fake_loop("What is the status of order 42?")
    assert {span.trace_id for span in result.spans} == {result.trace_id}

    by_kind = {span.kind: span for span in result.spans if span.kind is not SpanKind.MODEL}
    models = [span for span in result.spans if span.kind is SpanKind.MODEL]
    root = next(span for span in result.spans if span.kind is SpanKind.AGENT)
    tool = by_kind[SpanKind.TOOL]
    retrieval = by_kind[SpanKind.RETRIEVAL]

    assert root.attributes["user.prompt"] == "What is the status of order 42?"
    assert tool.parent_span_id == root.span_id
    assert retrieval.parent_span_id == root.span_id
    assert all(model.parent_span_id == root.span_id for model in models)
    assert tool.attributes["tool.name"] == "get_order"
    assert tool.duration_ms == 17.0
    assert retrieval.duration_ms == 8.0
    assert models[0].attributes[TOKEN_INPUT] == 24
    assert models[0].attributes[TOKEN_TOTAL] == 40
    assert models[1].attributes[TOKEN_INPUT] == 40
    assert models[1].attributes[TOKEN_TOTAL] == 62
    assert result.text == "Order 42 is packed and waiting for pickup."


def test_failed_tool_stays_on_the_same_trace() -> None:
    result = run_fake_loop(fail_tool=True)
    tool = next(span for span in result.spans if span.kind is SpanKind.TOOL)
    assert tool.status is SpanStatus.ERROR
    assert tool.status_message == "upstream timeout"
    assert {span.trace_id for span in result.spans} == {result.trace_id}
    assert result.text == "tool failed: upstream timeout"
