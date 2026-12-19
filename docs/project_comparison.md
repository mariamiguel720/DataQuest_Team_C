# Comparing the two ArteDrink projects

Confidential: contains results from the supplied data. Internal team use only.

- **Project A**: this repository (`DataQuest_Team_C`).
- **Project B**: the folder shared by the other members (`DataQuest Hackathon UM6P 2026`).

## Recommendation

Continue in Project A and move the best parts of Project B into it. A answers the brief's main question with a value in MAD and works across the portfolio. B is more careful about evidence, and has the tests and data checks that A lacks.

## The main difference: what does a week without sales mean?

Both projects start from the same 29,204 sales rows and the same 11,188,966 MAD. In 72% of customer-brand weeks there is no sale.

- **A** counts those weeks as zero sales.
- **B** counts them as unknown, and refuses to estimate when any week is missing.

This one choice explains most of the gap between the results. B can value only 62 of its 1,062 test-period promotions, and only 1 of those has no other promotion nearby.

We checked it against the invoice files. Only 1.5% of the empty weeks have an invoice for that brand that is missing from the sales file. In 60% of them the customer bought another brand that week. **Zero is the better main assumption.** B still has a point: 1,256 of 12,313 invoices (1.6M MAD) are missing from the sales file, and A did not mention it before the merge.

## Side by side

| Part | Project A | Project B | Keep |
|---|---|---|---|
| Recommendation | Extend SLV free goods, indirect. End it, direct | Modify one SLV offer for one customer (33) | A |
| Value | +168k MAD (12k to 368k) and -22k (-42k to -5k) | -112 MAD (-2,561 to +2,338) | A |
| Coverage | 1,476 of 3,577 promotion cycles, 22 decisions | 62 of 1,062 promotions, none reaches Extend or End | A |
| Normal-sales reference | ML model, calibrated per customer and brand | Median of the customer's last 12 unpromoted weeks | A, with B's as a check |
| Other promotions nearby | Stated as a limit | Flagged for every promotion, blocks a decision | B's flag |
| Sales lost on other brands | Subtracted from the value | Shown, but never complete enough to use | A |
| Test 1 | 22 decisions: 19 hold, 3 uncertain, 0 reverse | One case: sign holds with same-season weeks, flips with ML | A, plus B's seasonal comparison |
| Test 2 | ML beats two rules, ties with the median | Median beats ML: error 124 against 153 MAD | Both, see below |
| Data checks | Basic | Full audit and invoice reconciliation | B |
| Automated tests | None before the merge | 5, all pass | B |
| Rerunning | `prepare.py` crashed on the supplied calendar | One command, `run.py`; not rerun in full here | B's approach |
| App | 6 tabs, simulator, 4 languages | 6 views, 8 filters, French only, no simulator | A |
| KPI dictionary | 54 indicators, English, with actions | 42 indicators, French, with actions | A |
| Presentation | 10 slides, English, opens with the value | 10 slides, French, opens with one -112 MAD case | A |
| Jury preparation | Outdated numbers in `pitch_pack.md` | Timed script and strong answers | B's answers |

**Test 2 is not a contradiction.** A predicts a 4-week total and B predicts single weeks with a sale. In both, a simple median is as good as or better than ML on average error. A keeps ML because the median is 16% too low on the total.

## Merge status

Done in this repository:

- `prepare.py` reads the supplied calendar. Before, it crashed on the official data.
- B's data and invoice checks: `src/audit.py`, also shown in the app.
- B's same-season comparison, as a second part of Test 1.
- B's check for other promotions nearby: a column next to every decision.
- B's one-command rebuild (`run.py`), automated tests and decision export.
- B's jury answers, rewritten with A's numbers in `presentation/pitch_pack.md`.

Still open:

- `presentation/ArteDrink_Pitch.pdf` is an old export (+183k, 16/5/1). Export it again from the PowerPoint.
- The choice of headline, below.

## What the merge revealed: which offer should lead?

The same-season comparison splits the two largest Extend decisions:

| SLV, indirect | % discount | Free goods (current headline) |
|---|---|---|
| Value | +209k (70k to 354k) | +168k (12k to 368k) |
| Against the customer average | Extend | Extend |
| Against the same season | Extend: +85k on 110 of 164 cycles | Modify: -23k on 64 of 136 cycles |
| Without any one customer | Extend in 26 of 26 | Extend in 19 of 22 |
| If only half the lift is real | Extend | Modify |
| Break-even margin | 17% | 13% |

**Recommendation: lead with the SLV % discount** and keep the free-goods contrast between channels as the insight and the demo. Its break-even margin is slightly higher, but it pays back more reliably: in over 99% of resamples at a 30% margin and 84% at 20%, against 89% and 77% for free goods. Its weak point is concentration: 10 of its 164 cycles are very large orders and bring more than half of the gain. Without them it is still Extend: +94k (27k to 147k).

## The hardest question the jury could ask A

B's strictest rule is to trust a promotion only if no other promotion follows it. Applied to A, it keeps 703 of 1,476 cycles:

| | All cycles | No promotion in weeks 2 to 4 |
|---|---|---|
| Total | +1.00M | +144k (9k to 207k) |
| SLV free goods, indirect | +168k, Extend | +6k (-7k to 20k), Modify |
| SLV free goods, direct | -22k, End | -23k (-33k to -13k), End |

**Do not present +144k as a corrected value.** Promotions are recorded only when a customer buys, so this filter also removes customers who kept buying. Unpromoted cycles show the same bias: the ones the filter keeps are 10% below normal, and the ones it removes are 22% above. Compared with unpromoted cycles from the same group, promoted ones are still 31 to 37 points higher.

Two consequences for the pitch:

- The +168k describes **an offer that is often followed by more promotions**, not one isolated offer. 73% of those cycles had another promotion in weeks 2 to 4.
- **SLV direct is the weaker claim.** It rests on 9 customers, and its own-brand result is slightly positive (+2.7k). The loss comes from other brands. "Pause and check" is safer than "End for good".

## What to leave behind

- The customer 33 case as the headline: one customer, and the value could be a gain or a loss.
- The customer groups: two groups that mostly separate large from small accounts, and they did not improve predictions.
- The extra models (LightGBM, CatBoost, recursive forest): more to install, no better result.

## To settle as a team

- Which SLV offer leads the pitch.
- The Git repository is private, but it tracks customer-level sales (`data/processed_v2/`, `artifacts/*.pkl`). Keep it private and delete it after judging.

## How this was checked

A's data preparation (with the date fix) and training were rerun in a separate copy, and matched the saved results. B's tests were run on a copy. B's full pipeline was not rerun, so its figures come from its saved results.
