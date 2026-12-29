"""The simulated market behaves as described, and learning wins when there is much to learn."""

import numpy as np

from mm.simulate import one_experiment, simulated_market


def test_trades_are_one_sided_only_when_somebody_is_informed():
    def same_side_as_previous(one_sided):
        side = simulated_market(one_sided, 20_000, seed=1).trades.side
        return (side.diff().iloc[1:] == 0).mean()

    assert abs(same_side_as_previous(0.5) - 0.5) < 0.02
    assert same_side_as_previous(0.9) > 0.6


def test_price_stays_where_the_last_trade_left_it():
    market = simulated_market(0.7, 1000, seed=2)
    time, price = market.trades.time.to_numpy()[:-5], market.trades.price.to_numpy()[:-5]
    alone = np.diff(time, append=np.inf) > 0.2  # no other trade right after it
    assert np.abs(market.mid_at(time + 0.11) - price)[alone].max() < 0.02


def test_learning_wins_when_the_informed_traders_are_strong():
    _, _, low, _ = one_experiment(0.9, (1, 1), q=0.75, tau=5, fit_seconds=3600, test_seconds=3600)
    assert low > 0
