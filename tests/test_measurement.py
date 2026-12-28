import numpy as np
import pandas as pd
import pytest
from helpers import make_market, random_market

from mm.load import bursts, load
from mm.markout import markout
from mm.stats import difference_ci, mean_ci


@pytest.mark.parametrize("horizon", [1, 5])
def test_built_in_effect_is_found(horizon):
    market = random_market(effect_bp=2.0)
    mean, low, high = mean_ci(markout(market, market.trades, horizon), market.trades.time)
    assert mean == pytest.approx(2.0, abs=0.1)
    assert low < 2.0 < high


@pytest.mark.parametrize("horizon", [1, 5, 20])
def test_no_effect_measures_close_to_zero(horizon):
    market = random_market(effect_bp=0.0)
    mean, low, high = mean_ci(markout(market, market.trades, horizon), market.trades.time)
    assert abs(mean) < 0.1
    assert low < 0 < high


def test_markout_sign_and_size():
    # the price steps from 100 to 101 at t = 10: good for the buyer, bad for the seller
    market = make_market([0, 10, 30], [100, 101, 101],
                         [(9.9, 100, 1, 1), (9.9, 100, 1, -1)])
    assert markout(market, market.trades, 5) == pytest.approx([100, -100])


def test_mid_at_uses_only_quotes_already_received():
    market = make_market([1, 2, 3], [10, 20, 30], [])
    assert market.mid_at([0.5, 1.0, 1.99, 2.0, 3.5]) == pytest.approx(
        [np.nan, 10, 10, 20, np.nan], nan_ok=True)


def test_bursts_split_on_side_and_on_pause():
    trades = pd.DataFrame({"time": [0.0, 0.5, 1.4, 2.5, 2.6, 2.7],
                           "side": [1, 1, 1, 1, -1, -1]})
    assert bursts(trades).time.tolist() == [0.0, 2.5, 2.6]


def test_clustered_trades_give_a_wider_interval():
    # 100 blocks with 50 identical trades each hold 100 facts, not 5000
    rng = np.random.default_rng(0)
    values = np.repeat(rng.normal(size=100), 50)
    times = np.repeat(np.arange(100) * 10.0, 50)
    _, low, high = mean_ci(values, times)
    naive_width = 2 * 1.96 * values.std() / np.sqrt(len(values))
    assert high - low > 5 * naive_width


def test_difference_of_identical_results_is_exactly_zero():
    values, times = np.arange(10.0), np.arange(10.0) * 7
    assert difference_ci(values, times, values, times) == (0, 0, 0)


def test_loader_reads_sides_and_drops_trades_near_a_gap(tmp_path):
    path = tmp_path / "recording.csv"
    path.write_text(
        "recv_time,event,market,bid,bid_size,ask,ask_size,price,size,buyer_is_maker,trade_id,trade_time\n"
        "100,quote,btcusdt,9,3,11,1,,,,,\n"
        "101,trade,btcusdt,,,,,11,1,0,1,101\n"
        "102,trade,btcusdt,,,,,9,1,1,2,102\n"
        "190,trade,btcusdt,,,,,9,1,1,3,190\n"
        "200,disconnect,,,,,,,,,,\n"
        "205,reconnect,,,,,,,,,,\n"
        "206,trade,btcusdt,,,,,9,1,1,6,206\n"
        "300,quote,btcusdt,9,1,11,1,,,,,\n")
    market = load(path)["btcusdt"]
    assert market.trades.time.tolist() == [101, 102]
    assert market.trades.side.tolist() == [1, -1]
    assert market.gaps == [(200, 205)]
    assert market.missing_trades == 2
    assert market.mid_at([150])[0] == 10
    assert market.imbalance.tolist() == [0.5, 0]
