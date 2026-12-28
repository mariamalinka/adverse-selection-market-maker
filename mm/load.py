"""Load a recording and check it."""

from dataclasses import dataclass

import numpy as np
import pandas as pd

BURST_PAUSE = 1.0  # seconds without a trade on the same side that end a burst
GAP_MARGIN = 25.0  # seconds around a gap that are not used (the longest markout is 20 s)


@dataclass
class Market:
    """Everything recorded for one market. All times are receive times in seconds."""
    quote_time: np.ndarray
    bid: np.ndarray
    ask: np.ndarray
    imbalance: np.ndarray  # -1 = all the size at the best prices is for sale, +1 = all wants to buy
    trades: pd.DataFrame  # columns: time, price, size, side (+1 = buyer was the aggressor)
    gaps: list            # (start, end) of every lost connection
    missing_trades: int   # holes in Binance's trade numbering

    @property
    def mid(self):
        return (self.bid + self.ask) / 2

    def mid_at(self, times):
        """Mid price known at each time: the last quote received at or before it.

        Times outside the recording give NaN.
        """
        times = np.asarray(times, dtype=float)
        index = self.last_quote(times)
        inside = (index >= 0) & (times <= self.quote_time[-1])
        return np.where(inside, self.mid[index], np.nan)

    def last_quote(self, times):
        """Position of the last quote received at or before each time (-1 if none)."""
        return np.searchsorted(self.quote_time, times, side="right") - 1

    def near_gap(self, times):
        """True for each time that is too close to a lost connection to be used."""
        times = np.asarray(times, dtype=float)
        near = np.zeros(len(times), dtype=bool)
        for start, end in self.gaps:
            near |= (times > start - GAP_MARGIN) & (times < end + GAP_MARGIN)
        return near


def load(path):
    """Read a recording and return {market name: Market}."""
    rows = pd.read_csv(path)
    lost = rows.loc[rows.event == "disconnect", "recv_time"].tolist()
    back = rows.loc[rows.event == "reconnect", "recv_time"].tolist()
    if len(back) < len(lost):  # the line was still down when the recording ended
        back.append(rows.recv_time.iloc[-1])
    gaps = list(zip(lost, back))

    markets = {}
    for name, data in rows.dropna(subset=["market"]).groupby("market"):
        quotes = data[data.event == "quote"]
        raw = data[data.event == "trade"]
        trades = pd.DataFrame({
            "time": raw.recv_time.to_numpy(),
            "price": raw.price.to_numpy(),
            "size": raw["size"].to_numpy(),
            # "buyer is maker" means the seller was the one who crossed the spread
            "side": np.where(raw.buyer_is_maker == 1, -1, 1),
        })
        steps = raw.trade_id.diff().dropna()
        imbalance = (quotes.bid_size - quotes.ask_size) / (quotes.bid_size + quotes.ask_size)
        market = Market(quotes.recv_time.to_numpy(), quotes.bid.to_numpy(), quotes.ask.to_numpy(),
                        imbalance.to_numpy(), trades, gaps, int((steps - 1).sum()))
        market.trades = trades[~market.near_gap(trades.time)].reset_index(drop=True)
        markets[name] = market
    return markets


def summary(markets):
    """One row per market: how much data there is and whether any is missing."""
    return pd.DataFrame({
        name: {
            "hours": (m.quote_time[-1] - m.quote_time[0]) / 3600,
            "quotes": len(m.quote_time),
            "trades": len(m.trades),
            "bursts": len(bursts(m.trades)),
            "gaps": len(m.gaps),
            "missing_trades": m.missing_trades,
            "median_spread_bp": np.median((m.ask - m.bid) / m.mid) * 1e4,
        }
        for name, m in markets.items()
    }).T


def bursts(trades):
    """Keep the first trade of every burst.

    One large order is often reported as many trades. A new burst starts when the
    side changes or after a pause longer than BURST_PAUSE.
    """
    new_side = trades.side.diff() != 0
    long_pause = trades.time.diff() > BURST_PAUSE
    return trades[new_side | long_pause].reset_index(drop=True)
