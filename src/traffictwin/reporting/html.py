"""Self-contained HTML rendering for deterministic reports."""

from __future__ import annotations

from html import escape
from pathlib import Path

from traffictwin.reporting.models import ReportClaimAvailability, ReportClaimKind, ResearchReport
from traffictwin.reporting.readout import format_measurement


def _inline_code(line: str) -> str:
    """Only pair backticks from the report formatter. Treat everything else as text."""

    parts = escape(line).split("`")
    if len(parts) % 2 == 0:
        return escape(line)
    return "".join(f"<code>{part}</code>" if i % 2 else part for i, part in enumerate(parts))


def _highlights(report: ResearchReport) -> str:
    """Summarise only typed claims already in the report, without parsing its prose."""

    comparisons = {
        claim.artifact_key: claim
        for claim in report.claim_snapshots
        if claim.claim_kind is ReportClaimKind.METRIC_COMPARISON
    }
    claims = comparisons or {
        claim.artifact_key: claim
        for claim in report.claim_snapshots
        if claim.claim_kind is ReportClaimKind.METRIC_RESULT
    }
    labels = {
        "task.completion.rate": "Task completion",
        "task.latency.p99_ms": "P99 task latency",
        "trip.duration.p95_s": "P95 trip time",
        "infra.queue_length.max": "Peak queue",
    }
    rows = []
    for key, label in labels.items():
        claim = claims.get(key)
        if claim is None:
            continue
        available = claim.availability is ReportClaimAvailability.AVAILABLE
        if comparisons:
            values = claim.value if available and isinstance(claim.value, dict) else {}
            cells = [
                format_measurement(values.get(field), claim.unit, change=field == "absolute_delta")
                for field in ("baseline", "variation", "absolute_delta")
            ]
        else:
            cells = [format_measurement(claim.value if available else None, claim.unit)]
        data = "".join(f"<td>{escape(cell)}</td>" for cell in cells)
        rows.append(f'<tr><th scope="row">{label}</th>{data}</tr>')
    if not rows:
        return ""
    headings = ("Baseline", "Variation", "Change") if comparisons else ("Value",)
    columns = "".join(f'<th scope="col">{label}</th>' for label in headings)
    note = (
        " Change is variation minus baseline. Rates use percentage points (pp)."
        if comparisons
        else ""
    )
    caption = "Run comparison" if comparisons else "Run highlights"
    return f"""<div class="highlights">
<table><caption>{caption}</caption>
<thead><tr><th scope="col">Measurement</th>{columns}</tr></thead>
<tbody>{"".join(rows)}</tbody></table>
<p>P99 and P95 are the 99th and 95th percentiles.{note}</p></div>"""


def report_to_html(report: ResearchReport) -> str:
    """Render the report model directly with local styles and no scripts or remote assets."""

    css = Path(__file__).with_name("report.css").read_text(encoding="utf-8")
    title = escape(report.title)
    links = []
    sections = []
    for index, (heading, items) in enumerate(report.sections, 1):
        label = escape(heading)
        links.append(f'<a href="#section-{index}">{label}</a>')
        lines = "".join(f"<li>{_inline_code(item)}</li>" for item in items)
        sections.append(f'<section id="section-{index}"><h2>{label}</h2><ul>{lines}</ul></section>')
    if report.analyst_annotations:
        links.append('<a href="#annotations">Analyst annotations</a>')
    warnings = "".join(
        f'<p class="warning"><strong>Warning</strong> {escape(w)}</p>' for w in report.warnings
    )
    synthetic = "Synthetic data" if report.synthetic else "Check individual source declarations"
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title}</title>
<style>{css}</style>
</head>
<body>
<header id="top"><div>
<p><strong>TrafficTwin</strong><span>{escape(report.report_type.value)} · {synthetic}</span></p>
<h1>{title}</h1>
</div></header>
<main>
{warnings}
{_highlights(report)}
<dl>
<dt>Report ID</dt><dd><code>{escape(report.report_id)}</code></dd>
<dt>Generated at</dt><dd><time>{escape(report.generated_at.isoformat())}</time></dd>
<dt>Source</dt><dd><code>{escape(report.source_reference)}</code></dd>
</dl>
<div class="grid">
<nav aria-label="Report sections"><strong>Contents</strong>{"".join(links)}</nav>
<div>
{"".join(sections)}
{_annotation_html(report)}
<footer><a href="#top">Back to top</a> · TrafficTwin · Standalone report</footer>
</div></div>
</main>
</body>
</html>
"""


def _annotation_html(report: ResearchReport) -> str:
    if not report.analyst_annotations:
        return ""
    parts = [
        '<section id="annotations" class="analyst-annotations" aria-label="Analyst annotations">\n',
        "  <h2>Analyst Annotations — Non-computed</h2>\n",
        (
            "  <p><strong>Analyst-authored append-only commentary.</strong> These entries are "
            "not computed findings and do not change metrics, rules, provenance, or claim "
            "counts.</p>\n"
        ),
    ]
    for annotation in report.analyst_annotations:
        parts.extend(
            [
                '  <article class="analyst-annotation">\n',
                (
                    f"    <h3>Annotation {annotation.sequence}: "
                    f"{escape(annotation.decision_label.value)}</h3>\n"
                ),
                (
                    f"    <p>Author: <code>{escape(annotation.author_label)}</code><br>"
                    f"Timestamp: <code>{escape(annotation.created_at.isoformat())}</code><br>"
                    f"Target: <code>{escape(annotation.target.key)}</code><br>"
                    f"Annotation ID: <code>{escape(annotation.annotation_id)}</code></p>\n"
                ),
                f'    <p class="analyst-note">{escape(annotation.note)}</p>\n',
                "  </article>\n",
            ]
        )
    parts.append("</section>\n")
    return "".join(parts)
