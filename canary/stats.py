"""Small, dependency-free statistics used by the verifier."""
import math


def _gamma_q(a, x):
    """Regularized upper incomplete gamma Q(a, x) (Numerical Recipes 6.2)."""
    if x < 0 or a <= 0:
        raise ValueError("invalid arguments")
    if x == 0:
        return 1.0
    gln = math.lgamma(a)
    if x < a + 1:
        # Series for P(a, x), then Q = 1 - P.
        ap, total, delta = a, 1.0 / a, 1.0 / a
        for _ in range(1000):
            ap += 1
            delta *= x / ap
            total += delta
            if abs(delta) < abs(total) * 1e-15:
                break
        return max(0.0, 1.0 - total * math.exp(-x + a * math.log(x) - gln))
    # Continued fraction for Q(a, x).
    tiny = 1e-300
    b = x + 1 - a
    c = 1 / tiny
    d = 1 / b
    h = d
    for i in range(1, 1000):
        an = -i * (i - a)
        b += 2
        d = an * d + b
        d = tiny if abs(d) < tiny else d
        c = b + an / c
        c = tiny if abs(c) < tiny else c
        d = 1 / d
        delta = d * c
        h *= delta
        if abs(delta - 1) < 1e-15:
            break
    return math.exp(-x + a * math.log(x) - gln) * h


def chi2_sf(statistic, df):
    """Survival function of the chi-square distribution."""
    if statistic <= 0:
        return 1.0
    return _gamma_q(df / 2.0, statistic / 2.0)


def srm_p_value(counts, weights):
    """Chi-square goodness-of-fit p-value of observed arm counts against a declared split.

    counts:  {"control": 57, "treatment": 63}
    weights: {"control": 50, "treatment": 50}  (any positive scale)
    Returns None when there is nothing to test.
    """
    # Identities counted in an arm the split says should be empty are an outright mismatch.
    if any(counts.get(a, 0) > 0 for a in counts if weights.get(a, 0) <= 0):
        return 0.0
    arms = [a for a in weights if weights[a] > 0]
    total = sum(counts.get(a, 0) for a in arms)
    if total == 0 or len(arms) < 2:
        return None
    weight_sum = float(sum(weights[a] for a in arms))
    statistic = 0.0
    for arm in arms:
        expected = total * weights[arm] / weight_sum
        statistic += (counts.get(arm, 0) - expected) ** 2 / expected
    return chi2_sf(statistic, len(arms) - 1)


def reconcile(sent, counted, loss_tolerance, over_tolerance=0.0):
    """Compare what the application sent with what the platform counted, per arm.

    Returns a list of {arm, sent, counted, ratio, ok} rows.
    """
    rows = []
    for arm in sorted(set(sent) | set(counted)):
        s, c = sent.get(arm, 0), counted.get(arm, 0)
        if s == 0:
            ok = c == 0
            ratio = None if c == 0 else math.inf
        else:
            ratio = c / s
            ok = (1 - loss_tolerance) <= ratio <= (1 + over_tolerance)
        rows.append({"arm": arm, "sent": s, "counted": c,
                     "ratio": None if ratio is None else round(ratio, 4), "ok": ok})
    return rows
