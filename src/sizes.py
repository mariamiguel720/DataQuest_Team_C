"""The same model by bottle size, for the simulator.

Each brand and size ("SLV|50") is treated as a product of its own. "Other brands" then also covers the
customer's other sizes of that brand, so switching size is not counted as a gain.

Run:  python src/sizes.py      (after src/prepare.py; writes artifacts/sizes.pkl)
"""
from __future__ import annotations

import pickle
import sys
from pathlib import Path

import pandas as pd

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src import model as m  # noqa: E402
from src.prepare import build_features  # noqa: E402

MIN_CUSTOMERS = 10  # customers with enough unpromoted purchases for a size to be modelled


def size_name(code: str) -> str:
    """"SLV|150" -> "1.5 L", "SLV|33" -> "33 cl"."""
    cl = int(code.split("|")[1])
    return f"{cl / 100:g} L" if cl >= 100 else f"{cl} cl"


def main():
    s = m.load_sales()
    s["brand"] = s.brand + "|" + s.size_cl.astype(int).astype(str)
    cal = pd.read_csv(m.GOLD / "dim_date.csv", parse_dates=["date", "week_start"])
    df = m.build_cycles(s, build_features(s, cal))
    ctl = df[df.mechanic == "none"].groupby(["brand", "customer"]).size() >= m.MIN_CONTROLS
    known = ctl.groupby("brand").sum()
    known = known[known >= MIN_CUSTOMERS].index
    covered = float(s.loc[s.brand.isin(known), "net_revenue_mad"].sum() / s.net_revenue_mad.sum())
    df = df[df.brand.isin(known)].reset_index(drop=True)
    levels = {"brand": sorted(known), "channel": sorted(df.channel.unique()), "mechanic": m.MECHANICS}
    names = list(m.candidates())
    best, _ = m.select_model(df, levels, names)
    hold, base, _ = m.evaluate(df, levels, m.TEST_START, pd.Timestamp.max, names)
    cyc, bundle, _, _ = m.measure(df, levels, best)
    quality = {"baseline_bias_pct": base["bias_pct"], "total_error_pct": hold[best]["total_uplift_error_pct"],
               "revenue_covered": covered}
    with open(m.ART / "sizes.pkl", "wb") as f:
        pickle.dump({"bundle": bundle, "cycles": cyc, "quality": quality}, f)
    print(f"{len(known)} sizes, {covered:.0%} of revenue, {best}. Hold-out: normal sales {base['bias_pct']:+.1f}%, "
          f"promoted sales {hold[best]['total_uplift_error_pct']:+.1f}%")


if __name__ == "__main__":
    main()
