# ArteDrink promotion decisions

A Streamlit platform for one Sales Manager question:

> Which promotions should ArteDrink extend, modify or end, and what is each decision worth in net incremental revenue (MAD)?

Available in English, Portuguese, French and Arabic. The ArteDrink mark is a concept drawn by the team.

## Launch it with the supplied data

The raw data is confidential and is not part of the submission. From this folder, with Python 3.11 to 3.13:

```bash
pip install -r requirements.txt
python src/prepare.py --data "PATH/TO/SUPPLIED/data"
python src/model.py
streamlit run app/streamlit_app.py
```

1. `prepare.py` finds `sales_rows.csv` and `calendar_events.csv` anywhere in the supplied folder, cleans them and writes `data/prepared/`.
2. `model.py` retrains the ML models **and** the rule-based baselines, runs both tests and writes every precomputed result to `artifacts/`.
3. The app reads `artifacts/` and recalculates the outputs for each selection.

Steps 1 and 2 take under a minute. Rerun step 2 alone to regenerate the models, the baselines and all precomputed results. The random seed is fixed, so the numbers are the same each time.

On macOS, XGBoost needs OpenMP (`brew install libomp`). Without XGBoost, training falls back to scikit-learn models and the simulator's numbers change slightly.

To build the submission file without any data: `python src/package.py`.

## Structure

```
src/prepare.py         supplied files to clean tables
src/model.py           training, rule baselines, both tests, decision and simulation logic
src/package.py         builds the submission zip without data
src/eda.py             descriptive calculations shared by the app and the EDA notebook
app/streamlit_app.py   summary, data exploration, performance and Test 1, simulator, model and Test 2, method
app/explore.py         data exploration tab
app/i18n.py            EN / PT / FR / AR strings
app/theme.py, brand.py themes, chart styling, ArteDrink concept mark
notebooks/             01_data_overview and 02_exploratory_analysis, see below
artifacts/             trained model and precomputed results (rebuilt by model.py)
```

## Notebooks

Both are saved with their results, so they can be read without running them. They show customer sales, so `src/package.py` leaves them out of the submission file. Running them also needs `pip install jupyter matplotlib`.

1. `01_data_overview.ipynb`: what each original file contains and what to watch out for. Needs the supplied data and step 1 above.
2. `02_exploratory_analysis.ipynb`: the EDA. What the data says and how it shaped the model. Needs only `artifacts/`.

## Method

- **Unit:** a purchase cycle, i.e. one customer and brand over 4 weeks starting with a purchase. Cycles do not overlap.
- **NIR (net incremental revenue):** promo-week lift, minus the drop in weeks 2 to 4, minus sales lost on the customer's other brands. Gains on other brands are not credited. Free units are already outside net revenue (`CA_NET` = list value − discount), so they are not deducted twice.
- **Reference:** gradient boosting trained only on cycles that start without a promotion, then calibrated per customer and brand. Lift is measured only where that customer and brand has at least 8 unpromoted purchase weeks (1,476 of 3,577 promotion cycles).
- **Decision rule:** Extend if the whole 90% NIR range is above zero, End if it is all below, Modify if it includes zero. The range resamples customers 1,000 times. No margin is used.
- **Hypothetical net impact:** `margin x (NIR + promo cost) - promo cost`, with a 30% placeholder margin. It never sets a decision.

## Results

| | NIR (MAD) | 90% range | Decision |
|---|---|---|---|
| All measured cycles | +1.00M | 0.61M to 1.36M | |
| SLV free goods, indirect | +168k | 12k to 368k | Extend |
| SLV free goods, direct | -22k | -42k to -5k | End |

Of 22 promotions with enough evidence: 12 Extend, 9 Modify, 1 End.

**Test 1, a different comparison.** Replacing the ML reference with each customer's simple average, 19 of 22 decisions hold, 3 are uncertain and none reverses. SLV free goods: indirect +348k, direct -115k.

**Test 2, ML against fixed rules.** Trained on the past, tested from July 2017 with a 4-week gap.

| Predicting normal sales (630 cycles) | Average error (MAD) | Error on the total | Error avoided by ML, 90% range |
|---|---|---|---|
| ML model | 375 | +3% | |
| Customer median | 374 | -16% | -21 to +16 (tie) |
| Customer average | 414 | +12% | 12 to 63 |
| 12-week pace | 501 | +8% | 35 to 277 |

We use ML here because NIR is a total, and the median's error on the total would look like lift. For the lift of one promotion (311 cycles), ML does **not** beat the average lift: 1,168 against 1,096 MAD, range 157 worse to 4 better. The simulator therefore only compares options.

## Limits

- The data is observational. Minimum-quantity rules select larger orders, so true lift is probably lower. At half the lift, 8 of 12 Extend decisions remain and SLV indirect drops to Modify.
- One customer brings 52% of the SLV indirect lift. Without them the gain is +53k and the range includes zero.
- The decision rule was changed from a 90% payback probability at a 30% margin to the margin-free rule after cannibalization was added to NIR. Under the old rule SLV indirect would be Modify, at 89%.
- In 52% of measured cycles another promotion ran in weeks 2 to 4, so the drop may be understated.
- Net revenue appears to include 20% VAT (VAT is one sixth of invoice amounts). To be confirmed.
- There is no cost or margin in the data, so nothing here is profit.
- 51% of discount value has no promo code and may be contractual. It is shown as its own type.
- Weeks without a sales row count as zero sales. March 2018 is incomplete and excluded.
