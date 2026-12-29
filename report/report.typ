// Build: python report/figures.py, then: typst compile --root . report/report.typ
// Every number in the tables is read from results/ and settings.json.

#let names = (btcusdt: "BTC", ethusdt: "ETH", solusdt: "SOL")
#let read(file) = csv("../results/" + file, row-type: dictionary)
#let final = read("final_test.csv")
#let looser = read("final_test_looser.csv")
#let settings = json("../settings.json")
#let pick(rows, market, measure) = rows.find(r => r.market == market and r.measure == measure)
#let num(x, digits: 2) = {
  let v = calc.round(float(x), digits: digits)
  let s = str(calc.abs(v))
  if not s.contains(".") { s += "." }
  while s.split(".").at(1).len() < digits { s += "0" }
  if v < 0 { sym.minus } + s
}
#let int-text(x) = {
  let s = str(int(float(x)))
  if s.len() > 3 { s.slice(0, -3) + "," + s.slice(-3) } else { s }
}
#let ci(r, digits: 2) = [#num(r.mean, digits: digits) #h(2pt) \[#num(r.low, digits: digits), #num(r.high, digits: digits)\]]

#set document(title: "Does Learning from Order Flow Protect a Market Maker?", author: "Maria")
#set page(paper: "a4", margin: (x: 2.6cm, y: 2.5cm), numbering: "1")
#set text(font: "New Computer Modern", size: 10.5pt, lang: "en")
#set par(justify: true, leading: 0.62em, spacing: 0.62em, first-line-indent: 1.4em)
#set heading(numbering: "1.1")
#show heading: it => block(above: 1.35em, below: 0.75em, text(size: if it.level == 1 { 12.5pt } else { 10.8pt }, it))
#set math.equation(numbering: "(1)")
#show figure: set block(above: 1.3em, below: 1.3em)
#set figure(placement: auto)
#set list(spacing: 0.75em)
#set enum(spacing: 0.75em)
#show list: set block(above: 0.9em, below: 0.9em)
#show enum: set block(above: 0.9em, below: 0.9em)
#show figure.caption: it => block(width: 94%, align(left, text(size: 9.2pt)[*#it.supplement #context it.counter.display(it.numbering).* #it.body]))
#show figure.where(kind: table): set figure.caption(position: top)
#set table(stroke: none, inset: (x: 5pt, y: 3.2pt))
#show table: set text(size: 9.2pt)
#let rule = table.hline(stroke: 0.4pt)
#let thick = table.hline(stroke: 0.9pt)
#show link: set text(fill: rgb("#1f3f7a"))

#align(center)[
  #v(0.4cm)
  #text(size: 17pt, weight: "bold")[Does Learning from Order Flow\ Protect a Market Maker?]
  #v(0.25cm)
  #text(size: 11.5pt)[Maria]
  #v(-0.1cm)
  #text(size: 9.5pt)[#link("https://github.com/mariamalinka/adverse-selection-market-maker")[github.com/mariamalinka/adverse-selection-market-maker]]
  #v(-0.1cm)
  #text(size: 10pt)[29 December 2026]
]
#v(0.35cm)
#pad(x: 1cm)[
  #set text(size: 9.6pt)
  #set par(first-line-indent: 0pt)
  #align(center)[*Abstract*]
  A market maker loses money when it trades with better informed counterparties. This paper tests whether quotes that are updated from observed trades with Bayes' rule reduce this loss, compared with fixed quotes that trade equally often. The data are ten hours of self-recorded quotes and trades for BTC, ETH and SOL on Binance. Settings are chosen on the first two hours, and the rules of the final test were written before its six hours of data were recorded. Learning changes the result by #num(pick(final, "btcusdt", "learning - fixed").mean, digits: 3) basis points per trade on BTC (95% confidence interval #num(pick(final, "btcusdt", "learning - fixed").low, digits: 3) to #num(pick(final, "btcusdt", "learning - fixed").high, digits: 3)) and by #num(pick(final, "ethusdt", "learning - fixed").mean, digits: 3) on ETH (#num(pick(final, "ethusdt", "learning - fixed").low, digits: 3) to #num(pick(final, "ethusdt", "learning - fixed").high, digits: 3)), while on SOL both strategies make the same trades. The null hypothesis of no difference is not rejected in any market, and all strategies lose money before fees. Simulations show that the test detects strong informed trading reliably, but has limited power at the signal strength found in the data.

  *Keywords:* market making, adverse selection, order flow, Bayesian learning, backtesting
]
#v(0.2cm)

