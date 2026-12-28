"""The quoting strategies.

All of them quote  fair value - w  and  fair value + w,  where

    fair value = mid price + k x signal

and they differ only in the signal, a number from -1 to 1:

    fixed      no signal, so the fair value is the mid price
    learning   what recent trades say (see belief.py)
    book       order book imbalance: is more size waiting to buy or to sell?

With k = 0 every strategy is exactly the fixed one.
"""

import numpy as np

from mm.belief import signal_at

STRATEGIES = ("fixed", "learning", "book")
TICK = 0.01  # smallest price step on Binance for BTCUSDT, ETHUSDT and SOLUSDT


def signals(market, seconds, q, tau):
    """The signal of each strategy at each second, using only what was known by then."""
    return {
        "fixed": np.zeros(len(seconds)),
        "learning": signal_at(seconds, market.trades, q, tau),
        "book": market.imbalance[market.last_quote(seconds)],
    }


def quotes(market, seconds, signal, k, w):
    """Buy and sell prices decided at each second. k and w are in basis points."""
    mid = market.mid_at(seconds)
    fair = mid * (1 + k * signal / 1e4)
    width = mid * w / 1e4
    buy = _round_down(fair - width)
    sell = -_round_down(-(fair + width))

    # A market maker waits to be traded with, so it never quotes a price that
    # would trade at once against the best price on the other side.
    last = market.last_quote(seconds)
    buy = np.minimum(buy, np.round(market.ask[last] - TICK, 2))
    sell = np.maximum(sell, np.round(market.bid[last] + TICK, 2))
    return buy, sell


def _round_down(price):
    """Round down to a whole tick (the tiny number absorbs floating point error)."""
    return np.round(np.floor(price / TICK + 1e-6) * TICK, 2)


def fit_k(market, seconds, signal, horizon=5):
    """The price move over the next 5 s, in basis points, per unit of signal.

    Returns k and R2, the share of the price movement that the signal explains.
    """
    now = market.mid_at(seconds)
    move = (market.mid_at(seconds + horizon) / now - 1) * 1e4
    k = (signal @ move) / (signal @ signal)
    r2 = 1 - ((move - k * signal) ** 2).sum() / (move ** 2).sum()
    return k, r2
