### Decision 1: History pruning uses naive slice deletion
**Verdict:** Partially Agree
**Why:** Slice pruning is lightweight and adequate for tiny sessions, but it can accidentally remove paired context boundaries in longer tool loops.
**Alternative:** Keep bounded history using role-aware turn windows (for example preserving complete user-assistant/tool-result units).

### Decision 2: The regex parser extracts FIELD: value pairs from model output
**Verdict:** Disagree
**Why:** Regex parsing of free-form model text is brittle and can silently misparse formatting drift in production.
**Alternative:** Enforce strict structured output (JSON/Pydantic schema) and parse with schema validation.

### Decision 3: The system prompt is stored as a Python constant in prompts.py
**Verdict:** Disagree
**Why:** Hardcoded prompts prevent runtime prompt versioning and fast operational iteration without redeploys.
**Alternative:** Load prompts from a configuration store/service with explicit version control.

### Decision 4: No retry logic on messages.create() calls
**Verdict:** Disagree
**Why:** External LLM calls are failure-prone and need retry/backoff to avoid dropping tickets on transient errors.
**Alternative:** Wrap LLM API calls with bounded exponential-backoff retries at the call site.

### Decision 5: response.content[0].text is accessed without checking block type
**Verdict:** Disagree
**Why:** The content array can contain non-text blocks, so direct `.text` access is unsafe and can raise runtime exceptions.
**Alternative:** Iterate blocks and only read `.text` after confirming `block.type == "text"`.

### Decision 6: The audit log uses a module-level mutable list (_audit_log = [])
**Verdict:** Disagree
**Why:** Module-level mutable state introduces hidden coupling and risks cross-request leakage in concurrent execution.
**Alternative:** Move audit logging into an injected per-run logger/state object.
