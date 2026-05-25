# Solution

## Q1: Retrieval Fix

**Is increasing `top_k` from 3 to 10 effective?**
No. `top_k` limits how many results are returned after passing the similarity threshold. The real problem is that zero chunks pass the threshold in the first place increasing `top_k` on an empty result set does nothing.

**Actual root cause:**
`embed_query()` in `retrieval.py` maps query text to embeddings using substring matching against only 3 hardcoded patterns. If the LLM queries with something like `"VPN error 619"` instead of the exact pattern `"vpn connection error"`, nothing matches and a uniform fallback embedding `[0.25 × 8]` is returned. That embedding scores ~0.6 against all chunks below the `SIMILARITY_THRESHOLD` of 0.85 so `retrieve_chunks()` returns an empty list, the tool returns `"No matching runbook found"`, and the model falls back on generic training knowledge instead of the specific error 619 fix in chunk `net-001-b`.

**Smallest fix:**
Add one entry to `QUERY_EMBEDDINGS` in `retrieval.py`, mapped to `net-001-b`'s embedding:

```python
"619": [0.85, 0.10, 0.06, 0.03, 0.80, 0.12, 0.08, 0.05],
```

Using `"619"` rather than `"error 619"` is important: the ticket says `"error code 619"` and the LLM may phrase its query the same way. `"error 619"` is NOT a substring of `"error code 619"` (the word `"code"` breaks the sequence), so it would still fail to match. `"619"` is a substring of any phrasing — `"error 619"`, `"error code 619"`, `"vpn 619 fix"` — making the match robust. Any such query now returns the correct embedding and scores `net-001-b` above the threshold, surfacing the fix: *"Error 619: port 1723 is blocked."*

---

## Q2: Code Review Triage

**A Conversation history shared across tickets** (`main.py`)
**Real bug.** A single `conversation_history = []` is shared across all tickets, so ticket 2 sees ticket 1's full conversation causing cross-ticket contamination and ordering-dependent results.

**B `_prune_history` uses naive slice deletion** (`agent.py`)
**Real bug.** `del history_list[:-MAX_HISTORY_MESSAGES]` can cut between a tool call and its corresponding tool result, leaving an invalid message sequence that the Anthropic API will reject.

**C `response.content[0].text` accessed without type check** (`agent.py`)
**Real bug.** If the first content block is a `ToolUseBlock` rather than a `TextBlock`, accessing `.text` raises `AttributeError` and crashes the agent.

**D No retry logic on `messages.create()`** (`agent.py`)
**Real bug.** Any transient network error or rate limit silently drops the ticket with no recovery unacceptable in production.

**E Tool dispatch uses `if` instead of a registry** (`tools.py`)
**Acceptable as-is.** There is only one tool; an `if` statement is readable and sufficient at this scale. A registry adds complexity with no benefit here.

**F Tool inputs accessed via `params.get()` without Pydantic validation** (`tools.py`)
**Acceptable as-is.** The tool input schema enforces required fields at the API level, so wild or malformed input is already constrained. Safe enough for a single tool in a controlled codebase.
