"""Replay a recording and work out which quotes would have been filled."""

import numpy as np
import pandas as pd

from mm.strategies import quotes

DELAY = 0.2         # seconds before a new quote is active in the market
LIFETIME = 1.0      # seconds a quote stays active
VALUE_AFTER = 5.0   # a fill is valued at the mid price this long after its quote expires
WARM_UP = 30.0      # seconds at the start used only to build up the signal
TARGET_RATE = 0.1   # fills per second


def decision_seconds(market):
    """Every whole second at which a quote can be placed and later valued."""
    first = np.ceil(market.quote_time[0] + WARM_UP)
    last = market.quote_time[-1] - DELAY - LIFETIME - VALUE_AFTER
    seconds = np.arange(first, last)
    return seconds[~market.near_gap(seconds)]


def find_fills(market, seconds, buy, sell, touch=False):
    """The fills of one strategy, at most one per side each second.

    Conservative rule: our buy order is filled only if somebody sold below our
    price, because then every order at our price must have been filled, wherever
    we stood in the queue. With touch=True a sale exactly at our price is enough.
    """
    lowest_sale = _extreme_price(market, seconds, side=-1)
    highest_purchase = _extreme_price(market, seconds, side=1)
    if touch:
        bought, sold = lowest_sale <= buy, highest_purchase >= sell
    else:
        bought, sold = lowest_sale < buy, highest_purchase > sell

    value = market.mid_at(seconds + DELAY + LIFETIME + VALUE_AFTER)
    fills = pd.concat([
        pd.DataFrame({"time": seconds, "side": 1, "price": buy, "value": value})[bought],
        pd.DataFrame({"time": seconds, "side": -1, "price": sell, "value": value})[sold],
    ]).sort_values("time", kind="stable", ignore_index=True)
    fills["result_bp"] = fills.side * (fills.value - fills.price) / fills.price * 1e4
    return fills


def _extreme_price(market, seconds, side):
    """The lowest sale (side -1) or highest purchase (side +1) while each quote was active."""
    trades = market.trades[market.trades.side == side]
    time, price = trades.time.to_numpy(), trades.price.to_numpy()
    active_from = seconds + DELAY
    quote = np.searchsorted(active_from, time, side="right") - 1
    hit = (quote >= 0) & (time < active_from[quote] + LIFETIME)

    extreme = np.full(len(seconds), np.inf if side == -1 else -np.inf)
    keep_extreme = np.minimum if side == -1 else np.maximum
    keep_extreme.at(extreme, quote[hit], price[hit])
    return extreme


def run(market, signal, k, w, touch=False):
    """Fills of one strategy over a whole recording."""
    seconds = decision_seconds(market)
    buy, sell = quotes(market, seconds, signal, k, w)
    return find_fills(market, seconds, buy, sell, touch)


def fill_rate(market, signal, k, w):
    return len(run(market, signal, k, w)) / len(decision_seconds(market))


def width_for_rate(market, signal, k, rate, widest=50.0):
    """The width w (in basis points) whose fill rate is closest to the wanted rate.

    Wider quotes are filled less often, so we can halve the search range each time.
    """
    low, high = 0.0, widest
    for _ in range(30):
        middle = (low + high) / 2
        if fill_rate(market, signal, k, middle) > rate:
            low = middle
        else:
            high = middle
    return min(low, high, key=lambda w: abs(fill_rate(market, signal, k, w) - rate))


def matched_widths(market, signal, k):
    """Widths that make both strategies trade equally often: (fixed, learning).

    If either strategy cannot reach the target rate, both use the highest rate
    that both can reach. Prices move in whole ticks, so the fixed strategy cannot
    hit every rate exactly; the learning one is matched to the rate it does get.
    """
    reachable = min(TARGET_RATE, fill_rate(market, signal, 0, 0), fill_rate(market, signal, k, 0))
    fixed = width_for_rate(market, signal, 0, reachable)
    learning = width_for_rate(market, signal, k, fill_rate(market, signal, 0, fixed))
    return fixed, learning
