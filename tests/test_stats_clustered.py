import random

from stats_clustered import balanced_accuracy, cluster_bootstrap_diff, icc_binary, mde_paired, permutation_p

LABELS = ["VALID", "POLICY_CONFLICT", "INSUFFICIENT_EVIDENCE"]


def make(n_repos, per_repo, acc_a, acc_b, seed=0):
    rng = random.Random(seed)
    items = []
    for r in range(n_repos):
        for k in range(per_repo):
            gold = LABELS[(r + k) % 3]
            wrong = LABELS[(LABELS.index(gold) + 1) % 3]
            items.append({
                "repo": f"o/r{r}", "gold": gold,
                "a": gold if rng.random() < acc_a else wrong,
                "b": gold if rng.random() < acc_b else wrong,
            })
    return items


def test_balanced_accuracy_is_macro_recall():
    gold = ["VALID", "VALID", "VALID", "POLICY_CONFLICT"]
    pred = ["VALID", "VALID", "VALID", "VALID"]
    assert balanced_accuracy(gold, pred) == 0.5


def test_bootstrap_ci_excludes_zero_for_real_effect():
    items = make(40, 5, acc_a=0.9, acc_b=0.6)
    lo, point, hi = cluster_bootstrap_diff(items, "a", "b", n_boot=1000, seed=1)
    assert lo > 0 and point > 0.2 and hi > lo


def test_bootstrap_ci_covers_zero_for_null():
    items = make(40, 5, acc_a=0.75, acc_b=0.75, seed=3)
    lo, _, hi = cluster_bootstrap_diff(items, "a", "b", n_boot=1000, seed=1)
    assert lo < 0 < hi


def test_permutation_p_small_for_effect_and_large_for_null():
    assert permutation_p(make(40, 5, 0.9, 0.6), "a", "b", n_perm=1000, seed=2) < 0.01
    assert permutation_p(make(40, 5, 0.75, 0.75, seed=3), "a", "b", n_perm=1000, seed=2) > 0.05


def test_pairs_must_stay_in_one_repo():
    items = [
        {"repo": "o/r1", "pair_id": "p1", "gold": "VALID", "a": "VALID", "b": "VALID"},
        {"repo": "o/r2", "pair_id": "p1", "gold": "VALID", "a": "VALID", "b": "VALID"},
    ]
    try:
        cluster_bootstrap_diff(items, "a", "b", n_boot=10)
    except ValueError as err:
        assert "pair" in str(err)
    else:
        raise AssertionError("split pair not rejected")


def test_icc_detects_clustering():
    clustered = [{"repo": f"r{r}", "correct": int(r % 2 == 0)} for r in range(20) for _ in range(5)]
    independent = [{"repo": f"r{r}", "correct": (r * 5 + k) % 2} for r in range(20) for k in range(5)]
    assert icc_binary(clustered) > 0.9
    assert icc_binary(independent) < 0.1


def test_mde_grows_with_icc():
    assert mde_paired(n_items=200, n_repos=40, icc=0.3) > mde_paired(n_items=200, n_repos=40, icc=0.0)
