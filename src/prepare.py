"""Build the tables the model needs from the supplied ArteDrink files.

Run:  python src/prepare.py --data PATH_TO_SUPPLIED_FOLDER

The folder is searched for sales_rows.csv and calendar_events.csv (data/csv/ and data/ in the
supplied layout). Output goes to data/prepared/, which is git-ignored and never submitted.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "prepared"
KEY = ["customer_id", "brand"]
RENAME = {
    "TYPE_CANAL": "channel", "NUMERO_FACTURE": "invoice_id", "CodeClient": "customer_id",
    "CODE_PRODUIT": "product_code", "PRODUIT": "produit", "BRAND": "brand", "QTE_PACK": "quantity_packs",
    "QTE_GRATUIT": "free_quantity_source", "REMISE": "discount_mad", "CA_NET": "net_revenue_mad",
    "PROMO_CODE_ARTICLE": "promo_code_article", "b_PROMOTYPE": "b_promotype",
    "PROMO_CODE_MIX_ARTICLE": "promo_code_mix_article", "c_PROMOTYPE": "c_promotype", "FORMAT": "size_cl",
}
INCOMPLETE_FROM = pd.Timestamp("2018-03-01")  # March 2018 is incomplete (brief, section 6.2)


def find(folder: Path, name: str) -> Path:
    hits = sorted(folder.rglob(name))
    if not hits:
        sys.exit(f"{name} not found under {folder}. Pass the supplied data folder with --data.")
    return hits[0]


def monday(d: pd.Series) -> pd.Series:
    return d - pd.to_timedelta(d.dt.weekday, unit="D")


def load_sales(folder: Path) -> pd.DataFrame:
    raw = pd.read_csv(find(folder, "sales_rows.csv"), low_memory=False)
    raw["date"] = pd.to_datetime(dict(year=raw.ANNEE, month=raw.MOIS, day=raw.JOUR))
    s = raw.rename(columns=RENAME)[["date", *RENAME.values()]]
    # Text fields carry padding spaces: trim before any grouping or join.
    for c in s.select_dtypes("object"):
        s[c] = s[c].str.strip().str.replace(r"\s+", " ", regex=True).replace("", np.nan)
    s["week_start"] = monday(s.date)
    return s


def build_calendar(folder: Path, first: pd.Timestamp, last: pd.Timestamp) -> pd.DataFrame:
    ev = pd.read_csv(find(folder, "calendar_events.csv"))
    # Supplied as 2015-03-23. Day-first (23/03/2015) is accepted too, in case the file was re-saved.
    iso = ev["date"].str.match(r"\d{4}-").all()
    ev["date"] = pd.to_datetime(ev["date"], format="ISO8601") if iso else pd.to_datetime(ev["date"], dayfirst=True)
    ev["event"] = ev["event"].str.strip()
    cal = pd.DataFrame({"date": pd.date_range(first, last)})
    cal["week_start"] = monday(cal.date)
    cal["event_names"] = cal.date.map(ev.groupby("date").event.agg(" | ".join))
    cal["is_eid"] = cal.event_names.fillna("").str.contains("Eid al-")
    cal["is_ramadan"] = False
    for a, b in zip(ev.date[ev.event == "Ramadan start"], ev.date[ev.event == "Ramadan end"]):
        cal.loc[cal.date.between(a, b), "is_ramadan"] = True
    return cal


def build_features(s: pd.DataFrame, cal: pd.DataFrame) -> pd.DataFrame:
    """Weekly customer-brand panel from the first observed week, with strictly past history."""
    weeks = pd.date_range(s.week_start.min(), s.week_start.max(), freq="7D")
    obs = s.groupby([*KEY, "week_start"]).net_revenue_mad.sum()
    parts = []
    for (cust, brand), g in obs.groupby(level=[0, 1]):
        x = g.droplevel([0, 1]).reindex(weeks[weeks >= g.index.get_level_values(2).min()])
        f = pd.DataFrame({"week_start": x.index, "customer_id": cust, "brand": brand})
        seen, n = x.notna().to_numpy(), np.arange(len(x))
        past = x.shift().reset_index(drop=True)
        f["weeks_since_first_observed"] = n
        f["weeks_since_last_observed_sale"] = n - pd.Series(np.where(seen, n, np.nan)).ffill().shift()
        for k in (1, 2, 4):
            f[f"lag_{k}"] = x.shift(k).to_numpy()
        for k in (4, 8, 12):
            f[f"rolling_mean_{k}"] = past.rolling(k, min_periods=1).mean()
        for k in (4, 12):
            f[f"observed_weeks_last_{k}"] = past.notna().rolling(k, min_periods=1).sum()
        parts.append(f)
    df = pd.concat(parts, ignore_index=True)
    df["month"], df["iso_week"] = df.week_start.dt.month, df.week_start.dt.isocalendar().week.astype(int)
    per_week = cal.groupby("week_start").agg(
        ramadan_days=("is_ramadan", "sum"), eid_days=("is_eid", "sum"), event_days=("event_names", "count"))
    df = df.merge(per_week, how="left", left_on="week_start", right_index=True)
    end = df.week_start + pd.Timedelta(days=6)
    df["period_within_bounds"] = (df.week_start >= s.date.min().replace(day=1)) & (end < INCOMPLETE_FROM)
    return df


def build_episodes(s: pd.DataFrame) -> pd.DataFrame:
    """Runs of consecutive weeks in which a customer used the same promotion code on a brand."""
    use = pd.concat([
        s[[*KEY, "week_start"]].assign(promo_type=kind, promo_code=s[col])
        for kind, col in (("article", "promo_code_article"), ("basket", "promo_code_mix_article"))])
    ids = [*KEY, "promo_type", "promo_code"]
    use = use.dropna(subset=["promo_code"]).drop_duplicates().sort_values([*ids, "week_start"])
    gap = use.groupby(ids).week_start.diff() != pd.Timedelta(weeks=1)
    use["episode"] = gap.cumsum()
    return use.groupby([*ids, "episode"]).week_start.agg(
        first_active_week="min", episode_span_weeks="size").reset_index().drop(columns="episode")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", type=Path, default=ROOT / "data", help="supplied data folder")
    folder = ap.parse_args().data.expanduser()
    s = load_sales(folder)
    last = s.week_start.max() + pd.Timedelta(days=6)
    cal = build_calendar(folder, s.week_start.min(), last)
    tables = {"fact_sales": s, "mart_model_features": build_features(s, cal),
              "fact_promotion_episodes": build_episodes(s), "dim_date": cal}
    OUT.mkdir(parents=True, exist_ok=True)
    for name, t in tables.items():
        t.to_csv(OUT / f"{name}.csv", index=False)
        print(f"{name:26s}{len(t):>8,} rows")
    print(f"Net revenue {s.net_revenue_mad.sum():,.0f} MAD, {s.customer_id.nunique()} customers, "
          f"{s.brand.nunique()} brands, {s.date.min().date()} to {s.date.max().date()}")


if __name__ == "__main__":
    main()
