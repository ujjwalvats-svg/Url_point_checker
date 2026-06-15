from __future__ import annotations

from urllib.parse import urlsplit

from flask import Flask, abort, redirect, render_template, request, url_for

import db
import jobs
from core import DEFAULT_SOFT_404_KEYWORDS, normalize_base


app = Flask(__name__)
app.config["TEMPLATES_AUTO_RELOAD"] = True


def _is_valid_http_url(url: str) -> bool:
    parts = urlsplit(url)
    return parts.scheme in {"http", "https"} and bool(parts.netloc)


def _parse_url_list(text: str) -> list[str]:
    urls: list[str] = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        urls.append(line)
    return urls


@app.route("/")
def dashboard():
    runs = db.list_runs(limit=100)
    return render_template(
        "dashboard.html.j2",
        runs=runs,
        form={},
        errors=[],
    )


@app.route("/runs", methods=["POST"])
def create_run():
    source_base = (request.form.get("source_base") or "").strip()
    target_base = (request.form.get("target_base") or "").strip()
    url_list_text = request.form.get("urls") or ""

    errors: list[str] = []
    if not _is_valid_http_url(source_base):
        errors.append("Source URL must be a valid http(s) URL.")
    if not _is_valid_http_url(target_base):
        errors.append("Target URL must be a valid http(s) URL.")

    source_urls = _parse_url_list(url_list_text)
    if not source_urls:
        errors.append("Please paste at least one URL in the list.")

    if errors:
        return render_template(
            "dashboard.html.j2",
            runs=db.list_runs(limit=100),
            form={
                "source_base": source_base,
                "target_base": target_base,
                "urls": url_list_text,
            },
            errors=errors,
        ), 400

    source_base = normalize_base(source_base)
    target_base = normalize_base(target_base)

    run_id = db.create_run(source_base=source_base, target_base=target_base)
    jobs.start_run(
        run_id=run_id,
        target_base=target_base,
        source_urls=source_urls,
        workers=10,
        timeout=15,
        keywords=list(DEFAULT_SOFT_404_KEYWORDS),
    )
    return redirect(url_for("view_run", run_id=run_id))


@app.route("/runs/<int:run_id>")
def view_run(run_id: int):
    run = db.get_run(run_id)
    if run is None:
        abort(404)

    results = []
    pass_rate = "0.0"
    mismatched_count = 0
    if run["status"] == "done":
        results = db.get_results(run_id)
        total = run["total"] or 0
        passed = run["passed"] or 0
        if total:
            pass_rate = f"{(passed / total * 100.0):.1f}"
        mismatched_count = sum(
            1 for r in results if not r["source_url"].startswith(run["source_base"])
        )

    return render_template(
        "run.html.j2",
        run=run,
        results=results,
        pass_rate=pass_rate,
        mismatched_count=mismatched_count,
    )


@app.route("/runs/<int:run_id>/delete", methods=["POST"])
def delete_run(run_id: int):
    db.delete_run(run_id)
    return redirect(url_for("dashboard"))


def main() -> None:
    db.init_db()
    app.run(host="0.0.0.0", port=5000, debug=False)


if __name__ == "__main__":
    main()
