# agent-trace-observability

**One `trace_id` from the prompt to the tool.** Model steps, tool
calls, and retrieval are spans. Token counts are *fields* on the model
span. Tool latency is the span's duration. There is no fake p95 and no
token SLO in this repository.

Bruno Carvalho de Aquino — AI/Platform Engineer · DevOps · SRE

This is the trace half of agent cost. It complements
[`token-cost-guard`](https://github.com/brunoaquino/token-cost-guard)
(count, trim, refuse). That repo is the gate. This repo is the
timeline. If a percentile is not produced from a production series, it
is `[FILL IN]`.

## Problem

Agents fail in the dark before they fail in the bill.

A notebook prints the last model message. Production needs the same
contract HTTP already has: a shared identifier, a start, an end, and
attributes you can query. Without that, "the tool was slow" is a
feeling and "we saved [FILL IN]% tokens" is a slide.

Two mistakes show up in the same week:

| Mistake | What it looks like | What this repo does |
|---|---|---|
| No shared id | Model log in one system, tool log in another | One `trace_id` on every span |
| Tokens as a vanity SLO | A gauge named `token_slo` with no budget owner | Tokens are attributes. The ceiling lives in `token-cost-guard` |
| Invented p95 | README quotes a latency from one happy path | Duration is per span. Aggregates stay `[FILL IN]` |

A model in production is a distributed system. The inner loop still
owes a trace.

## Constraints

- Python 3.11+. Zero runtime dependencies. Typed public surface.
- Tests drive `run_fake_loop`. No paid API. CI blanks vendor keys.
- Token helpers only accept **model** spans. Putting a token count on
  a tool span is a `TypeError`, not a silent gauge.
- Export is a payload: JSON list or OTLP-shaped `resourceSpans`. This
  package does not open a socket and does not ship Jaeger.
- No invented dollar, p95, error-budget, or "N% saved" figures.

## Architecture

```mermaid
flowchart TB
  prompt[User prompt] --> root[agent.run]
  root --> model1[model.invoke]
  root --> tool[tool.call]
  root --> retrieval[retrieval]
  root --> model2[model.invoke]
  model1 --> tokens["gen_ai.usage.* fields"]
  tool --> latency["duration_ms"]
  root --> json[JSON span list]
  root --> otlp[OTLP-shaped resourceSpans]
```

```
prompt
  └─ agent.run                 trace_id = T
       ├─ model.invoke         tokens as attributes
       ├─ tool.call            latency = duration
       ├─ retrieval            hits as attributes
       └─ model.invoke         tokens as attributes
```

```python
from agent_trace_observability import (
    AgentTracer,
    FakeClock,
    JsonSpanExporter,
    SequentialIds,
    SpanKind,
)

clock = FakeClock()
tracer = AgentTracer(service_name="support-agent", clock=clock, ids=SequentialIds())

with tracer.start_run("What is the status of order 42?") as run:
    with run.span("model.invoke", kind=SpanKind.MODEL) as model:
        clock.advance_ms(40)
        model.set_tokens(input_tokens=24, output_tokens=16)
    with run.span("tool.call", kind=SpanKind.TOOL, attributes={"tool.name": "get_order"}):
        clock.advance_ms(17)

spans = JsonSpanExporter().export(tracer.finished_spans)
# every row shares run.trace_id — including the tool
```

Short ADR: [`docs/adr-0001-spans-not-slos.md`](docs/adr-0001-spans-not-slos.md).

## Complements `token-cost-guard`

| Concern | `token-cost-guard` | this repo |
|---|---|---|
| When | before the vendor call | during / after the turn |
| Token numbers | ceiling, trim, refuse | fields on the model span |
| Failure signal | 429 | span `status=error` |
| Latency | not its job | `duration_ms` on each span |
| Export | Prometheus counters / JSON lines | JSON list or OTLP-shaped JSON |
| Policy | yes (hard stop) | no (observe only) |

Do not clone the proxy here. A trace that also 429s is two products
in one package, and neither is clear.

Sibling runtimes that should emit this shape:
[`agent-tool-runtime`](https://github.com/brunoaquino/agent-tool-runtime)
(the loop),
[`langgraph-production-scaffold`](https://github.com/brunoaquino/langgraph-production-scaffold)
(the graph). Offline checks that *consume* traces:
[`agent-eval-harness`](https://github.com/brunoaquino/agent-eval-harness).

## What is in here

| Path | Role |
|---|---|
| `src/agent_trace_observability/tracer.py` | `AgentTracer` + nested spans |
| `src/agent_trace_observability/export.py` | JSON list and OTLP-shaped payload |
| `src/agent_trace_observability/loop.py` | Fake model → tool → retrieval → model |
| `src/agent_trace_observability/clock.py` | `FakeClock` so tests do not sleep |
| `docs/adr-0001-spans-not-slos.md` | Why tokens are fields |

## Run

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
pytest
python -m agent_trace_observability --format json
python -m agent_trace_observability --format otlp
```

The CLI always uses the fake loop. It does not read a vendor key.
`--fail-tool` marks the tool span as `error` and exits `1`. The
`trace_id` does not change.

Production tool p95: `[FILL IN]`.
Production tokens per turn: `[FILL IN]`.

## What this is not

- **Not `token-cost-guard`.** No ceiling, no trim, no 429, no
  Prometheus SLO. Token spend as policy is the other repo.
- **Not an OTEL SDK.** No `TracerProvider`, no batch processor, no
  gRPC exporter. The OTLP document is a shape you can POST later.
- **Not a collector.** No Jaeger, Tempo, or Grafana in this tree.
  [`observability-as-code`](https://github.com/brunoaquino/observability-as-code)
  is the stack. This is the agent payload.
- **Not a promise that production got faster.** There is no
  production series here. Measured tool p95: `[FILL IN]`.
- **Not a billing export.** No USD, no vendor price table.

## What I would not do

- Publish a p95 from the fake loop and call it capacity planning.
- Put a token ceiling in this package so the portfolio shows two
  gates and no timeline.
- Treat token count as a Prometheus SLO here. That number has no
  owner and no burn.
- Open a socket to "be production-grade". Transport is a later
  adapter; the span list is the contract.
- Log the raw tool payload as an attribute when it can hold a
  secret. The lab records `tool.result.status`, not a dump.

## License

Apache-2.0. Copyright 2026 Bruno Carvalho de Aquino.
