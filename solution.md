# Part 1 — Section A

## Q1: Retrieval Fix

**Is increasing `top_k` from 3 to 10 effective?**  
No. There are only eight runbook chunks, so `top_k` is already capped by corpus size. For realistic ticket wording (full body of TKT-001), **no chunk clears `similarity_threshold` (0.85)**, so `retrieve_chunks` returns an empty list regardless of `top_k`. Even if the threshold were lowered, the problem is **embedding scoring**, not how many slots you take after filtering.

**Actual root cause**  
`embed_query` only gets the strong VPN-aligned vector from `QUERY_EMBEDDINGS` when the query matches the canned phrase (including the substring trick where `"vpn"` matches inside `"vpn connection error"`). Phrases like “connect to the VPN” plus “error code 619” fall through to the **uniform fallback vector**, so every chunk scores in a tight band around ~0.62—**below 0.85**—so nothing is retrieved (or, with a lower threshold, **unrelated chunks can rank first**, e.g. DNS).

**Smallest fix**  
In `embed_query`, before the category/uniform fallback, map natural VPN/error language to the existing VPN query vector, e.g. if `"vpn"` or **`"619"`** appears in `query_lower`, `return QUERY_EMBEDDINGS["vpn connection error"]` (one small branch reusing the current embedding, no new vectors). That aligns the query with `net-001-a` / `net-001-b` so the correct chunk clears the threshold.

---

## Q2: Code Review Triage

| # | Verdict | One-sentence rationale |
|---|---------|------------------------|
| **A** | **Real bug that must be fixed** | `conversation_history` is reused across tickets, so prior tickets’ turns leak into later ones and violate isolated context per item. |
| **B** | **Acceptable as-is for this codebase** | `_prune_history` keeps the last N messages and bound context; slice deletion is simple and acceptable at this scale. |
| **C** | **Real bug that must be fixed** | `response.content[0]` may not be a text block after tool use or with multi-block responses, so `.text` can raise or read the wrong block. |
| **D** | **Real bug that must be fixed (for production)** | Without retries, transient network or rate-limit failures fail the whole triage; for a local demo-only path it is tolerable but not production-safe. |
| **E** | **Acceptable as-is for this codebase** | There is only one tool; an `if` dispatcher is clear until several tools force a registry. |
| **F** | **Real bug that must be fixed (for production)** | `params.get()` skips schema validation, so bad types or missing fields slip through; for this small assessment repo it is acceptable, but not for real LLM tool boundaries. |
