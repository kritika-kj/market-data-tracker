from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Literal

from app.market_api import FundData


@dataclass(frozen=True)
class QualityFinding:
    check_name: str
    severity: Literal["error", "warning"]
    message: str
    nav_date: date | None = None


def classify_nav_change(change_percent: Decimal) -> Literal["green", "amber", "red"]:
    absolute_change = abs(change_percent)
    if absolute_change < Decimal("5"):
        return "green"
    if absolute_change < Decimal("10"):
        return "amber"
    return "red"


def validate_fund_data(fund: FundData) -> list[QualityFinding]:
    findings: list[QualityFinding] = []
    previous_record: tuple[date, Decimal] | None = None

    for record in sorted(fund.nav_records, key=lambda item: item.nav_date):
        nav_date = record.nav_date
        try:
            nav = Decimal(str(record.nav))
        except (InvalidOperation, TypeError, ValueError):
            findings.append(QualityFinding(
                "nav_value", "error", f"NAV value {record.nav!r} is not numeric", nav_date
            ))
            previous_record = None
            continue

        if not nav.is_finite() or nav < 0:
            findings.append(QualityFinding(
                "nav_value", "error", f"NAV value {nav} is invalid; it must be numeric and non-negative", nav_date
            ))
            previous_record = None
        elif nav == 0:
            findings.append(QualityFinding(
                "nav_closed", "warning", "NAV is zero; the fund is considered closed", nav_date
            ))
            previous_record = None
        else:
            if previous_record is not None:
                previous_date, previous_nav = previous_record
                change_percent = abs((nav - previous_nav) / previous_nav) * Decimal("100")
                level = classify_nav_change(change_percent)
                if level != "green":
                    findings.append(QualityFinding(
                        f"nav_change_{level}",
                        "warning",
                        f"NAV changed {change_percent:.2f}% between {previous_date} and {nav_date} ({level})",
                        nav_date,
                    ))
            previous_record = (nav_date, nav)

    return findings