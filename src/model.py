"""Promotion uplift model for ArteDrink.

Unit of analysis: a *purchase cycle* = customer x brand, anchored on a week with a
purchase, with the outcome measured over that week and the 3 following ones, so any
post-promo dip is already netted out:
NIR = promo-week lift - dip in weeks 2 to 4 - sales lost on the customer's other brands.
Free units need no further deduction: CA_NET already excludes their list value.

Stage 1  counterfactual   mu0(x): expected cycle revenue, trained on cycles whose
                          anchor week has no promotion signal, then calibrated per
                          customer-brand (shrunken). Lift is only measured on common
                          support: customer-brands with >= MIN_CONTROLS such weeks.
Stage 2  uplift           r(x, promo): actual / mu0 multiplier, trained on promoted
                          cycles only, weighted by mu0.

Run:  python src/model.py      (reads data/prepared, see src/prepare.py; writes artifacts/)
"""
from __future__ import annotations

import json
import pickle
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.inspection import permutation_importance
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

try:
    from xgboost import XGBRegressor
except Exception:  # package or its OpenMP runtime missing
    XGBRegressor = None

ROOT = Path(__file__).resolve().parents[1]
GOLD = ROOT / "data" / "prepared"
ART = ROOT / "artifacts"

KEY = ["week_start", "customer_id", "brand"]
HORIZON = 4                                   # weeks in a purchase cycle
LAST_WEEK = pd.Timestamp("2018-02-19")        # last week not touching incomplete March 2018
TEST_START = pd.Timestamp("2017-07-03")
CV_STARTS = ["2016-07-04", "2016-11-07", "2017-03-06"]
WINSOR = 0.995
SEED = 42
MIN_CONTROLS = 8                              # non-promo anchor weeks needed to measure lift
SHRINK = 5                                    # pseudo-observations in the customer-brand factor
SEASON_WEEKS = 6                              # same season = launch within 6 weeks, whatever the year
MIN_SEASON_REFS = 3                           # same-season unpromoted cycles needed to check one promotion
BEFORE = {f"week_m{k}": k for k in range(4, 0, -1)}   # sales 4 to 1 weeks before the launch
AFTER = {f"week_{k + 1}": k for k in range(1, HORIZON)}  # sales in weeks 2 to 4
MECHANICS = ["pct_article", "pct_basket", "free_article", "free_basket", "uncoded"]

HISTORY = [
    "month", "iso_week", "ramadan_days", "eid_days", "event_days",
    "weeks_since_first_observed", "weeks_since_last_observed_sale",
    "lag_1", "lag_2", "lag_4", "rolling_mean_4", "rolling_mean_8", "rolling_mean_12",
    "observed_weeks_last_4", "observed_weeks_last_12",
    "hist_mean_order", "hist_orders", "promo_share_12w",
]
CATS = ["brand", "channel", "customer"]
BASE_FEATURES = HISTORY + CATS
UPLIFT_FEATURES = ["mechanic", "depth", "brand", "channel", "log_baseline", "month",
                   "ramadan_days", "event_days", "promo_share_12w", "observed_weeks_last_12"]


# --------------------------------------------------------------------- data
def load_sales() -> pd.DataFrame:
    s = pd.read_csv(GOLD / "fact_sales.csv", low_memory=False, parse_dates=["week_start", "date"])
    benefit = s.discount_mad.gt(0) | s.free_quantity_source.gt(0)
    s["mechanic"] = np.select(
        [s.b_promotype.eq("% DISCOUNT"), s.c_promotype.eq("REMISE"),
         s.b_promotype.eq("FREEGOODS"), s.c_promotype.eq("FREEGOODS"), benefit],
        MECHANICS, "none")
    return s


