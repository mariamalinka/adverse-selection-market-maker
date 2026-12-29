"""The six charts. Each function draws one table of results and saves it."""

import matplotlib

matplotlib.use("Agg")  # draw straight to files, no window needed
import matplotlib.pyplot as plt

INK, MUTED, GRID = "#191919", "#666666", "#e4e4e4"
BLUE, ORANGE, GREEN = "#257de0", "#f47230", "#00b894"
COLORS = {"fixed": BLUE, "learning": ORANGE, "book": GREEN}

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


def _side_by_side(ax, table, column, colors, spacing=0.24, form="{:.2f}"):
    """One point per market and series, with the averages written above them."""
    markets = list(table.market.unique())
    for i, (name, color) in enumerate(colors.items()):
        rows = table[table[column] == name]
        shift = (i - (len(colors) - 1) / 2) * spacing
        x = [markets.index(market) + shift for market in rows.market]
        _points(ax, x, rows, color, name, linestyle="none")
        _write_values(ax, x, rows, form)
    _market_axis(ax, markets)
    ax.legend(loc="lower left", bbox_to_anchor=(0, 1), ncol=len(colors), borderaxespad=0.2)


def _write_values(ax, x, rows, form):
    for position, value, top in zip(x, rows["mean"], rows["high"]):
        ax.annotate(form.format(value), (position, top), xytext=(0, 6), fontsize=8,
                    textcoords="offset points", ha="center")


def _market_axis(ax, markets):
    ax.axhline(0, color=MUTED, linewidth=1)
    ax.set_xticks(range(len(markets)), [market_label(market) for market in markets])
    ax.set_xlim(-0.5, len(markets) - 0.5)


def markout_over_time(table, path, source):
    markets = table.market.unique()
    figure, axes = plt.subplots(1, len(markets), figsize=(10, 4), sharey=True, squeeze=False)
    for ax, market in zip(axes[0], markets):
        rows = table[table.market == market]
        _points(ax, rows.horizon, rows, BLUE, None)
        ax.axhline(0, color=MUTED, linewidth=1)
        ax.set(title=market_label(market), xlabel="seconds after the trade", xticks=rows.horizon)
    axes[0][0].set_ylabel("markout, basis points")
    _finish(figure, "How far the price moves after a trade",
            f"Average move after a burst of trades, with 95% intervals. {source}.", path)


def trades_versus_bursts(table, path, source):
    figure, ax = plt.subplots(figsize=(8, 4.4))
    _side_by_side(ax, table, "counting", {"every trade": MUTED, "bursts": BLUE})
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
            for strategy, color in COLORS.items():
                line = rows[rows.strategy == strategy]
                ax.plot(line.width, line["mean"], color=color, label=strategy)
                ax.fill_between(line.width, line.low, line.high, color=color, alpha=0.12, linewidth=0)
                chosen = line[line.chosen]
                ax.plot(chosen.width, chosen["mean"], "o", color=color, markersize=8,
                        markeredgecolor="white", markeredgewidth=1.5)
            ax.axhline(0, color=MUTED, linewidth=1)
            ax.set_title(f"{market_label(market)}, {session}")
        row[0].set_ylabel("result per trade, bp")
    for ax in axes[-1]:
        ax.set_xlabel("width w, basis points")
    figure.legend(*axes[0][0].get_legend_handles_labels(), loc="upper right", ncol=3)
    _finish(figure, "Result per trade at different quote widths",
            "Before fees, with 95% intervals. Dots mark the widths chosen on session A.", path)


def result_parts(table, path, source):
    names = {"earned": "earned by\nthe quote", "during": "move until\nit expired",
             "after": "move in the\nnext 5 s", "result": "total"}
    markets = table.market.unique()
    figure, axes = plt.subplots(1, len(markets), figsize=(11, 4.2), sharey=True, squeeze=False)
    for ax, market in zip(axes[0], markets):
        for i, (strategy, color) in enumerate(COLORS.items()):
            rows = table[(table.market == market) & (table.strategy == strategy)]
            x = [list(names).index(part) + (i - 1) * 0.2 for part in rows.part]
            _points(ax, x, rows, color, strategy, linestyle="none")
        ax.axhline(0, color=MUTED, linewidth=1)
        ax.set_title(market_label(market))
        ax.set_xticks(range(len(names)), names.values(), fontsize=8)
    axes[0][0].set_ylabel("basis points per trade")
    figure.legend(*axes[0][0].get_legend_handles_labels(), loc="upper right", ncol=3)
    _finish(figure, "Where the result of a trade comes from",
            f"Average per trade before fees, with 95% intervals. {source}.", path)


def final_result(table, path):
    figure, (left, right) = plt.subplots(1, 2, figsize=(11, 4.4), width_ratios=(3, 2))
    _side_by_side(left, table, "measure", COLORS)
    left.set_ylabel("result per trade, basis points")
    _side_by_side(right, table, "measure",
                  {f"{s} - fixed": COLORS[s] for s in ("learning", "book")},
                  spacing=0.4, form="{:.3f}")
    _finish(figure, "Final test: sessions C, D and E, never looked at before",
            "Average result per trade before fees, with 95% intervals. "
            "Right, above 0: better than fixed quotes.", path)


def simulated_gain(table, real_k, path):
    """Every simulated final test, against how much the signal was worth in it."""
    figure, ax = plt.subplots(figsize=(8, 4.4))
    ax.axhline(0, color=MUTED, linewidth=1)
    levels = table.groupby("one_sided")
    k = levels.k.mean()
    ax.plot(table.one_sided.map(k), table["mean"], "o", color=ORANGE, alpha=0.3, markersize=5,
            markeredgewidth=0, label="one simulated test")
    ax.plot(k, levels["mean"].mean(), "-o", color=ORANGE, markersize=7, label="average")
    # The first two levels are close together, so their labels lean away from each other
    for (one_sided, runs), x, align in zip(levels, k, ["right", "left"] + ["center"] * len(k)):
        ax.annotate(f"{one_sided:.0%}\n{(runs.low > 0).sum()} of {len(runs)}", (x, runs["mean"].max()),
                    xytext=(0, 7), textcoords="offset points", ha=align, fontsize=8)
    for market, value in real_k.items():
        ax.axvline(value, color=MUTED, linewidth=1, linestyle=":")
        ax.annotate(f"real {market_label(market)[:3]}", (value, 1), xycoords=("data", "axes fraction"),
                    xytext=(3, -10), textcoords="offset points", fontsize=8, color=MUTED)
    ax.margins(y=0.15)
    ax.set(xlabel="k: price move in the next 5 s when the signal is at its strongest, basis points",
           ylabel="learning minus fixed, bp per trade")
    ax.legend(loc=(0.42, 0.72))
    _finish(figure, "Simulated market: how strong must informed traders be?",
            "Labels: share of trades on the informed side, and how many tests found learning better.",
            path)
