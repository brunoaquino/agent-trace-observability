from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from agent_trace_observability.types import Span, SpanKind, SpanStatus

# OTLP proto JSON: SPAN_KIND_INTERNAL=1, SPAN_KIND_CLIENT=3.
# Model/tool/retrieval are outbound calls from the agent process.
_OTLP_KIND = {
    SpanKind.AGENT: 1,
    SpanKind.INTERNAL: 1,
    SpanKind.MODEL: 3,
    SpanKind.TOOL: 3,
    SpanKind.RETRIEVAL: 3,
}

# STATUS_CODE_UNSET=0, OK=1, ERROR=2
_OTLP_STATUS = {
    SpanStatus.UNSET: 0,
    SpanStatus.OK: 1,
    SpanStatus.ERROR: 2,
}


def _otlp_value(value: Any) -> dict[str, Any]:
    if isinstance(value, bool):
        return {"boolValue": value}
    if isinstance(value, int) and not isinstance(value, bool):
        return {"intValue": str(value)}
    if isinstance(value, float):
        return {"doubleValue": value}
    return {"stringValue": str(value)}


class JsonSpanExporter:
    """A flat list. Easy to diff, easy to feed a later eval harness."""

    def export(self, spans: Sequence[Span]) -> list[dict[str, Any]]:
        return [span.as_dict() for span in spans]


class OtlpJsonExporter:
    """OTLP-shaped JSON. Shape only — this package does not open a socket."""

    def __init__(self, *, service_name: str = "agent", scope_version: str = "0.1.0") -> None:
        self.service_name = service_name
        self.scope_version = scope_version

    def export(self, spans: Sequence[Span]) -> dict[str, Any]:
        return {
            "resourceSpans": [
                {
                    "resource": {
                        "attributes": [
                            {
                                "key": "service.name",
                                "value": {"stringValue": self.service_name},
                            }
                        ]
                    },
                    "scopeSpans": [
                        {
                            "scope": {
                                "name": "agent-trace-observability",
                                "version": self.scope_version,
                            },
                            "spans": [self._span(span) for span in spans],
                        }
                    ],
                }
            ]
        }

    def _span(self, span: Span) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "traceId": span.trace_id,
            "spanId": span.span_id,
            "name": span.name,
            "kind": _OTLP_KIND[span.kind],
            "startTimeUnixNano": str(span.start_time_unix_nano),
            "endTimeUnixNano": str(span.end_time_unix_nano or 0),
            "attributes": [
                {"key": key, "value": _otlp_value(value)}
                for key, value in span.attributes.items()
            ],
            "status": {"code": _OTLP_STATUS[span.status]},
        }
        if span.parent_span_id:
            payload["parentSpanId"] = span.parent_span_id
        if span.status_message:
            payload["status"]["message"] = span.status_message
        return payload
