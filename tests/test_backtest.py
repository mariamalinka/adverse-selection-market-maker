import numpy as np
import pytest
from helpers import make_market, random_market

from mm.backtest import decision_seconds, fill_rate, find_fills, matched_widths


def hand_written_market():
    """Quotes decided at 0, 1 and 2 are active during 0.2-1.2, 1.2-2.2 and 2.2-3.2."""
    trades = [
        (0.10, 98.00, 1, -1),   # before our first quote is active: ignored
        (0.50, 98.90, 1, -1),   # a sale below our 99: we buy at 99
        (0.60, 98.80, 1, -1),   # same second, same side: no second fill
        (1.50, 99.00, 1, -1),   # exactly at our price: only the looser rule fills
        (2.50, 101.10, 1, 1),   # a purchase above our 101: we sell at 101
        (3.50, 90.00, 1, -1),   # after our last quote expired: ignored
    ]
    return make_market([0, 6, 7, 8, 9], [100, 100.5, 100, 99, 99], trades)


def test_hand_written_example():
    market = hand_written_market()
    seconds = np.array([0.0, 1.0, 2.0])
    buy, sell = np.full(3, 99.0), np.full(3, 101.0)

    fills = find_fills(market, seconds, buy, sell)
    assert fills[["time", "side", "price"]].values.tolist() == [[0, 1, 99], [2, -1, 101]]
    # valued at 0 + 6.2 s (mid 100.5) and 2 + 6.2 s (mid 99)
    assert fills.result_bp.tolist() == pytest.approx([1.5 / 99 * 1e4, 2 / 101 * 1e4])

    looser = find_fills(market, seconds, buy, sell, touch=True)
    assert looser[["time", "side"]].values.tolist() == [[0, 1], [1, 1], [2, -1]]
    assert looser.result_bp[1] == pytest.approx(1 / 99 * 1e4)  # 1 + 6.2 s: mid 100


def test_matched_widths_give_equal_rates():
    rng = np.random.default_rng(3)
    market = random_market(effect_bp=0.0, seconds=5000)
    time = np.sort(rng.uniform(1, 4990, 5000))
    side = rng.choice([-1, 1], 5000)
    price = np.round(market.mid_at(time) * (1 + side * rng.exponential(3e-4, 5000)), 2)
    market = make_market(market.quote_time, market.mid,
                         {"time": time, "price": price, "size": 1.0, "side": side})
    signal = rng.uniform(-1, 1, len(decision_seconds(market)))
    fixed, learning = matched_widths(market, signal, k=2.0)
    assert fill_rate(market, signal, 0, fixed) == pytest.approx(0.1, abs=0.01)
    assert fill_rate(market, signal, 2.0, learning) == pytest.approx(0.1, abs=0.01)
