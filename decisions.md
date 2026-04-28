### Decision 1: History pruning uses naive slice deletion

**Verdict:** Partially Agree
**Why:** The approach is simple and deterministic, but it can discard important long-range context without preserving semantic relevance.
**Alternative:** Keep a fixed short window plus a rolling structured summary of prior tool outcomes and key ticket facts.

### Decision 2: The regex parser extracts FIELD: value pairs from model output

**Verdict:** Disagree
**Why:** Regex parsing of free text is brittle and can silently mis-parse when the model adds formatting variation.
**Alternative:** Require strict JSON output and validate with a schema before accepting the classification.

### Decision 3: The system prompt is stored as a Python constant in prompts.py

**Verdict:** Disagree
**Why:** Hardcoded prompts block runtime versioning and force code deploys for prompt iteration.
**Alternative:** Load prompts from a configuration store with explicit versioning and rollback support.

### Decision 4: No retry logic on messages.create() calls

**Verdict:** Disagree
**Why:** External API calls fail transiently in production and no retry causes avoidable ticket loss.
**Alternative:** Add bounded retries with exponential backoff and jitter around each model call.

### Decision 5: response.content[0].text is accessed without checking block type

**Verdict:** Disagree
**Why:** Assuming the first block is text is unsafe and can raise runtime errors on non-text blocks.
**Alternative:** Iterate blocks, select `type == "text"`, and raise a controlled error if no text block exists.

### Decision 6: The audit log uses a module-level mutable list (\_audit_log = [])

**Verdict:** Partially Agree
**Why:** It is convenient for a single-process demo but introduces hidden shared state and test-order coupling.
**Alternative:** Inject an audit logger object per run or per request scope to avoid global mutable state.