def build_cycles(s: pd.DataFrame, feats: pd.DataFrame | None = None) -> pd.DataFrame:
    """One row per observed customer-brand-week, with its forward 4-week outcome."""
    wk = s.groupby(KEY).agg(net1=("net_revenue_mad", "sum"), disc1=("discount_mad", "sum"),
                            channel=("channel", "first")).reset_index()
    promo = s[s.mechanic != "none"].assign(
        gross=lambda d: d.net_revenue_mad.clip(lower=0) + d.discount_mad)
    promo = promo.groupby(KEY + ["mechanic"]).agg(
        pdisc=("discount_mad", "sum"), pgross=("gross", "sum")).reset_index()
    # A week can mix mechanics: label it by the one carrying most discount value.
    promo = promo.sort_values("pdisc").drop_duplicates(KEY, keep="last")
    promo["depth"] = (promo.pdisc / promo.pgross.where(promo.pgross > 0)).clip(0, .5)
    wk = wk.merge(promo[KEY + ["mechanic", "depth"]], how="left", on=KEY)
    wk["mechanic"] = wk.mechanic.fillna("none")
    wk["depth"] = wk.depth.fillna(0.0)

    if feats is None:
        feats = pd.read_csv(GOLD / "mart_model_features.csv", parse_dates=["week_start"], low_memory=False)
    panel = feats[KEY].merge(wk[KEY + ["net1", "disc1"]], how="left", on=KEY)
    panel = panel.fillna({"net1": 0.0, "disc1": 0.0}).sort_values(["customer_id", "brand", "week_start"])
    g = panel.groupby(["customer_id", "brand"])
    for src, dst in [("net1", "net4"), ("disc1", "disc4")]:
        panel[dst] = sum(g[src].shift(-i) for i in range(HORIZON))
    for c, k in BEFORE.items():  # empty before the customer's first purchase of the brand
        panel[c] = g.net1.shift(k)
    for c, k in AFTER.items():
        panel[c] = g.net1.shift(-k)
    df = wk.merge(feats[KEY + [c for c in HISTORY if c in feats] + ["period_within_bounds"]], on=KEY)
    df = df.merge(panel[KEY + ["net4", "disc4", *BEFORE, *AFTER]], on=KEY)

    # The same customer's purchases of the other brands, for the cannibalization check.
    tot = s.groupby(["customer_id", "week_start"]).net_revenue_mad.sum().unstack(fill_value=0.0)
    tot = tot.reindex(columns=pd.date_range(s.week_start.min(), s.week_start.max(), freq="7D"), fill_value=0.0)
    long = pd.DataFrame({"tot4": sum(tot.shift(-i, axis=1) for i in range(HORIZON)).stack(),
                         "tot12": sum(tot.shift(i, axis=1) for i in range(1, 13)).stack()})
    df = df.merge(long.rename_axis(["customer_id", "week_start"]).reset_index(), how="left",
                  on=["customer_id", "week_start"])
    own12 = df.rolling_mean_12.fillna(0) * df.observed_weeks_last_12.fillna(0)
    df["other4"] = (df.tot4 - df.net4).clip(lower=0)
    df["other12"] = (df.tot12 - own12).clip(lower=0)

    df = df.sort_values(["customer_id", "brand", "week_start"]).reset_index(drop=True)
    grp = df.groupby(["customer_id", "brand"])
    # Strictly past information only (shifted before any expanding/rolling statistic).
    df["hist_mean_order"] = grp.net1.transform(lambda x: x.clip(lower=0).shift().expanding().mean())
    df["hist_orders"] = grp.cumcount()
    share = np.full(len(df), np.nan)
    weeks, promoted = df.week_start.values, (df.mechanic != "none").values
    for idx in grp.indices.values():
        for k, i in enumerate(idx):
            past = idx[:k][weeks[idx[:k]] >= weeks[i] - np.timedelta64(12 * 7, "D")]
            if len(past):
                share[i] = promoted[past].mean()
    df["promo_share_12w"] = share

    last_anchor = LAST_WEEK - pd.Timedelta(weeks=HORIZON - 1)
    df = df[df.period_within_bounds & (df.week_start <= last_anchor) & df.net4.notna()].copy()
    # Keep signed net1/net4 intact for reporting; clip(lower=0) is applied only inside Poisson targets.
    df["later_disc"] = (df.disc4 - df.disc1).clip(lower=0)

    # Did another promotion follow in weeks 2 to 4? Then "after" is not a promotion-free period.
    wk_promo = panel[KEY].merge(wk[KEY + ["mechanic"]], how="left", on=KEY)
    wk_promo["p"] = wk_promo.mechanic.fillna("none").ne("none")
    gp = wk_promo.groupby(["customer_id", "brand"]).p
    wk_promo["later_promo"] = sum(gp.shift(-i, fill_value=False).astype(int) for i in range(1, HORIZON)) > 0
    df = df.merge(wk_promo[KEY + ["later_promo"]], on=KEY)

    # Non-overlapping cycles: next anchor is the first purchase after the window closes.
    df["is_cycle"] = False
    for idx in df.groupby(["customer_id", "brand"]).groups.values():
        free_from = pd.Timestamp.min
        for i in idx:
            if df.at[i, "week_start"] >= free_from:
                df.at[i, "is_cycle"] = True
                free_from = df.at[i, "week_start"] + pd.Timedelta(weeks=HORIZON)
    df["customer"] = df.customer_id.astype("category").cat.codes
    return df.sort_values("week_start").reset_index(drop=True)


def encode(df: pd.DataFrame, cols: list[str], levels: dict) -> pd.DataFrame:
    x = df[cols].copy()
    for c in ("brand", "channel", "mechanic"):
        if c in x:
            x[c] = x[c].map({v: i for i, v in enumerate(levels[c])}).astype(float)
    return x.astype(float)


# ------------------------------------------------------------------- models
class Baseline:
    """Counterfactual model. Poisson loss targets the mean (no log-retransform bias)."""

    def __init__(self, df, levels, target="net4", features=BASE_FEATURES):
        # Same cap for promoted and control outcomes, otherwise lift is biased upward.
        self.levels, self.features = levels, features
        tr = df[df.mechanic == "none"]
        y = tr[target].clip(lower=0, upper=df[target].quantile(WINSOR))
        self.gbm = HistGradientBoostingRegressor(
            loss="poisson", max_iter=200, learning_rate=.05, max_leaf_nodes=12,
            min_samples_leaf=30, l2_regularization=5, random_state=SEED,
            categorical_features=[features.index(c) for c in CATS],
        ).fit(encode(tr, features, levels), y)
        d = tr[["customer", "brand"]].assign(y=y, b=self.gbm.predict(encode(tr, features, levels)))
        g = d.groupby(["customer", "brand"]).agg(y=("y", "sum"), b=("b", "sum"), controls=("y", "size"))
        k = SHRINK * d.b.mean()
        g["factor"] = (g.y + k) / (g.b + k)
        self.calib = g[["factor", "controls"]].reset_index()

    def predict(self, df):
        c = df[["customer", "brand"]].merge(self.calib, how="left", on=["customer", "brand"])
        pred = self.gbm.predict(encode(df, self.features, self.levels)) * c.factor.fillna(1).to_numpy()
        return pred, c.controls.fillna(0).to_numpy()


def add_baseline(df, mu0):
    df = df.copy()
    pred, df["controls"] = mu0.predict(df)
    df["baseline"] = np.maximum(pred, 20.0)
    df["log_baseline"] = np.log(df.baseline)
    df["supported"] = df.controls >= MIN_CONTROLS
    return df


