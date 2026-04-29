# Part 1 — Section A

## Q1: Retrieval Fix

Increasing `top_k` from 3 to 10 is not the right fix because the issue is query embedding quality, not result count: the query path does not reliably encode the `"error code 619"` signal, so retrieval favors generic VPN chunks.

The smallest effective fix is to make `embed_query()` detect the `619` pattern and return an embedding aligned with the specific error-code chunk (or apply an equivalent targeted lexical boost), so the error-specific runbook ranks first at existing `top_k`.

## Q2: Code Review Triage

- **A (`main.py`) — Real bug, must fix:** sharing one `conversation_history` across independent tickets causes cross-ticket contamination and non-deterministic classification behavior.
- **B (`agent.py`) — Acceptable as-is for this codebase:** naive slicing in `_prune_history` is simple and safe for small bounded histories, though role-aware truncation would be more robust.
- **C (`agent.py`) — Real bug, must fix:** reading `response.content[0].text` without checking block type can raise runtime errors when the first block is not text.
- **D (`agent.py`) — Real bug, must fix:** lack of retries around `messages.create()` makes transient provider/network failures cause avoidable ticket-processing failures.
- **E (`tools.py`) — Acceptable as-is for this codebase:** an `if` dispatcher is fine with one tool today, but should become a registry as tool count grows.
- **F (`tools.py`) — Real bug, must fix:** using `params.get()` without schema validation permits malformed tool payloads and silent bad defaults in production paths.
