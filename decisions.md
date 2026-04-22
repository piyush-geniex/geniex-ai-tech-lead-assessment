### Decision 1: History pruning uses naive slice deletion
**Verdict:** Partially Agree

**Why:** Bounding history is required, but naive slicing can cut tool-call turn boundaries and degrade decision quality under longer exchanges.

**Alternative:** Prune by complete turns (user + assistant + tool_result) to preserve context integrity while enforcing a hard cap.

### Decision 2: The regex parser extracts 'FIELD: value' pairs from model output
**Verdict:** Disagree

**Why:** Regex parsing of free-form output is brittle and fails under benign formatting drift.

**Alternative:** Require schema-constrained structured output (JSON/Pydantic) and validate before accepting results.

### Decision 3: The system prompt is stored as a Python constant in prompts.py
**Verdict:** Disagree

**Why:** Hardcoded prompts block runtime versioning and slow safe iteration.

**Alternative:** Move prompts to a versioned configuration layer so updates do not require code deployment.

### Decision 4: No retry logic on messages.create() calls
**Verdict:** Disagree

**Why:** External LLM calls are transiently unreliable, so no retry policy causes preventable ticket failures.

**Alternative:** Add bounded exponential backoff retries (with jitter) at the API call boundary.

### Decision 5: response.content[0].text is accessed without checking block type
**Verdict:** Disagree

**Why:** Provider responses can start with non-text blocks, so direct .text access is an unsafe assumption.

**Alternative:** Iterate blocks, extract only type == "text", and raise a clear error if no text block is present.

### Decision 6: The audit log uses a module-level mutable list (_audit_log = [])
**Verdict:** Disagree

**Why:** Module-level mutable state creates hidden coupling across sessions and is unsafe for concurrent or test-isolated execution.

**Alternative:** Use an injected per-session audit logger dependency owned by the caller.
