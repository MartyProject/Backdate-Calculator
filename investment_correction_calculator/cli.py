
# cli.py
# Command-line interface for batch calculations (optional helper).

import argparse, json, sys, csv
from decimal import Decimal
from engine import normalize_table, propose_corrections, compute_pnl, summarize_by_instrument

def read_csv(path):
    rows = []
    with open(path, newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            rows.append(row)
    return rows

def main():
    parser = argparse.ArgumentParser(description="Investment Transaction Correction Calculator (CLI)")
    parser.add_argument("--happened", required=True, help="CSV with columns: Bought/Sold,Instrument Name,Date,Units,Price,Value")
    parser.add_argument("--should", required=True, help="CSV with columns: Bought/Sold,Instrument Name,Date,Units,Price,Value")
    parser.add_argument("--corrections", required=False, help="CSV with columns: Bought/Sold,Instrument Name,Date,Units,Price,Value")
    args = parser.parse_args()

    happened = normalize_table(read_csv(args.happened))
    should = normalize_table(read_csv(args.should))
    corrections = normalize_table(read_csv(args.corrections)) if args.corrections else []

    if not corrections:
        corrections = propose_corrections(happened, should)

    pnl = compute_pnl(happened, should, corrections)
    summary = summarize_by_instrument(happened, should, corrections)

    print("=== Cash Flow & P/L ===")
    for k, v in pnl.items():
        print(f"{k}: {v}")

    print("\n=== By-instrument summary ===")
    if summary:
        keys = list(summary[0].keys())
        print(",".join(keys))
        for row in summary:
            print(",".join(str(row[k]) for k in keys))
    else:
        print("No instruments")

if __name__ == "__main__":
    main()
