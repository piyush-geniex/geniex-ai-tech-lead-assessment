"""Confidence scoring for human-review routing in triage.

Confidence mechanism rationale:
- We score confidence using deterministic, inspectable signals from retrieval
  and parse quality instead of model self-confidence.
- This approach is more trustworthy in production because retrieval scores and
  consistency checks are reproducible across runs.
- Trade-off: heuristic thresholds require tuning and may over-escalate some
  borderline tickets, but they reduce the risk of bad auto-classification.
"""

from parser import DEFAULT_VALUES
from retrieval import retrieve_chunks


def _clip(value, low=0.0, high=1.0):
    return max(low, min(high, value))


def evaluate_confidence(
    ticket_text,
    triage_result,
    *,
    review_threshold,
    min_top_score,
    min_margin,
):
    """Return confidence metadata used for human-review gating."""
    evidence = retrieve_chunks(query_text=ticket_text, top_k=2, similarity_threshold=0.0)

    top_chunk, top_score = evidence[0] if evidence else (None, 0.0)
    second_score = evidence[1][1] if len(evidence) > 1 else 0.0
    margin = top_score - second_score

    predicted_category = triage_result.get("category", "other").strip().lower()
    top_category = top_chunk.category if top_chunk else "unknown"
    category_aligned = predicted_category == top_category
    parse_healthy = triage_result.get("summary") != DEFAULT_VALUES["summary"]

    # Weighted deterministic scoring based on signal trustworthiness.
    score = 0.0
    score += 0.45 * _clip(top_score)
    score += 0.20 * _clip(margin / 0.12)
    score += 0.20 if category_aligned else 0.0
    score += 0.15 if parse_healthy else 0.0
    score = round(_clip(score), 3)

    reasons = []
    if top_score < min_top_score:
        reasons.append("weak_retrieval_evidence")
    if margin < min_margin:
        reasons.append("ambiguous_retrieval_ranking")
    if not category_aligned:
        reasons.append("category_mismatch_with_top_evidence")
    if not parse_healthy:
        reasons.append("fallback_summary_detected")
    if score < review_threshold:
        reasons.append("composite_confidence_below_threshold")

    return {
        "confidence_score": score,
        "needs_human_review": bool(reasons),
        "confidence_reasons": reasons,
        "confidence_signals": {
            "top_retrieval_score": round(top_score, 3),
            "retrieval_margin": round(margin, 3),
            "predicted_category": predicted_category,
            "top_evidence_category": top_category,
            "category_aligned": category_aligned,
            "parse_healthy": parse_healthy,
        },
    }
