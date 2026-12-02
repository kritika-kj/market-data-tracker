from __future__ import annotations

from dataclasses import dataclass

from app.data_quality import QualityFinding, validate_fund_data
from app.market_api import FundData, MarketApiError, fetch_fund
from app.market_db import save_fund
from app.quality_db import finish_ingestion_run, record_quality_findings, start_ingestion_run


class IngestionError(RuntimeError):
    status_code = 502


class DataQualityError(IngestionError):
    status_code = 422


@dataclass(frozen=True)
class IngestionResult:
    fund: FundData
    fund_id: int
    run_id: int
    findings: list[QualityFinding]


def ingest_fund(scheme_code: str) -> IngestionResult:
    run_id = start_ingestion_run(scheme_code)
    try:
        fund = fetch_fund(scheme_code)
    except (MarketApiError, ValueError) as error:
        finding = QualityFinding("api_response_valid", "error", str(error))
        record_quality_findings(run_id, [finding])
        finish_ingestion_run(run_id, "failed", error_message=str(error))
        raise IngestionError(str(error)) from error

    findings = validate_fund_data(fund)
    record_quality_findings(run_id, findings)
    errors = [finding for finding in findings if finding.severity == "error"]
    if errors:
        message = f"{len(errors)} blocking data-quality finding(s)"
        finish_ingestion_run(run_id, "quality_failed", len(fund.nav_records), message)
        raise DataQualityError(message)

    try:
        fund_id = save_fund(fund)
    except Exception as error:
        finding = QualityFinding("database_persistence", "error", str(error))
        record_quality_findings(run_id, [finding])
        finish_ingestion_run(run_id, "failed", len(fund.nav_records), str(error))
        raise

    run_status = "completed_with_warnings" if findings else "succeeded"
    finish_ingestion_run(run_id, run_status, len(fund.nav_records))
    return IngestionResult(fund, fund_id, run_id, findings)