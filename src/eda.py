"""Descriptive calculations shared by the app's data exploration tab and notebooks/02_exploratory_analysis.ipynb.

Every function takes the sales lines in artifacts/eda.pkl (or a filtered part of them) and returns
a table or a number. No charts and no Streamlit here, so both places show the same figures.
"""
from pathlib import Path

import numpy as np
import pandas as pd

ART = Path(__file__).resolve().parents[1] / "artifacts"
FULL_YEARS = (2015, 2016, 2017)
LAST_FULL_WEEK = pd.Timestamp("2018-02-19")   # last week not touching incomplete March 2018


def load():
    """Sales lines (complete weeks only), promotion episodes and calendar, as the app shows them."""
    d, episodes, cal = (pd.read_pickle(ART / f"{n}.pkl") for n in ("eda", "episodes", "calendar"))
    return with_promo(d[d.week_start <= LAST_FULL_WEEK]), episodes, cal


def with_promo(d):
    """Adds `promo`: net revenue of the lines sold with any promotion or discount."""
    return d.assign(promo=d.net.where(d.mechanic != "none", 0.0))


def discount_rate(net, discount):
    """Discount as a share of list value."""
    return discount / (net + discount)


# ------------------------------------------------------------------ over time
def event_windows(cal):
    """Event start and end per year, from the supplied calendar (not the historical one)."""
    out = []
    ram = cal[cal.is_ramadan]
    for _, g in ram.groupby(ram.date.dt.year):
        out.append(("ramadan", g.date.min(), g.date.max()))
    for name, key in (("Eid al-Fitr", "fitr"), ("Eid al-Adha", "adha")):
        e = cal[cal.event_names.fillna("").str.contains(name)]
        for _, g in e.groupby(e.date.dt.year):
            out.append((key, g.date.min(), g.date.max()))
            if key == "adha":
                out.append(("pre_adha", g.date.min() - pd.Timedelta(days=21), g.date.min() - pd.Timedelta(days=1)))
    return out


def weekly_revenue(d):
    return d[d.week_start <= LAST_FULL_WEEK].groupby("week_start").net.sum().asfreq("7D", fill_value=0)


def season_index(d):
    """Revenue by calendar month, 100 = average month of the same year. None without a complete year."""
    full = d[d.date.dt.year.isin(FULL_YEARS)]
    m = full.groupby([full.date.dt.month, full.date.dt.year]).net.sum().unstack()
    m = m.loc[:, m.notna().sum() == 12]
    return (m / m.mean()).mean(axis=1) * 100 if m.shape[1] else None


def event_index(w, wins):
    """Average weekly revenue around each event, 100 = median week of the same year."""
    iw = w / w.groupby(w.index.year).transform("median") * 100
    out = {}
    for key in ("ramadan", "fitr", "pre_adha", "adha"):
        hit = np.zeros(len(iw), bool)
        for k, s0, s1 in wins:
            if k == key:
                hit |= (iw.index + pd.Timedelta(days=6) >= s0) & (iw.index <= s1)
        if hit.any():
            out[key] = float(iw[hit].mean())
    return out


# ------------------------------------------------------- customers and channels
def by_customer(d):
    """One row per customer, largest first. `dep` is the share of revenue sold with a promotion."""
    g = d.groupby("customer").agg(net=("net", "sum"), promo=("promo", "sum"), discount=("discount", "sum"),
                                  channel=("channel", "first"), inv=("invoice", "nunique")).sort_values("net", ascending=False)
    g["dep"] = (g.promo / g.net.where(g.net > 0)).clip(0, 1)
    return g


def by_channel(customers):
    return customers.groupby("channel").agg(n=("net", "size"), net=("net", "sum"), promo=("promo", "sum"),
                                            disc=("discount", "sum"), inv=("inv", "sum"))


# --------------------------------------------------------- brands and products
def by_brand(d):
    return d.groupby("brand")[["net", "promo", "discount"]].sum().sort_values("net", ascending=False)


def brand_growth(d):
    """2017 against 2016. Empty if either year is missing."""
    yb = d[d.date.dt.year.isin([2016, 2017])].groupby(["brand", d.date.dt.year]).net.sum().unstack()
    return yb[2017] / yb[2016] - 1 if {2016, 2017} <= set(yb.columns) else pd.Series(dtype=float)


# ---------------------------------------------------------------- promotions
def free_rate(d):
    """Free units as a share of all units delivered."""
    pos = d[d.packs > 0]
    return pos.free.sum() / (pos.packs.sum() + pos.free.sum()) if len(pos) else np.nan


def monthly_promo(d):
    mo = d[d.date < "2018-03-01"]
    return mo.groupby(mo.date.dt.to_period("M").dt.to_timestamp())[["net", "promo", "discount"]].sum()


def discount_by_mechanic(d):
    return d[d.mechanic != "none"].groupby("mechanic").discount.sum().sort_values(ascending=False)


def line_depth(d):
    """Discount rate of each promoted line that has both revenue and a discount."""
    x = d[(d.mechanic != "none") & (d.net > 0) & (d.discount > 0)]
    return discount_rate(x.net, x.discount)


# ------------------------------------------------- what the model must handle
def purchase_weeks(d):
    """One row per customer, brand and week with a purchase; `promoted` if any line had a promotion."""
    keys = ["customer", "brand", "week_start"]
    w = d.assign(promoted=d.mechanic != "none").groupby(keys).agg(
        net=("net", "sum"), promoted=("promoted", "any"), channel=("channel", "first")).reset_index()
    w["gap"] = w.groupby(["customer", "brand"]).week_start.diff().dt.days / 7   # weeks since the last purchase
    return w


def same_customer_ratio(w, min_weeks=8):
    """Promoted against unpromoted purchase weeks of the same customer and brand.

    Only pairs with at least `min_weeks` of each kind, weighted by promoted weeks. Returns (ratio, pairs).
    """
    m = w.groupby(["customer", "brand", "promoted"]).net.agg(["mean", "size"]).unstack()
    m = m[(m["size"].fillna(0) >= min_weeks).all(axis=1)]
    n = m["size"][True]
    return (m["mean"][True] * n).sum() / (m["mean"][False] * n).sum(), len(m)