class GroupRatio:
    """Benchmark: historical lift multiplier, overall or per mechanic."""
    def __init__(self, by=None):
        self.by = by

    def fit(self, x, y, sample_weight):
        w = sample_weight
        self.all_ = np.average(y, weights=w)
        if self.by:
            d = pd.DataFrame({"k": x[self.by].values, "yw": np.asarray(y) * w, "w": np.asarray(w)})
            t = d.groupby("k")[["yw", "w"]].sum()
            self.map_ = (t.yw / t.w).to_dict()
        return self

    def predict(self, x):
        if not self.by:
            return np.full(len(x), self.all_)
        return x[self.by].map(self.map_).fillna(self.all_).to_numpy()


class FilledForest(RandomForestRegressor):
    def fit(self, x, y, sample_weight=None):
        return super().fit(x.fillna(-1), y, sample_weight=sample_weight)

    def predict(self, x):
        return super().predict(x.fillna(-1))


def candidates() -> dict:
    c = {
        "Constant lift (benchmark)": lambda: GroupRatio(),
        "Mean lift by mechanic (benchmark)": lambda: GroupRatio("mechanic"),
        "HistGradientBoosting": lambda: HistGradientBoostingRegressor(
            loss="poisson", max_iter=120, learning_rate=.04, max_leaf_nodes=6,
            min_samples_leaf=60, l2_regularization=20, random_state=SEED,
            categorical_features=[UPLIFT_FEATURES.index(k) for k in ("mechanic", "brand", "channel")]),
        "RandomForest": lambda: FilledForest(
            n_estimators=200, min_samples_leaf=40, max_features=.5, n_jobs=1, random_state=SEED),
    }
    if XGBRegressor is not None:
        c["XGBoost"] = lambda: XGBRegressor(
            objective="count:poisson", n_estimators=150, learning_rate=.04, max_depth=3,
            min_child_weight=20, subsample=.8, colsample_bytree=.8, reg_lambda=20,
            n_jobs=1, random_state=SEED)
    return c


def uplift_xy(df, levels, cap):
    ratio = (df.net4.clip(lower=0, upper=cap) / df.baseline)
    return encode(df, UPLIFT_FEATURES, levels), ratio, df.baseline.to_numpy()


def fit_uplift(make, df, levels, cap):
    x, r, w = uplift_xy(df, levels, cap)
    # Weights rescaled to mean 1 so that regularisation is comparable across libraries.
    return make().fit(x, r, sample_weight=w / w.mean())


def error_gain(customer, err_rule, err_ml, draws=2000):
    """Mean error avoided by the ML model against a rule on the same cases (MAD per cycle), 90% range over customers."""
    d = pd.DataFrame({"c": np.asarray(customer), "g": np.asarray(err_rule) - np.asarray(err_ml)})
    c = d.groupby("c").g.agg(["sum", "size"]).to_numpy()
    b = np.random.default_rng(SEED).multinomial(len(c), np.full(len(c), 1 / len(c)), size=draws) @ c
    r = b[:, 0] / b[:, 1]
    return dict(gain=float(d.g.mean()), lo=float(np.quantile(r, .05)), hi=float(np.quantile(r, .95)))


def rule_baselines(train, test, run_rate):
    """Fixed rules for normal sales: no learning, same past unpromoted purchases as the ML model."""
    ctl = train[train.mechanic == "none"]
    key, n = ["customer", "brand"], SHRINK
    g = ctl.groupby(key).net4.agg(["sum", "size", "median"]).reset_index()
    m = test[key].merge(g, how="left", on=key)
    b = ctl.groupby("brand").net4.agg(["mean", "median"])
    mean = (m["sum"].fillna(0) + n * m.brand.map(b["mean"])) / (m["size"].fillna(0) + n)
    return {"run_rate": np.asarray(run_rate), "customer_mean": mean.to_numpy(),
            "customer_median": m["median"].fillna(m.brand.map(b["median"])).to_numpy()}


def evaluate(df, levels, start, end, names):
    """Train strictly before `start` with a 4-week purge; test on [start, end)."""
    purge = pd.Timestamp(start) - pd.Timedelta(weeks=HORIZON)
    train, test = df[df.week_start < purge], df[(df.week_start >= start) & (df.week_start < end) & df.is_cycle]
    mu0 = Baseline(train, levels)
    train, test = add_baseline(train, mu0), add_baseline(test, mu0)
    ptr = train[(train.mechanic != "none") & train.supported]
    pte = test[(test.mechanic != "none") & test.supported]
    cap = train.net4.quantile(WINSOR)
    y = pte.net4.clip(upper=cap)
    true_up = y - pte.baseline
    out, err = {}, {}
    for n in names:
        m = fit_uplift(candidates()[n], ptr, levels, cap)
        pred = m.predict(encode(pte, UPLIFT_FEATURES, levels)) * pte.baseline
        up, err[n] = pred - pte.baseline, np.abs(y - pred)
        out[n] = dict(
            mae=mean_absolute_error(y, pred), rmse=mean_squared_error(y, pred) ** .5,
            r2=r2_score(y, pred), uplift_r2=r2_score(true_up, up), direction_accuracy=float(((up > 0) == (true_up > 0)).mean()),
            always_positive_accuracy=float((true_up > 0).mean()),
            total_uplift_error_pct=float((pred.sum() - y.sum()) / y.sum() * 100))
    for n in names:
        out[n]["vs_constant"] = error_gain(pte.customer, err["Constant lift (benchmark)"], err[n])
    ctl = test[test.mechanic == "none"]
    yc = ctl.net4.clip(upper=cap)
    naive = (ctl.rolling_mean_12.fillna(ctl.hist_mean_order).fillna(train.net1.mean())
             * ctl.observed_weeks_last_12.fillna(0).clip(lower=1) / 12 * HORIZON)
    base = dict(
        mae=mean_absolute_error(yc, ctl.baseline), rmse=mean_squared_error(yc, ctl.baseline) ** .5,
        r2=r2_score(yc, ctl.baseline), naive_mae=mean_absolute_error(yc, naive),
        placebo_lift_pct=float((yc.sum() / ctl.baseline.sum() - 1) * 100), n=int(len(ctl)),
        bias_pct=float((ctl.baseline.sum() / yc.sum() - 1) * 100), rules={})
    for k, p in rule_baselines(train, ctl, naive).items():
        base["rules"][k] = dict(mae=mean_absolute_error(yc, p), bias_pct=float((p.sum() / yc.sum() - 1) * 100),
                                **error_gain(ctl.customer, np.abs(yc - p), np.abs(yc - ctl.baseline)))
    return out, base, dict(n_train=int(len(ptr)), n_test=int(len(pte)))


