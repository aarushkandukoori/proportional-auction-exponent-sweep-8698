"""Toy r-proportional first-price auction with ROS-constrained value maximizers.

This is a toy illustration on synthetic data. Inspired by Cai et al.,
Efficiency of Generalized Proportional First-Price Auctions Under Auto-bidding
(arXiv:2609.38698). The bidder model, the solver and every number used here
are this toy's own choices. Pure Python standard library, no third-party
packages.

Model, per query j: bidder i wins with probability b_ij^r / sum_k b_kj^r and
pays b_ij when it wins. Each bidder maximizes its total expected value subject
to total expected spend <= total expected value (a return-on-spend target of 1).

Best response used here (Lagrangian form): for a multiplier alpha >= 1 the
bidder picks, on each query, the bid b that maximizes x(b) * (alpha * v - b).
It then picks a multiplier alpha in [1, A_MAX] at which its ROS constraint is
satisfied and (up to tolerance) tight, found by a bracketed root search. This
is a heuristic best response. It is exact only when the Lagrangian relaxation
has no duality gap.

Per-query bid, closed-form inverse: let S = sum of rivals' b^r, s = S^(1/r),
w = alpha * v, and write the bid as b = c * s. The first-order condition
r * (1 - x) * (w - b) = b becomes  W = c * (1 + (1 + c^r) / r)  with W = w / s.
The right side is strictly increasing in c, so the optimal bid is unique.
In u = log c the equation G(u) = log W is increasing and convex, so Newton's
method started to the right of the root converges without overshooting.
"""
import math

A_MAX = 8.0             # upper end of the multiplier search, a toy choice
ALPHA_TOL = 1e-9        # bracket width at which the alpha search stops
SLACK_TOL = 1e-10       # ROS slack treated as tight
ALPHA_MAX_EVALS = 60    # safety cap on alpha evaluations per best response
NEWTON_TOL = 1e-12      # step size (in log bid) at which Newton stops
NEWTON_MAX_ITERS = 60   # safety cap on Newton steps per query
EXP_CAP = 700.0         # keeps exp() finite
ROUNDS = 20             # best-response rounds per market
ROUND_TOL = 1e-3        # settled when no multiplier moves more than this


def logsumexp(values):
    """Numerically stable log(sum(exp(values))) for a non-empty list."""
    m = max(values)
    return m + math.log(sum(math.exp(a - m) for a in values))


def sigmoid(z):
    """Logistic function without overflow."""
    if z >= 0.0:
        return 1.0 / (1.0 + math.exp(-z))
    e = math.exp(z)
    return e / (1.0 + e)


def normalized_log_bid(log_w, r, u):
    """Solve u + log(1 + (1 + e^(r u)) / r) = log_w for u = log c.

    The start u must lie at or to the right of the root; Newton then
    decreases monotonically to the root because the left side is convex.
    """
    for _ in range(NEWTON_MAX_ITERS):
        y = math.exp(min(r * u, EXP_CAP))
        g = u + math.log1p((1.0 + y) / r) - log_w
        dg = 1.0 + r * y / (r + 1.0 + y)
        step = g / dg
        u -= step
        if abs(step) < NEWTON_TOL:
            break
    return u


