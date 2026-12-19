"""Promotion uplift model for ArteDrink.

Unit of analysis: a *purchase cycle* = customer x brand, anchored on a week with a
purchase, with the outcome measured over that week and the 3 following ones, so any
post-promo dip is already netted out: NIR = promo-week lift - dip in weeks 2 to 4.

Stage 1  counterfactual   mu0(x): expected cycle revenue, trained on cycles whose
                          anchor week has no promotion signal, then calibrated per
                          customer-brand (shrunken). Lift is only measured on common
                          support: customer-brands with >= MIN_CONTROLS such weeks.
Stage 2  uplift           r(x, promo): actual / mu0 multiplier, trained on promoted
                          cycles only, weighted by mu0.

Run:  python src/model.py      (reads gold only, writes artifacts/)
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
GOLD = ROOT / "data" / "processed_v2" / "gold"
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


def build_cycles(s: pd.DataFrame) -> pd.DataFrame:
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

    feats = pd.read_csv(GOLD / "mart_model_features.csv", parse_dates=["week_start"],
                        low_memory=False)
    panel = feats[KEY].merge(wk[KEY + ["net1", "disc1"]], how="left", on=KEY)
    panel = panel.fillna({"net1": 0.0, "disc1": 0.0}).sort_values(["customer_id", "brand", "week_start"])
    g = panel.groupby(["customer_id", "brand"])
    for src, dst in [("net1", "net4"), ("disc1", "disc4")]:
        panel[dst] = sum(g[src].shift(-i) for i in range(HORIZON))
    df = wk.merge(feats[KEY + [c for c in HISTORY if c in feats] + ["period_within_bounds"]], on=KEY)
    df = df.merge(panel[KEY + ["net4", "disc4"]], on=KEY)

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
    out = {}
    for n in names:
        m = fit_uplift(candidates()[n], ptr, levels, cap)
        pred = m.predict(encode(pte, UPLIFT_FEATURES, levels)) * pte.baseline
        up = pred - pte.baseline
        out[n] = dict(
            mae=mean_absolute_error(y, pred), rmse=mean_squared_error(y, pred) ** .5,
            r2=r2_score(y, pred), uplift_r2=r2_score(true_up, up), direction_accuracy=float(((up > 0) == (true_up > 0)).mean()),
            always_positive_accuracy=float((true_up > 0).mean()),
            total_uplift_error_pct=float((pred.sum() - y.sum()) / y.sum() * 100))
    ctl = test[test.mechanic == "none"]
    yc = ctl.net4.clip(upper=cap)
    naive = (ctl.rolling_mean_12.fillna(ctl.hist_mean_order).fillna(train.net1.mean())
             * ctl.observed_weeks_last_12.fillna(0).clip(lower=1) / 12 * HORIZON)
    base = dict(
        mae=mean_absolute_error(yc, ctl.baseline), rmse=mean_squared_error(yc, ctl.baseline) ** .5,
        r2=r2_score(yc, ctl.baseline), naive_mae=mean_absolute_error(yc, naive),
        placebo_lift_pct=float((yc.sum() / ctl.baseline.sum() - 1) * 100), n=int(len(ctl)))
    return out, base, dict(n_train=int(len(ptr)), n_test=int(len(pte)))


# ------------------------------------------------- decisions (used by the app)
def economics(uplift, cost, margin, credit=1.0):
    """Net impact = margin x incremental list-value shipped - promo cost.

    Net revenue already excludes the benefit, so goods shipped are worth uplift + cost
    at list price. This holds for % discounts and for free goods alike.
    """
    return margin * (credit * uplift + cost) - cost


def segment_table(cyc, by, margin, credit=1.0, min_cycles=20, min_customers=5, draws=1000):
    """Lift, cost, net impact and verdict per segment, with a customer-cluster bootstrap."""
    d = cyc[(cyc.mechanic != "none") & cyc.supported]
    rows = []
    for key, g in d.groupby(by, observed=True):
        key = key if isinstance(key, tuple) else (key,)
        c = g.assign(spike=g.same_week_actual - g.baseline_same_week).groupby("customer")[
            ["uplift", "baseline", "cost", "spike"]].sum().to_numpy()
        rng = np.random.default_rng(SEED)
        weights = rng.multinomial(len(c), np.full(len(c), 1 / len(c)), size=draws)
        b = weights @ c
        lift_b = credit * b[:, 0] / np.maximum(b[:, 1], 1e-9)
        net_b = economics(b[:, 0], b[:, 2], margin, credit)
        u, base, cost, spike = c.sum(axis=0)
        net = economics(u, cost, margin, credit)
        p = float((net_b > 0).mean())
        goods = credit * u + cost
        if len(g) < min_cycles or len(c) < min_customers:
            verdict = "insufficient"
        elif net <= 0:
            verdict = "stop"
        else:
            verdict = "keep" if p >= .9 else "modify"
        rows.append({**dict(zip(by, key)), "cycles": len(g), "customers": len(c), "baseline": base,
                     "uplift": credit * u, "cost": cost,
                     "nir_lo": np.quantile(credit * b[:, 0], .05), "nir_hi": np.quantile(credit * b[:, 0], .95),
                     "spike": credit * spike, "dip": credit * (spike - u),
                     "dip_lo": np.quantile(credit * (b[:, 3] - b[:, 0]), .05),
                     "dip_hi": np.quantile(credit * (b[:, 3] - b[:, 0]), .95),
                     "efficiency": credit * u / cost if cost > 0 else np.nan, "net": net, "lift": credit * u / base,
                     "lift_lo": np.quantile(lift_b, .05), "lift_hi": np.quantile(lift_b, .95),
                     "cost_rate": cost / base, "roi": net / cost if cost > 0 else np.nan,
                     "p_profit": p, "breakeven_margin": cost / goods if goods > 0 else np.nan,
                     "verdict": verdict})
    cols = list(by) + ["cycles", "customers", "baseline", "uplift", "cost", "net", "lift", "lift_lo",
                       "lift_hi", "nir_lo", "nir_hi", "spike", "dip", "dip_lo", "dip_hi", "efficiency", "cost_rate", "roi", "p_profit", "breakeven_margin", "verdict"]
    return pd.DataFrame(rows, columns=cols)


def test1_baseline_table(cyc, margin, credit=1.0, min_cycles=20, min_customers=5):
    """Test 1: compare verdicts under a simple control-mean baseline vs. calibrated Poisson GBM."""
    ctl = cyc[(cyc.mechanic == "none") & (cyc.actual >= 0)]
    if ctl.empty:
        return pd.DataFrame()
    brand_mean = ctl.groupby("brand")["actual"].mean().to_dict()
    global_mean = float(ctl["actual"].mean())
    cb = ctl.groupby(["customer", "brand"])["actual"].agg(s="sum", n="size").reset_index()
    cb["b_prior"] = cb["brand"].map(brand_mean).fillna(global_mean)
    cb["base_naive"] = np.maximum((cb["s"] + SHRINK * cb["b_prior"]) / (cb["n"] + SHRINK), 20.0)

    d = cyc[(cyc.mechanic != "none") & cyc.supported].merge(
        cb[["customer", "brand", "base_naive"]], on=["customer", "brand"], how="left"
    )
    if d.empty:
        return pd.DataFrame()
    d["base_naive"] = d["base_naive"].fillna(d["brand"].map(brand_mean)).fillna(global_mean)
    d_naive = d.assign(baseline=d["base_naive"], uplift=d["actual"] - d["base_naive"])

    seg_a = segment_table(d_naive, ["brand", "channel", "mechanic"], margin, credit,
                          min_cycles=min_cycles, min_customers=min_customers)
    seg_b = segment_table(d, ["brand", "channel", "mechanic"], margin, credit,
                          min_cycles=min_cycles, min_customers=min_customers)
    m = seg_a[["brand", "channel", "mechanic", "cycles", "lift", "net", "verdict"]].merge(
        seg_b[["brand", "channel", "mechanic", "lift", "net", "verdict"]],
        on=["brand", "channel", "mechanic"], suffixes=("_naive", "_gbm"),
    )
    m = m[(m.verdict_naive != "insufficient") & (m.verdict_gbm != "insufficient")].copy()

    def _stab(r):
        if r.verdict_naive == r.verdict_gbm and r.verdict_gbm in ("keep", "stop"):
            return "holds"
        if {r.verdict_naive, r.verdict_gbm} == {"keep", "stop"} or (r.lift_naive * r.lift_gbm < 0):
            return "reverses"
        return "uncertain"

    m["stability"] = m.apply(_stab, axis=1)
    return m.sort_values(["stability", "net_gbm"], ascending=[True, False]).reset_index(drop=True)


def cannibalization(cyc, draws=1000):
    """Change in the customer's other-brand purchases over the cycle, with a 90% interval.

    Reported as a rate and never subtracted from NIR: when several brands are promoted
    together the same other-brand sales appear in several cycles.
    """
    d = cyc[(cyc.mechanic != "none") & cyc.supported].dropna(subset=["other_baseline"])
    c = d.groupby("customer")[["other_actual", "other_baseline"]].sum().to_numpy()
    if len(c) < 5 or c[:, 1].sum() <= 0:
        return None
    b = np.random.default_rng(SEED).multinomial(len(c), np.full(len(c), 1 / len(c)), size=draws) @ c
    r = b[:, 0] / b[:, 1] - 1
    return c[:, 0].sum() / c[:, 1].sum() - 1, np.quantile(r, .05), np.quantile(r, .95)


def repurchase_rate(cyc, promoted):
    """Share of customer-brands whose weeks 2-4 reach at least 90% of expected sales."""
    d = cyc[(cyc.mechanic != "none") == promoted]
    d = d[d.supported].assign(after=lambda x: x.actual - x.same_week_actual,
                              exp=lambda x: x.baseline - x.baseline_same_week)
    g = d.groupby(["customer", "brand"])[["after", "exp"]].sum()
    g = g[g.exp > 0]
    return float((g.after >= .9 * g.exp).mean()) if len(g) >= 10 else np.nan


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
    # Closed-form break-even lift independent of predicted lift: solves margin*(u + c*(1+u)) - c*(1+u) = 0.
    denom = margin - (1 - margin) * c_rate
    be_lift = float((1 - margin) * c_rate / denom) if denom > 1e-9 else np.nan
    return dict(lift=credit * float(uplift.sum() / base.sum()), baseline=float(base.sum()),
                season=float(base.mean() / year_avg) - 1,
                uplift=credit * float(uplift.sum()), cost=float(cost.sum()), net=float(net.sum()),
                roi=float(net.sum() / cost.sum()) if cost.sum() > 0 else np.nan, contexts=len(ctx),
                breakeven_lift=be_lift,
                similar=int(((ref.brand == brand) & ((ref.channel == channel) | (channel == "ALL"))
                             & ((ref.depth - depth).abs() <= .015)).sum()))


# --------------------------------------------------------------------- main
def main():
    ART.mkdir(exist_ok=True)
    s = load_sales()
    df = build_cycles(s)
    levels = {"brand": sorted(df.brand.unique()), "channel": sorted(df.channel.unique()),
              "mechanic": MECHANICS}
    names = list(candidates())

    # 1. Model selection by expanding-window CV, all before the final hold-out.
    folds, bounds = [], [pd.Timestamp(x) for x in CV_STARTS] + [TEST_START]
    for a, b in zip(bounds[:-1], bounds[1:]):
        # Outcomes of fold-test anchors must also close before the hold-out starts.
        end = min(b, TEST_START - pd.Timedelta(weeks=HORIZON))
        folds.append(evaluate(df, levels, a, end, names)[0])
    cv = {n: {k: float(np.mean([f[n][k] for f in folds])) for k in folds[0][n]} for n in names}
    ml_names = [n for n in names if "benchmark" not in n]
    best = min(ml_names, key=lambda n: cv[n]["mae"])

    # 2. One-shot hold-out.
    hold, base, sizes = evaluate(df, levels, TEST_START, pd.Timestamp.max, names)

    # 3. Refit on everything for measurement and simulation.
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

    x, r, w = uplift_xy(promo, levels, cap)
    imp = permutation_importance(model, x, r, sample_weight=w, n_repeats=10, random_state=SEED,
                                 scoring="neg_mean_absolute_error")
    total = np.clip(imp.importances_mean, 0, None)
    importance = {f: float(v) for f, v in sorted(
        zip(UPLIFT_FEATURES, total / max(total.sum(), 1e-12)), key=lambda t: -t[1])}

    # 4. Scored, non-overlapping cycles (additive). Identifiers replaced by a cluster code.
    cyc = full[full.is_cycle].copy()
    cyc["actual"] = cyc.net4.clip(upper=cap)
    cyc["uplift"] = cyc.actual - cyc.baseline
    cyc["cost"] = np.where(cyc.mechanic == "none", 0.0,
                           (cyc.disc1 + cyc.later_disc - cyc.exp_later_disc).clip(lower=0))
    cyc["same_week_actual"] = cyc.net1.clip(upper=df.net1.quantile(WINSOR))
    is_p = cyc.mechanic != "none"
    cyc["pred_lift"] = np.nan
    cyc.loc[is_p, "pred_lift"] = model.predict(encode(cyc[is_p], UPLIFT_FEATURES, levels)) - 1
    keep = ["week_start", "customer", "brand", "channel", "mechanic", "depth", "actual", "baseline",
            "uplift", "cost", "pred_lift", "same_week_actual", "baseline_same_week", "log_baseline",
            "month", "ramadan_days", "event_days", "promo_share_12w", "observed_weeks_last_12", "supported",
            "other_actual", "other_baseline"]
    keep += [c for c in HISTORY if c not in keep]  # lets the simulator re-score the baseline by season
    cyc[keep].to_pickle(ART / "cycles.pkl")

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
        pickle.dump({"model": model, "mu0": mu0, "levels": levels, "features": UPLIFT_FEATURES, "name": best}, f)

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
