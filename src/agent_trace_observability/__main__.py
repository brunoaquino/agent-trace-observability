from __future__ import annotations

import argparse
import json

from agent_trace_observability.export import JsonSpanExporter, OtlpJsonExporter
from agent_trace_observability.loop import run_fake_loop


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Run a fake agent loop and print spans. JSON list or OTLP-shaped. "
            "No paid API, no cost gate."
        ),
    )
    parser.add_argument(
        "--prompt",
        default="What is the status of order 42?",
        help="User prompt recorded on the root span.",
    )
    parser.add_argument(
        "--format",
        choices=("json", "otlp"),
        default="json",
        help="json = flat span list. otlp = resourceSpans payload (shape only).",
    )
    parser.add_argument(
        "--fail-tool",
        action="store_true",
        help="Mark the tool span as error (status=error). Still one trace_id.",
    )
    args = parser.parse_args(argv)

    result = run_fake_loop(args.prompt, fail_tool=args.fail_tool)
    if args.format == "otlp":
        payload = OtlpJsonExporter(service_name="lab-agent").export(result.spans)
    else:
        payload = JsonSpanExporter().export(result.spans)
    print(json.dumps(payload, indent=2))
    return 1 if args.fail_tool else 0


if __name__ == "__main__":
    raise SystemExit(main())
