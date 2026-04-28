# Part 1 — Section A

## Q1: Retrieval Fix

Increasing `top_k` from 3 to 10 is not the right fix, because the issue is not recall depth but query embedding specificity: `embed_query()` matches generic patterns first and does not explicitly prioritize `error 619`, so the query vector can bias toward generic VPN chunks.

**Root cause:** retrieval is driven by coarse, hardcoded query-pattern embeddings, and the phrase-level matching logic can return a generic embedding before a more specific error-code intent is represented.

**Smallest effective fix:** add a specific `"error 619"` (or `"error code 619"`) pattern embedding mapped close to the `net-001-b` chunk and ensure pattern matching prioritizes the most specific pattern first (e.g., longest-match-first in `embed_query()`).

---

## Q2: Code Review Triage

| Issue                                                           | Verdict                                | Why                                                                                                                         |
| --------------------------------------------------------------- | -------------------------------------- | --------------------------------------------------------------------------------------------------------------------------- |
| A. Conversation history shared across tickets (`main.py`)       | **Real bug — must fix**                | Cross-ticket context contamination can cause incorrect classifications and leak prior ticket details into later inferences. |
| B. `_prune_history` uses naive slice deletion (`agent.py`)      | **Acceptable as-is for this codebase** | For a small in-memory demo pipeline, slice-based truncation is simple, deterministic, and operationally sufficient.         |
| C. `response.content[0].text` without type check (`agent.py`)   | **Real bug — must fix**                | Non-text content blocks can appear and cause runtime failures when `.text` is accessed blindly.                             |
| D. No retry logic on `messages.create()` (`agent.py`)           | **Real bug — must fix**                | Transient provider/network failures are common and can drop tickets without retries.                                        |
| E. Tool dispatch uses `if` instead of registry (`tools.py`)     | **Acceptable as-is for this codebase** | With one tool today, a registry adds architectural overhead without immediate functional benefit.                           |
| F. Tool inputs via `params.get()` without Pydantic (`tools.py`) | **Acceptable as-is for this codebase** | In this constrained demo, lightweight dict access is tolerable, though schema validation should be added before production. |
