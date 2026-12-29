"""Draw the figures of the report from the saved results: python report/figures.py"""

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

HERE = Path(__file__).parent
RESULTS = HERE.parent / "results"
MARKETS = {"btcusdt": "BTC", "ethusdt": "ETH", "solusdt": "SOL"}
STYLE = {"fixed": ("#1b1b1b", "o", "-"), "learning": ("#c44e1c", "s", "--"), "book": ("#1f5fa8", "^", ":")}

plt.rcParams.update({
    "font.family": "cmr10", "mathtext.fontset": "cm", "axes.formatter.use_mathtext": True,
    "font.size": 9, "axes.titlesize": 9.5, "axes.linewidth": 0.6, "xtick.direction": "in",
    "ytick.direction": "in", "legend.frameon": False, "lines.linewidth": 1, "lines.markersize": 4, "svg.hashsalt": "report",
})


def errors(rows):
    return [rows["mean"] - rows.low, rows.high - rows["mean"]]


def save(figure, name):
    figure.tight_layout()
    figure.savefig(HERE / f"{name}.svg", bbox_inches="tight", metadata={"Date": None})
    plt.close(figure)


def markouts():
    table = pd.read_csv(RESULTS / "markouts.csv").query("before == 0.15")
    figure, axes = plt.subplots(1, 3, figsize=(6.3, 2.2), sharey=True)
    for ax, (market, name) in zip(axes, MARKETS.items()):
        for counting, color, marker in (("every trade", "#777777", "D"), ("bursts", "#1b1b1b", "o")):
            rows = table[(table.market == market) & (table.counting == counting)]
            ax.errorbar(range(3), rows["mean"], errors(rows), color=color, marker=marker, capsize=2,
                        label=counting)
        ax.axhline(0, color="black", linewidth=0.5)
        ax.set(title=name, xticks=range(3), xticklabels=rows.horizon, xlabel="horizon $h$ (s)")
    axes[0].set_ylabel("markout (bp)")
    axes[2].legend(loc="upper right")
    save(figure, "markouts")


def differences():
    files = {"C": "final_test_session_C", "D": "final_test_session_D", "E": "final_test_session_E",
             "C+D+E": "final_test"}
    tables = {name: pd.read_csv(RESULTS / f"{file}.csv") for name, file in files.items()}
    figure, axes = plt.subplots(1, 2, figsize=(6.3, 2.3), sharey=True, sharex=True)
    for ax, market in zip(axes, ("btcusdt", "ethusdt")):
        for shift, strategy in ((0.13, "learning"), (-0.13, "book")):
            color, marker, _ = STYLE[strategy]
            rows = pd.concat([t[(t.market == market) & (t.measure == f"{strategy} - fixed")]
                              for t in tables.values()])
            y = [3 - i + shift for i in range(4)]
            ax.errorbar(rows["mean"], y, xerr=errors(rows), color=color, marker=marker, capsize=2,
                        linestyle="none", label=f"{strategy} $-$ fixed")
        ax.axvline(0, color="black", linewidth=0.5)
        ax.axhline(0.5, color="#999999", linewidth=0.5, linestyle=":")
        ax.set(title=MARKETS[market], xlabel="difference (bp per trade)", yticks=range(4),
               yticklabels=reversed(["session C", "session D", "session E", "pooled"]))
    axes[0].legend(loc="upper left", fontsize=8, ncol=2, columnspacing=1, handletextpad=0.4)
    axes[0].set_ylim(-0.5, 4.2)
    save(figure, "differences")


def power():
    table = pd.read_csv(RESULTS / "simulation.csv")
    levels = table.groupby("one_sided")
    k = levels.k.mean()
    settings = json.loads((HERE.parent / "settings.json").read_text())["markets"]
    figure, (left, right) = plt.subplots(1, 2, figsize=(6.3, 2.4))
    color = STYLE["learning"][0]
    left.plot(table.one_sided.map(k), table["mean"], "o", color=color, alpha=0.3, markersize=3, markeredgewidth=0)
    left.plot(k, levels["mean"].mean(), "-s", color=color)
    left.set(title="(a) gain from learning", ylabel="learning $-$ fixed (bp per trade)")
    right.plot(k, (table.low > 0).groupby(table.one_sided).mean(), "-s", color=color)
    right.set(title="(b) share of tests that detect it", ylim=(-0.05, 1.12))
    for ax in (left, right):
        ax.axhline(0, color="black", linewidth=0.5)
        ax.set_xlabel("signal strength $k$ (bp)")
        for market in ("btcusdt", "ethusdt"):
            value = settings[market]["learning"]["k"]
            ax.axvline(value, color="#777777", linewidth=0.7, linestyle=":")
            ax.annotate(MARKETS[market], (value, 1), xycoords=("data", "axes fraction"), xytext=(2, -9),
                        textcoords="offset points", fontsize=7.5, color="#555555")
    save(figure, "power")


def widths():
    table = pd.read_csv(RESULTS / "widths.csv")
    figure, axes = plt.subplots(2, 3, figsize=(6.3, 3.7), sharex=True, sharey="col")
    for row, session in zip(axes, table.session.unique()):
        for ax, (market, name) in zip(row, MARKETS.items()):
            for strategy, (color, marker, line) in STYLE.items():
                rows = table[(table.session == session) & (table.market == market) & (table.strategy == strategy)]
                ax.plot(rows.width, rows["mean"], line, color=color, label=strategy)
                chosen = rows[rows.chosen]
                ax.plot(chosen.width, chosen["mean"], marker, color=color)
            ax.set_title(f"{name}, {session}")
        row[0].set_ylabel("result (bp per trade)")
    for ax in axes[1]:
        ax.set_xlabel("width $w$ (bp)")
    figure.legend(*axes[0][0].get_legend_handles_labels(), loc="upper center", ncol=3, bbox_to_anchor=(0.5, 1.05))
    save(figure, "widths")


if __name__ == "__main__":
    markouts()
    differences()
    power()
    widths()
