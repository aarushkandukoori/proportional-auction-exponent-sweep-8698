"""Entry point: toy sweep of the exponent r on synthetic auto-bidding markets.

This is a toy illustration on synthetic data generated below with fixed
seeds. Inspired by Cai et al., Efficiency of Generalized Proportional
First-Price Auctions Under Auto-bidding (arXiv:2609.38698). It does not
reproduce or test any result of that paper. The welfare ratios here are
averages and maxima over random toy markets, not worst-case bounds.

No third-party packages needed (standard library only).
Run:  python3 src/run_demo.py
"""
import json
import math
import os
import random
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from toy_auction import (  # noqa: E402
    solve_market, welfare_ratio, ros_violation)
from tiny_plot import Canvas, draw_panel, draw_legend  # noqa: E402

R_GRID = [0.25, 0.5, 1.0, 2.0, 4.0, 8.0, 16.0]  # exponents swept
N_GRID = [2, 3, 4]                              # numbers of bidders
K = 40                                          # random markets per n
M = 24                                          # queries per market

COLORS = {2: (31, 119, 180), 3: (214, 96, 0), 4: (44, 140, 60)}
MARKERS = {2: "o", 3: "s", 4: "^"}
DASH = (9, 6)


def make_values(n, seed):
    """Synthetic values: K markets, each a list of n bidders x M queries.

    Each query has a common scale (some queries are worth more to everyone)
    times a bidder-specific lognormal taste. All values are positive, so
    every query is contested.
    """
    rng = random.Random(seed)
    markets = []
    for _ in range(K):
        scale = [rng.lognormvariate(0.0, 0.5) for _ in range(M)]
        market = [[min(max(scale[j] * rng.lognormvariate(0.0, 0.7), 0.02),
                       20.0) for j in range(M)] for _ in range(n)]
        markets.append(market)
    return markets


def run_sweep():
    """Solve every (n, r) setting and collect summary statistics."""
    table = {}
    conv_all, viol_all = [], []
    for n in N_GRID:
        markets = make_values(n, seed=100 + n)  # same markets for every r
        for r in R_GRID:
            ratios, shades, convs = [], [], []
            worst_viol = -math.inf
            for v in markets:
                bids, _, conv = solve_market(v, r)
                ratios.append(welfare_ratio(v, bids, r))
                worst_viol = max(worst_viol, ros_violation(v, bids, r))
                shades.extend(b / val for row_b, row_v in zip(bids, v)
                              for b, val in zip(row_b, row_v))
                convs.append(conv)
            table[(n, r)] = {
                "mean": sum(ratios) / len(ratios),
                "worst": max(ratios),
                "shade": sum(shades) / len(shades),
                "conv": sum(convs) / len(convs),
            }
            conv_all.extend(convs)
            viol_all.append(worst_viol)
    return table, conv_all, viol_all


def make_figure(table, path):
    """Two panels: welfare ratio vs r, and mean bid-to-value ratio vs r."""
    cv = Canvas(1100, 600)
    cv.text(550, 12, "toy sweep of exponent r, proportional first-price "
            "auction (synthetic data)", anchor="center")
    xlabels = [f"{r:g}" for r in R_GRID]
    left_series, right_series, legend = [], [], []
    for n in N_GRID:
        c, mk = COLORS[n], MARKERS[n]
        left_series.append({"y": [table[(n, r)]["mean"] for r in R_GRID],
                            "color": c, "marker": mk})
        left_series.append({"y": [table[(n, r)]["worst"] for r in R_GRID],
                            "color": c, "marker": mk, "dash": DASH,
                            "hollow": True})
        right_series.append({"y": [table[(n, r)]["shade"] for r in R_GRID],
                             "color": c, "marker": mk})
        legend.append({"label": f"n={n} mean", "color": c, "marker": mk})
        legend.append({"label": f"n={n} worst", "color": c, "marker": mk,
                       "dash": DASH, "hollow": True})
    draw_panel(cv, (110, 70, 520, 470), R_GRID, xlabels, left_series,
               f"welfare ratio, {K} toy markets per n",
               "exponent r (log2 scale)",
               "optimal welfare / reached welfare")
    draw_panel(cv, (650, 70, 1060, 470), R_GRID, xlabels, right_series,
               "mean bid / value after dynamics",
               "exponent r (log2 scale)", "mean bid / value")
    draw_legend(cv, 60, 540, legend)
    cv.text(550, 574, "worst = market with the largest ratio; right panel: "
            "mean over markets", anchor="center")
    cv.save_png(path)


def main():
    """Run the sweep, print a summary, write results.json and figure.png."""
    t0 = time.time()
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    out_dir = os.path.join(root, "results")
    os.makedirs(out_dir, exist_ok=True)

    table, conv_all, viol_all = run_sweep()

    print("Toy sweep on synthetic data (not worst-case bounds)")
    print("n   r      mean ratio  worst ratio  bid/value  converged")
    for n in N_GRID:
        for r in R_GRID:
            s = table[(n, r)]
            print(f"{n}  {r:5.2f}   {s['mean']:9.4f}   {s['worst']:9.4f}"
                  f"   {s['shade']:8.3f}   {100 * s['conv']:6.1f}%")

    res = {}
    for n in N_GRID:
        means = [table[(n, r)]["mean"] for r in R_GRID]
        k = min(range(len(means)), key=lambda idx: means[idx])
        res[f"n{n}_best_r"] = float(R_GRID[k])
        res[f"n{n}_ratio_best"] = round(means[k], 4)
        res[f"n{n}_ratio_r{int(R_GRID[-1])}"] = round(means[-1], 4)
    res["converged_share"] = round(sum(conv_all) / len(conv_all), 4)
    res["max_ros_violation"] = round(max(viol_all), 6)
    res["markets_per_n"] = K

    with open(os.path.join(out_dir, "results.json"), "w") as f:
        json.dump(res, f, indent=2)
    make_figure(table, os.path.join(out_dir, "figure.png"))

    for n in N_GRID:
        print(f"n={n}: lowest mean ratio {res[f'n{n}_ratio_best']:.4f} "
              f"at r={res[f'n{n}_best_r']}")
    print(f"share of markets where dynamics settled: "
          f"{res['converged_share']:.3f}")
    print(f"largest leftover ROS violation (relative): "
          f"{res['max_ros_violation']:.6f}")
    print(f"wrote results/results.json and results/figure.png "
          f"in {time.time() - t0:.1f}s")


if __name__ == "__main__":
    main()
