"""Confidence intervals that respect how trades cluster in time.

Trades a moment apart are not independent, so treating each one as separate
evidence gives intervals that are far too narrow. We resample whole 10-second
blocks of time instead (a block bootstrap).
"""

import numpy as np

BLOCK = 10.0      # seconds
RESAMPLES = 2000


def mean_ci(values, times):
    """Mean of the values and its 95% confidence interval: (mean, low, high)."""
    keep = np.isfinite(values)
    values, blocks = np.asarray(values)[keep], _block_number(np.asarray(times)[keep])
    if len(values) == 0:
        return np.nan, np.nan, np.nan
    picks = _resample(blocks.max() + 1)
    means = _resampled_means(values, blocks, picks)
    return (values.mean(), *np.nanpercentile(means, [2.5, 97.5]))


def difference_ci(values_a, times_a, values_b, times_b):
    """Mean of a minus mean of b, with its 95% confidence interval.

    Both sides use the same resampled blocks, because both saw the same market.
    """
    if len(values_a) == 0 or len(values_b) == 0:
        return np.nan, np.nan, np.nan
    blocks = _block_number(np.concatenate([times_a, times_b]))
    blocks_a, blocks_b = blocks[:len(times_a)], blocks[len(times_a):]
    picks = _resample(blocks.max() + 1)
    differences = (_resampled_means(values_a, blocks_a, picks)
                   - _resampled_means(values_b, blocks_b, picks))
    return (np.mean(values_a) - np.mean(values_b), *np.nanpercentile(differences, [2.5, 97.5]))


def _block_number(times):
    """Number the 10-second blocks that contain data 0, 1, 2, ..."""
    return np.unique(np.floor(times / BLOCK), return_inverse=True)[1]


def _resample(number_of_blocks):
    """Each row is one new data set: block numbers drawn at random, with repeats."""
    return np.random.default_rng(0).integers(number_of_blocks, size=(RESAMPLES, number_of_blocks))


def _resampled_means(values, blocks, picks):
    size = picks.shape[1]
    totals = np.bincount(blocks, weights=values, minlength=size)
    counts = np.bincount(blocks, minlength=size)
    with np.errstate(invalid="ignore"):  # a resample can contain no trades at all
        return totals[picks].sum(axis=1) / counts[picks].sum(axis=1)
