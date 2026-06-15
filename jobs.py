from __future__ import annotations

import threading
import traceback

import db
from core import run_checks


def start_run(
    run_id: int,
    target_base: str,
    source_urls: list[str],
    workers: int,
    timeout: int,
    keywords: list[str],
) -> None:
    thread = threading.Thread(
        target=_run_job,
        args=(run_id, target_base, source_urls, workers, timeout, keywords),
        daemon=True,
    )
    thread.start()


def _run_job(
    run_id: int,
    target_base: str,
    source_urls: list[str],
    workers: int,
    timeout: int,
    keywords: list[str],
) -> None:
    try:
        db.mark_running(run_id)
        results = run_checks(
            source_urls=source_urls,
            target_base=target_base,
            workers=max(1, workers),
            timeout=timeout,
            keywords=keywords,
            progress=False,
        )
        db.save_results(run_id, results)
        total = len(results)
        passed = sum(1 for r in results if r.result == "PASS")
        failed = total - passed
        db.mark_done(run_id, total, passed, failed)
    except Exception:
        db.mark_error(run_id, traceback.format_exc(limit=3))
