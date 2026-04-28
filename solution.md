# Part 1 — Section A

## Q1: Retrieval Fix

Increasing `top_k` from 3 to 10 is not an effective fix because the problem is upstream: `embed_query()` only recognizes a few exact substring patterns, so real ticket phrasing (including "error code 619") often falls back to a generic embedding that does not reliably surface the specific 619 guidance.

The smallest fix is to add a targeted rule in `embed_query()` for `"619"` (or `"error 619"`) that returns the VPN-error embedding, e.g. the same vector used for `"vpn connection error"`, so retrieval is steered to the error-code chunk before ranking and truncation.

## Q2: Code Review Triage

A. **Must fix** — sharing `conversation_history` across tickets in `main.py` creates cross-ticket contamination and order-dependent outputs in batch classification.

B. **Acceptable as-is for this codebase** — `_prune_history` uses a clear, bounded in-place slice deletion that is simple and correct for a small in-memory list.

C. **Must fix** — `response.content[0].text` in `agent.py` assumes the first block is text and can raise at runtime when the API returns a different block type.

D. **Must fix** — lack of retry logic around `messages.create()` makes transient provider/network failures turn into avoidable ticket-processing failures.

E. **Acceptable as-is for this codebase** — an `if` dispatcher in `tools.py` is pragmatic and readable with only one tool, though a registry is better when tool count grows.

F. **Must fix** — using `params.get()` without schema validation allows malformed tool inputs to pass silently and can degrade retrieval quality or produce hidden failures.
