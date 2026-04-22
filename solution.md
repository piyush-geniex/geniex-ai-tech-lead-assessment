# Part 1 — Solution

## Q1: Retrieval Fix

Increasing top_k from 3 to 10 is not an effective fix because the failure is ranking quality, not depth.  
embed_query() does not reliably map "error code 619" to an identifier-specific embedding, so the generic VPN chunk can score above the Error 619 chunk and remain the first guidance the model sees.

The smallest fix is to add an explicit "error 619" query pattern so the identifier-specific chunk is ranked first; this directly closes the identifier matching gap without broadening retrieval scope.

## Q2: Code Review Triage

- **A — Real bug that must be fixed:** Shared conversation history across tickets violates isolation and can leak prior-ticket context into subsequent classifications.
- **B — Acceptable as-is for this codebase:** Naive slice pruning is simplistic but acceptable in this small single-threaded exercise, provided message count remains bounded.
- **C — Real bug that must be fixed:** Accessing response.content[0].text without block-type checks can raise runtime errors when the first block is non-text.
- **D — Real bug that must be fixed:** Missing retries/backoff on messages.create() creates avoidable failures under transient provider or network issues.
- **E — Real bug that must be fixed:** if-based dispatch is not scalable and does not meet the required registry-based tool architecture.
- **F — Real bug that must be fixed:** Tool inputs read via .get() without schema validation allow malformed or hallucinated arguments to execute unchecked.

## Part 2 Implementation

I implemented a deterministic confidence gate that flags uncertain tickets with 'needs_human_review: true' using retrieval evidence strength, ranking ambiguity (top-1 vs top-2 margin), category-evidence alignment, and parse health instead of model self-reported confidence. This approach was chosen because these signals are auditable and stable in production, with the explicit trade-off that conservative thresholds can increase human-review volume on borderline cases.
