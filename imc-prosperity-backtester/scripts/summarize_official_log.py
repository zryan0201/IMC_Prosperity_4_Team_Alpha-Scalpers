from __future__ import annotations

import argparse
import json
from collections import OrderedDict
from pathlib import Path


def summarize_log(path: Path) -> None:
    payload = json.loads(path.read_text(encoding="utf-8"))
    activities_log = payload.get("activitiesLog", "")
    submission_id = payload.get("submissionId", "unknown")

    lines = [line for line in activities_log.splitlines() if line.strip()]
    if len(lines) <= 1:
        print(f"{path}: no activities log rows found")
        return

    rows = [line.split(";") for line in lines[1:]]
    last_timestamp = max(int(row[1]) for row in rows)

    final_rows = [row for row in rows if int(row[1]) == last_timestamp]
    pnl_by_product: OrderedDict[str, float] = OrderedDict()
    total = 0.0
    for row in final_rows:
        product = row[2]
        pnl = float(row[-1])
        pnl_by_product[product] = pnl
        total += pnl

    print(f"File: {path}")
    print(f"Submission ID: {submission_id}")
    print(f"Final timestamp: {last_timestamp}")
    for product, pnl in pnl_by_product.items():
        print(f"  {product}: {pnl:,.0f}")
    print(f"  Total: {total:,.0f}")
    print()


def main() -> None:
    parser = argparse.ArgumentParser(description="Summarize official-style Prosperity submission log JSON files.")
    parser.add_argument("files", nargs="+", help="One or more log files to summarize")
    args = parser.parse_args()

    for raw_path in args.files:
        path = Path(raw_path).expanduser().resolve()
        if not path.is_file():
            raise SystemExit(f"Not a file: {path}")
        summarize_log(path)


if __name__ == "__main__":
    main()
