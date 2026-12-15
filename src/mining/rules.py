"""Heuristics for splitting an instruction file into rule lines and matching a citation to a line."""
import re

DIRECTIVE = re.compile(r"\b(must|never|always|should|shall|do not|don't|avoid|prefer|use|required?|only|no |forbid|prohibit|ensure|keep|make sure)\b", re.I)
WORD = re.compile(r"[A-Za-z_][A-Za-z0-9_]{2,}")
STOP = set("the and for with that this from are was were you your our have has not but all any can will into use using per should must when then than also only each such its it's they them their there here what which who how via more most less very just like over under".split())
CITE_RE = re.compile(
    r"(?:\bper\b|violat\w*|according to|(?:as )?required by|compl(?:y|ying|iance|iant) with|in line with|align\w* with|"
    r"follow\w*|against|(?:rules?|conventions?|guidelines?|policy|standards?) (?:in|from|of))\s+(?:the\s+)?(?:project'?s?\s+|repo\w*'?s?\s+)?"
    r"[`'\"*]?(?:\.github/)?(AGENTS\.md|CLAUDE\.md|GEMINI\.md|copilot-instructions(?:\.md)?|\.cursorrules)"
    r"|(AGENTS\.md|CLAUDE\.md|GEMINI\.md|copilot-instructions(?:\.md)?|\.cursorrules)[`'\"*]?\s+"
    r"(?:says|states|requires|mandates|forbids|prohibits|rule|conventions?|guidelines?|policy|requirement)", re.I)


def toks(s):
    return {w.lower() for w in WORD.findall(s) if w.lower() not in STOP}


def rule_lines(text):
    """Candidate rule lines: (1-based line number, stripped text), skipping fenced code and headings."""
    out, fenced = [], False
    for i, raw in enumerate(text.splitlines(), 1):
        s = raw.strip()
        if s.startswith("```"):
            fenced = not fenced
            continue
        if fenced or not s or s.startswith("#") or s.startswith("|--") or len(s) < 12:
            continue
        body = re.sub(r"^([-*+]|\d+[.)])\s+", "", s)
        if re.match(r"^([-*+]|\d+[.)])\s+", s) or DIRECTIVE.search(body):
            out.append((i, s))
    return out


def citation_context(text):
    """Sentences mentioning an instruction file plus quoted fragments in the PR/commit text."""
    parts = re.split(r"(?<=[.!?\n])\s+", text)
    idx = [i for i, x in enumerate(parts) if re.search(r"AGENTS\.md|CLAUDE\.md|GEMINI\.md|copilot-instructions|cursorrules", x, re.I)]
    sents = [parts[i] for i in idx]
    near = " ".join(parts[j] for j in sorted({k for i in idx for k in (i, i + 1) if k < len(parts)}))
    quotes = re.findall(r"[`\"“]([^`\"”\n]{12,200})[`\"”]", near)
    quotes += [m.strip() for m in re.findall(r"^\s*>\s*(.{12,300})$", text, re.M)]
    return " ".join(sents), quotes


def best_rule(instr_text, cite_text, diff_text=""):
    """Return (line_no, line, score, verbatim) for the instruction line best matching the citation."""
    ctx, quotes = citation_context(cite_text)
    ctoks = toks(ctx)
    dtoks = toks(diff_text[:8000])
    best = (None, None, 0.0, False)
    norm = lambda s: re.sub(r"\W+", " ", s).strip().lower()
    nq = [norm(q) for q in quotes if len(norm(q)) >= 12]
    for ln, line in rule_lines(instr_text):
        lt = toks(line)
        if not lt:
            continue
        nl = norm(line)
        verbatim = any(q in nl or (len(nl) >= 20 and nl in q) for q in nq)
        score = len(lt & ctoks) / (len(lt) ** 0.5) + 0.25 * len(lt & dtoks) / (len(lt) ** 0.5) + (3.0 if verbatim else 0)
        if score > best[2]:
            best = (ln, line, round(score, 3), verbatim)
    return best


def demo():
    instr = "# Rules\n- Never use `print`; use the logger.\n- Tests live in tests/.\n```\nnever run this\n```\n"
    pr = 'Replace print calls per AGENTS.md: "Never use `print`; use the logger".'
    ln, line, score, verb = best_rule(instr, pr)
    assert ln == 2 and score > 0, (ln, line, score)
    assert CITE_RE.search(pr) and not CITE_RE.search("update AGENTS.md")
    assert all(l != 5 for l, _ in rule_lines(instr))
    print("rules demo ok")


if __name__ == "__main__":
    demo()
