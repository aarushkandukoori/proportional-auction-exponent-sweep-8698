# Exponent Sweep for Proportional First-Price Auctions with Auto-bidders

A toy sweep showing how the exponent r of a proportional first-price auction changes welfare, bid shading and convergence when simulated value-maximizing bidders with a return-on-spend constraint best-respond to each other on synthetic data.

Inspired by Cai et al., Efficiency of Generalized Proportional First-Price Auctions Under Auto-bidding (arXiv:2609.38698). This is a small toy illustration on synthetic data. It is not a reproduction of the paper,
it does not use the paper's data, and it says nothing about the paper's own results.

Project page: https://aarushkandukoori.github.io/proportional-auction-exponent-sweep-8698/

## Run it

    pip install numpy matplotlib
    python3 src/run_demo.py

It generates its own synthetic data with fixed seeds, runs in under a minute, prints a summary and writes
`results/results.json` and `results/figure.png`. Two runs give identical numbers.

## What it showed (synthetic data, one toy setup)

| result | value |
|---|---|
| Best exponent r, 2 bidders | 8.0 |
| Mean welfare ratio at best r, 2 bidders | 1.0947 |
| Mean welfare ratio at r=16, 2 bidders | 1.1152 |
| Best exponent r, 3 bidders | 16.0 |
| Mean welfare ratio at best r, 3 bidders | 1.0823 |
| Mean welfare ratio at r=16, 3 bidders | 1.0823 |
| Best exponent r, 4 bidders | 16.0 |
| Mean welfare ratio at best r, 4 bidders | 1.0682 |
| Mean welfare ratio at r=16, 4 bidders | 1.0682 |
| Share of markets where dynamics settled (fraction) | 0.9774 |
| Largest leftover return-on-spend violation (relative) | 0.002419 |
| Random markets per bidder count | 40 |

- In this toy run with 2 bidders, the mean ratio of optimal welfare to reached welfare fell from 1.3127 at r=0.25 to its lowest value, 1.0947, at r=8.0. It then rose again to 1.1152 at r=16.0.
- With 3 and 4 bidders, the lowest mean ratio came at the largest exponent tried, r=16.0, with values of 1.0823 and 1.0682.
- Small exponents did worst as bidders were added. At r=0.25 the mean ratio went from 1.3127 with 2 bidders to 1.6563 with 4, and the worst single market reached 1.8406.
- Bids grew relative to values as r increased. With 2 bidders the mean bid-to-value ratio went from 0.888 at r=0.25 to 1.392 at r=16.0.
- The dynamics settled less often at large exponents (87.5% and 75.0% of markets for 2 bidders at r=8 and r=16). Overall, 0.977 of markets settled, and the largest leftover return-on-spend violation was 0.002419.

## Limits

- This is a toy illustration on small random synthetic markets the code generates (40 markets per bidder count, 24 queries each). It does not use the paper's data or settings.
- The ratios are typical-case averages over these random markets, not worst-case bounds. They are not a test of the paper's results.
- Markets where the dynamics did not settle are still included in the averages, so the numbers at large exponents are less reliable.

## Proposal

A one-page proposal for a small follow-up project is in `docs/proposal.pdf`.

## License

MIT. Made by Aarush Kandukoori, Carnegie Mellon University. Contact: akanduko@andrew.cmu.edu
