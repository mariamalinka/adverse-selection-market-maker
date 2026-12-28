# Rules of the final test

Written on 28 December 2026, after looking at sessions A and B and before session C was recorded. Nothing here, in `settings.json` or in the strategies changes after the test.

**Data.** Sessions C, D and E, two hours each, put together. They are opened once, with `python run_all.py --final-test`. Before that I only check that each recording finished and whether the connection was lost. The data near a lost connection is left out. If a recording fails completely, it is recorded again at another time before any of the three is opened.

**Main question.** Does the learning strategy have a better average result per trade than the fixed one? Measured before fees, with the conservative fill rule, separately for BTC, ETH and SOL.

**How the answer is read.** From the 95% interval of the difference, learning minus fixed:

| Interval | Conclusion |
|---|---|
| entirely above 0 | learning is better |
| entirely below 0 | learning is worse |
| contains 0 | no difference found |

There are three markets, so one of them could show a difference by luck. All three are reported, whatever they show.

**Equal trading.** The widths stay as chosen on session A. If the number of fills of two strategies differs by more than 10%, the result is reported with a warning that they did not trade equally often.

**Second question.** The same comparison for the book strategy minus the fixed one. The looser fill rule and the result of each session are also reported, but do not change the conclusion.

**What I expect.** Sessions A and B showed no difference between learning and fixed quotes in any market:

| Learning minus fixed, basis points | Session A | Session B |
|---|---|---|
| BTC | -0.009 [-0.067, 0.047] | 0.002 [-0.036, 0.040] |
| ETH | 0.006 [-0.066, 0.077] | -0.031 [-0.129, 0.072] |
| SOL | 0 | 0 |

On SOL the signal is too weak to move a quote by a whole price step, so both strategies place the same quotes and the difference should again be exactly 0.

**What the test can detect.** Judging by the intervals above, six hours should be enough to notice a real difference of roughly 0.03 to 0.05 basis points on BTC and 0.06 to 0.08 on ETH (in 8 out of 10 cases). "No difference found" therefore means that any difference is probably smaller than that, not that it is exactly zero.
