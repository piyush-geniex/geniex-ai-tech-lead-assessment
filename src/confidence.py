"""Deterministic confidence scoring for triage classifications.

Confidence note:
- Confidence is determined from parser completeness and retrieval evidence:
  missing fields, absent or weak runbook matches, category mismatch, and
  cross-category retrieval ambiguity reduce the score.
- This is preferred over model self-reported confidence because these signals
  are auditable, deterministic, and tied to evidence the system already uses.
- The trade-off is that borderline tickets may be reviewed more often, but that
  is safer than auto-classifying weakly supported or malformed outputs.
"""

HUMAN_REVIEW_THRESHOLD = 0.8
STRONG_RETRIEVAL_SCORE = 0.85
AMBIGUOUS_MARGIN = 0.03


def evaluate_confidence(classification, parse_metadata, retrieval_evidence):
    """Return confidence fields for a parsed classification."""
    score = 1.0
    reasons = []

    missing_fields = parse_metadata.get("missing_fields", [])
    if missing_fields:
        score -= 0.35
        reasons.append(
            "missing parsed fields: " + ", ".join(sorted(missing_fields))
        )

    if not retrieval_evidence:
        score -= 0.4
        reasons.append("no matching runbook evidence")
    else:
        top_chunk, top_score = retrieval_evidence[0]
        if top_score < STRONG_RETRIEVAL_SCORE:
            score -= 0.25
            reasons.append(f"weak retrieval score: {top_score:.2f}")

        category = classification.get("category")
        if category and category != top_chunk.category:
            score -= 0.25
            reasons.append(
                f"classification category '{category}' does not match "
                f"top runbook category '{top_chunk.category}'"
            )

        if len(retrieval_evidence) > 1:
            second_chunk, second_score = retrieval_evidence[1]
            same_category = top_chunk.category == second_chunk.category
            close_scores = (top_score - second_score) < AMBIGUOUS_MARGIN
            if close_scores and not same_category:
                score -= 0.15
                reasons.append(
                    "top retrieval results are close across different categories"
                )

    score = max(0.0, min(1.0, round(score, 2)))
    if not reasons:
        reasons.append("complete parse with strong matching runbook evidence")

    return {
        "confidence_score": score,
        "needs_human_review": score < HUMAN_REVIEW_THRESHOLD,
        "confidence_reasons": reasons,
    }