# ------------------------------------------------- decisions (used by the app)
def economics(uplift, cost, margin, credit=1.0):
    """Net impact = margin x incremental list-value shipped - promo cost.

    Net revenue already excludes the benefit, so goods shipped are worth uplift + cost
    at list price. This holds for % discounts and for free goods alike.
    """
    return margin * (credit * uplift + cost) - cost


def nir_parts(d):
    """Own-brand uplift and change in the customer's other brands, per cycle."""
    return d.assign(other=(d.other_actual - d.other_baseline).fillna(0.0),
                    spike=d.same_week_actual - d.baseline_same_week)


def net_of_losses(own, other):
    """NIR: own-brand uplift minus sales lost on other brands. Gains on other brands are never credited."""
    return own + np.minimum(other, 0.0)


def verdict_of(lo, hi):
    """Extend when the whole 90% NIR range is above zero, End when it is all below, Modify otherwise."""
    return "keep" if lo > 0 else "stop" if hi < 0 else "modify"


def segment_table(cyc, by, margin, credit=1.0, min_cycles=20, min_customers=5, draws=1000):
    """NIR, cost, hypothetical net impact and verdict per segment, with a customer-cluster bootstrap.

    The verdict uses NIR only. The margin feeds the hypothetical net impact and payback probability.
    """
    d = nir_parts(cyc[(cyc.mechanic != "none") & cyc.supported])
    rows = []
    for key, g in d.groupby(by, observed=True):
        key = key if isinstance(key, tuple) else (key,)
        c = g.groupby("customer")[["uplift", "baseline", "cost", "spike", "other"]].sum().to_numpy()
        rng = np.random.default_rng(SEED)
        b = rng.multinomial(len(c), np.full(len(c), 1 / len(c)), size=draws) @ c
        own_b, base_b = credit * b[:, 0], np.maximum(b[:, 1], 1e-9)
        nir_b = net_of_losses(own_b, b[:, 4])
        u, base, cost, spike, other = c.sum(axis=0)
        own = credit * u
        nir = float(net_of_losses(own, other))
        net = economics(nir, cost, margin)
        q = lambda x: np.quantile(x, [.05, .95])  # noqa: E731
        (lo, hi), (dip_lo, dip_hi) = q(nir_b), q(credit * (b[:, 3] - b[:, 0]))
        (lift_lo, lift_hi), (own_lo, own_hi) = q(nir_b / base_b), q(own_b / base_b)
        enough = len(g) >= min_cycles and len(c) >= min_customers
        rows.append({**dict(zip(by, key)), "cycles": len(g), "customers": len(c), "baseline": base,
                     "uplift": nir, "own": own, "other_loss": nir - own, "cost": cost, "nir_lo": lo, "nir_hi": hi,
                     "spike": credit * spike, "dip": credit * (spike - u), "dip_lo": dip_lo, "dip_hi": dip_hi,
                     "efficiency": nir / cost if cost > 0 else np.nan, "net": net,
                     "lift": nir / base, "lift_lo": lift_lo, "lift_hi": lift_hi,
                     "own_lift": own / base, "own_lo": own_lo, "own_hi": own_hi,
                     "cost_rate": cost / base, "roi": net / cost if cost > 0 else np.nan,
                     "overlap": float(g.later_promo.mean()) if "later_promo" in g else np.nan,
                     "p_profit": float((economics(nir_b, b[:, 2], margin) > 0).mean()),
                     # No margin below 100% can pay back an offer that loses revenue.
                     "breakeven_margin": cost / (nir + cost) if nir > 0 else np.nan,
                     "verdict": verdict_of(lo, hi) if enough else "insufficient"})
    cols = list(by) + ["cycles", "customers", "baseline", "uplift", "own", "other_loss", "cost", "net", "lift", "lift_lo",
                       "lift_hi", "own_lift", "own_lo", "own_hi", "nir_lo", "nir_hi", "spike", "dip", "dip_lo", "dip_hi",
                       "efficiency", "cost_rate", "roi", "overlap", "p_profit", "breakeven_margin", "verdict"]
    return pd.DataFrame(rows, columns=cols)


