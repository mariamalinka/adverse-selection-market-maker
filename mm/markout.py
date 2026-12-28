"""How far the price moves after a trade."""

HORIZONS = (1, 5, 20)  # seconds
BEFORE = 0.15          # the "price before the trade" is the quote from this many seconds earlier


def markout(market, trades, horizon, before=BEFORE):
    """Price move in the direction of each trade, in basis points.

    Positive means the price rose after a buy or fell after a sell, so whoever
    took the other side of the trade lost money.
    """
    time = trades.time.to_numpy()
    start = market.mid_at(time - before)
    end = market.mid_at(time + horizon)
    return trades.side.to_numpy() * (end - start) / start * 1e4
