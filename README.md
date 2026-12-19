# ArteDrink promotion decisions

A Streamlit decision-support app for one Sales Manager question:

> Which promotions should ArteDrink extend, modify or end to maximise net incremental revenue (MAD)?

It gives an Extend / Modify / End verdict per brand, channel and promotion type, and a simulator for planning new promotions. Available in English, Portuguese, French and Arabic, with light and dark themes. The ArteDrink mark in the app is a concept drawn by the team: the brief has no official logo.

## Data

This repository includes the processed ArteDrink tables (`data/processed_v2/`) and the trained model and scored tables (`artifacts/`), so the app runs straight after cloning. The data is confidential: keep the repository private.

## Run it

```bash
pip install -r requirements.txt
streamlit run app/streamlit_app.py
```

To retrain after changing the data or the model (about 20 seconds), run `python src/model.py`.

On macOS, XGBoost needs OpenMP (`brew install libomp`). Without XGBoost, training falls back to scikit-learn models.

## Structure

```
src/model.py           data preparation, training, evaluation, verdict and simulation logic
app/streamlit_app.py   dashboard: summary, data exploration, performance, simulator, model, method
app/explore.py         data exploration tab
app/i18n.py            EN / PT / FR / AR strings
app/theme.py           themes, RTL styles, chart styling
app/brand.py           ArteDrink concept mark, pattern and bottle shelf
artifacts/             trained model, scored tables and metrics.json
data/processed_v2/     processed source tables
.streamlit/config.toml default theme
```

## Method

- **Unit:** a purchase cycle, i.e. one customer and brand over 4 weeks starting with a purchase. Cycles do not overlap.
- **NIR (net incremental revenue):** promo-week lift minus any dip in weeks 2 to 4. Across measured cycles it is +1.00M MAD (90% range 0.68M to 1.40M) on 190k MAD of promo cost.
- **Post-promo dip and cannibalization:** neither is detectable in total. The weeks 2 to 4 change is +56k MAD (90% range -85k to +199k) and other-brand sales change by +1.6% (-4% to +7%). Cannibalization is reported but not subtracted, to avoid double counting.
- **Baseline model:** gradient boosting trained only on cycles that start without a promotion signal, then calibrated per customer and brand.
- **Uplift model:** predicts the multiplier over baseline from mechanic, discount level, brand, channel, customer history and calendar.
- **Comparison rule:** lift is measured only where the customer and brand has at least 8 unpromoted purchase weeks (1,476 of 3,577 promotion cycles).
- **Net impact:** `margin x (incremental revenue + promo cost) - promo cost`. Free goods are already valued in the recorded discount.
- **Verdicts:** customer-cluster bootstrap. Extend needs at least 90% probability of paying back at the assumed margin, Modify pays back on average but below that, End does not pay back on average.
- **Season in the simulator:** launch month and period (Ramadan, Eid) re-score both models. The month mainly moves normal sales. History shows no clear difference in lift during Ramadan or Eid.
- **Channels together or separate:** verdicts can be merged across channels. Check the separate view before acting: SLV free goods is Extend when merged but End in the direct channel.
- **Validation:** expanding-window cross-validation, then a hold-out from July 2017, with a 4-week gap so outcomes never leak into training.

## Results and limits

| Hold-out check | Result |
|---|---|
| Baseline model MAE against a naive run-rate | 375 vs 501 MAD (25% lower) |
| "Lift" found where there was no promotion | -2.5% (ideal 0%) |
| Uplift model MAE against assuming average lift | 1,168 vs 1,096 MAD (**not better**) |

- The uplift model won cross-validation but did not beat the constant-lift benchmark on the hold-out. Use the simulator to compare options, not to forecast one customer.
- The data is observational. Minimum-quantity rules select larger orders, so true lift is probably lower than measured. At half the measured lift, 8 of 16 Extend verdicts remain.
- There is no unit cost in the data. The 30% gross margin is a placeholder to replace with Finance's figure.
- 51% of discount value has no promo code and may be contractual. It is reported as its own mechanic.
- Weeks without a sales row count as zero sales. March 2018 is incomplete and excluded from lift.
