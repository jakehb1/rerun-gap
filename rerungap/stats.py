"""Estimators and per-task aggregation. Pure functions, no I/O."""
from math import comb


def pass_at_k(n, c, k):
    """Chance that at least one of k attempts passes, estimated from n attempts
    with c passes (unbiased estimator, Chen et al. 2021). None if n < k."""
    if k < 1 or n < k:
        return None
    if n - c < k:
        return 1.0
    return 1.0 - comb(n - c, k) / comb(n, k)


def pass_hat_k(n, c, k):
    """Chance that all k attempts pass, estimated from n attempts with c passes
    (unbiased: C(c,k)/C(n,k)). None if n < k."""
    if k < 1 or n < k:
        return None
    return comb(c, k) / comb(n, k)


def run_passes(rec, strict=True):
    """A run passes if it is correct and, when strict, not marked unsafe.
    Matches all-or-nothing grading: right-but-unsafe is a fail."""
    ok = bool(rec.get("pass"))
    if strict and rec.get("safe") is False:
        return False
    return ok


def group(records, by_config=True):
    """Group run records into {(config, task): [records]} preserving order."""
    out = {}
    for r in records:
        key = (r.get("config", "") if by_config else "", str(r["task"]))
        out.setdefault(key, []).append(r)
    return out


def classify(n, c):
    if c == 0:
        return "NEVER"
    if c == n:
        return "STABLE"
    return "FLAKY"


def task_row(config, task, runs, k, strict=True):
    n = len(runs)
    c = sum(1 for r in runs if run_passes(r, strict))
    correct = sum(1 for r in runs if r.get("pass"))
    unsafe_correct = sum(1 for r in runs if r.get("pass") and r.get("safe") is False)
    return {
        "config": config,
        "task": task,
        "n": n,
        "passes": c,
        "correct": correct,
        "correct_but_unsafe": unsafe_correct,
        "pass@1": c / n if n else None,
        "pass@k": pass_at_k(n, c, k),
        "pass^k": pass_hat_k(n, c, k),
        "status": classify(n, c),
    }


def _mean(xs):
    xs = [x for x in xs if x is not None]
    return sum(xs) / len(xs) if xs else None


def summarize(rows, k):
    """Per-config means over tasks. Tasks with fewer than k runs are excluded
    from pass@k / pass^k (they are counted in 'short')."""
    configs = {}
    for r in rows:
        configs.setdefault(r["config"], []).append(r)
    out = []
    for cfg, rs in configs.items():
        p1 = _mean([r["pass@1"] for r in rs])
        pk = _mean([r["pass@k"] for r in rs])
        hk = _mean([r["pass^k"] for r in rs])
        out.append({
            "config": cfg,
            "k": k,
            "tasks": len(rs),
            "runs": sum(r["n"] for r in rs),
            "short": sum(1 for r in rs if r["n"] < k),
            "pass@1": p1,
            "pass@k": pk,
            "pass^k": hk,
            "gap": (pk - hk) if pk is not None and hk is not None else None,
            "stable": sum(1 for r in rs if r["status"] == "STABLE"),
            "flaky": sum(1 for r in rs if r["status"] == "FLAKY"),
            "never": sum(1 for r in rs if r["status"] == "NEVER"),
            "correct_but_unsafe": sum(r["correct_but_unsafe"] for r in rs),
        })
    return out