= Introduction

A market maker offers to buy slightly below the market price and to sell slightly above it. It earns the spread when buyers and sellers arrive at random, and loses when the counterparty trades because the price is about to move. #cite(<glosten1985>, form: "prose") show that this _adverse selection_ alone is enough to create a spread, and that a rational market maker revises its estimate of value after every trade, since a purchase is weak evidence that the price is too low. #cite(<easley1996>, form: "prose") estimate the probability of informed trading from the arrival of buys and sells, and #cite(<avellaneda2008>, form: "prose") describe how a market maker should place its quotes around an estimate of value.

This paper asks a practical version of the question: _does a market maker that learns from other people's trades lose less per trade than one that does not, if both trade equally often?_ The hypotheses, for each market, are
$ H_0: Delta = 0 quad "against" quad H_1: Delta != 0, quad quad Delta = EE[r^"learning"] - EE[r^"fixed"], $ <hypothesis>
where $r$ is the result of one trade in basis points (bp), before fees.

Three errors make such a comparison look better than it is. A strategy can appear to win because it trades less, because one large order is counted as many observations, or because its settings were adjusted after the result was seen. The design addresses each of them: trading rates are matched (@matching), trades are grouped into bursts (@data), and the final test follows rules fixed in advance (@protocol).

= Data <data>

The data are the public Binance streams of best quotes and trades for BTC, ETH and SOL against USDT. Each trade carries the side that initiated it. All events are ordered by the time at which they were received. Five sessions of two hours were recorded on two consecutive days (@sessions). No session lost its connection, and the exchange's trade numbers show no missing trades.

#figure(
  table(
    columns: 6, align: (left, left, left, right, right, right),
    thick, table.header([Session], [Local time (2026)], [Use], [BTC], [ETH], [SOL]), rule,
    [A], [28 Dec, 01:09--03:09], [estimation], [113,948 / 8,555], [55,401 / 5,483], [7,900 / 3,783],
    [B], [28 Dec, 09:30--11:30], [validation], [61,452 / 7,703], [29,140 / 4,851], [7,605 / 4,144],
    [C], [28 Dec, 15:30--17:30], [final test], [120,215 / 10,634], [55,080 / 6,126], [8,452 / 4,252],
    [D], [29 Dec, 09:30--11:30], [final test], [53,768 / 6,641], [30,873 / 5,115], [6,575 / 4,077],
    [E], [29 Dec, 15:30--17:30], [final test], [169,020 / 16,196], [107,148 / 11,794], [10,335 / 4,974],
    thick,
  ),
  caption: [Recorded sessions, with the number of trades / bursts in each market.],
) <sessions>

One large order is often reported as many small trades. A _burst_ is a run of trades on the same side without a pause longer than one second, and it counts as one observation. The effect of this choice is visible in the markout, the price move after a trade in its own direction.

#block(breakable: false)[For a trade at time $t$ with side $d = plus.minus 1$ and mid price $m$, the markout after $h$ seconds is
$ M_h = 10^4 dot d dot (m(t+h) - m(t - 0.15)) / m(t - 0.15). $ <markout>]
Five seconds after a BTC trade, the average markout in session A is 1.67 bp when every trade counts and 0.16 bp when every burst counts once (@markouts). The larger number mostly describes a few large orders.

#figure(image("markouts.svg", width: 100%), caption: [Average markout in session A, counting every trade or every burst once. Bars are 95% confidence intervals.]) <markouts>

= Method

== Learning from trades

Let $theta in {B, Q, S}$ be a hidden state: an informed buyer is active, nobody informed is active, or an informed seller is active, with starting probabilities $pi = (0.25, 0.50, 0.25)$. A burst with side $d$ updates the probabilities $p$ by Bayes' rule,
$ p'_theta = (p_theta L_theta (d)) / (sum_j p_j L_j (d)), quad quad L(+1) = (q, 1/2, 1 - q), quad L(-1) = (1 - q, 1/2, q), $ <bayes>
where $q > 1\/2$ is the share of bursts that an informed trader pushes in their own direction. Between bursts, old information loses its value and the probabilities return to $pi$ at speed $1\/tau$:
$ p_theta (t + u) = pi_theta + (p_theta (t) - pi_theta) e^(-u\/tau). $ <decay>
The learning signal is $s_t = p_B (t) - p_S (t) in (-1, 1)$, using only trades received strictly before $t$.

== Quotes