def test1_baseline_table(cyc, controls, margin, credit=1.0):
    """Test 1: the same KPI (NIR in MAD) and verdict under two references for normal sales.

    A = the customer's plain average cycle without promotion (no season, no recent pace); B = the ML baseline.
    `controls` holds the unpromoted cycles of the whole portfolio, so filters never change reference A.
    Also reports how much the verdict depends on single customers.
    """
    by = ["brand", "channel", "mechanic"]
    ctl = controls[(controls.mechanic == "none") & (controls.actual >= 0)]
    d = cyc[(cyc.mechanic != "none") & cyc.supported]
    if ctl.empty or d.empty:
        return pd.DataFrame()
    brand_mean = ctl.groupby("brand").actual.mean()
    cb = ctl.groupby(["customer", "brand"]).actual.agg(s="sum", n="size").reset_index()
    cb["base_naive"] = np.maximum((cb.s + SHRINK * cb.brand.map(brand_mean)) / (cb.n + SHRINK), 20.0)
    d = d.merge(cb[["customer", "brand", "base_naive"]], on=["customer", "brand"], how="left")
    d["base_naive"] = d.base_naive.fillna(d.brand.map(brand_mean)).fillna(float(ctl.actual.mean()))
    d_naive = d.assign(baseline=d.base_naive, uplift=d.actual - d.base_naive)

    show = ["cycles", "customers", "uplift", "nir_lo", "nir_hi", "verdict"]
    m = segment_table(d_naive, by, margin, credit)[by + show[2:]].merge(
        segment_table(d, by, margin, credit)[by + show], on=by, suffixes=("_naive", "_gbm"))
    m = m[m.verdict_gbm != "insufficient"].copy()
    if m.empty:
        return m

    def stability(r):
        if r.verdict_naive == r.verdict_gbm:
            return "holds"
        return "reverses" if {r.verdict_naive, r.verdict_gbm} == {"keep", "stop"} else "uncertain"

    def dependence(r):
        g = d[(d.brand == r.brand) & (d.channel == r.channel) & (d.mechanic == r.mechanic)]
        own = g.groupby("customer").uplift.sum()
        loo = [segment_table(g[g.customer != c], by, margin, credit, 1, 1, 500).verdict.iloc[0] for c in own.index]
        return pd.Series({"top_share": own.max() / own.sum() if own.sum() > 0 else np.nan,
                          "same_without_one": sum(v == r.verdict_gbm for v in loo)})

    m["stability"] = m.apply(stability, axis=1)
    m = m.join(m.apply(dependence, axis=1))
    rank = {"keep": 0, "modify": 1, "stop": 2}
    return m.assign(o=m.verdict_gbm.map(rank)).sort_values(["o", "uplift_gbm"], ascending=[True, False]).drop(columns="o").reset_index(drop=True)


def seasonal_reference(cyc, controls):
    """Average unpromoted cycle of the same customer and brand in the same season, for each row of `cyc`.

    Same season: launched within SEASON_WEEKS of the same time of year, with the same Ramadan and Eid status.
    Returns (reference, number of cycles behind it). The reference is missing below MIN_SEASON_REFS: no
    fallback to another average, which would hide that the season cannot be checked.
    """
    cols = ["customer", "brand", "iso_week", "ramadan_days", "eid_days"]
    ctl = controls.loc[(controls.mechanic == "none") & (controls.actual >= 0), [*cols, "actual"]]
    m = cyc[cols].assign(row=np.arange(len(cyc))).merge(ctl, on=["customer", "brand"], suffixes=("", "_c"))
    gap = (m.iso_week - m.iso_week_c).abs()
    same = ((np.minimum(gap, 52 - gap) <= SEASON_WEEKS) & ((m.ramadan_days > 0) == (m.ramadan_days_c > 0))
            & ((m.eid_days > 0) == (m.eid_days_c > 0)))
    g = m[same].groupby("row").actual.agg(["mean", "size"]).reindex(range(len(cyc)))
    n = g["size"].fillna(0).astype(int)
    ref = g["mean"].clip(lower=20.0).where(n >= MIN_SEASON_REFS)
    return pd.Series(ref.to_numpy(), index=cyc.index), pd.Series(n.to_numpy(), index=cyc.index)


def test1_season_table(cyc, controls, margin, credit=1.0):
    """Test 1, second comparison: could the season explain the result?

    Scores the ML reference and the same-season reference on the same cycles, those with enough same-season
    purchases. Status compares the same-season verdict with the app's decision; "unchecked" means too few cycles.
    """
    by = ["brand", "channel", "mechanic"]
    d = cyc[(cyc.mechanic != "none") & cyc.supported]
    full = segment_table(d, by, margin, credit)
    full = full[full.verdict != "insufficient"]
    if full.empty:
        return pd.DataFrame()
    ref, _ = seasonal_reference(d, controls)
    some = d[ref.notna()]
    season = some.assign(baseline=ref, uplift=some.actual - ref)
    m = full[[*by, "cycles", "uplift", "verdict"]]
    for name, x in (("same", some), ("season", season)):
        t = segment_table(x, by, margin, credit)[[*by, "cycles", "uplift", "nir_lo", "nir_hi", "verdict"]]
        m = m.merge(t, how="left", on=by, suffixes=("", f"_{name}"))
    m["cycles_season"] = m.cycles_season.fillna(0).astype(int)
    m["verdict_season"] = m.verdict_season.fillna("insufficient")

    def status(r):
        if r.verdict_season == "insufficient":
            return "unchecked"
        if r.verdict_season == r.verdict:
            return "holds"
        return "reverses" if {r.verdict_season, r.verdict} == {"keep", "stop"} else "uncertain"

    m["status"] = m.apply(status, axis=1)
    rank = {"keep": 0, "modify": 1, "stop": 2}
    return m.assign(o=m.verdict.map(rank)).sort_values(["o", "uplift"], ascending=[True, False]).drop(columns="o").reset_index(drop=True)


def cannibalization(cyc, draws=1000):
    """Change in the customer's other-brand purchases over the cycle, with a 90% interval.

    Losses are subtracted from NIR. When several brands are promoted together, the same loss can
    count in more than one promotion, so verdicts per promotion are cautious and do not add up to the total.
    """
    d = cyc[(cyc.mechanic != "none") & cyc.supported].dropna(subset=["other_baseline"])
    c = d.groupby("customer")[["other_actual", "other_baseline"]].sum().to_numpy()
    if len(c) < 5 or c[:, 1].sum() <= 0:
        return None
    b = np.random.default_rng(SEED).multinomial(len(c), np.full(len(c), 1 / len(c)), size=draws) @ c
    r = b[:, 0] / b[:, 1] - 1
    return c[:, 0].sum() / c[:, 1].sum() - 1, np.quantile(r, .05), np.quantile(r, .95)


