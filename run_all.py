"""Recreate every result and chart.

    python run_all.py                recreate the tables and charts
    python run_all.py --fit          choose the settings again on session A
    python run_all.py --final-test   open session C; works only once

Without the full recordings, which are too large for GitHub, charts 1-3 are made
from the small data/sample.csv and saved in figures/sample/.
"""

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from mm import charts
from mm.backtest import TARGET_RATE, decision_seconds, matched_widths, run
from mm.belief import Q_CHOICES, TAU_CHOICES, signal_at
from mm.load import bursts, load, summary
from mm.markout import HORIZONS, markout
from mm.stats import difference_ci, mean_ci
from mm.strategies import fit_k

ROOT = Path(__file__).parent
RAW = ROOT / "data" / "raw"
SAMPLE = ROOT / "data" / "sample.csv"
SETTINGS = ROOT / "settings.json"
FIGURES = ROOT / "figures"
RESULTS = ROOT / "results"
FINAL = RESULTS / "final_test.csv"
WIDTHS = np.arange(0, 3.01, 0.25)  # basis points, for chart 3


# ---------- choosing the settings on session A ----------

def fit_settings(markets):
    """Choose q and tau for all markets together, then k and the widths for each market."""
    scores = {}
    for q in Q_CHOICES:
        for tau in TAU_CHOICES:
            fits = []
            for market in markets.values():
                seconds = decision_seconds(market)
                fits.append(fit_k(market, seconds, signal_at(seconds, market.trades, q, tau)))
            scores[q, tau] = np.mean([r2 for _, r2 in fits])
            print(f"q {q:<5} tau {tau:<3} explains {scores[q, tau]:.3%} of the next 5 s   k:",
                  "  ".join(f"{k:+.2f}" for k, _ in fits))
    q, tau = max(scores, key=scores.get)

    settings = {"q": q, "tau": tau, "markets": {}}
    for name, market in markets.items():
        seconds = decision_seconds(market)
        signal = signal_at(seconds, market.trades, q, tau)
        k, _ = fit_k(market, seconds, signal)
        fixed, learning = matched_widths(market, signal, k)
        settings["markets"][name] = {
            "k": round(k, 4), "w_fixed": round(fixed, 4), "w_learning": round(learning, 4)}
    return settings


# ---------- tables ----------

def compare(markets, settings, touch=False):
    """Both strategies at their chosen widths, and the difference between them."""
    rows = []
    for name, market in markets.items():
        chosen = settings["markets"][name]
        seconds = decision_seconds(market)
        signal = signal_at(seconds, market.trades, settings["q"], settings["tau"])
        fixed = run(market, signal, 0, chosen["w_fixed"], touch)
        learning = run(market, signal, chosen["k"], chosen["w_learning"], touch)
        for strategy, fills in (("fixed", fixed), ("learning", learning)):
            rows.append([name, strategy, *mean_ci(fills.result_bp, fills.time),
                         len(fills), len(fills) / len(seconds)])
        rows.append([name, "difference",
                     *difference_ci(learning.result_bp, learning.time, fixed.result_bp, fixed.time),
                     np.nan, np.nan])
    return pd.DataFrame(rows, columns=["market", "measure", "mean", "low", "high",
                                       "fills", "fills_per_second"])


def markout_table(markets):
    """Price moves for every way of counting trades and both choices of starting price."""
    rows = []
    for name, market in markets.items():
        for counting, trades in (("every trade", market.trades), ("bursts", bursts(market.trades))):
            for before in (0.15, 1.0):
                for horizon in HORIZONS:
                    moves = markout(market, trades, horizon, before)
                    rows.append([name, counting, before, horizon, *mean_ci(moves, trades.time),
                                 len(trades)])
    return pd.DataFrame(rows, columns=["market", "counting", "before", "horizon",
                                       "mean", "low", "high", "count"])


def width_table(sessions, settings):
    """Result per trade over a range of widths, including the two chosen ones."""
    rows = []
    for session, markets in sessions.items():
        for name, market in markets.items():
            chosen = settings["markets"][name]
            seconds = decision_seconds(market)
            signal = signal_at(seconds, market.trades, settings["q"], settings["tau"])
            for strategy, k, own in (("fixed", 0, chosen["w_fixed"]),
                                     ("learning", chosen["k"], chosen["w_learning"])):
                for width in sorted({*WIDTHS, own}):
                    fills = run(market, signal, k, width)
                    rows.append([session, name, strategy, width, width == own,
                                 *mean_ci(fills.result_bp, fills.time), len(fills)])
    return pd.DataFrame(rows, columns=["session", "market", "strategy", "width", "chosen",
                                       "mean", "low", "high", "fills"])


# ---------- running it ----------

def show(title, table):
    print(f"\n{title}\n{table.round(3).to_string(index=False)}")


def recreate(sessions, settings, figures, results):
    """Tables and charts 1-3. The first session is the one used for charts 1 and 2."""
    figures.mkdir(parents=True, exist_ok=True)
    results.mkdir(parents=True, exist_ok=True)
    first = next(iter(sessions))
    for name, markets in sessions.items():
        print(f"\n{name}\n{summary(markets).round(3).to_string()}")
        for rule, touch in (("conservative", False), ("looser", True)):
            table = compare(markets, settings, touch)
            show(f"{name}, {rule} fill rule", table)
            table.to_csv(results / f"{name.replace(' ', '_')}_{rule}.csv", index=False,
                         float_format="%.6g")

    moves = markout_table(sessions[first])
    show(f"Markouts, {first}", moves)
    moves.to_csv(results / "markouts.csv", index=False, float_format="%.6g")
    main = moves[moves.before == 0.15]
    source = first[0].upper() + first[1:]
    charts.markout_over_time(main[main.counting == "bursts"], figures / "1_markout.png", source)
    charts.trades_versus_bursts(main[main.horizon == 5], figures / "2_bursts.png", source)

    widths = width_table(sessions, settings)
    widths.to_csv(results / "widths.csv", index=False, float_format="%.6g")
    charts.result_by_width(widths, figures / "3_widths.png")


def final_test(settings):
    """Run session C with the saved settings and store the result for good."""
    if FINAL.exists():
        sys.exit("The final test has already been run. Its result is in results/final_test.csv.")
    markets = load(RAW / "C.csv")
    print(summary(markets).round(3).to_string())
    RESULTS.mkdir(exist_ok=True)
    compare(markets, settings).to_csv(FINAL, index=False, float_format="%.6g")
    compare(markets, settings, touch=True).to_csv(
        RESULTS / "final_test_looser.csv", index=False, float_format="%.6g")


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--fit", action="store_true", help="choose the settings again on session A")
    parser.add_argument("--final-test", action="store_true", help="open session C, only once")
    args = parser.parse_args()

    if args.fit:
        SETTINGS.write_text(json.dumps(fit_settings(load(RAW / "A.csv")), indent=2) + "\n")
    settings = json.loads(SETTINGS.read_text())
    if args.final_test:
        final_test(settings)

    recorded = {f"session {s}": RAW / f"{s}.csv" for s in "AB" if (RAW / f"{s}.csv").exists()}
    if recorded:
        recreate({name: load(path) for name, path in recorded.items()}, settings, FIGURES, RESULTS)
    else:
        print("Full recordings not found, using the small sample instead.")
        recreate({"sample": load(SAMPLE)}, settings, FIGURES / "sample", RESULTS / "sample")

    if FINAL.exists():
        result = pd.read_csv(FINAL)
        show("Final test, session C, before fees", result)
        charts.final_result(result, FIGURES / "4_final_test.png")


if __name__ == "__main__":
    main()