Once per second, each strategy places one buy and one sell quote at distance $w$ around its fair value,
$ "bid"_t = m_t (1 + k s_t) - m_t w, quad quad "ask"_t = m_t (1 + k s_t) + m_t w. $ <quotes>
Prices are rounded away from the mid price to the exchange's tick of 0.01 USDT, and a quote never crosses the best opposite price at the moment of decision. Both $k$ and $w$ are stated in bp in the rest of the paper. The strategies differ only in the signal:

- *Fixed:* $s_t = 0$.
- *Learning:* the signal defined above.
- *Book:* a benchmark that uses the order book imbalance $s_t = (V_t^b - V_t^a) \/ (V_t^b + V_t^a)$, where $V^b$ and $V^a$ are the sizes at the best buy and sell price. #cite(<cont2014>, form: "prose") document that supply and demand at the best quotes drive short-term price changes.

The coefficient $k$ is the least-squares slope, without intercept, of the mid price move over the next 5 s on the signal, estimated in session A. The pair $(q, tau)$ is the one with the highest average $R^2$ over the three markets on the grid $q in {0.6, 0.75, 0.9}$, $tau in {1, 5, 20}$ s.

== Fills and results

A quote decided at $t$ is active during $[t + 0.2, t + 1.2)$ seconds. Under the main, _conservative_ rule, a buy quote is filled only if a sale takes place strictly below its price during that time, and a sell quote only if a purchase takes place strictly above it. Every order at the quoted price must then have been filled, so the result does not depend on the position in the queue. A _looser_ rule also accepts trades exactly at the quoted price. A fill at price $P$ on side $d$ is valued 5 s after the quote expires:
$ r = 10^4 dot d dot (m(t + 6.2) - P) / P. $ <result>

== Matching the trading rate <matching>

A wide quote is rarely filled, so a strategy could reduce its losses simply by quoting further away. The width $w$ is therefore set separately for each strategy such that all have the same number of fills per second in session A. The target is 0.1, or the highest rate that every strategy can reach.

== Confidence intervals <inference>

Trades close in time are not independent. Following the idea of block resampling @kunsch1989, time is divided into blocks of 10 s, and $N$ blocks are drawn with replacement from the $N$ blocks that contain fills. With $c_b^((i))$ fills and total result $R_b^((i))$ for strategy $i$ in block $b$, each resample gives
$ hat(Delta)^* = (sum_(b in cal(B)^*) R_b^((1))) / (sum_(b in cal(B)^*) c_b^((1))) - (sum_(b in cal(B)^*) R_b^((2))) / (sum_(b in cal(B)^*) c_b^((2))). $ <bootstrap>
Both strategies use the same blocks $cal(B)^*$, because they faced the same market. The 95% interval is given by the 2.5th and 97.5th percentiles of 2,000 resamples.

= Test protocol <protocol>

All settings were chosen in session A and checked in session B. The rules of the final test were then committed to the repository (`FINAL_TEST.md`) before session C was recorded:

+ The main comparison is learning minus fixed, in each market, before fees, under the conservative rule, with sessions C, D and E pooled.
+ $H_0$ is rejected only if the 95% interval excludes zero. The comparison of the book strategy with fixed quotes is secondary.
+ If fill counts differ by more than 10%, the comparison is reported with a warning.
+ The test is run once, and no strategy or setting changes afterwards.

The simulation study in @simulation was added after the final test, to help interpret it.

= Results

== Main comparison

@main reports the final test. The interval for learning minus fixed contains zero for BTC and ETH, so $H_0$ is not rejected. On SOL the tick is large compared with the signal: the fair value never moves far enough to change a fill, and the two strategies make the same trades. Fill counts of the two strategies differ by about 1% at most, so the trading rates stayed matched outside the estimation sample.

#let result-rows = {
  let cells = ()
  for (i, market) in names.keys().enumerate() {
    if i > 0 { cells.push(rule) }
    for (j, s) in ("fixed", "learning", "book").enumerate() {
      let r = pick(final, market, s)
      cells += (
        if j == 0 { names.at(market) } else { [] },
        upper(s.first()) + s.slice(1),
        ci(r),
        if j == 0 { [] } else if market == "solusdt" { [0 (same trades)] } else { ci(pick(final, market, s + " - fixed"), digits: 3) },
        int-text(r.fills),
      )
    }
  }
  cells
}
#figure(
  table(columns: 5, align: (left, left, right, right, right), column-gutter: 5pt,
    thick, table.header([Market], [Strategy], [Result (bp per trade)], [Difference from fixed (bp)], [Fills]), rule,
    ..result-rows, thick),
  caption: [Final test, sessions C, D and E pooled, before fees, conservative rule. Brackets are 95% confidence intervals.],
) <main>