def cannibalization_by_brand(cyc, min_cycles=20):
    """The same change, split by the promoted brand: a total near zero can hide a loss in one of them."""
    rows = []
    for b, g in cyc[(cyc.mechanic != "none") & cyc.supported].dropna(subset=["other_baseline"]).groupby("brand"):
        r = cannibalization(g) if len(g) >= min_cycles else None
        if r:
            rows.append(dict(brand=b, cycles=len(g), change=r[0], lo=r[1], hi=r[2],
                             mad=float((g.other_actual - g.other_baseline).sum())))
    return pd.DataFrame(rows, columns=["brand", "cycles", "change", "lo", "hi", "mad"]).sort_values("mad", ignore_index=True)


def lifecycle(cyc):
    """Average weekly sales per measured promotion, before and during the cycle, with expected sales for weeks 1 to 4.

    The launch week always has a purchase, so it is compared with a normal purchase week, not with the weeks before.
    """
    d = cyc[(cyc.mechanic != "none") & cyc.supported]
    later = (d.baseline - d.baseline_same_week).mean() / len(AFTER)
    return pd.DataFrame({
        "week": [*(-k for k in BEFORE.values()), 1, *(k + 1 for k in AFTER.values())],
        "actual": [*d[list(BEFORE)].mean(), d.same_week_actual.mean(), *d[list(AFTER)].mean()],
        "expected": [np.nan] * len(BEFORE) + [d.baseline_same_week.mean()] + [later] * len(AFTER)})


def repurchase_rates(promoted, unpromoted, draws=400):
    """Share of customer-brands whose weeks 2-4 reach at least 90% of expected sales: (promoted, unpromoted).

    Pairs have fewer promoted than unpromoted cycles, and a total over few cycles misses the 90% mark more
    often by chance alone. So both shares use the same pairs and, in each pair, the same number of cycles,
    drawn at random and averaged over many draws.
    """
    def by_pair(cyc):
        d = cyc[cyc.supported]
        d = pd.DataFrame({"c": d.customer, "b": d.brand, "after": d.actual - d.same_week_actual,
                          "exp": d.baseline - d.baseline_same_week})
        return {k: g[["after", "exp"]].to_numpy() for k, g in d[d.exp > 0].groupby(["c", "b"])}

    a, b = by_pair(promoted[promoted.mechanic != "none"]), by_pair(unpromoted[unpromoted.mechanic == "none"])
    pairs = sorted(a.keys() & b.keys())
    if len(pairs) < 10:
        return np.nan, np.nan
    rng = np.random.default_rng(SEED)

    def reached(x, n):
        t = x[rng.random((draws, len(x))).argsort(axis=1)[:, :n]].sum(axis=1)
        return (t[:, 0] >= .9 * t[:, 1]).mean()

    sizes = [min(len(a[k]), len(b[k])) for k in pairs]
    return (float(np.mean([reached(a[k], n) for k, n in zip(pairs, sizes)])),
            float(np.mean([reached(b[k], n) for k, n in zip(pairs, sizes)])))


OCCASIONS = {"normal": (0, 0), "ramadan": (7, 0), "eid": (0, 2)}  # (ramadan_days, eid_days) in the launch week


def occasion_mask(cyc, occasion):
    """Cycles whose launch week falls in the occasion."""
    if occasion == "eid":
        return cyc.eid_days > 0
    if occasion == "ramadan":
        return (cyc.ramadan_days > 0) & (cyc.eid_days == 0)
    return (cyc.ramadan_days == 0) & (cyc.eid_days == 0)


def in_season(ctx, month, occasion, k):
    """Move customer contexts to the k-th cycle after a launch in `month`.

    The occasion applies to the launch cycle only (Ramadan lasts about one cycle).
    """
    x = ctx.copy()
    if month:
        m = (month - 1 + int(k * HORIZON * 7 / 30.44)) % 12 + 1
        x["month"], x["iso_week"] = m, round((m - .5) * 4.345)
        x["ramadan_days"] = x["eid_days"] = x["event_days"] = 0
    if occasion != "normal" and k == 0:
        x["ramadan_days"], x["eid_days"] = OCCASIONS[occasion]
        x["event_days"] = x["eid_days"]
    return x


