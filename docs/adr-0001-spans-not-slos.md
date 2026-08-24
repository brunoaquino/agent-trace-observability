# ADR 0001 — Spans, not SLOs

- Status: accepted
- Date: 2026-08-24
- Author: Bruno Carvalho de Aquino

## Context

An agent that works in a notebook disappears in production. The model
call, the tool, and the retrieval each have a duration and a token
count, but they do not share an identifier. Operators page on a 5xx
from the HTTP edge and cannot say which tool hung.

The usual over-correction is to invent a dashboard: "tool p95 =
[FILL IN] ms", "token SLO = [FILL IN]%". Those numbers are not in this
repository. A span is a measurement. An SLO is a policy. Mixing them
is how vanity metrics get into a README.

[`token-cost-guard`](https://github.com/brunoaquino/token-cost-guard)
already owns the cost *gate*: count, trim, refuse, 429. Cloning that
proxy here would give the portfolio two ceilings and no trace.

## Decision

1. One `trace_id` covers the user prompt, every model step, every tool
   call, and retrieval. Parent/child is a stack, not a convention.
2. Token counts are **attributes** on model spans
   (`gen_ai.usage.input_tokens`, `output_tokens`, `total_tokens`).
   They are not a ceiling, not a Prometheus SLO, and not a dollar
   figure.
3. Tool latency is the tool span's `duration_ms`. There is no p95
   helper. Aggregate in the backend that already has a time series.
4. Export two shapes: a flat JSON list (diffable, eval-friendly) and
   an OTLP-shaped `resourceSpans` object. This package does not open a
   socket and does not ship a collector.
5. Tests drive a fake loop. No paid API. A failed tool is a span with
   `status=error`, still under the same `trace_id`.

## Consequences

- A Head of Platform can follow one id from the prompt to the tool
  without a vendor SDK.
- Operators who want a token *budget* still call `token-cost-guard`
  before the request. This repo will not 429.
- Anyone who publishes a p95 or a "N% cheaper" figure from this lab
  is inventing a number. Production latency stays `[FILL IN]`.
- OTLP here is a payload shape. Wiring it to a collector is a later
  transport decision, not a dependency of this library.
