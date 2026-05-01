#### Q1: Retrieval Fix

Increasing `top_k` from 3 to 10 is not the right fix.

The correct runbook chunk for **Error 619** is already being retrieved within the current `top_k=3`. So this is not primarily a retrieval recall problem. Increasing `top_k` would mostly add more noise and token usage without guaranteeing better answers.

There is likely some ranking overlap because the generic VPN chunk and the Error 619 chunk have very similar embeddings, but with only 3 retrieved chunks, the LLM should still be able to read all retrieved context and select the most relevant remediation. That suggests the bigger issue is in how the prompt guides generation.

Another contributing factor is chunking: the troubleshooting flow is split into separate chunks (`general VPN steps` vs `Error 619 remediation`), which weakens context continuity. However, reworking chunking is a larger architectural change.

The quickest and smallest fix is to improve the prompt instruction, especially this line:

> **Current Prompt**
>
> `SUMMARY: <one sentence summary including the recommended first troubleshooting step>`

This biases the model toward generic “first troubleshooting steps” instead of selecting the most specific remediation from the retrieved context.

A minimal prompt update would be:

> **Updated Prompt**
>
> `SUMMARY: <one sentence summary including the most relevant troubleshooting step based on retrieved runbooks>`

Optionally, we can strengthen it further with an additional instruction:

> `When multiple runbook chunks are retrieved, prioritize the most specific troubleshooting guidance relevant to the ticket.`

## Why this is the best minimal fix

- retrieval recall is already good
- only 3 chunks are being retrieved
- no retrieval/indexing changes are needed
- no hardcoded error-code logic is introduced
- it improves how the LLM uses retrieved context rather than changing retrieval behavior itself

#### Q2: Code Review Triage

| # | Verdict | Explanation |
|---|---|---|
| A | **Real bug that must be fixed** | Conversation history should never be shared across tickets because it can leak context between users/tickets and creates a clear session isolation problem. |
| B | **Acceptable as-is for this codebase** | The slice-based pruning is simple but completely fine for a small in-memory history list where scale and performance are not major concerns. |
| C | **Real bug that must be fixed** | Accessing `response.content[0].text` directly assumes the response always contains a text payload, which can lead to runtime failures on unexpected model responses. |
| D | **Acceptable as-is for this codebase** | Retry handling would improve resiliency, but for a lightweight/internal workflow this is more of a production-hardening improvement than a blocking bug. |
| E | **Acceptable as-is for this codebase** | An `if`-based tool dispatch is readable and maintainable when the number of tools are small, so introducing a registry now would be unnecessary abstraction. |
| F | **Real bug that should be fixed** | Relying on `params.get()` without proper validation makes it easy for invalid or incomplete tool inputs to silently pass through and cause inconsistent behavior later. |