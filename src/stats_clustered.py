"""Repository-clustered statistics: items from one repo are not independent, and pairs stay together."""

import math
import random
from collections import defaultdict

Z_975 = 1.959964
Z_80 = 0.841621


def balanced_accuracy(gold, pred):
    """Macro recall over the labels present in gold."""
    hits, totals = defaultdict(int), defaultdict(int)
    for g, p in zip(gold, pred, strict=True):
        totals[g] += 1
        hits[g] += g == p
    return sum(hits[g] / totals[g] for g in totals) / len(totals)


def _by_repo(items):
    pair_repo = {}
    for item in items:
        pair = item.get("pair_id")
        if pair is not None and pair_repo.setdefault(pair, item["repo"]) != item["repo"]:
            raise ValueError(f"pair {pair} spans repos {pair_repo[pair]} and {item['repo']}")
    groups = defaultdict(list)
    for item in items:
        groups[item["repo"]].append(item)
    return list(groups.values())


def _diff(items, a, b):
    gold = [i["gold"] for i in items]
    return balanced_accuracy(gold, [i[a] for i in items]) - balanced_accuracy(gold, [i[b] for i in items])


def cluster_bootstrap_diff(items, a, b, n_boot=10_000, seed=0):
    """95% percentile CI for balanced_accuracy(a) - balanced_accuracy(b), resampling whole repos."""
    clusters, rng = _by_repo(items), random.Random(seed)
    stats = sorted(
        _diff([i for c in rng.choices(clusters, k=len(clusters)) for i in c], a, b) for _ in range(n_boot)
    )
    return stats[int(0.025 * n_boot)], _diff(items, a, b), stats[int(0.975 * n_boot) - 1]


def permutation_p(items, a, b, n_perm=10_000, seed=0):
    """Two-sided p from swapping systems a and b for all items of a repo at once."""
    clusters, rng = _by_repo(items), random.Random(seed)
    observed = abs(_diff(items, a, b))
    extreme = 0
    for _ in range(n_perm):
        flipped = []
        for cluster in clusters:
            swap = rng.random() < 0.5
            flipped += [i | {a: i[b], b: i[a]} if swap else i for i in cluster]
        extreme += abs(_diff(flipped, a, b)) >= observed - 1e-12
    return (extreme + 1) / (n_perm + 1)


def icc_binary(rows):
    """One-way ANOVA ICC(1) of per-item correctness (rows: repo, correct) across repos."""
    groups = defaultdict(list)
    for r in rows:
        groups[r["repo"]].append(r["correct"])
    sizes = [len(g) for g in groups.values()]
    n, k = sum(sizes), len(groups)
    grand = sum(sum(g) for g in groups.values()) / n
    ssb = sum(len(g) * (sum(g) / len(g) - grand) ** 2 for g in groups.values())
    ssw = sum((x - sum(g) / len(g)) ** 2 for g in groups.values() for x in g)
    msb, msw = ssb / (k - 1), ssw / (n - k)
    k0 = (n - sum(s * s for s in sizes) / n) / (k - 1)
    denom = msb + (k0 - 1) * msw
    return (msb - msw) / denom if denom else 0.0


def mde_paired(n_items, n_repos, icc, p_discordant=0.2):
    """Approximate minimum detectable paired accuracy difference (alpha 0.05 two-sided, power 0.8).

    ponytail: normal approximation on accuracy with a design effect; balanced accuracy needs simulation if
    classes are very unequal.
    """
    design_effect = 1 + (n_items / n_repos - 1) * max(icc, 0.0)
    return (Z_975 + Z_80) * math.sqrt(p_discordant / (n_items / design_effect))
