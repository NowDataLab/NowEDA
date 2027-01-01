from datetime import datetime
from math import isfinite

from noweda.insights.findings import findings_to_review


REPORT_STYLES = """
  :root {
    color-scheme: light;
    --page: #faf9f6;
    --text: #22232a;
    --muted: #545761;
    --rule: #d9d7d1;
    --strong-rule: #9b9890;
    --wash: #eeece6;
    --accent: #493480;
    --warning: #8a571c;
    --alert: #a13b48;
  }
  @media (prefers-color-scheme: dark) {
    :root {
      color-scheme: dark;
      --page: #1c1d21;
      --text: #f2f1ee;
      --muted: #bdbfc6;
      --rule: #3f4148;
      --strong-rule: #777984;
      --wash: #292b30;
      --accent: #c6b7f3;
      --warning: #e8b874;
      --alert: #f0a6af;
    }
  }
  * { box-sizing: border-box; }
  body { margin: 0; background: var(--page); color: var(--text); font: 1rem/1.5 system-ui, sans-serif; }
  .container { max-width: 68rem; margin: 0 auto; padding: clamp(1.25rem, 5vw, 3rem); }
  h1, h2, h3, p, ul { margin: 0; }
  h1 {
    margin: 1.25rem 0 .5rem;
    font: 500 clamp(2rem, 5.5vw, 3.5rem)/1.08 Georgia, "Times New Roman", serif;
    letter-spacing: -.035em;
    overflow-wrap: anywhere;
  }
  h2 { font-size: 1.2rem; line-height: 1.3; }
  .masthead {
    display: flex; flex-wrap: wrap; align-items: baseline; justify-content: space-between;
    gap: .25rem 1rem; padding-bottom: .65rem; border-bottom: 1px solid var(--strong-rule);
  }
  .brand { color: var(--accent); font-weight: 750; }
  .meta { color: var(--muted); font-size: .8125rem; font-variant-numeric: tabular-nums; }
  .scope, .empty { color: var(--muted); }
  #findings, #report-details { margin-top: 2rem; }
  #findings h2, #report-details h2 { margin-bottom: .75rem; }
  .insight-list { list-style: none; padding: 0; border-top: 1px solid var(--rule); }
  .insight-item { padding: .65rem 0; border-bottom: 1px solid var(--rule); overflow-wrap: anywhere; }
  .check-list { border-top: 1px solid var(--strong-rule); }
  .check { border-bottom: 1px solid var(--rule); }
  summary {
    display: flex; align-items: baseline; justify-content: space-between; gap: 1rem;
    padding: .7rem .15rem; cursor: pointer; font-weight: 650; list-style: none;
  }
  summary::-webkit-details-marker { display: none; }
  .disclosure::before { content: "+"; color: var(--muted); font-weight: 400; }
  .check[open] > summary .disclosure::before { content: "−"; }
  summary:hover, .check:target > summary { background: var(--wash); }
  summary:focus-visible, a:focus-visible, .section-body:focus-visible {
    outline: 2px solid var(--accent); outline-offset: 2px;
  }
  a { color: var(--accent); text-underline-offset: .16em; }
  .section-body { overflow-x: auto; padding: .15rem 0 .85rem; }
  .section-body h3 { margin: .9rem 0 .35rem; font-size: 1rem; }
  .section-body > p { margin-bottom: .55rem; color: var(--muted); font-size: .9rem; }
  .section-body > p:last-child { margin-bottom: 0; }
  table { width: 100%; border-collapse: collapse; font-size: .9rem; }
  th, td { text-align: left; vertical-align: top; padding: .46rem .55rem; border-bottom: 1px solid var(--rule); }
  thead th { border-bottom-color: var(--strong-rule); color: var(--muted); font-weight: 650; }
  tbody th { font-weight: 550; }
  td { font-variant-numeric: tabular-nums; overflow-wrap: anywhere; }
  th.number, td.number { text-align: right; white-space: nowrap; }
  .pct-bar { background: var(--wash); height: .375rem; width: 5rem; display: inline-block; vertical-align: middle; margin-inline-start: .35rem; }
  .pct-fill { display: block; height: 100%; }
  .range-plot { position: relative; display: block; min-width: 6rem; height: 1rem; margin: .15rem 0; }
  .range-line { position: absolute; top: 7px; width: 100%; height: 1px; background: var(--strong-rule); }
  .quartile { position: absolute; top: 4px; height: 7px; background: var(--accent); }
  .median { position: absolute; top: 1px; width: 2px; height: 13px; background: var(--warning); }
  .range-labels { display: flex; flex-wrap: wrap; justify-content: space-between; gap: .25rem .65rem; font-size: .8125rem; }
"""