@differences shows the sessions separately. The sign of the learning effect on ETH is not stable: it is negative in session C and positive in sessions D and E, and every interval contains zero.

#figure(image("differences.svg", width: 100%), caption: [Differences from fixed quotes in each test session and pooled, with 95% confidence intervals.]) <differences>

== Order book benchmark

On ETH the book strategy improves on fixed quotes by #num(pick(final, "ethusdt", "book - fixed").mean, digits: 3) bp, with an interval that excludes zero. This should be read as a hint and not as a finding. The comparison was secondary and one of several, the strategy traded #calc.round((float(pick(final, "ethusdt", "book").fills) / float(pick(final, "ethusdt", "fixed").fills) - 1) * 100)% more often, and the effect is not clear under the looser rule (@robust).

== Fees

The break-even fee, the highest fee at which a strategy does not lose money, equals its average result before fees. It is negative for every strategy, whereas the regular Binance spot fee is 10 bp per trade.#footnote[Binance spot fee schedule, #link("https://www.binance.com/en/fee/schedule")[binance.com/en/fee/schedule], read on 28 December 2026.] None of the strategies would be profitable.

== Robustness to the fill rule

#let robust-rows = {
  let cells = ()
  for market in names.keys() {
    cells += (names.at(market), ci(pick(looser, market, "fixed")))
    cells += if market == "solusdt" { ([0 (same trades)], [0 (same trades)]) } else {
      (ci(pick(looser, market, "learning - fixed"), digits: 3), ci(pick(looser, market, "book - fixed"), digits: 3)) }
  }
  cells
}
#figure(
  table(columns: 4, align: (left, right, right, right), column-gutter: 5pt,
    thick, table.header([Market], [Fixed (bp per trade)], [Learning #sym.minus fixed], [Book #sym.minus fixed]), rule, ..robust-rows, thick),
  caption: [Final test under the looser rule, where a trade exactly at the quoted price is enough for a fill.],
) <robust>

The conclusion about learning does not depend on the fill rule (@robust). The level of the SOL result does: it changes from #num(pick(final, "solusdt", "fixed").mean) to #num(pick(looser, "solusdt", "fixed").mean) bp, because on a market with a large tick most trades happen exactly at the quoted price. Which level is closer to reality depends on the position in the queue.

= Where the losses come from

The result of a fill can be split exactly into the distance quoted from the mid price, the mid price move until the quote expires, and the move in the following 5 s. @parts shows this for the fixed strategy in session A.

#let parts = read("parts.csv")
#let part(market, p) = num(parts.find(r => r.market == market and r.strategy == "fixed" and r.part == p).mean)
#figure(
  table(columns: 5, align: (left, right, right, right, right), column-gutter: 8pt,
    thick, table.header([Market], [Quoted distance], [Move until expiry], [Next 5 s], [Total]), rule,
    ..names.keys().map(m => (names.at(m), part(m, "earned"), part(m, "during"), part(m, "after"), part(m, "result"))).flatten(),
    thick),
  caption: [Parts of the average result of the fixed strategy, session A, in bp per trade.],
) <parts>

The price moves further against the quote than the quote earns. Part of this follows from the conservative rule: a fill requires a trade through the quoted price, which happens mostly while the price moves in the wrong direction. The rest of the loss could be avoided only with a signal that predicts such moves. In session A, the learning signal explains 0.2% of the variation in the next 5 s price move on BTC, 1.1% on ETH and 0.5% on SOL. The order book imbalance explains about 4%, 6% and 5%, but this did not lead to a clear gain either.

= Power of the test <simulation>

A result that does not reject $H_0$ can mean that there is no effect or that the test is too weak to see it. To separate the two, the same code is run on a simulated market in which the answer is known.

Quiet and informed periods alternate, each lasting 10 s on average. An informed period has a buyer or a seller with equal probability. Trades arrive at random at 1.2 per second. In quiet periods they are buys or sells with equal probability, and in informed periods a share $phi$ goes in the informed direction. Each trade moves the price permanently by an exponentially distributed amount with mean 0.65 bp. These values were chosen to resemble the activity and price variation of BTC in session A. For each $phi$, ten independent experiments use two hours to estimate $k$ and $w$ and six hours for the test, as with the real data.

#let sim = read("simulation.csv")
#let levels = sim.map(r => r.one_sided).dedup()
#let mean(rows, key) = rows.map(r => float(r.at(key))).sum() / rows.len()
#figure(
  table(columns: 1 + levels.len(), align: (left,) + levels.map(_ => right), column-gutter: 4pt,
    thick, table.header([Informed share $phi$], ..levels.map(l => [#calc.round(float(l) * 100)%])), rule,
    [Average $k$ (bp)], ..levels.map(l => num(mean(sim.filter(r => r.one_sided == l), "k"))),
    [Average gain $hat(Delta)$ (bp)], ..levels.map(l => num(mean(sim.filter(r => r.one_sided == l), "mean"), digits: 3)),
    [Tests with $hat(Delta)$ significantly above 0], ..levels.map(l => [#sim.filter(r => r.one_sided == l and float(r.low) > 0).len()/10]),
    thick),
  caption: [Simulated final tests, ten for each strength of informed trading.],
) <simtable>

#figure(image("power.svg", width: 100%), caption: [Simulated market. Light points are single experiments. Dotted lines mark $k$ estimated from real data in session A.]) <power>

From $phi = 70%$ upwards, every experiment detects the gain (@simtable, @power). The signal strengths estimated for BTC (#num(settings.markets.btcusdt.learning.k)) and ETH (#num(settings.markets.ethusdt.learning.k)) are close to the cases of 60% and 65%, where the average gain is only 0.02 to 0.03 bp and is detected in 3 and 5 of 10 experiments. A large benefit of learning is therefore unlikely in the real data, but a very small one cannot be excluded. The comparison is approximate, because real markets are more complex and $k$ is itself imprecise when it is estimated from two hours.

= Limitations

*Sample.* Ten hours from two consecutive days on one exchange cover few market conditions. *Queue.* The position in the order queue is not modelled, and the two fill rules only show how much it can matter. *Risk.* Trade size is fixed, positions are not limited, and each fill is valued on its own, so inventory risk @avellaneda2008 is left out. *Timing.* Events are ordered by local receive time, and a quote that would have crossed the market after its 0.2 s delay is still filled at its own price.

= Conclusion

At a matched trading rate, updating quotes from order flow did not measurably reduce the losses of a simple market maker in BTC, ETH or SOL. The information in recent trades is real, but small compared with ordinary price variation and, on SOL, smaller than the tick. The way of counting matters: treating every trade as a separate observation makes the information in BTC order flow look ten times larger. A natural next step is a new test on more days, with a model of the order queue and with the order book imbalance as the main hypothesis.

#heading(numbering: none)[Data and code]

The repository contains the code, tests, settings, result tables and a two-minute data sample. `python run_all.py` recreates the tables and charts, and `python run_all.py --simulate` repeats @simulation. The full recordings are too large for the repository, but `data/record.py` records new ones without an account.

#bibliography("references.bib", title: "References", style: "apa")

#pagebreak(weak: true)
#set figure(placement: none)
#counter(heading).update(0)
#set heading(numbering: "A.1", supplement: [Appendix])
= Settings

@settings lists the settings that were fixed before the final test.

#figure(
  table(columns: 7, align: (left, right, right, right, right, right, right), column-gutter: 6pt,
    thick, table.header([], table.cell(colspan: 2, align: center)[BTC], table.cell(colspan: 2, align: center)[ETH], table.cell(colspan: 2, align: center)[SOL],
      [Strategy], $k$, $w$, $k$, $w$, $k$, $w$), rule,
    ..("fixed", "learning", "book").map(s => (upper(s.first()) + s.slice(1), ..names.keys().map(m => {
      let v = settings.markets.at(m).at(s)
      (num(v.k), num(v.w)) }).flatten())).flatten(), thick),
  caption: [Settings used in the final test, in bp, estimated in session A. In all markets, $q = #settings.q$ and $tau = #settings.tau$#sym.space.nobreak#[s]. On SOL a width of zero means that the quotes stay at the nearest tick.],
) <settings>

= Results at other widths

@widths repeats sessions A and B for other widths. Near the chosen widths, the learning and fixed strategies stay close to each other. At large widths there are few fills, so the lines become noisy, and neither strategy is better throughout.

#figure(image("widths.svg", width: 100%), caption: [Average result per trade for different widths $w$, before fees. Markers show the widths chosen in session A.]) <widths>
