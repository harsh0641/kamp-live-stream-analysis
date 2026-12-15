# Live stream sales analysis

Cleans an order log from a three-hour live shopping stream and answers two questions: how much sold in each 10-minute block, and which three products earned the most.

**[Open the report](docs/index.html)** (a single static page, no server needed)

## Results

- **Net sales:** $42,124.45 after discounts, from 1,800 completed orders ($43,017.00 before discounts).
- **Best 10 minutes:** 8:30–8:40 PM, $3,213.55 from 151 orders.
- **Weakest block after the peak:** 9:20–9:30 PM, $1,486.60. The data cannot explain why, so treat it as a hypothesis to test.

| Rank | Product | Units | Sales after discount | Share |
|---|---|---|---|---|
| 1 | Watercolor Pan Kit | 440 | $12,142.20 | 28.8% |
| 2 | Glitter Gel Pen Set (24 ct) | 533 | $6,299.40 | 15.0% |
| 3 | Mini Easel Bundle | 187 | $6,286.60 | 14.9% |

Second and third place are $12.80 apart, so their order is close. Full block-by-block figures are in [`output/sales_by_10_minutes.csv`](output/sales_by_10_minutes.csv).

## What happened to every row

The file has 2,002 rows. Each one ends in exactly one outcome, and only completed orders count as sales.

| Outcome | Rows |
|---|---|
| Completed order, counted as a sale | 1,800 |
| Cancelled, not a sale | 111 |
| Refunded, not a sale | 88 |
| Test order, not a real sale | 1 |
| Repeat of an order ID already seen | 1 |
| Quantity missing, amount unknown | 1 |

## Method

1. **Clean.** Trim and lowercase statuses, remove the `$` from one price, and read one 12-hour timestamp (`11/14/2026 08:47 PM`, no time zone) as New York time, which matches its neighbouring rows.
2. **Classify.** Assign each row one outcome: test order, repeated order ID, missing quantity, cancelled, refunded, or counted.
3. **Calculate.** Sales = quantity × unit price − discount. Group counted orders into 10-minute blocks from 7:00 PM and rank products by sales.
4. **Reconcile.** The script stops if any total fails to match (every row has one outcome, block totals equal product totals, order counts agree).

### Assumptions

- `discount` is dollars taken off an order. This is inferred from values such as 0.60 on a $6.00 item, not stated in the file. The report shows sales both before and after discount, and the top three products are the same under either reading.
- Cancelled and refunded orders are not sales.
- The stream runs 7:00 to 10:00 PM Eastern, and every counted order falls inside it.

## Run it

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python src/analyze.py      # rebuilds output/ and docs/index.html
pytest                     # 8 tests for the cleaning rules and reconciliation
```

## Structure

```
data/orders.csv            input file
src/analyze.py             cleaning, calculations, reconciliation checks
tests/test_analyze.py      tests for each cleaning rule
dashboard/template.html    report template
docs/index.html            generated report
output/                    results.json and CSV tables
```

## Limitations

Revenue per block shows when people bought, not why. One sample stream cannot show a pattern across streams, so any change suggested by the data should be tested on later streams.

## License

MIT
