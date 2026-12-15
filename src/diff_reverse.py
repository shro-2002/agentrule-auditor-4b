"""Reverse a unified diff, so a fix diff becomes the change that introduces the violating code."""
import re

HUNK = re.compile(r"^@@ -(\S+) \+(\S+) @@(.*)$")


def _reverse_line(line):
    if line.startswith("--- "):
        return "+++ " + line[4:]
    if line.startswith("+++ "):
        return "--- " + line[4:]
    match = HUNK.match(line)
    if match:
        return f"@@ -{match.group(2)} +{match.group(1)} @@{match.group(3)}"
    if line.startswith("+"):
        return "-" + line[1:]
    if line.startswith("-"):
        return "+" + line[1:]
    return line


def reverse_diff(diff):
    """Swap added/removed lines, file headers and hunk ranges; context and git metadata stay as they are."""
    out, pending_plus = [], None
    for line in diff.splitlines():
        flipped = _reverse_line(line)
        # Headers must stay in ---/+++ order after the swap.
        if line.startswith("--- "):
            pending_plus = flipped
            continue
        if line.startswith("+++ ") and pending_plus is not None:
            out += [flipped, pending_plus]
            pending_plus = None
            continue
        out.append(flipped)
    return "\n".join(out)
