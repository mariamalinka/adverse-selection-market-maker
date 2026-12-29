"""Recreate every result and chart.

    python run_all.py                recreate the tables and charts
    python run_all.py --fit          choose the settings again on session A
    python run_all.py --simulate     repeat the simulated market
    python run_all.py --final-test   open sessions C, D and E; works only once

Without the full recordings, which are too large for GitHub, charts 1-4 are made
from the small data/sample.csv and saved in figures/sample/.
"""

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from mm import charts
from mm.backtest import decision_seconds, matched_widths, run
from mm.belief import Q_CHOICES, TAU_CHOICES, signal_at
from mm.load import bursts, load, summary
from mm.markout import HORIZONS, markout
from mm.simulate import simulation_table
from mm.stats import difference_ci, mean_ci
from mm.strategies import STRATEGIES, fit_k, signals

ROOT = Path(__file__).parent
RAW = ROOT / "data" / "raw"
SAMPLE = ROOT / "data" / "sample.csv"
SETTINGS = ROOT / "settings.json"
FIGURES = ROOT / "figures"
RESULTS = ROOT / "results"
FINAL = RESULTS / "final_test.csv"
SIMULATION = RESULTS / "simulation.csv"
WIDTHS = np.arange(0, 3.01, 0.25)  # basis points, for chart 3
FINAL_SESSIONS = "CDE"
PARTS = ("earned", "during", "after", "result")


# ---------- choosing the settings on session A ----------

def fit_settings(markets):
    """Choose q and tau for all markets together, then k and w for each market."""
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
        signal = signals(market, seconds, q, tau)
        k = {s: 0.0 if s == "fixed" else fit_k(market, seconds, signal[s])[0] for s in STRATEGIES}
        w = matched_widths(market, signal, k)
        settings["markets"][name] = {
            s: {"k": round(float(k[s]), 4), "w": round(w[s], 4)} for s in STRATEGIES}
    return settings


# ---------- tables ----------

def replay(market, name, settings, touch=False):
    """The fills of every strategy in one market, with the saved settings."""
    seconds = decision_seconds(market)
    signal = signals(market, seconds, settings["q"], settings["tau"])
    chosen = settings["markets"][name]
    return {s: run(market, signal[s], chosen[s]["k"], chosen[s]["w"], touch) for s in STRATEGIES}


def compare(sessions, settings, touch=False):
    """Every strategy over all given sessions together, and its difference from the fixed one."""
    rows = []
    for name in settings["markets"]:
        replays = [replay(markets[name], name, settings, touch) for markets in sessions]
        fills = {s: pd.concat([r[s] for r in replays], ignore_index=True) for s in STRATEGIES}
        seconds = sum(len(decision_seconds(markets[name])) for markets in sessions)
        fixed = fills["fixed"]
        for strategy in STRATEGIES:
            f = fills[strategy]
            rows.append([name, strategy, *mean_ci(f.result_bp, f.time), len(f), len(f) / seconds])
        for strategy in STRATEGIES[1:]:
            f = fills[strategy]
            rows.append([name, f"{strategy} - fixed",
                         *difference_ci(f.result_bp, f.time, fixed.result_bp, fixed.time),
                         np.nan, np.nan])
    return pd.DataFrame(rows, columns=["market", "measure", "mean", "low", "high",
                                       "fills", "fills_per_second"])


def parts_table(markets, settings):
    """Where the result of an average trade comes from."""
    rows = []
    for name, market in markets.items():
        for strategy, fills in replay(market, name, settings).items():
            for part in PARTS:
                rows.append([name, strategy, part, *mean_ci(fills[f"{part}_bp"], fills.time)])
    return pd.DataFrame(rows, columns=["market", "strategy", "part", "mean", "low", "high"])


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
    """Result per trade over a range of widths, including the chosen ones."""
    rows = []
    for session, markets in sessions.items():
        for name, market in markets.items():
            seconds = decision_seconds(market)
            signal = signals(market, seconds, settings["q"], settings["tau"])
            for strategy, chosen in settings["markets"][name].items():
                for width in sorted({*WIDTHS, chosen["w"]}):
                    fills = run(market, signal[strategy], chosen["k"], width)
                    rows.append([session, name, strategy, width, width == chosen["w"],
                                 *mean_ci(fills.result_bp, fills.time), len(fills)])
    return pd.DataFrame(rows, columns=["session", "market", "strategy", "width", "chosen",
                                       "mean", "low", "high", "fills"])


# ---------- running it ----------

def show(title, table):
    print(f"\n{title}\n{table.round(3).to_string(index=False)}")


def recreate(sessions, settings, figures, results):
    """Tables and charts 1-4. Charts 1, 2 and 4 use the first session."""
    figures.mkdir(parents=True, exist_ok=True)
    results.mkdir(parents=True, exist_ok=True)
    first = next(iter(sessions))
    for name, markets in sessions.items():
        print(f"\n{name}\n{summary(markets).round(3).to_string()}")
        for rule, touch in (("conservative", False), ("looser", True)):
            table = compare([markets], settings, touch)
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

    parts = parts_table(sessions[first], settings)
    show(f"Where the result comes from, {first}", parts)
    parts.to_csv(results / "parts.csv", index=False, float_format="%.6g")
    charts.result_parts(parts, figures / "4_parts.png", source)


def final_test(settings):
    """Run the test sessions with the saved settings and store the result for good."""
    if FINAL.exists():
        sys.exit("The final test has already been run. Its result is in results/final_test.csv.")
    paths = [RAW / f"{s}.csv" for s in FINAL_SESSIONS]
    if not all(path.exists() for path in paths):
        sys.exit("The final test needs all of its recordings: " + ", ".join(FINAL_SESSIONS))
    sessions = [load(path) for path in paths]

    tables = {"final_test": compare(sessions, settings),
              "final_test_looser": compare(sessions, settings, touch=True)}
    for letter, markets in zip(FINAL_SESSIONS, sessions):
        print(f"\nsession {letter}\n{summary(markets).round(3).to_string()}")
        tables[f"final_test_session_{letter}"] = compare([markets], settings)
    RESULTS.mkdir(exist_ok=True)
    for name, table in tables.items():
        table.to_csv(RESULTS / f"{name}.csv", index=False, float_format="%.6g")


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--fit", action="store_true", help="choose the settings again on session A")
    parser.add_argument("--simulate", action="store_true", help="repeat the simulated market")
    parser.add_argument("--final-test", action="store_true", help="open sessions C, D and E, only once")
    args = parser.parse_args()

    if args.fit:
        SETTINGS.write_text(json.dumps(fit_settings(load(RAW / "A.csv")), indent=2) + "\n")
    settings = json.loads(SETTINGS.read_text())
    if args.simulate:
        simulation_table(settings["q"], settings["tau"]).to_csv(SIMULATION, index=False,
                                                                float_format="%.6g")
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
        show("Final test, sessions C, D and E, before fees", result)
        charts.final_result(result, FIGURES / "5_final_test.png")
    if SIMULATION.exists():
        real_k = {m: settings["markets"][m]["learning"]["k"] for m in ("btcusdt", "ethusdt")}
        charts.simulated_gain(pd.read_csv(SIMULATION), real_k, FIGURES / "6_simulation.png")


if __name__ == "__main__":
    main()
