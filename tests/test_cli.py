from __future__ import annotations

import json

from agent_trace_observability.__main__ import main


def test_cli_prints_a_json_span_list(capsys) -> None:
    assert main(["--format", "json", "--prompt", "order 42"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert isinstance(payload, list)
    assert {row["trace_id"] for row in payload} == {payload[0]["trace_id"]}
    assert any(row["kind"] == "tool" for row in payload)
    root = next(row for row in payload if row["name"] == "agent.run")
    assert root["attributes"]["user.prompt"] == "order 42"


def test_cli_otlp_and_failed_tool(capsys) -> None:
    assert main(["--format", "otlp", "--fail-tool"]) == 1
    payload = json.loads(capsys.readouterr().out)
    spans = payload["resourceSpans"][0]["scopeSpans"][0]["spans"]
    tool = next(row for row in spans if row["name"] == "tool.call")
    assert tool["status"]["code"] == 2
    assert {row["traceId"] for row in spans} == {spans[0]["traceId"]}
