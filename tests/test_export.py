from __future__ import annotations

import json

from agent_trace_observability import JsonSpanExporter, OtlpJsonExporter, run_fake_loop


BANNED = ("p95", "error_budget", "slo", "usd", "dollar", "429")


def test_json_list_is_one_trace_and_has_no_vanity_fields() -> None:
    result = run_fake_loop()
    payload = JsonSpanExporter().export(result.spans)
    assert isinstance(payload, list)
    assert {row["trace_id"] for row in payload} == {result.trace_id}
    tool = next(row for row in payload if row["kind"] == "tool")
    assert tool["duration_ms"] == 17.0
    model = next(row for row in payload if row["kind"] == "model")
    assert model["attributes"]["gen_ai.usage.input_tokens"] == 24
    blob = json.dumps(payload).lower()
    for banned in BANNED:
        assert banned not in blob


def test_otlp_shape_uses_hex_ids_and_int_token_fields() -> None:
    result = run_fake_loop()
    payload = OtlpJsonExporter(service_name="lab-agent").export(result.spans)
    resource = payload["resourceSpans"][0]
    assert resource["resource"]["attributes"][0] == {
        "key": "service.name",
        "value": {"stringValue": "lab-agent"},
    }
    spans = resource["scopeSpans"][0]["spans"]
    assert len(spans) == len(result.spans)
    assert all(row["traceId"] == result.trace_id for row in spans)
    assert all(len(row["traceId"]) == 32 for row in spans)
    assert all(len(row["spanId"]) == 16 for row in spans)
    model = next(row for row in spans if row["name"] == "model.invoke")
    tokens = {item["key"]: item["value"] for item in model["attributes"]}
    assert tokens["gen_ai.usage.input_tokens"] == {"intValue": "24"}
    blob = json.dumps(payload).lower()
    for banned in BANNED:
        assert banned not in blob
