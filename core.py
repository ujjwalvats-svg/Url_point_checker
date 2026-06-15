from __future__ import annotations

import csv
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit, urlunsplit

import requests
from bs4 import BeautifulSoup


DEFAULT_SOFT_404_KEYWORDS = [
    "page not found",
    "not found",
    "404",
    "does not exist",
    "sorry, this page",
]

USER_AGENT = "UrlEndpointChecker/1.0 (+https://example.local)"


@dataclass
class CheckResult:
    source_url: str
    target_url: str
    final_url: str
    status_code: int | None
    result: Literal["PASS", "FAIL"]
    reason: str
    elapsed_ms: int


def parse_input(path: Path) -> list[str]:
    suffix = path.suffix.lower()
    if suffix == ".csv":
        return _parse_csv(path)
    return _parse_txt(path)


def _parse_txt(path: Path) -> list[str]:
    urls: list[str] = []
    with path.open("r", encoding="utf-8") as fh:
        for raw in fh:
            line = raw.strip()
            if not line or line.startswith("#"):
                continue
            urls.append(line)
    return urls


def _parse_csv(path: Path) -> list[str]:
    urls: list[str] = []
    with path.open("r", encoding="utf-8", newline="") as fh:
        reader = csv.DictReader(fh)
        if reader.fieldnames is None:
            return urls
        url_field = next(
            (f for f in reader.fieldnames if f and f.strip().lower() == "url"),
            None,
        )
        if url_field is None:
            raise ValueError(
                f"CSV {path} has no 'url' column. Found columns: {reader.fieldnames}"
            )
        for row in reader:
            value = (row.get(url_field) or "").strip()
            if value and not value.startswith("#"):
                urls.append(value)
    return urls


def normalize_base(target_base: str) -> str:
    return target_base.rstrip("/")


def map_to_target(source_url: str, target_base: str) -> str:
    src = urlsplit(source_url)
    if not src.scheme or not src.netloc:
        raise ValueError(f"Invalid source URL: {source_url!r}")
    base = urlsplit(normalize_base(target_base))
    if not base.scheme or not base.netloc:
        raise ValueError(f"Invalid target base URL: {target_base!r}")
    return urlunsplit((base.scheme, base.netloc, src.path, src.query, src.fragment))


def _soft_404_match(html: str, keywords: list[str]) -> tuple[str, str] | None:
    try:
        soup = BeautifulSoup(html, "html.parser")
    except Exception:
        return None

    fields: list[tuple[str, str]] = []
    if soup.title and soup.title.string:
        fields.append(("title", soup.title.string.strip().lower()))
    h1 = soup.find("h1")
    if h1:
        fields.append(("h1", h1.get_text(" ", strip=True).lower()))

    for field_name, text in fields:
        for kw in keywords:
            if kw and kw in text:
                return field_name, kw
    return None


def check_url(
    source_url: str,
    target_base: str,
    session: requests.Session,
    keywords: list[str],
    timeout: int,
) -> CheckResult:
    try:
        target_url = map_to_target(source_url, target_base)
    except ValueError as exc:
        return CheckResult(
            source_url=source_url,
            target_url="",
            final_url="",
            status_code=None,
            result="FAIL",
            reason=f"Invalid source URL: {exc}",
            elapsed_ms=0,
        )

    started = time.monotonic()
    try:
        resp = session.get(
            target_url,
            timeout=timeout,
            allow_redirects=True,
            headers={"User-Agent": USER_AGENT},
        )
    except requests.exceptions.Timeout:
        return CheckResult(
            source_url=source_url,
            target_url=target_url,
            final_url=target_url,
            status_code=None,
            result="FAIL",
            reason=f"Timeout after {timeout}s",
            elapsed_ms=int((time.monotonic() - started) * 1000),
        )
    except requests.exceptions.ConnectionError as exc:
        return CheckResult(
            source_url=source_url,
            target_url=target_url,
            final_url=target_url,
            status_code=None,
            result="FAIL",
            reason=f"ConnectionError: {exc.__class__.__name__}",
            elapsed_ms=int((time.monotonic() - started) * 1000),
        )
    except requests.exceptions.RequestException as exc:
        return CheckResult(
            source_url=source_url,
            target_url=target_url,
            final_url=target_url,
            status_code=None,
            result="FAIL",
            reason=f"RequestError: {exc.__class__.__name__}",
            elapsed_ms=int((time.monotonic() - started) * 1000),
        )

    elapsed_ms = int((time.monotonic() - started) * 1000)
    final_url = resp.url

    if resp.status_code != 200:
        return CheckResult(
            source_url=source_url,
            target_url=target_url,
            final_url=final_url,
            status_code=resp.status_code,
            result="FAIL",
            reason=f"HTTP {resp.status_code}",
            elapsed_ms=elapsed_ms,
        )

    content_type = resp.headers.get("Content-Type", "").lower()
    if "html" in content_type:
        match = _soft_404_match(resp.text, keywords)
        if match is not None:
            field, kw = match
            return CheckResult(
                source_url=source_url,
                target_url=target_url,
                final_url=final_url,
                status_code=200,
                result="FAIL",
                reason=f"Soft-404: {field} matched '{kw}'",
                elapsed_ms=elapsed_ms,
            )

    return CheckResult(
        source_url=source_url,
        target_url=target_url,
        final_url=final_url,
        status_code=200,
        result="PASS",
        reason="OK",
        elapsed_ms=elapsed_ms,
    )


def run_checks(
    source_urls: list[str],
    target_base: str,
    workers: int,
    timeout: int,
    keywords: list[str],
    progress: bool = True,
) -> list[CheckResult]:
    session = requests.Session()
    adapter = requests.adapters.HTTPAdapter(
        pool_connections=workers,
        pool_maxsize=workers,
    )
    session.mount("http://", adapter)
    session.mount("https://", adapter)

    results: list[CheckResult | None] = [None] * len(source_urls)
    total = len(source_urls)
    done = 0

    with ThreadPoolExecutor(max_workers=workers) as executor:
        futures = {
            executor.submit(
                check_url, url, target_base, session, keywords, timeout
            ): idx
            for idx, url in enumerate(source_urls)
        }
        for future in futures:
            pass
        from concurrent.futures import as_completed

        for future in as_completed(futures):
            idx = futures[future]
            result = future.result()
            results[idx] = result
            done += 1
            if progress:
                marker = "PASS" if result.result == "PASS" else "FAIL"
                print(
                    f"[{done}/{total}] {marker}  {result.target_url}"
                    f"  ({result.reason})"
                )

    return [r for r in results if r is not None]
