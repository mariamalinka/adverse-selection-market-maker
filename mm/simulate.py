"""An artificial market in which we know how much the informed traders know.

It answers a question that real data cannot: would the backtest notice if learning
from trades did help? Informed buyers and sellers come and go unseen. While one is
active, more trades than usual go in its direction, and every trade moves the price.
Everything after that (signal, k, widths, fills) is the same code as for real data.
"""

from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

from mm.backtest import decision_seconds, matched_widths, run
from mm.belief import signal_at
from mm.load import Market
from mm.stats import difference_ci
from mm.strategies import TICK, fit_k

# Chosen once to resemble BTC in session A, not tuned to the result
PRICE = 90_000.0
TRADES_PER_SECOND = 1.2
MOVE = 0.65             # average price move caused by a trade, basis points
EPISODE = 10.0          # average length of a quiet or an informed period, seconds

ONE_SIDED = (0.50, 0.55, 0.60, 0.65, 0.70, 0.75, 0.80)  # share of trades in the informed direction
REPEATS = 10  # independent runs for each of them, because one run can be lucky
FIT_SECONDS, TEST_SECONDS = 2 * 3600, 6 * 3600  # as long as session A and as C, D and E together


def simulated_market(one_sided, seconds, seed):
    """One recording. With one_sided = 0.5 nobody is informed and trades say nothing."""
    rng = np.random.default_rng(seed)
    trade_time = np.cumsum(rng.exponential(1 / TRADES_PER_SECOND, int(seconds * TRADES_PER_SECOND)))

    # Quiet and informed periods take turns; each informed one is a buyer or a seller
    periods = int(seconds / EPISODE * 2)
    ends = np.cumsum(rng.exponential(EPISODE, periods))
    direction = rng.choice([-1, 1], periods) * (np.arange(periods) % 2)
    informed = direction[np.searchsorted(ends, trade_time)]
    chance_of_buy = 0.5 + informed * (one_sided - 0.5)
    side = np.where(rng.random(len(trade_time)) < chance_of_buy, 1, -1)

    # Each trade moves the price to where it traded, and the price stays there
    price = PRICE * np.exp(np.cumsum(side * rng.exponential(MOVE, len(trade_time))) / 1e4)
    trades = pd.DataFrame({"time": trade_time, "price": np.round(price, 2), "size": 1.0, "side": side})

    quote_time = np.arange(0, trade_time[-1], 0.1)
    mid = np.append(PRICE, price)[np.searchsorted(trade_time, quote_time)]
    bid = np.round(mid - TICK / 2, 2)
    return Market(quote_time, bid, bid + TICK, np.zeros(len(mid)), trades, gaps=[], missing_trades=0)


def one_experiment(one_sided, seed, q, tau, fit_seconds=FIT_SECONDS, test_seconds=TEST_SECONDS):
    """Learning minus fixed on one simulated final test: (k, mean, low, high).

    As with the real data, k and the widths come from one recording and the
    result from another.
    """
    market = simulated_market(one_sided, fit_seconds, [*seed, 0])
    seconds = decision_seconds(market)
    signal = {"fixed": np.zeros(len(seconds)), "learning": signal_at(seconds, market.trades, q, tau)}
    k = {"fixed": 0.0, "learning": fit_k(market, seconds, signal["learning"])[0]}
    w = matched_widths(market, signal, k)

    market = simulated_market(one_sided, test_seconds, [*seed, 1])
    seconds = decision_seconds(market)
    fixed = run(market, np.zeros(len(seconds)), 0, w["fixed"])
    learning = run(market, signal_at(seconds, market.trades, q, tau), k["learning"], w["learning"])
    return k["learning"], *difference_ci(learning.result_bp, learning.time, fixed.result_bp, fixed.time)


def simulation_table(q, tau):
    """Every run at every strength of the informed traders."""
    runs = [(one_sided, (i, repeat)) for i, one_sided in enumerate(ONE_SIDED) for repeat in range(REPEATS)]
    with ProcessPoolExecutor(max_workers=4) as workers:  # four at a time, to save time
        results = workers.map(one_experiment, *zip(*runs), [q] * len(runs), [tau] * len(runs))
        rows = [[one_sided, seed[1], *result] for (one_sided, seed), result in zip(runs, results)]
    return pd.DataFrame(rows, columns=["one_sided", "repeat", "k", "mean", "low", "high"])
