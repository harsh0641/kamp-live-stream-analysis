import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from analyze import analyze, clean, parse_ts  # noqa: E402

COLS = ["order_id", "timestamp", "buyer_id", "product_id", "product_name", "qty", "unit_price", "discount", "status"]


def frame(*rows):
    return pd.DataFrame(rows, columns=COLS)


def row(oid="K1", ts="2026-11-14T19:05:00-05:00", name="Pen", qty=1, price="10.00", disc=0.0, status="completed"):
    return (oid, ts, "B1", "P1", name, qty, price, disc, status)


def outcome(*rows):
    return clean(frame(*rows))["outcome"].tolist()


def test_test_order_is_excluded():
    assert outcome(row(name="TEST ORDER do not ship")) == ["test_order"]


def test_duplicate_order_id_counted_once():
    assert outcome(row(), row()) == ["counted", "duplicate"]


def test_cancelled_and_refunded_are_not_sales():
    assert outcome(row(status="cancelled"), row("K2", status="refunded")) == ["cancelled", "refunded"]


def test_messy_status_and_price_are_repaired():
    df = clean(frame(row(price="$6.00", status=" Completed ")))
    assert df["outcome"].tolist() == ["counted"] and df["unit_price"].iloc[0] == 6.0


def test_blank_quantity_is_excluded():
    assert outcome(row(qty=None)) == ["blank_quantity"]


def test_twelve_hour_timestamp_is_read_as_new_york_time():
    assert parse_ts("11/14/2026 08:47 PM") == parse_ts("2026-11-14T20:47:00-05:00")


def test_net_is_quantity_times_price_minus_discount():
    df = clean(frame(row(qty=3, price="10.00", disc=2.5)))
    assert df["net"].iloc[0] == 27.5


def test_blocks_are_ten_minutes_and_reconcile():
    raw = frame(
        row("K1", "2026-11-14T19:00:00-05:00"),
        row("K2", "2026-11-14T19:09:59-05:00"),
        row("K3", "2026-11-14T19:10:00-05:00", qty=2),
    )
    r = analyze(raw)
    assert [b["orders"] for b in r["blocks"][:2]] == [2, 1]
    assert r["totals"]["net"] == 40.0 and all(c["ok"] for c in r["checks"])
