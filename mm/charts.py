"""The four charts. Each function draws one table of results and saves it."""

import matplotlib

matplotlib.use("Agg")  # draw straight to files, no window needed
import matplotlib.pyplot as plt

FIXED, LEARNING = "#257de0", "#f47230"
INK, MUTED, GRID = "#191919", "#666666", "#e4e4e4"

plt.rcParams.update({
    "font.size": 10, "text.color": INK, "axes.labelcolor": MUTED, "axes.edgecolor": GRID,
    "xtick.color": MUTED, "ytick.color": MUTED, "axes.spines.top": False,
    "axes.spines.right": False, "axes.grid": True, "axes.grid.axis": "y", "grid.color": GRID,
    "axes.axisbelow": True, "legend.frameon": False, "lines.linewidth": 2,
})


def market_label(market):
    return market.upper().replace("USDT", "/USDT")


def _finish(figure, title, subtitle, path):
    inch = 1 / figure.get_figheight()
    figure.text(0.01, 1 - 0.10 * inch, title, va="top", fontsize=13, fontweight="bold")
    figure.text(0.01, 1 - 0.38 * inch, subtitle, va="top", color=MUTED)
    figure.tight_layout(rect=(0, 0, 1, 1 - 0.65 * inch))
    figure.savefig(path, dpi=160)
    plt.close(figure)


def _points(ax, x, rows, color, label, **style):
    """Averages with their 95% confidence intervals."""
    ax.errorbar(x, rows["mean"], yerr=[rows["mean"] - rows.low, rows.high - rows["mean"]],
                color=color, label=label, marker="o", markersize=7, capsize=3, **style)


def _pair(ax, table, column, series):
    """Two series side by side for each market, with the averages written next to them."""
    markets = list(table.market.unique())
    for (name, color), side in zip(series, (-1, 1)):
        rows = table[table[column] == name]
        x = [markets.index(market) + side * 0.08 for market in rows.market]
        _points(ax, x, rows, color, name, linestyle="none")
        _write_values(ax, x, rows["mean"], side)
    _market_axis(ax, markets)
    ax.legend(loc="lower left", bbox_to_anchor=(0, 1), ncol=2, borderaxespad=0.2)


def _write_values(ax, x, values, side=1, form="{:.2f}"):
    for position, value in zip(x, values):
        ax.annotate(form.format(value), (position, value), xytext=(side * 9, 0),
                    textcoords="offset points", va="center", ha="left" if side > 0 else "right")


def _market_axis(ax, markets):
    ax.axhline(0, color=MUTED, linewidth=1)
    ax.set_xticks(range(len(markets)), [market_label(market) for market in markets])
    ax.set_xlim(-0.5, len(markets) - 0.5)


def markout_over_time(table, path, source):
    markets = table.market.unique()
    figure, axes = plt.subplots(1, len(markets), figsize=(10, 4), sharey=True, squeeze=False)
    for ax, market in zip(axes[0], markets):
        rows = table[table.market == market]
        _points(ax, rows.horizon, rows, FIXED, None)
        ax.axhline(0, color=MUTED, linewidth=1)
        ax.set(title=market_label(market), xlabel="seconds after the trade", xticks=rows.horizon)
    axes[0][0].set_ylabel("markout, basis points")
    _finish(figure, "How far the price moves after a trade",
            f"Average move after a burst of trades, with 95% intervals. {source}.", path)


def trades_versus_bursts(table, path, source):
    figure, ax = plt.subplots(figsize=(8, 4.4))
    _pair(ax, table, "counting", (("every trade", MUTED), ("bursts", FIXED)))
    ax.set_ylabel("markout after 5 s, basis points")
    _finish(figure, "Counting every trade separately, or each burst once",
            f"Average move 5 s after a trade, with 95% intervals. {source}.", path)


def result_by_width(table, path):
    markets, sessions = table.market.unique(), table.session.unique()
    figure, axes = plt.subplots(len(sessions), len(markets), squeeze=False, sharex="col",
                                sharey="col", figsize=(10, 1.4 + 2.7 * len(sessions)))
    for row, session in zip(axes, sessions):
        for ax, market in zip(row, markets):
            rows = table[(table.session == session) & (table.market == market)]
            for strategy, color in (("fixed", FIXED), ("learning", LEARNING)):
                line = rows[rows.strategy == strategy]
                ax.plot(line.width, line["mean"], color=color, label=strategy)
                ax.fill_between(line.width, line.low, line.high, color=color, alpha=0.15, linewidth=0)
                chosen = line[line.chosen]
                ax.plot(chosen.width, chosen["mean"], "o", color=color, markersize=8,
                        markeredgecolor="white", markeredgewidth=1.5)
            ax.axhline(0, color=MUTED, linewidth=1)
            ax.set_title(f"{market_label(market)}, {session}")
        row[0].set_ylabel("result per trade, bp")
    for ax in axes[-1]:
        ax.set_xlabel("width w, basis points")
    figure.legend(*axes[0][0].get_legend_handles_labels(), loc="upper right", ncol=2)
    _finish(figure, "Result per trade at different quote widths",
            "Before fees, with 95% intervals. Dots mark the widths chosen on session A.", path)


def final_result(table, path):
    figure, (left, right) = plt.subplots(1, 2, figsize=(10, 4.4), width_ratios=(3, 2))
    _pair(left, table, "measure", (("fixed", FIXED), ("learning", LEARNING)))
    left.set_ylabel("result per trade, basis points")

    rows = table[table.measure == "difference"]
    _points(right, range(len(rows)), rows, INK, None, linestyle="none")
    _write_values(right, range(len(rows)), rows["mean"], form="{:+.2f}")
    _market_axis(right, rows.market)
    right.set_title("Learning minus fixed", loc="left", fontsize=10)
    _finish(figure, "Final test: session C, never looked at before",
            "Average result per trade before fees, with 95% intervals. Right, above 0: learning is better.", path)
