from __future__ import annotations

from datetime import datetime
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape

from core import CheckResult


def render_report(
    results: list[CheckResult],
    target_base: str,
    output_path: Path,
    input_path: Path,
) -> None:
    templates_dir = Path(__file__).parent / "templates"
    env = Environment(
        loader=FileSystemLoader(str(templates_dir)),
        autoescape=select_autoescape(["html", "j2"]),
    )
    template = env.get_template("report.html.j2")

    total = len(results)
    passed = sum(1 for r in results if r.result == "PASS")
    failed = total - passed
    pass_rate = (passed / total * 100.0) if total else 0.0

    sorted_results = sorted(results, key=lambda r: (r.result == "PASS", r.source_url))

    html = template.render(
        generated_at=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        target_base=target_base,
        input_path=str(input_path),
        total=total,
        passed=passed,
        failed=failed,
        pass_rate=f"{pass_rate:.1f}",
        results=sorted_results,
    )
    output_path.write_text(html, encoding="utf-8")
