import numpy as np
import pytest
from helpers import make_market, random_market

from mm.strategies import fit_k, quotes

SECONDS = np.arange(30.0, 1990.0)


def test_learning_with_zero_k_equals_fixed():
    market = random_market(effect_bp=1.0, seconds=2000)
    noise = np.random.default_rng(0).uniform(-1, 1, len(SECONDS))
    fixed = quotes(market, SECONDS, np.zeros(len(SECONDS)), k=0, w=2)
    learning = quotes(market, SECONDS, noise, k=0, w=2)
    assert np.array_equal(fixed, learning)


def test_a_positive_signal_moves_both_quotes_up_by_k():
    market = random_market(effect_bp=0.0, seconds=2000)
    signal = np.ones(len(SECONDS))
    fixed_buy, fixed_sell = quotes(market, SECONDS, signal, k=0, w=20)
    buy, sell = quotes(market, SECONDS, signal, k=10, w=20)
    assert buy - fixed_buy == pytest.approx(0.1, abs=0.011)  # 10 bp of about 100
    assert sell - fixed_sell == pytest.approx(0.1, abs=0.011)


def test_quotes_never_cross_the_market():
    market = random_market(effect_bp=0.0, seconds=2000)
    last = np.searchsorted(market.quote_time, SECONDS, side="right") - 1
    buy, sell = quotes(market, SECONDS, np.ones(len(SECONDS)), k=50, w=0)
    assert (buy < market.ask[last]).all()
    assert (sell > market.bid[last]).all()


def test_fit_k_recovers_a_known_relation():
    seconds = np.arange(0, 5000, 10.0)
    signal = np.random.default_rng(0).uniform(-1, 1, len(seconds))
    # the price starts every 10 s block at 100 and has moved by 3 bp x signal after 5 s
    time = np.sort(np.concatenate([seconds, seconds + 4]))
    mid = np.empty(len(time))
    mid[0::2], mid[1::2] = 100, 100 * (1 + 3e-4 * signal)
    market = make_market(np.append(time, 5001), np.append(mid, 100), [])
    k, r2 = fit_k(market, seconds, signal)
    assert k == pytest.approx(3)
    assert r2 == pytest.approx(1)
