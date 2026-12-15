"""Clean a live-stream orders file, then report sales per 10-minute block and top products.

Every input row ends in exactly one outcome, and the script stops if any total fails to reconcile.
Run:  python src/analyze.py
"""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

TZ = "America/New_York"
STREAM_START = pd.Timestamp("2026-11-14 19:00", tz=TZ)
BLOCK = pd.Timedelta(minutes=10)
N_BLOCKS = 18  # 3 hours
ROOT = Path(__file__).resolve().parents[1]

OUTCOMES = {
    "counted": "Completed order, counted as a sale",
    "cancelled": "Cancelled, not a sale",
    "refunded": "Refunded, not a sale",
    "test_order": "Test order, not a real sale",
    "duplicate": "Repeat of an order ID already seen",
    "blank_quantity": "Quantity missing, amount unknown",
}


def parse_ts(value: str) -> pd.Timestamp:
    """ISO stamps carry an offset; the odd '11/14/2026 08:47 PM' row has none, so it is read as New York time."""
    t = pd.Timestamp(value)
    return t.tz_localize(TZ) if t.tzinfo is None else t.tz_convert(TZ)


def clean(raw: pd.DataFrame) -> pd.DataFrame:
    df = raw.copy()
    df["status"] = df["status"].str.strip().str.lower()
    df["unit_price"] = pd.to_numeric(df["unit_price"].astype(str).str.replace("$", "", regex=False).str.strip())
    df["ts"] = df["timestamp"].map(parse_ts)

    outcome = df["status"].where(df["status"].isin(["cancelled", "refunded"]), "counted")
    outcome[df["qty"].isna()] = "blank_quantity"
    outcome[df["order_id"].duplicated()] = "duplicate"
    outcome[df["product_name"].str.contains("TEST ORDER", case=False)] = "test_order"
    df["outcome"] = outcome

    df["gross"] = df["qty"] * df["unit_price"]
    df["net"] = df["gross"] - df["discount"]
    return df


def analyze(raw: pd.DataFrame) -> dict:
    df = clean(raw)
    sales = df[df["outcome"] == "counted"].copy()

    sales["block"] = ((sales["ts"] - STREAM_START) // BLOCK).astype(int)
    assert sales["block"].between(0, N_BLOCKS - 1).all(), "a counted order falls outside 7:00 to 10:00 PM"
    assert (sales["net"] >= 0).all(), "negative net amount"

    blocks = sales.groupby("block").agg(orders=("order_id", "count"), units=("qty", "sum"), gross=("gross", "sum"), net=("net", "sum"))
    blocks = blocks.reindex(range(N_BLOCKS), fill_value=0)
    blocks["start"] = [(STREAM_START + i * BLOCK).strftime("%-I:%M") for i in range(N_BLOCKS)]
    prods = sales.groupby("product_name").agg(orders=("order_id", "count"), units=("qty", "sum"), gross=("gross", "sum"), net=("net", "sum"))
    prods = prods.sort_values("net", ascending=False)

    # Reconciliation: stop loudly if anything does not add up.
    counts = df["outcome"].value_counts()
    checks = {
        "Every input row has exactly one outcome": int(counts.sum()) == len(raw),
        "Block orders add up to counted orders": int(blocks["orders"].sum()) == len(sales),
        "Product orders add up to counted orders": int(prods["orders"].sum()) == len(sales),
        "Block net sales add up to total net sales": abs(blocks["net"].sum() - sales["net"].sum()) < 0.005,
        "Product net sales add up to total net sales": abs(prods["net"].sum() - sales["net"].sum()) < 0.005,
        "Block gross sales add up to total gross sales": abs(blocks["gross"].sum() - sales["gross"].sum()) < 0.005,
    }
    failed = [k for k, ok in checks.items() if not ok]
    if failed:
        raise AssertionError(f"Reconciliation failed: {failed}")

    return {
        "rows_in": len(raw),
        "outcomes": [{"key": k, "label": OUTCOMES[k], "rows": int(counts.get(k, 0))} for k in OUTCOMES],
        "totals": {"orders": len(sales), "units": int(sales["qty"].sum()), "gross": round(sales["gross"].sum(), 2), "net": round(sales["net"].sum(), 2)},
        "blocks": [{"start": r.start, "orders": int(r.orders), "units": int(r.units), "gross": round(r.gross, 2), "net": round(r.net, 2)} for r in blocks.itertuples()],
        "products": [{"name": n, "orders": int(r.orders), "units": int(r.units), "gross": round(r.gross, 2), "net": round(r.net, 2)} for n, r in prods.iterrows()],
        "checks": [{"name": k, "ok": bool(v)} for k, v in checks.items()],
    }


def main() -> None:
    result = analyze(pd.read_csv(ROOT / "data" / "orders.csv"))
    out = ROOT / "output"
    out.mkdir(exist_ok=True)
    (out / "results.json").write_text(json.dumps(result, indent=1))
    pd.DataFrame(result["blocks"]).to_csv(out / "sales_by_10_minutes.csv", index=False)
    pd.DataFrame(result["products"]).to_csv(out / "products.csv", index=False)
    page = (ROOT / "dashboard" / "template.html").read_text().replace("__DATA__", json.dumps(result))
    (ROOT / "docs").mkdir(exist_ok=True)
    (ROOT / "docs" / "index.html").write_text(page)
    t = result["totals"]
    print(f"Net sales ${t['net']:,.2f} from {t['orders']:,} orders. All {len(result['checks'])} checks passed.")
    for p in result["products"][:3]:
        print(f"  {p['name']}: ${p['net']:,.2f}")


if __name__ == "__main__":
    main()
