import numpy as np
import pandas as pd
import pytest

from mm.belief import START, bayes_update, beliefs_after, signal_at


def trades(*rows):
    return pd.DataFrame(rows, columns=["time", "side"])


def test_probabilities_always_sum_to_one():
    rng = np.random.default_rng(0)
    times = np.cumsum(rng.exponential(2, 500))
    beliefs = beliefs_after(times, rng.choice([-1, 1], 500), q=0.9, tau=5)
    assert beliefs.sum(axis=1) == pytest.approx(np.ones(500))
    assert (beliefs > 0).all()


def test_a_buy_raises_the_signal_and_a_sell_lowers_it():
    history = trades((10, 1), (20, -1))
    before, after_buy, after_sell = signal_at(np.array([9, 10.1, 20.1]), history, q=0.75, tau=20)
    assert before == 0
    assert after_buy > 0
    assert after_sell < after_buy


def test_signal_fades_with_time():
    now, later = signal_at(np.array([10.0001, 15.0001]), trades((10, 1)), q=0.75, tau=5)
    assert later == pytest.approx(now * np.exp(-1))


def test_signal_ignores_the_present_and_the_future():
    moments = np.array([5.0, 10.0])
    with_future = signal_at(moments, trades((1, 1), (10, -1), (11, -1)), q=0.9, tau=5)
    without = signal_at(moments, trades((1, 1)), q=0.9, tau=5)
    assert with_future == pytest.approx(without)


def test_bayes_rule_on_a_die():
    # A die is rolled and we quote 3 / 4 on the result. Half of the players know the
    # result and trade only when it pays; the other half buy or sell at random.
    faces = np.arange(1, 7)
    prior = np.full(6, 1 / 6)
    chance_of_buy = 0.5 * 0.5 + 0.5 * (faces > 4)
    chance_of_sell = 0.5 * 0.5 + 0.5 * (faces < 3)
    assert faces @ prior == pytest.approx(3.5)
    assert faces @ bayes_update(prior, chance_of_buy) == pytest.approx(4.3)
    assert faces @ bayes_update(prior, chance_of_sell) == pytest.approx(2.7)


def test_start_is_balanced():
    assert START.sum() == 1 and START[0] == START[2]