def simulate(bundle, cyc, brand, channel, mechanic, depth, cycles, participation, margin, credit=1.0,
             month=None, occasion="normal"):
    """Score the promo on last year's real customer contexts for a brand and channel ("ALL" = both)."""
    in_channel = (cyc.channel == channel) | (channel == "ALL")
    ctx = cyc[(cyc.brand == brand) & in_channel & cyc.supported]
    ctx = ctx[ctx.week_start > cyc.week_start.max() - pd.Timedelta(weeks=52)]
    if len(ctx) < 10:
        return None
    ref = cyc[(cyc.mechanic == mechanic) & cyc.supported]
    # ref.cost spans the 4-week cycle, so coverage scales the depth ratio consistently against 4-week (base + uplift).
    list_cost = (ref.depth / (1 - ref.depth) * ref.actual.clip(lower=0)).sum()
    coverage = float(np.clip(ref.cost.sum() / max(list_cost, 1e-9), 0, 1.5))
    year_avg = ctx.baseline.sum() / (52 / HORIZON) * participation
    lifts, bases = [], []
    for k in range(cycles):
        x = in_season(ctx, month, occasion, k).assign(mechanic=mechanic, depth=depth)
        if month or occasion != "normal":
            x["baseline"] = np.maximum(bundle["mu0"].predict(x)[0], 20.0)
            x["log_baseline"] = np.log(x.baseline)
        bases.append(year_avg * x.baseline.sum() / ctx.baseline.sum())
        if k:  # repeated promotion: recent promo exposure builds up over 12 weeks
            x["promo_share_12w"] = np.maximum(x.promo_share_12w.fillna(0), min(1, k * HORIZON / 12))
        r = bundle["model"].predict(encode(x, bundle["features"], bundle["levels"]))
        lifts.append(float(np.average(r, weights=x.baseline)) - 1)
    lift, base = np.array(lifts), np.array(bases)
    uplift = base * lift
    c_rate = depth / (1 - depth) * coverage
    cost = c_rate * (base + uplift)
    net = economics(uplift, cost, margin, credit)
    # Closed-form break-even lift, independent of the predicted lift: net impact is zero when the credited lift
    # reaches it, i.e. margin*(credit*u + c*(1+u)) - c*(1+u) = 0, expressed as credit*u.
    denom = margin * credit - (1 - margin) * c_rate
    be_lift = float(credit * (1 - margin) * c_rate / denom) if denom > 1e-9 else np.nan
    return dict(lift=credit * float(uplift.sum() / base.sum()), baseline=float(base.sum()),
                season=float(base.mean() / year_avg) - 1,
                uplift=credit * float(uplift.sum()), cost=float(cost.sum()), net=float(net.sum()),
                roi=float(net.sum() / cost.sum()) if cost.sum() > 0 else np.nan, contexts=len(ctx),
                breakeven_lift=be_lift, min_sales=float(base.sum()) * (1 + be_lift),
                similar=int(((ref.brand == brand) & ((ref.channel == channel) | (channel == "ALL"))
                             & ((ref.depth - depth).abs() <= .015)).sum()))


def simulate_brands(bundle, cyc, brands, channel, *args, **kw):
    """The same promotion on several brands at once: (total, {brand: result}), without brands that lack history.

    The total is a plain sum. It assumes the brands do not take sales from each other.
    """
    parts = {b: simulate(bundle, cyc, b, channel, *args, **kw) for b in brands}
    parts = {b: r for b, r in parts.items() if r}
    if not parts:
        return None, {}
    if len(parts) == 1:
        return next(iter(parts.values())), parts
    tot = {k: sum(r[k] for r in parts.values()) for k in ("baseline", "uplift", "cost", "net", "min_sales", "contexts", "similar")}
    year_avg = sum(r["baseline"] / (1 + r["season"]) for r in parts.values())
    return {**tot, "lift": tot["uplift"] / tot["baseline"], "breakeven_lift": tot["min_sales"] / tot["baseline"] - 1,
            "season": tot["baseline"] / year_avg - 1, "roi": tot["net"] / tot["cost"] if tot["cost"] > 0 else np.nan}, parts


# --------------------------------------------------------------------- main
def select_model(df, levels, names):
    """Model selection by expanding-window CV, all before the final hold-out: (best ML model, scores)."""
    folds, bounds = [], [pd.Timestamp(x) for x in CV_STARTS] + [TEST_START]
    for a, b in zip(bounds[:-1], bounds[1:]):
        # Outcomes of fold-test anchors must also close before the hold-out starts.
        end = min(b, TEST_START - pd.Timedelta(weeks=HORIZON))
        folds.append(evaluate(df, levels, a, end, names)[0])
    cv = {n: {k: float(np.mean([f[n][k] for f in folds])) for k in folds[0][n] if k != "vs_constant"} for n in names}
    return min((n for n in names if "benchmark" not in n), key=lambda n: cv[n]["mae"]), cv


def measure(df, levels, best):
    """Refit on everything, then score the non-overlapping (additive) cycles for measurement and simulation."""
    cap = float(df.net4.quantile(WINSOR))
    mu0 = Baseline(df, levels)
    full = add_baseline(df, mu0)
    full["baseline_same_week"] = np.maximum(Baseline(df, levels, "net1").predict(df)[0], 10.0)
    full["exp_later_disc"] = Baseline(df, levels, "later_disc").predict(df)[0]
    other = full.dropna(subset=["tot4", "tot12"])
    full["other_baseline"] = pd.Series(
        Baseline(other, levels, "other4", BASE_FEATURES + ["other12"]).predict(other)[0], index=other.index)
    full["other_actual"] = full.other4.clip(upper=full.other4.quantile(WINSOR)).where(full.other_baseline.notna())
    promo = full[(full.mechanic != "none") & full.supported]
    model = fit_uplift(candidates()[best], promo, levels, cap)

    # Identifiers replaced by a cluster code.
    cyc = full[full.is_cycle].copy()
    cyc["actual"] = cyc.net4.clip(upper=cap)
    cyc["uplift"] = cyc.actual - cyc.baseline
    cyc["cost"] = np.where(cyc.mechanic == "none", 0.0,
                           (cyc.disc1 + cyc.later_disc - cyc.exp_later_disc).clip(lower=0))
    # The largest orders count only up to the cap, so their cost is scaled by the same proportion.
    cyc["cost"] *= np.where(cyc.net4 > cap, cap / cyc.net4.where(cyc.net4 > cap, cap), 1.0)
    cyc["same_week_actual"] = cyc.net1.clip(upper=df.net1.quantile(WINSOR))
    cyc[list(BEFORE)] = cyc[list(BEFORE)].clip(upper=df.net1.quantile(WINSOR))
    # Weeks 2 to 4 take the same cap as the cycle, so they add up to the totals shown in the app.
    gap = (cyc.actual - cyc.same_week_actual - cyc[list(AFTER)].sum(axis=1)) / len(AFTER)
    cyc[list(AFTER)] = cyc[list(AFTER)].add(gap, axis=0)
    is_p = cyc.mechanic != "none"
    cyc["pred_lift"] = np.nan
    cyc.loc[is_p, "pred_lift"] = model.predict(encode(cyc[is_p], UPLIFT_FEATURES, levels)) - 1
    keep = ["week_start", "customer", "brand", "channel", "mechanic", "depth", "actual", "baseline",
            "uplift", "cost", "pred_lift", "same_week_actual", "baseline_same_week", "log_baseline",
            "month", "ramadan_days", "event_days", "promo_share_12w", "observed_weeks_last_12", "supported",
            "other_actual", "other_baseline", "later_promo", *BEFORE, *AFTER]
    keep += [c for c in HISTORY if c not in keep]  # lets the simulator re-score the baseline by season
    bundle = {"model": model, "mu0": mu0, "levels": levels, "features": UPLIFT_FEATURES, "name": best}
    return cyc[keep], bundle, promo, cap