def generate_html_report(report, output_path):
    html = _render_html_report(report)
    with open(output_path, "w", encoding="utf-8") as file:
        file.write(html)


def _render_html_report(report):
    scores = report.get("scores", {})
    insights = report.get("insights", [])
    results = report.get("results", {})
    dimensions = report.get("dimensions", {})
    rows, columns = dimensions.get("rows"), dimensions.get("columns")
    large_scope = report.get("large_mode")
    analyzed = large_scope["sample_rows"] if large_scope else rows
    has_observations = analyzed != 0 and columns != 0
    findings = findings_to_review(results, analyzed) if has_observations else []
    if not has_observations:
        findings_html = "<p class='empty'>There are no observations to review.</p>"
    elif not findings:
        findings_html = "<p class='empty'>See Detailed checks for the results.</p>"
    else:
        findings_html = _insight_list(findings)

    schema_html = _schema_table(results.get("schema", {}))
    numeric_html = _numeric_table(results)
    missing_html = _missing_table(results.get("missing", {}))
    duplicates_html = _duplicates_section(results.get("duplicates", {}))
    outliers_html = _outliers_table(results.get("outliers", {}))
    pii_html = _pii_table(results.get("pii", {}))
    encoding_html = _encoding_table(results.get("encoding", {}), report.get("encoding_details", {}))
    insights_html = _details("insights", "All insights", _insight_list(insights)) if insights else ""
    scores_html = _scores_section(scores, report.get("score_breakdown", [])) if has_observations else ""

    generated_at = datetime.now()
    scope_html = ""
    if large_scope:
        total_rows = large_scope["rows"]
        description = (
            f"Results use a sample of {analyzed:,} of {total_rows:,} rows drawn across the file."
            if analyzed < total_rows else f"Results use all {total_rows:,} rows."
        )
        scope_html = f'<p class="scope">{description} The file has {large_scope["columns"]:,} columns.</p>'
    elif rows is not None and columns is not None:
        scope_html = f'<p class="scope">{rows:,} rows and {columns:,} columns analyzed.</p>'

    sections = "\n".join(filter(None, (
        missing_html, duplicates_html, numeric_html, schema_html,
        outliers_html, pii_html, encoding_html, insights_html, scores_html,
    )))
    details_html = f"""<section id="report-details" aria-labelledby="checks-title">
    <h2 id="checks-title">Detailed checks</h2>
    <div class="check-list">{sections}</div>
  </section>""" if sections else ""

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>NowEDA Report</title>
<style>
{REPORT_STYLES.strip()}
</style>
</head>
<body>
<main class="container">

  <header>
    <div class="masthead">
      <span class="brand">NowEDA</span>
      <p class="meta">Generated <time datetime="{generated_at.isoformat(timespec='seconds')}">{generated_at:%Y-%m-%d %H:%M}</time></p>
    </div>
    <h1>Dataset review</h1>
    {scope_html}
  </header>

  <section id="findings" aria-labelledby="findings-title">
    <h2 id="findings-title">Findings to review</h2>
    {findings_html}
  </section>

  {details_html}

</main>
</body>
</html>"""
    return "\n".join(line.rstrip() for line in html.splitlines()) + "\n"


# ------------------------------------------------------------------
# Helpers
# ------------------------------------------------------------------

def _escape(s):
    return (
        str(s)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def _insight_list(insights):
    items = "".join(f'<li class="insight-item">{_escape(text)}</li>' for text in insights)
    return f'<ul class="insight-list" role="list">{items}</ul>'


def _details(anchor, title, content):
    return f"""<details class="check" id="{anchor}">
  <summary id="{anchor}-title">{title}<span class="disclosure" aria-hidden="true"></span></summary>
  <div class="section-body" role="region" aria-labelledby="{anchor}-title" tabindex="0">
    {content}
  </div>