def best_response(v_i, log_s, r):
    """Multiplier alpha and bids for one bidder against fixed rivals.

    v_i: values per query. log_s: log(sum over rivals of b^r) per query.
    At alpha = 1 every bid is below value, so ROS holds with slack. The
    search only moves its lower end to multipliers checked to be feasible,
    so the returned alpha is always ROS-feasible against the current rivals.
    Returns (alpha, list of bids).
    """
    inv_r = 1.0 / r
    scale = [ls * inv_r for ls in log_s]               # log s per query
    ell = [math.log(vj) - sc for vj, sc in zip(v_i, scale)]  # log(v / s)
    cold = math.log(r / (r + 1.0))
    state = {"la": None, "u": None}

    def evaluate(alpha):
        la = math.log(alpha)
        if state["u"] is None:
            start = [la + l + cold for l in ell]
        else:
            # Root moves by between d/(1+r) and d when log alpha moves by d,
            # so this shifted start is still to the right of the new root.
            d = la - state["la"]
            shift = d if d > 0.0 else d / (1.0 + r)
            start = [min(u + shift, la + l + cold)
                     for u, l in zip(state["u"], ell)]
        us = [normalized_log_bid(la + l, r, u0)
              for l, u0 in zip(ell, start)]
        state["la"], state["u"] = la, us
        bids = [math.exp(u + sc) for u, sc in zip(us, scale)]
        slack = 0.0
        for u, vj, b in zip(us, v_i, bids):
            slack += sigmoid(r * u) * (vj - b)
        return slack, bids

    lo = 1.0
    f_lo, bids_lo = evaluate(lo)
    f_hi, bids_hi = evaluate(A_MAX)
    if f_hi >= 0.0:
        return A_MAX, bids_hi
    hi = A_MAX
    fa, fb = f_lo, f_hi
    side = 0
    # Illinois variant of regula falsi on the ROS slack; bracket [lo, hi]
    # always has slack >= 0 at lo and < 0 at hi.
    for _ in range(ALPHA_MAX_EVALS):
        if hi - lo <= ALPHA_TOL:
            break
        c = (lo * fb - hi * fa) / (fb - fa)
        if not lo < c < hi:
            c = 0.5 * (lo + hi)
        fc, bc = evaluate(c)
        if fc >= 0.0:
            lo, fa, bids_lo = c, fc, bc
            if fc <= SLACK_TOL:
                break
            if side == 1:
                fb *= 0.5
            side = 1
        else:
            hi, fb = c, fc
            if side == -1:
                fa *= 0.5
            side = -1
    return lo, bids_lo


def rivals_log_s(bids, i, r):
    """log of sum over rivals k != i of b_k^r, per query."""
    n, m = len(bids), len(bids[0])
    return [logsumexp([r * math.log(bids[k][j]) for k in range(n) if k != i])
            for j in range(m)]


def solve_market(v, r, rounds=ROUNDS, tol=ROUND_TOL):
    """Round-robin best-response dynamics for one market.

    v is a list of n bidders, each a list of M values. Starts from truthful
    bids. The market counts as settled when no bidder's multiplier moved by
    more than tol in a full round. Returns (bids, alphas, settled).
    """
    n = len(v)
    bids = [row[:] for row in v]
    alpha = [1.0] * n
    for _ in range(rounds):
        delta = 0.0
        for i in range(n):
            a, b = best_response(v[i], rivals_log_s(bids, i, r), r)
            delta = max(delta, abs(a - alpha[i]))
            alpha[i] = a
            bids[i] = b
        if delta < tol:
            return bids, alpha, True
    return bids, alpha, False


def allocation(bids, r):
    """Win probabilities x[i][j] of all bidders on all queries."""
    n, m = len(bids), len(bids[0])
    x = [[0.0] * m for _ in range(n)]
    for j in range(m):
        logits = [r * math.log(bids[i][j]) for i in range(n)]
        lse = logsumexp(logits)
        for i in range(n):
            x[i][j] = math.exp(logits[i] - lse)
    return x


def welfare_ratio(v, bids, r):
    """Optimal welfare divided by expected welfare reached in one market.

    With every ROS target equal to 1, welfare is total expected value won.
    The optimum gives each query to its highest-value bidder.
    """
    x = allocation(bids, r)
    n, m = len(v), len(v[0])
    reached = sum(x[i][j] * v[i][j] for i in range(n) for j in range(m))
    best = sum(max(v[i][j] for i in range(n)) for j in range(m))
    return best / reached


def ros_violation(v, bids, r):
    """Largest relative ROS violation (spend - value) / value in one market.

    Values at or below zero mean every bidder satisfies its constraint.
    """
    x = allocation(bids, r)
    worst = -math.inf
    for xi, bi, vi in zip(x, bids, v):
        spend = sum(p * b for p, b in zip(xi, bi))
        value = sum(p * val for p, val in zip(xi, vi))
        worst = max(worst, (spend - value) / value)
    return worst
