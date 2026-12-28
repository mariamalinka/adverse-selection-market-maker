"""What the learning strategy believes about the traders it faces.

Three hidden states: an informed buyer is active, nobody informed is active
(quiet), or an informed seller is active. Every burst of trades shifts the
probabilities (Bayes' rule), and between bursts they drift back to the start.
"""

import numpy as np

from mm.load import bursts

START = np.array([0.25, 0.50, 0.25])  # informed buyer, quiet, informed seller
Q_CHOICES = (0.6, 0.75, 0.9)
TAU_CHOICES = (1, 5, 20)              # seconds


def bayes_update(probabilities, chance_of_event):
    """New probability = old probability x chance of what we just saw, rescaled to sum to 1."""
    updated = probabilities * chance_of_event
    return updated / updated.sum()


def relax(probabilities, seconds, tau):
    """Move the probabilities back towards START as time passes without news."""
    return START + (probabilities - START) * np.exp(-seconds / tau)


def beliefs_after(times, sides, q, tau):
    """Probabilities of the three states right after each burst, one row per burst."""
    chance = {1: np.array([q, 0.5, 1 - q]), -1: np.array([1 - q, 0.5, q])}
    probabilities, last_time = START, 0.0
    rows = np.empty((len(times), 3))
    for i, (time, side) in enumerate(zip(times, sides)):
        probabilities = bayes_update(relax(probabilities, time - last_time, tau), chance[side])
        rows[i], last_time = probabilities, time
    return rows


def signal_at(moments, trades, q, tau):
    """P(informed buyer) - P(informed seller) at each moment, from -1 to 1.

    Only trades received strictly before the moment are used.
    """
    b = bursts(trades)
    beliefs = beliefs_after(b.time.to_numpy(), b.side.to_numpy(), q, tau)
    # START is symmetric, so the signal itself simply decays towards zero between bursts
    after = np.append(beliefs[:, 0] - beliefs[:, 2], 0.0)
    time = np.append(b.time.to_numpy(), -np.inf)
    last = np.searchsorted(b.time.to_numpy(), moments, side="left") - 1  # -1 = no burst yet
    return after[last] * np.exp(-(moments - time[last]) / tau)
