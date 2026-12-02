from __future__ import annotations

from app.data_quality import QualityFinding
from app.db import get_connection


def start_ingestion_run(scheme_code: str) -> int:
    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                "INSERT INTO finance.ingestion_runs (scheme_code, status) VALUES (%s, 'running') RETURNING id",
                (scheme_code,),
            )
            return cursor.fetchone()[0]


def record_quality_findings(run_id: int, findings: list[QualityFinding]) -> None:
    if not findings:
        return
    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.executemany(
                """
                INSERT INTO finance.data_quality_exceptions
                    (run_id, check_name, severity, message, nav_date)
                VALUES (%s, %s, %s, %s, %s)
                """,
                [
                    (run_id, item.check_name, item.severity, item.message, item.nav_date)
                    for item in findings
                ],
            )


def finish_ingestion_run(
    run_id: int,
    status: str,
    records_received: int = 0,
    error_message: str | None = None,
) -> None:
    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                UPDATE finance.ingestion_runs
                SET status = %s, records_received = %s, error_message = %s,
                    completed_at = CURRENT_TIMESTAMP
                WHERE id = %s
                """,
                (status, records_received, error_message, run_id),
            )


def list_open_quality_exceptions(limit: int = 100) -> list[tuple[object, ...]]:
    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT e.id, r.scheme_code, e.check_name, e.severity, e.message,
                       e.nav_date, e.created_at
                FROM finance.data_quality_exceptions e
                JOIN finance.ingestion_runs r ON r.id = e.run_id
                WHERE e.status = 'open'
                ORDER BY CASE e.severity WHEN 'error' THEN 0 ELSE 1 END, e.created_at DESC
                LIMIT %s
                """,
                (limit,),
            )
            return cursor.fetchall()


def resolve_quality_exception(exception_id: int, admin_id: int, resolution_note: str) -> bool:
    with get_connection() as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                UPDATE finance.data_quality_exceptions
                SET status = 'resolved', resolution_note = %s,
                    resolved_at = CURRENT_TIMESTAMP, resolved_by = %s
                WHERE id = %s AND status = 'open'
                RETURNING id
                """,
                (resolution_note, admin_id, exception_id),
            )
            return cursor.fetchone() is not None