</details>"""


def _scores_section(scores, breakdown):
    breakdown_html = _score_breakdown_table(breakdown)
    if not scores:
        return _details("scores", "Score details", breakdown_html) if breakdown_html else ""

    metrics = (
        ("Data quality", scores.get("data_quality", 0), "Out of 100"),
        ("Risk score", scores.get("risk", 0), "0 = no signals detected"),
        ("Model readiness", scores.get("model_readiness", 0), "Out of 100"),
    )
    rows = "".join(
        f'<tr><th scope="row">{label}</th><td class="number">{_escape(value)}</td><td>{scale}</td></tr>'
        for label, value, scale in metrics
    )
    content = f"""<p>These scores summarize automated data checks. Evaluate model performance
    on held-out data for your chosen target.</p>
    <table><thead><tr><th>Measure</th><th class="number">Score</th><th>Scale</th></tr></thead>
      <tbody>{rows}</tbody>
    </table>
    {breakdown_html}"""
    return _details("scores", "Score details", content)


def _role_label(role):
    mapping = {
        "id_candidate": "ID",
        "categorical": "Categorical",
        "categorical_numeric": "Cat. Numeric",
        "numeric": "Numeric",
        "text": "Text",
        "datetime": "Datetime",
        "unknown": "Unknown",
    }
    return _escape(mapping.get(role, role))


def _schema_table(schema):
    if not schema:
        return ""
    rows = ""
    for col, info in schema.items():
        rows += (
            f"<tr>"
            f"<td>{_escape(col)}</td>"
            f"<td>{_escape(info.get('dtype', ''))}</td>"
            f"<td>{_role_label(info.get('role', 'unknown'))}</td>"
            f'<td class="number">{info.get("unique", "")}</td>'
            f'<td class="number">{info.get("uniqueness_ratio", ""):.2%}</td>'
            f"</tr>"
        )
    table = f"""<table>
    <thead><tr><th>Column</th><th>Dtype</th><th>Role</th><th class="number">Unique values</th><th class="number">Uniqueness</th></tr></thead>
    <tbody>{rows}</tbody>
  </table>"""
    return _details("columns", "Column Schema", table)


def _missing_table(missing):
    if not missing:
        return ""
    rows = ""
    for col, pct in sorted(
        missing.items(),
        key=lambda item: item[1] if item[1] is not None and isfinite(item[1]) else -1,
        reverse=True,
    ):
        if pct is None or not isfinite(pct):
            rows += f'<tr><td>{_escape(col)}</td><td class="number">No observations</td></tr>'
            continue
        bar_color = "var(--alert)" if pct > 0.3 else "var(--warning)"
        bar = (
            f'<span class="pct-bar" aria-hidden="true"><span class="pct-fill" '
            f'style="width:{pct:.4%};background:{bar_color}"></span></span>'
        )
        rows += f'<tr><td>{_escape(col)}</td><td class="number">{pct:.1%} {bar}</td></tr>'
    table = f"""<table>
    <thead><tr><th>Column</th><th class="number">Missing %</th></tr></thead>
    <tbody>{rows}</tbody>
  </table>"""
    return _details("missing", "Missing Values", table)


def _range_label(value, digits=5):
    return f"{value:,}" if isinstance(value, int) else f"{value:,.{digits}g}"


def _digits_to_tell_apart(values):
    """Use more than five digits only when different values would read the same."""
    distinct = len(set(map(float, values)))
    for digits in range(5, 15):
        if len({f"{value:.{digits}g}" for value in values}) >= distinct:
            return digits
    return 15


def _range_plot(minimum, maximum, quartiles):
    scale = max(abs(minimum), abs(maximum))
    span = maximum / scale - minimum / scale
    # Quartiles are floats. Show just the exact bounds when a plot would
    # collapse the range or put a rounded quartile outside it.
    if not span or float(minimum) == float(maximum) or any(
        q < minimum or q > maximum for q in quartiles
    ):
        return ""
    start, middle, end = (
        100 * (value / scale - minimum / scale) / span for value in quartiles
    )
    return (
        '<span class="range-plot" aria-hidden="true"><span class="range-line"></span>'
        f'<span class="quartile" style="left:{start:.2f}%;width:{end-start:.2f}%"></span>'
        f'<span class="median" style="left:{middle:.2f}%"></span></span>'
    )


def _numeric_table(results):
    """Draw compact distributions using summary statistics already in the report."""
    schema = results.get("schema", {})
    hidden = set(results.get("pii", {})) | set(results.get("encoding", {}))
    rows = []
    for column, stats in results.get("stats", {}).items():
        if column in hidden or schema.get(column, {}).get("role") == "id_candidate":
            continue
        values = [stats.get(key) for key in ("min", "q25", "median", "q75", "max")]
        if any(value is None or not isfinite(value) for value in values):
            continue
        minimum, first_quartile, median, third_quartile, maximum = values
        digits = _digits_to_tell_apart(values)
        if minimum == maximum:
            chart = f"<span>Constant value {_range_label(minimum)}</span>"
        else:
            chart = _range_plot(minimum, maximum, values[1:4])
            chart += (
                f'<span class="range-labels"><span>Min {_range_label(minimum, digits)}</span>'
                f'<span>Max {_range_label(maximum, digits)}</span></span>'
            )
        rows.append(
            f'<tr><td>{_escape(column)}</td><td class="number">{_escape(stats.get("count", "—"))}</td>'
            f'<td class="number">{first_quartile:,.{digits}g}</td><td class="number">{median:,.{digits}g}</td>'
            f'<td class="number">{third_quartile:,.{digits}g}</td><td>{chart}</td></tr>'
        )
    if not rows:
        return ""
    content = f"""
  <p>The shaded segment shows the middle half of the values. The vertical line marks the median.</p>
  <table>
    <thead><tr><th>Column</th><th class="number">Observed</th><th class="number">25%</th><th class="number">Median</th><th class="number">75%</th><th>Range</th></tr></thead>
    <tbody>{''.join(rows)}</tbody>
  </table>"""
    return _details("numeric", "Numeric Distributions", content)


def _duplicates_section(duplicates):
    if not duplicates:
        return ""
    dup_rows = duplicates.get("duplicate_rows", 0)
    dup_pct = duplicates.get("duplicate_rows_pct", 0.0)
    const_cols = duplicates.get("constant_columns", [])
    const_str = ", ".join(map(str, const_cols)) if const_cols else "None"
    table = f"""<table>
    <thead><tr><th>Metric</th><th>Value</th></tr></thead>
    <tbody>
      <tr><td>Duplicate rows</td><td>{dup_rows} ({dup_pct:.1%})</td></tr>
      <tr><td>Constant columns</td><td>{_escape(const_str)}</td></tr>
    </tbody>
  </table>"""
    return _details("duplicates", "Duplicates &amp; Constants", table)


def _outliers_table(outliers):
    if not outliers:
        return ""
    rows = "".join(
        f"<tr><td>{_escape(col)}</td><td>{count}</td></tr>"
        for col, count in sorted(outliers.items(), key=lambda x: -x[1])
        if count > 0
    )
    if not rows:
        return ""
    table = f"""<table>
    <thead><tr><th>Column</th><th>Outlier Count</th></tr></thead>
    <tbody>{rows}</tbody>
  </table>"""
    return _details("outliers", "Outliers (IQR Method)", table)


def _pii_table(pii):
    if not pii:
        return ""
    rows = ""
    for col, info in pii.items():
        rows += f"<tr><td>{_escape(col)}</td><td>{_escape(str(info))}</td></tr>"
    table = f"""<table>
    <thead><tr><th>Column</th><th>Finding</th></tr></thead>
    <tbody>{rows}</tbody>
  </table>"""
    return _details("pii", "Possible personal information", table)


def _encoding_table(encoding, details=None):
    if not encoding:
        return ""
    details = details or {}
    rows = "".join(
        f"<tr><td>{_escape(col)}</td><td>{_escape(enc_type)}</td>"
        f"<td>{_escape(details.get(col, {}).get('matches', 'N/A'))} / "
        f"{_escape(details.get(col, {}).get('sample_size', 'N/A'))}</td></tr>"
        for col, enc_type in encoding.items()
    )
    table = f"""<table>
    <thead><tr><th>Column</th><th>Detected Encoding</th><th>Sample matches / size</th></tr></thead>
    <tbody>{rows}</tbody>
  </table>"""
    return _details("encoding", "Encoding Detection", table)


def _score_breakdown_table(breakdown):
    if not breakdown:
        return ""
    rows = []
    for entry in breakdown:
        reason = str(entry.get("reason", ""))
        evidence = entry.get("evidence", {})
        if entry.get("rule") == "outliers":
            rate = evidence.get("rate")
            reason += f"; observed rate: {rate:.2%}" if rate is not None else "; rate unavailable"
        contributions = entry.get("contributions", {})
        cells = "".join(f"<td>{_escape(contributions.get(key, 0))}</td>"
                        for key in ("data_quality", "model_readiness", "risk"))
        rows.append(f"<tr><td>{_escape(reason)}</td>{cells}</tr>")
    return f"""<h3>Score Contributions</h3>
  <p>The starting values are 100 for quality, 100 for readiness, and 0 for risk.
  Each check contributes the points shown below.</p>
  <table><thead><tr><th>Rule</th><th>Quality</th><th>Readiness</th><th>Risk</th></tr></thead>
    <tbody>{''.join(rows)}</tbody>
  </table>"""
