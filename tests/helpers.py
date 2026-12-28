"""Build small artificial markets for the tests."""

import numpy as np
import pandas as pd

from mm.load import Market


def make_market(quote_time, mid, trades, half_spread=0.005, imbalance=0.0):
    trades = pd.DataFrame(trades, columns=["time", "price", "size", "side"])
    mid = np.asarray(mid, dtype=float)
    return Market(np.asarray(quote_time, dtype=float), mid - half_spread, mid + half_spread,
                  np.full(len(mid), imbalance), trades, gaps=[], missing_trades=0)


def random_market(effect_bp, seconds=20_000, seed=1):
    """A random-walk price with one trade every 10 s, each moving the price by effect_bp."""
    rng = np.random.default_rng(seed)
    quote_time = np.arange(0, seconds, 0.1)
    log_price = np.cumsum(rng.normal(0, 0.1e-4, len(quote_time)))
    trade_time = np.arange(10.05, seconds - 30, 10)
    side = rng.choice([-1, 1], len(trade_time))
    for time, direction in zip(trade_time, side):
        log_price[quote_time > time] += direction * effect_bp * 1e-4
    trades = {"time": trade_time, "price": 100.0, "size": 1.0, "side": side}
    return make_market(quote_time, 100 * np.exp(log_price), trades)