def main():
    ART.mkdir(exist_ok=True)
    s = load_sales()
    df = build_cycles(s)
    levels = {"brand": sorted(df.brand.unique()), "channel": sorted(df.channel.unique()),
              "mechanic": MECHANICS}
    names = list(candidates())
    best, cv = select_model(df, levels, names)
    # One-shot hold-out.
    hold, base, sizes = evaluate(df, levels, TEST_START, pd.Timestamp.max, names)
    cyc, bundle, promo, cap = measure(df, levels, best)
    cyc.to_pickle(ART / "cycles.pkl")
    is_p = cyc.mechanic != "none"

    x, r, w = uplift_xy(promo, levels, cap)
    imp = permutation_importance(bundle["model"], x, r, sample_weight=w, n_repeats=10, random_state=SEED,
                                 scoring="neg_mean_absolute_error")
    total = np.clip(imp.importances_mean, 0, None)
    importance = {f: float(v) for f, v in sorted(
        zip(UPLIFT_FEATURES, total / max(total.sum(), 1e-12)), key=lambda t: -t[1])}

    # Exclude partial March 2018 overlap so Tab 1 KPIs match the stated exclusion rule.
    s_full = s[s.week_start <= LAST_WEEK]
    weekly = s_full.assign(promo_net=s_full.net_revenue_mad.where(s_full.mechanic != "none", 0.0))
    weekly = weekly.groupby(["week_start", "brand", "channel", "mechanic"]).agg(
        net=("net_revenue_mad", "sum"), discount=("discount_mad", "sum"),
        rows=("net_revenue_mad", "size")).reset_index()
    weekly.to_pickle(ART / "weekly.pkl")
    # Slim tables for the data exploration tab (git-ignored; customer ids replaced by rank codes).
    rank = s.groupby("customer_id").net_revenue_mad.sum().rank(ascending=False, method="first").astype(int)
    eda = s.assign(customer=s.customer_id.map(rank), invoice=s.invoice_id.astype("category").cat.codes,
                   product=s.produit.fillna(s.product_code))
    eda[["week_start", "date", "customer", "invoice", "brand", "channel", "product", "mechanic",
         "net_revenue_mad", "discount_mad", "quantity_packs", "free_quantity_source"]].rename(columns={
             "net_revenue_mad": "net", "discount_mad": "discount", "quantity_packs": "packs",
             "free_quantity_source": "free"}).to_pickle(ART / "eda.pkl")
    ep = pd.read_csv(GOLD / "fact_promotion_episodes.csv", parse_dates=["first_active_week"])
    ep["channel"] = ep.customer_id.map(s.groupby("customer_id").channel.first())
    ep[["first_active_week", "brand", "channel", "promo_type", "episode_span_weeks"]].to_pickle(ART / "episodes.pkl")
    cal = pd.read_csv(GOLD / "dim_date.csv", parse_dates=["date"])
    cal[cal.event_names.notna() | cal.is_ramadan][["date", "event_names", "is_ramadan"]].to_pickle(ART / "calendar.pkl")

    with open(ART / "model.pkl", "wb") as f:
        pickle.dump(bundle, f)

    # Committed JSON holds model quality only: no revenue totals, no identifiers.
    metrics = {
        "selected_model": best, "horizon_weeks": HORIZON, "test_start": str(TEST_START.date()),
        "purge_weeks": HORIZON, "cv_fold_starts": CV_STARTS, "cv": cv, "holdout": hold,
        "baseline_model_holdout": base, "sizes": {**sizes, "cycles": int(len(cyc)),
                                                  "promo_cycles": int(is_p.sum()),
                                                  "supported_promo_cycles": int((is_p & cyc.supported).sum())},
        "min_controls": MIN_CONTROLS,
        "insample_placebo_lift_pct": float((cyc[~is_p].actual.sum() / cyc[~is_p].baseline.sum() - 1) * 100),
        "feature_importance": importance,
    }
    (ART / "metrics.json").write_text(json.dumps(metrics, indent=2))

    print(json.dumps(metrics, indent=1))
    p = cyc[is_p & cyc.supported]
    t = p.groupby("mechanic").agg(n=("uplift", "size"), act=("actual", "sum"), base=("baseline", "sum"),
                                  up=("uplift", "sum"), cost=("cost", "sum"), d1=("depth", "median"),
                                  sa=("same_week_actual", "sum"), sb=("baseline_same_week", "sum"))
    t["lift"], t["same_wk"] = t.up / t.base, t.sa / t.sb - 1
    t["breakeven_margin"] = t.cost / (t.up + t.cost)
    print(t.round(3).to_string())


if __name__ == "__main__":
    # Pickle classes under an importable module path, not __main__.
    import sys
    sys.path.insert(0, str(ROOT))
    from src.model import main as run
    run()
