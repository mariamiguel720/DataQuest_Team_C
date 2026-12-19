"""Check the prepared tables against the supplied files and the invoice system.

Run:  python src/audit.py --data PATH_TO_SUPPLIED_FOLDER      (after src/prepare.py)

Stops with an error if the preparation lost or changed a sale. Writes artifacts/audit.json, which the app shows.
Only counts and shares are written: no customer, no revenue total.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.prepare import KEY, OUT, find, monday  # noqa: E402


def text(s: pd.Series) -> pd.Series:
    return s.astype(str).str.strip()


def run(folder: Path) -> dict:
    raw = pd.read_csv(find(folder, "sales_rows.csv"), low_memory=False)
    head = pd.read_csv(find(folder, "invoice_head.csv"), low_memory=False)
    lines = pd.read_csv(find(folder, "invoice_lines.csv"), low_memory=False)
    sales = pd.read_csv(OUT / "fact_sales.csv", low_memory=False, parse_dates=["week_start"])
    panel = pd.read_csv(OUT / "mart_model_features.csv", usecols=[*KEY, "week_start"], parse_dates=["week_start"])
    for df, cols in ((raw, ["NUMERO_FACTURE", "CODE_PRODUIT", "BRAND"]), (head, ["SINVOICE_CODE", "Code client"]),
                     (lines, ["SINVOICE_CODE", "PRODUCT_CODE"])):
        for c in cols:
            df[c] = text(df[c])

    # 1. The preparation must keep every sale. Returns stay negative, as recorded.
    checks = {"Every sales row is kept": len(raw) == len(sales)}
    for a, b, label in (("CA_NET", "net_revenue_mad", "Net revenue"), ("REMISE", "discount_mad", "Discounts"),
                        ("QTE_PACK", "quantity_packs", "Packs"), ("QTE_GRATUIT", "free_quantity_source", "Free units")):
        checks[f"{label} unchanged"] = bool(np.isclose(raw[a].sum(), sales[b].sum(), atol=.01, rtol=0))
    checks["One row per customer, brand and week"] = not panel.duplicated().any()
    checks["Every sale has an invoice"] = bool(raw.NUMERO_FACTURE.isin(head.SINVOICE_CODE).all())

    # 2. Invoices that never reached the sales file.
    missing = head[~head.SINVOICE_CODE.isin(raw.NUMERO_FACTURE)].copy()
    missing["week_start"] = monday(pd.to_datetime(missing.THEDATE)).dt.normalize()

    # 3. Weeks without a sale count as zero in the model. Is there an invoice that says otherwise?
    brand = raw.drop_duplicates("CODE_PRODUIT").set_index("CODE_PRODUIT").BRAND
    hidden = lines.merge(missing[["SINVOICE_CODE", "Code client", "week_start"]], on="SINVOICE_CODE")
    hidden = hidden.assign(customer_id=hidden["Code client"], brand=hidden.PRODUCT_CODE.map(brand))
    hidden = hidden[[*KEY, "week_start"]].dropna().drop_duplicates()
    seen = sales[[*KEY, "week_start"]].drop_duplicates()
    empty = panel.merge(seen, how="left", on=[*KEY, "week_start"], indicator=True)
    empty = empty[empty._merge == "left_only"].drop(columns="_merge")
    other = empty.merge(seen[["customer_id", "week_start"]].drop_duplicates(), on=["customer_id", "week_start"])

    return {
        "checks": checks,
        "sales_rows": len(raw), "return_rows": int((raw.CA_NET < 0).sum()),
        "invoices": len(head), "invoices_missing": len(missing),
        "invoices_missing_value_share": float(missing.AMOUNT.sum() / head.AMOUNT.sum()),
        "empty_week_share": len(empty) / len(panel),
        "empty_weeks_with_hidden_invoice": len(empty.merge(hidden, on=[*KEY, "week_start"])) / len(empty),
        "empty_weeks_bought_other_brand": len(other) / len(empty),
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", type=Path, default=ROOT / "data", help="supplied data folder")
    out = run(ap.parse_args().data.expanduser())
    (ROOT / "artifacts").mkdir(exist_ok=True)
    (ROOT / "artifacts" / "audit.json").write_text(json.dumps(out, indent=2))
    print(json.dumps(out, indent=1))
    failed = [k for k, ok in out["checks"].items() if not ok]
    if failed:
        sys.exit("Failed checks: " + "; ".join(failed))


if __name__ == "__main__":
    main()
