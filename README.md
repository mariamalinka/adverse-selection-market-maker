# A market maker that learns from trades

**Question.** A market maker quotes a price to buy and a price to sell and earns the difference, but loses when the other side knows more than it does (*adverse selection*). Does a market maker that learns from other people's trades lose less per trade than one that does not, if both trade equally often?

**Answer.** No, not measurably. In six hours of data kept aside for one final test, learning changed the average result by -0.003 basis points per trade on BTC (95% interval -0.023 to 0.019) and by 0.016 on ETH (-0.025 to 0.056), and on SOL both made exactly the same trades, because the signal is too weak to move the price by a whole step. Every strategy lost money even before fees, between 1.1 and 2.0 basis points per trade.

The method and all results are described in the [full report](report/report.pdf).

![Final test](figures/5_final_test.png)

| Market | Strategy | Result per trade, bp (= break-even fee) | Difference from fixed, bp | Fills |
|---|---|---|---|---|
| BTC | Fixed | -1.21 [-1.37, -1.04] | | 2,483 |
| | Learning | -1.21 [-1.38, -1.05] | -0.003 [-0.023, 0.019] | 2,472 |
| | Book | -1.20 [-1.35, -1.05] | 0.006 [-0.076, 0.094] | 2,449 |
| ETH | Fixed | -1.23 [-1.40, -1.06] | | 2,767 |
| | Learning | -1.21 [-1.40, -1.02] | 0.016 [-0.025, 0.056] | 2,736 |
| | Book | -1.13 [-1.32, -0.97] | 0.092 [0.013, 0.177] | 2,921 |
| SOL | All three | -1.95 [-2.17, -1.76] | 0 (same trades) | 2,034 |

One basis point (bp) is 0.01%; brackets are 95% intervals, from resampling whole 10-second blocks because trades close in time are not independent. The break-even fee is the highest fee at which a strategy would not lose money; negative means it loses even without fees. The regular Binance spot fee is 10 bp per trade ([fee schedule](https://www.binance.com/en/fee/schedule), checked December 2026).

The book strategy was better on ETH, but I treat this as a hint, not a finding: it was a secondary comparison, it traded 6% more often there, and the difference is not clear under a looser fill rule (0.052 [-0.031, 0.133]).

## How it works

I recorded five 2-hour sessions of live Binance quotes and trades for BTC, ETH and SOL against USDT, on two days. Session A was used to choose every setting and session B to check them. Sessions C, D and E were opened once, together, for the result above. What would count as a success was [written down before that](FINAL_TEST.md).

Every second, each strategy quotes `fair value - w` and `fair value + w`. For the **fixed** strategy, fair value is the mid price, halfway between the best buy and sell price. The **learning** strategy adds `k` × a signal from recent trades. The **book** strategy is a benchmark and adds `k` × a well-known signal instead: whether more size is waiting to buy or to sell at the best prices.

**The learning signal.** The strategy keeps probabilities for three hidden states: an informed buyer is active, nobody informed is active, or an informed seller is active. Each new burst of trades updates them with Bayes' rule, and they drift back to the start when nothing happens. The signal is P(informed buyer) − P(informed seller). `k` is the price move over the next 5 s that followed a given signal in session A.

**The replay.** New quotes become active after 0.2 s and live for 1 s. Our buy order counts as filled only if somebody sold *below* our price, so the result does not depend on our place in the queue. Each fill is valued at the mid price 5 s after the quote expires. Prices are rounded to whole ticks, and a quote never crosses the best price on the other side at the moment it is decided.

## Why the strategies lose

On session A ([chart](figures/4_parts.png)), a fixed BTC quote earned 1.60 bp by being away from the mid price. By the time it expired, the price had moved 2.49 bp against it, and it lost another 0.24 bp in the next 5 s. ETH and SOL look similar. Part of this is built into the fill rule: fills happen mostly while the price is already moving through our quote.

The learning signal is real but small. It explained about 1% or less of the price moves over the next 5 s, too little to avoid the bad trades.

**Would the test notice if learning did help?** To check, I ran the same code on a [simulated market](mm/simulate.py) in which hidden informed traders push the price, with activity and price moves similar to BTC ([chart](figures/6_simulation.png)). If at least 70% of the trades go their way while they are active, all 10 simulated tests found learning better. At 65% only 5 of 10 did, with an average gain of 0.03 bp. The signals on real BTC and ETH are about as weak as in the 60% and 65% cases, so there may be a small gain that this test could miss. This is a rough guide, because a real market is more complicated.

## Two traps

**1. Bursts of trades.** One large order is often reported as many small trades. Counting each one separately gives most of the weight to a few large orders, so I count each burst once. On session A this turns 113,948 BTC trades into 8,555 bursts, and the average price move after 5 s falls from 1.67 to 0.16 bp ([chart](figures/2_bursts.png)).

**2. Winning by not trading.** A strategy that quotes far from the market hardly ever trades, so it hardly ever loses. The width `w` is therefore chosen for each strategy so that all trade equally often on session A (about 0.1 fills per second, or the highest rate all can reach).

## Limitations

- Ten hours of data from two days in a row, on one exchange.
- No order queue: the main fill rule is deliberately pessimistic. Under a looser rule, where a trade exactly at our price is enough, the SOL result changes from -1.95 to 0.13 bp, so there the real answer depends on the queue.
- Fixed trade size and no limit on the position; each fill is valued on its own.
- Quotes and trades are ordered by the time my computer received them. If the price moves during the 0.2 s delay, the replay still fills the quote at our price.

## How to run it

```powershell
python -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements.txt
.\.venv\Scripts\python -m pytest
.\.venv\Scripts\python run_all.py
```

The recordings are too large for GitHub. Without them, `run_all.py` uses the 2-minute `data/sample.csv` and redraws the final chart from the saved result. To record your own data, run `python data/record.py A --minutes 120` (no account needed, no orders placed). `run_all.py --simulate` repeats the simulated market.
