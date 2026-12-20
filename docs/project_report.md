# ArteDrink: full project report

For the team. It explains what we did, what we tested, what we kept or dropped, and why. All figures come from the current version of the app and code (19 December 2026).

> Confidential: it contains ArteDrink sales results. Do not publish it.

**Contents:** [1. In a nutshell](#1-in-a-nutshell) · [2. Question and data](#2-the-question-and-the-data) · [3. How we measure](#3-how-we-measure-a-promotion) · [4. KPIs and decision rule](#4-the-kpis-and-the-decision-rule) · [5. Hypotheses](#5-the-hypotheses) · [6. Models](#6-the-models) · [7. The two tests](#7-the-two-required-tests) · [8. All 22 decisions](#8-all-22-decisions) · [9. What we corrected](#9-what-we-corrected-along-the-way) · [10. Limits](#10-what-we-cannot-claim) · [11. App and files](#11-the-app-and-the-files) · [12. Next steps](#12-what-should-happen-next)

## 1. In a nutshell

- **Question:** which promotions should ArteDrink extend, modify or end?
- **Method:** we estimate what each customer would have bought without the promotion, and compare it with what they bought over 4 weeks.
- **Main KPI:** net incremental revenue (NIR), the extra revenue left after the later drop and after sales lost on other brands.
- **Result:** of 22 promotions with enough evidence, **12 Extend, 9 Modify, 1 End**.
- **Main recommendation:** extend the **SLV % discount in the indirect channel**: +209k MAD (90% range +70k to +354k). Do it with a control group.
- **Main insight:** the same offer can win in one channel and lose in the other. SLV free goods bring +168k in indirect and lose 22k in direct.
- **Models:** machine learning is used to estimate normal sales, where it helps. It does not predict the result of one promotion better than a simple average, so it never sets a decision.
- **Biggest limit:** this is past data without a control group. It shows association, not proof of cause, and it says nothing about profit.

## 2. The question and the data

| | |
|---|---|
| Sales rows | 29,204, from January 2015 to March 2018 (March 2018 is incomplete, so we leave it out) |
| Net revenue | 11.1M MAD |
| Customers / brands / channels | 60 / 7 / 2 (direct and indirect) |
| Promotions | 72% of revenue was sold with a discount or free goods |

What we had to handle:

- **Returns** (421 rows) stay in as negative sales.
- **Free units** are already outside net revenue, so we do not subtract them a second time.
- **No code:** 51% of discount value has no promotion code. We keep it as its own type, "discount without code".
- **Empty weeks** count as zero purchases (see hypothesis 2).
- **No costs or margins** exist in the data. We can talk about revenue, never profit.

`src/audit.py` compares our tables with the original files. All 7 checks pass: no row, revenue, discount or free unit was lost.

## 3. How we measure a promotion

**Unit: a purchase cycle.** One customer, one brand, 4 weeks, starting with a week in which they bought. Cycles do not overlap, so no sale is counted twice for the same brand.

**Example: SLV free goods, direct channel**

| Step | MAD |
|---|---|
| Promotion week, against normal sales | +19.3k |
| Weeks 2 to 4, against normal sales | -16.6k |
| Sales lost on the customer's other brands | -24.8k |
| **NIR: what is left** | **-22.1k** |

Looking only at the promotion week, this offer seems to work. Over the full cycle it does not.

**Where we can measure.** We need at least 8 purchases without a promotion from the same customer and brand. That leaves **1,476 of 3,577 promotion cycles (41%)**. In the direct channel it is only 20%, because almost everything there is sold on promotion. For the rest, we say "we do not know".

## 4. The KPIs and the decision rule

### The rule

We recalculate NIR 1,000 times, each time with a different random mix of customers. The middle 90% of those results is the **90% range**.

| 90% range of NIR | Decision | Meaning |
|---|---|---|
| Fully above zero | **Extend** | The gain holds whichever customers we happen to have |
| Includes zero | **Modify** | The gain is not proven: change the offer and test again |
| Fully below zero | **End** | The offer loses revenue |
| Under 20 cycles or 5 customers | No decision | Not enough evidence |

**Only NIR and its range decide.** No margin is used, because we do not know the real one.

### Which KPI does what

| KPI | Question it answers | Role |
|---|---|---|
| **NIR** | How much extra revenue is left? | **Decides** |
| **90% range of NIR** | How sure are we? | **Decides** |
| Change in weeks 2 to 4 | Did customers just buy earlier? | Part of NIR |
| Sales lost on other brands | Did they swap brands? | Part of NIR |
| Same-season check, dependence on one customer, half-lift test | Can we trust the decision? | Confidence: shown next to it, does not change it |
| Share followed by another promotion | Is this one offer or a series? | Warning |
| Break-even margin | From what gross margin does it cover its cost? | Priority, to confirm with Finance |
| Minimum sales needed | How much must we sell to cover the promotion's cost? | Planning, in the simulator |
| Promo efficiency | How much extra revenue per MAD given away? | Compares offers |
| Repurchase rate | Do customers come back at their normal level? | Context |

Total revenue and promotion-week sales are **not** used to decide: they hide the later drop. The KPI dictionary lists all 57 indicators.

## 5. The hypotheses

**Supported** means the data agrees and the checks did not contradict it. **Not supported** means the data did not show it. **Inconclusive** means we cannot tell. These are conclusions from past data, not proof. We also formed several of these ideas after seeing the data, so a single result could be chance.

| # | Hypothesis | Verdict |
|---|---|---|
| 1 | Comparing promoted and unpromoted sales shows the effect | **Rejected** |
| 2 | A week without sales means no purchase | **Supported** |
| 3 | Promotions bring extra revenue overall | **Supported**, size uncertain |
| 4 | Customers stock up, so sales drop afterwards | **Inconclusive** overall, true for some offers |
| 5 | Promotions take sales from other brands | **Not supported** overall, true for some offers |
| 6 | The same offer works equally in both channels | **Rejected** |
| 7 | A % discount works better than free goods of the same value | **Supported** overall and for SLV |
| 8 | The season explains the results | **Not supported** for the main recommendation, open for others |
| 9 | Promotions work better in Ramadan or Eid | **Inconclusive** |
| 10 | Deeper discounts bring more | **Cannot be tested** |
| 11 | Small customers buy less after a promotion | **Inconclusive** |
| 12 | Customers only switch bottle size | **Inconclusive** |
| 13 | Large orders trigger the promotion, not the other way round | **Cannot be ruled out** |
| 14 | Machine learning beats simple rules | **Split**: yes for total normal sales, no for one promotion |

**1. Comparing promoted and unpromoted sales shows the effect: rejected.** A purchase on promotion is worth 2.9 times one without. Among customers and brands that often buy both ways, it falls to 2.3 times. So part of the gap comes from comparing different customers. The rest still mixes in minimum quantities and early buying. That is why we need an estimate of normal sales.

**2. A week without sales means no purchase: supported.** 72% of weeks are empty, so this choice matters. Only 1.5% of them have an invoice for that brand that is missing from the sales file. In 60% of them the customer bought another brand. One weakness remains: 1,256 of 12,313 invoices (13% of invoiced value) are not in the sales file.

**3. Promotions bring extra revenue overall: supported, but the size is uncertain.** +1.00M MAD, range +0.61M to +1.36M, which is 46% above normal sales. As a control, we applied the method to purchases *without* a promotion, where the answer should be zero. It gave -2.5%, so the method does not invent a gain. The size is still probably too high, because of hypothesis 13.

**4. Customers stock up, so sales drop afterwards: inconclusive overall.** In weeks 2 to 4 the total change is +56k, but the range (-85k to +199k) includes zero. The drop is clear for some offers: SLV free goods in direct lose 16.6k of a 19.3k gain. In 52% of cycles another promotion followed, which can hide a drop. We keep the later weeks in NIR either way.

**5. Promotions take sales from other brands: not supported overall.** The change in other brands is +1.6% (-4% to +7%). For SLV free goods in direct it is **-23%** (-32% to -14%), and that is what turns the offer into a loss. We always subtract losses and never credit gains.

**6. The same offer works equally in both channels: rejected.** SLV free goods: +168k in indirect (Extend), -22k in direct (End). The two ranges do not overlap. This is why decisions are made by brand, channel and type, never by type alone.

**7. A % discount works better than free goods of the same value: supported overall and for SLV.** Buy 10 get 1 free is worth 9.1%. Among offers of that value, the % discount gives +51% and free goods +13% (gap between 17 and 81 points). For SLV it is +47% against +25%. For MNT and BRZ the gap includes zero. The two types went to different customers, so this is a reason to test, not proof.

**8. The season explains the results: not supported for the main recommendation.** Compared only with the same customer at the same time of year, the SLV % discount still gains +85k (37k to 122k) on the 110 of 164 cycles we can check. SLV free goods in indirect do **not** pass: -23k (-74k to +18k) on 64 of 136 cycles. That is why free goods are not our lead recommendation, even though their decision is also Extend.

**9. Promotions work better in Ramadan or Eid: inconclusive.** Ramadan gives +19% on 111 cycles, with a range from -28% to +49%. Eid gives +40% on only 67 cycles (8% to 72%), against +48% in normal weeks. In this data Ramadan also falls in weak months, so the two effects cannot be separated.

**10. Deeper discounts bring more: cannot be tested.** 79% of measured promotions are worth between 8% and 10%. There is almost nothing to compare with, so the simulator is unreliable above about 15%.

**11. Small customers buy less after a promotion: inconclusive.** Small customers fall 10% (-19% to -1%) in weeks 2 to 4 and large ones gain 2%. But the range of the difference includes zero, and the drop barely appears before mid-2016. They still gain over the full 4 weeks. Use customer size to split the pilot, not to exclude anyone.

**12. Customers only switch bottle size: inconclusive.** When one SLV size is promoted alone, the other sizes fall 17%. But they also fall 10% when nothing is promoted, so we cannot blame the promotion. It is not in the app.

**13. Large orders trigger the promotion: cannot be ruled out. This is our most serious doubt.** Many offers need a minimum quantity, so a large order can *cause* the promotion. 61% of promoted orders are more than twice the normal week, against 7% of unpromoted ones. And large orders *without* a promotion also end 65% above normal over 4 weeks, close to the 69% of large promoted ones. So part of the lift would probably have happened anyway. Our answer is the half-lift test: if only half the lift is real, 8 of the 12 Extend decisions remain, including the SLV % discount. Only a control group can settle it.

**14. Machine learning beats simple rules: split.** See the next section.

## 6. The models

We need two different predictions, so we tested models for two jobs. Every model was trained on the past and tested on months it had never seen (from July 2017), with a 4-week gap so that no result leaks into training.

### Job 1: what would the customer have bought normally? → we keep machine learning

Tested on 630 purchases without a promotion.

| Method | Average error (MAD) | Error on the total | Kept? |
|---|---|---|---|
| **Gradient boosting, adjusted per customer and brand** | 375 | **+3%** | **Yes** |
| Customer's median purchase | 374 | -16% | No |
| Customer's average purchase | 414 | +12% | Only as the comparison in Test 1 |
| Customer's pace over the last 12 weeks | 501 | +8% | No |

**Why we keep it.** Per purchase, it only ties with the median. But NIR is a total, and the median is 16% too low in total. That error would look like promotion success. The model has the total closest to reality.

**How it works.** It learns only from purchases without a promotion, using the customer's recent purchases, brand, channel, month, Ramadan and events. Then it is adjusted to each customer and brand.

### Job 2: how much will one promotion add? → no model beats the average

Tested on 311 promotions. The last column is how much better or worse than the average lift, in MAD per promotion.

| Method | Error in selection (MAD) | Error in final test (MAD) | Against the average lift, 90% range | Kept? |
|---|---|---|---|---|
| Average lift (simple rule) | 1,070 | **1,096** | | Benchmark |
| Average lift by type (simple rule) | 1,104 | 1,174 | -197 to +1 | No |
| **XGBoost** | **1,049** | 1,168 | -157 to +4 | **Simulator only** |
| Random forest | 1,099 | 1,163 | -135 to -3 | No |
| Histogram gradient boosting | 1,119 | 1,170 | -147 to -10 | No |

**Why XGBoost is in the simulator.** It had the lowest error in the selection phase, and the code chooses from that phase only, not from the final test. In the final test it did not beat the simple average, and we say so. An average gives every offer the same lift, so it cannot compare options. That is why the simulator uses XGBoost, **only to compare options**. It never sets a decision.

### Extra model: bottle sizes → simulator only

The same method, trained by brand and size. 14 sizes have enough history (95% of revenue). In testing it put normal sales **11% too low**, which makes promotions look better than they are. So the app shows a warning and gives no decision by size.

### Decision rules and references we dropped

| Idea | Why we dropped it |
|---|---|
| Decide by a 90% chance of paying back at a 30% margin | It depends on a margin we invented. NIR does not. |
| Judge only the promotion week | It hides the later drop and the losses on other brands |
| Treat empty weeks as missing data | The invoices support zero |
| Season check that falls back to another average when data is missing | It hides what cannot be checked |
| Keep only cycles with no later promotion | Promotions are only recorded when the customer buys, so this removes customers who kept buying |

## 7. The two required tests

**Test 1: could something else explain the result?** We kept the same KPI and the same rule, and changed only the reference for normal sales.

| Reference | Same decision | Uncertain | Opposite decision | Cannot be checked |
|---|---|---|---|---|
| Customer's average purchase | 19 of 22 | 3 | 0 | 0 |
| Same customer, same time of year | 9 of 22 | 5 | 0 | 8 |

No decision turns from Extend to End or the reverse. But 13 of 22 are not confirmed against the season. That is an honest weakness.

**Test 2: is machine learning worth it?** Yes for normal sales, because its total is the closest to reality. No for forecasting one promotion. We keep each where it helps.

## 8. All 22 decisions

NIR in MAD. The last four columns show how solid each decision is. For a Modify decision, "holds" means the gain is still not proven, not that the offer works.

| Brand, channel | Promotion type | Decision | NIR | 90% range | Break-even margin | Cycles / customers | Against the average | Against the same season | Same decision without any one customer | If half the lift is real |
|---|---|---|---|---|---|---|---|---|---|---|
| SLV, indirect | % discount, product | **Extend** | +208.9k | +70.1k to +354.1k | 17% | 164 / 26 | holds | holds | 26 of 26 | Extend |
| SLV, indirect | Free goods, product | **Extend** | +168.5k | +12.3k to +368.0k | 13% | 136 / 22 | holds | uncertain | 19 of 22 | Modify |
| SLV, indirect | Free goods, basket | **Extend** | +95.4k | +14.5k to +183.7k | 17% | 54 / 21 | holds | uncertain | 18 of 21 | Extend |
| PRL, direct | % discount, product | **Extend** | +63.2k | +19.1k to +103.7k | 11% | 76 / 21 | holds | uncertain | 21 of 21 | Extend |
| PRL, direct | Discount without code | **Extend** | +53.2k | +30.1k to +82.3k | 10% | 73 / 16 | holds | holds | 16 of 16 | Extend |
| SLV, indirect | Discount without code | **Extend** | +49.2k | +22.1k to +74.9k | 13% | 56 / 21 | holds | holds | 21 of 21 | Extend |
| SLV, direct | Discount without code | **Extend** | +39.0k | +10.3k to +72.3k | 13% | 57 / 8 | uncertain | too few cycles | 8 of 8 | Extend |
| PRL, indirect | Discount without code | **Extend** | +34.1k | +3.8k to +88.7k | 5% | 28 / 16 | holds | uncertain | 16 of 16 | Extend |
| SLV, indirect | % discount, basket | **Extend** | +21.9k | +1.9k to +42.5k | 12% | 24 / 15 | uncertain | too few cycles | 9 of 15 | Modify |
| PRL, indirect | % discount, basket | **Extend** | +8.4k | +0.7k to +11.2k | 13% | 22 / 14 | holds | too few cycles | 4 of 14 | Modify |
| BRZ, indirect | % discount, basket | **Extend** | +5.5k | +1.6k to +9.2k | 25% | 55 / 19 | uncertain | uncertain | 18 of 19 | Extend |
| ZST, indirect | Discount without code | **Extend** | +3.2k | +0.6k to +4.8k | 24% | 34 / 13 | holds | too few cycles | 4 of 13 | Modify |
| MNT, indirect | Discount without code | Modify | +20.6k | -16.6k to +44.9k | 19% | 44 / 21 | holds | holds | 20 of 21 | Modify |
| MNT, indirect | % discount, product | Modify | +14.0k | -13.4k to +29.0k | 16% | 57 / 22 | holds | holds | 22 of 22 | Modify |
| MNT, indirect | % discount, basket | Modify | +13.8k | -9.7k to +21.7k | 22% | 42 / 19 | holds | holds | 19 of 19 | Modify |
| BRZ, indirect | Free goods, basket | Modify | +2.2k | -0.8k to +4.9k | 27% | 22 / 15 | holds | too few cycles | 13 of 15 | Modify |
| ZST, direct | Discount without code | Modify | -0.8k | -30.0k to +9.8k | – | 23 / 5 | holds | too few cycles | 5 of 5 | Modify |
| BRZ, indirect | Discount without code | Modify | -2.4k | -14.0k to +4.1k | – | 30 / 19 | holds | too few cycles | 19 of 19 | Modify |
| BRZ, indirect | Free goods, product | Modify | -12.9k | -60.1k to +18.8k | – | 102 / 26 | holds | holds | 26 of 26 | Modify |
| MNT, indirect | Free goods, product | Modify | -17.1k | -100.6k to +45.1k | – | 86 / 23 | holds | holds | 23 of 23 | Modify |
| MNT, indirect | Free goods, basket | Modify | -17.4k | -48.3k to +11.5k | – | 43 / 15 | holds | holds | 14 of 15 | Modify |
| SLV, direct | Free goods, product | **End** | -22.1k | -41.8k to -4.6k | – | 112 / 9 | holds | too few cycles | 7 of 9 | End |

**Only three Extend decisions pass every check:** SLV % discount in indirect, discount without code for SLV in indirect, and discount without code for PRL in direct. The two without a code may be negotiated prices and not promotions, so ArteDrink must confirm what they are. **That leaves the SLV % discount as the only coded promotion that passes everything**, which is why it leads.

Two points about that recommendation:

- 10 of its 164 cycles are very large orders and bring more than half of the gain. Without them it is still Extend: +94k (27k to 147k).
- In 68% of its cycles another promotion followed. We measure a series of promotions, not one isolated offer.

The End decision is the weakest on evidence: 9 customers, and the season cannot be checked. So we suggest a **pause** and a check of total purchases, not a permanent ban.

## 9. What we corrected along the way

| Problem found | Fix | Effect |
|---|---|---|
| The code could not read the official calendar file | Accepts both date formats | The project can be rebuilt from the official data |
| Losses on other brands were not in NIR | Now subtracted | SLV free goods in indirect: +183k became +168k |
| Repurchase rate compared 7 cycles with 15 | Same number of cycles on both sides | 47% against 68% became 46% against 57% |
| Very large orders: sales were capped, their cost was not | Both scaled together | SLV % discount break-even margin: 23% became 17%. No decision changed |

The last change also explains older numbers you may still find: total promotion cost was 190k and is now 169k, and promo efficiency was 5.3 and is now 5.9. **The slides, PDF, pitch pack and screenshots in `presentation/` still have old numbers.**

## 10. What we cannot claim

- **Cause.** There was no control group. Say "associated with", not "caused by".
- **Profit.** There are no costs or margins. The 30% margin in the app is an assumption.
- **Everything.** We measure 41% of promotion cycles. Customers who are always on promotion are missing.
- **Refused offers.** Only used promotions are recorded.
- **VAT.** Revenue seems to include 20% VAT. Without it, amounts would be about 17% lower. Decisions would not change.
- **A total.** Decisions do not add up to the overall 1.00M, because the same lost sale can count in more than one promotion.

## 11. The app and the files

| Tab | What it answers |
|---|---|
| Summary | What should we do, and how much is it worth? |
| Explore the data | How do sales, customers, brands and promotions behave? |
| Promotion performance | What happened during and after? Does the decision hold (Test 1)? |
| Simulator | What if we run this offer? How much must we sell? |
| The model | Is the model better than a rule (Test 2)? |
| Method and KPIs | How is everything calculated, and what are the limits? |

| File | What it does |
|---|---|
| `run.py` | Rebuilds everything from the supplied data |
| `src/prepare.py`, `src/audit.py` | Build the tables and check them against the original files |
| `src/model.py` | Models, KPIs, decision rule and both tests |
| `src/sizes.py` | The model by bottle size |
| `app/` | The platform, in English, Portuguese, French and Arabic |
| `notebooks/` | Data overview and exploratory analysis |
| `tests/` | 21 automated checks |

## 12. What should happen next

1. **Extend the SLV % discount in indirect with a control group.** Keep similar customers without the offer, split by customer size. This is the only way to answer hypothesis 13.
2. **Pause SLV free goods in direct** and watch total purchases.
3. **Do not extend SLV free goods in indirect widely yet.** It needs a test that separates it from the season.
4. **Ask Finance for the real margin.** The SLV % discount covers its cost from 17%.
5. **Give every discount a code.** Half of the discount value cannot be traced today.
