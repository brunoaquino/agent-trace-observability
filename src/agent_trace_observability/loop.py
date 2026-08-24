from __future__ import annotations

from dataclasses import dataclass

from agent_trace_observability.clock import FakeClock
from agent_trace_observability.ids import SequentialIds
from agent_trace_observability.tracer import AgentTracer
from agent_trace_observability.types import Span, SpanKind, SpanStatus


@dataclass(frozen=True)
class FakeLoopResult:
    text: str
    trace_id: str
    spans: tuple[Span, ...]


def run_fake_loop(
    prompt: str = "What is the status of order 42?",
    *,
    tracer: AgentTracer | None = None,
    clock: FakeClock | None = None,
    model_latency_ms: float = 40,
    tool_latency_ms: float = 17,
    retrieval_latency_ms: float = 8,
    fail_tool: bool = False,
) -> FakeLoopResult:
    """Scripted model → tool → retrieval → model. No vendor. One `trace_id`."""

    clock = clock or FakeClock()
    tracer = tracer or AgentTracer(
        service_name="lab-agent",
        clock=clock,
        ids=SequentialIds(),
    )

    with tracer.start_run(prompt) as run:
        with run.span(
            "model.invoke",
            kind=SpanKind.MODEL,
            attributes={
                "gen_ai.request.model": "lab-fake",
                "gen_ai.operation.name": "chat",
            },
        ) as model:
            clock.advance_ms(model_latency_ms)
            model.set_tokens(input_tokens=24, output_tokens=16)
            model.set(**{"gen_ai.tool.name": "get_order"})

        with run.span(
            "tool.call",
            kind=SpanKind.TOOL,
            attributes={
                "tool.name": "get_order",
                "tool.arguments.order_id": "42",
            },
        ) as tool:
            clock.advance_ms(tool_latency_ms)
            if fail_tool:
                tool.set_status(SpanStatus.ERROR, "upstream timeout")
            else:
                tool.set(**{"tool.result.status": "packed"})

        with run.span(
            "retrieval",
            kind=SpanKind.RETRIEVAL,
            attributes={
                "retrieval.hits": 1,
                "retrieval.source": "orders/42.md",
            },
        ):
            clock.advance_ms(retrieval_latency_ms)

        with run.span(
            "model.invoke",
            kind=SpanKind.MODEL,
            attributes={
                "gen_ai.request.model": "lab-fake",
                "gen_ai.operation.name": "chat",
            },
        ) as model:
            clock.advance_ms(model_latency_ms)
            model.set_tokens(input_tokens=40, output_tokens=22)

    text = (
        "tool failed: upstream timeout"
        if fail_tool
        else "Order 42 is packed and waiting for pickup."
    )
    return FakeLoopResult(
        text=text,
        trace_id=run.trace_id,
        spans=tracer.finished_spans,
    )
