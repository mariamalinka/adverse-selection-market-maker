"""The two quoting strategies.

Both quote  fair value - w  and  fair value + w. They differ only in the fair value:

    fixed      mid price
    learning   mid price + k x signal

so the learning strategy with k = 0 is exactly the fixed one.
"""

import numpy as np

TICK = 0.01  # smallest price step on Binance for BTCUSDT, ETHUSDT and SOLUSDT


def quotes(market, seconds, signal, k, w):
    """Buy and sell prices decided at each second. k and w are in basis points."""
    mid = market.mid_at(seconds)
    fair = mid * (1 + k * signal / 1e4)
    width = mid * w / 1e4
    buy = _round_down(fair - width)
    sell = -_round_down(-(fair + width))

    # A market maker waits to be traded with, so it never quotes a price that
    # would trade at once against the best price on the other side.
    last = np.searchsorted(market.quote_time, seconds, side="right") - 1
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
