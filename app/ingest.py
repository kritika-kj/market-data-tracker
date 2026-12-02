from __future__ import annotations

import argparse

from app.ingestion_service import IngestionError, ingest_fund
from app.market_db import get_recent_nav, one_year_min_max_nav


def main() -> None:
    parser = argparse.ArgumentParser(description="Fetch and store mutual fund NAV history")
    parser.add_argument("scheme_code", nargs="?", default="119551")
    args = parser.parse_args()

    try:
        result = ingest_fund(args.scheme_code)
    except IngestionError as error:
        raise SystemExit(f"Ingestion failed: {error}") from error

    fund = result.fund
    warnings = [finding for finding in result.findings if finding.severity == "warning"]
    fund_id = result.fund_id
    recent_nav = get_recent_nav(fund_id)

    print(f"Fund: {fund.scheme_name}")
    print(f"Scheme code: {fund.scheme_code}")
    print(f"Stored NAV records: {len(fund.nav_records)}")
    run_status = "completed_with_warnings" if warnings else "succeeded"
    print(f"Ingestion run: {result.run_id} ({run_status})")
    for finding in warnings:
        print(f"WARNING: {finding.check_name}: {finding.message}")
    print("Recent NAV:")
    for nav_date, nav in recent_nav:
        print(f"  {nav_date}: {nav}")

    one_year_low_high = one_year_min_max_nav(fund_id, end_date='2025-10-31')
    print("\nOne-year low and high NAVs:")
    for max_nav, min_nav, fund_id in one_year_low_high:
        print(f"  Fund {fund_id}: low={min_nav:.6f}, high={max_nav:.6f}")


if __name__ == "__main__":
    main()