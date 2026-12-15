"""Structural citation validity and semantic evidence correctness, scored separately."""

def hunks(diff):
    return [h for h in diff.split("\n@@") if h.strip()] if diff.startswith("@@") else []


def structural_valid(out, entry, diff):
    quote, hunk = out.get("rule_quote") or "", (out.get("evidence") or {}).get("hunk")
    return bool(quote) and quote in entry and isinstance(hunk, int) and 0 <= hunk < len(hunks(diff))


def span_iou(a, b):
    inter = max(0, min(a[1], b[1]) - max(a[0], b[0]))
    union = max(a[1], b[1]) - min(a[0], b[0])
    return inter / union if union else 0.0


def semantic_scores(out, entry, gold, iou_threshold=0.5):
    """gold: {"clause": (start, end) char span in entry, "lines": [decisive diff line numbers]}."""
    quote = out.get("rule_quote") or ""
    start = entry.find(quote) if quote else -1
    clause_iou = span_iou((start, start + len(quote)), gold["clause"]) if start >= 0 else 0.0
    lines_hit = bool(set((out.get("evidence") or {}).get("lines") or []) & set(gold["lines"]))
    return {"clause_iou": clause_iou, "lines_hit": lines_hit, "correct": clause_iou >= iou_threshold and lines_hit}
