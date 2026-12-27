from datetime import datetime
from math import isfinite

from noweda.insights.findings import findings_to_review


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
        findings_html = "<p class='empty'>Open Detailed checks to review the results.</p>"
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

    generated_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    scope_html = ""
    if large_scope:
        total_rows = large_scope["rows"]
        description = (
            f"Results use a sample of {analyzed:,} of {total_rows:,} rows drawn across the file."
            if analyzed < total_rows else f"Results use all {total_rows:,} rows."
        )
        scope_html = f'<p>{description} The file has {large_scope["columns"]:,} columns.</p>'
    elif rows is not None and columns is not None:
        scope_html = f"<p>{rows:,} rows and {columns:,} columns analyzed.</p>"

    sections = "\n".join(filter(None, (
        missing_html, duplicates_html, numeric_html, schema_html,
        outliers_html, pii_html, encoding_html, insights_html, scores_html,
    )))
    details_html = _details("report-details", "Detailed checks", sections) if sections else ""

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>NowEDA Report</title>
<style>
  :root {{
    color-scheme: light;
    --bg: #f1eff5;
    --surface: #fcfbfd;
    --surface2: #eee9f5;
    --border: #d7cfdf;
    --text: #292337;
    --muted: #574f64;
    --accent: #57388f;
    --green: #246246;
    --yellow: #795400;
    --red: #9c3048;
  }}
  @media (prefers-color-scheme: dark) {{
    :root {{
      color-scheme: dark;
      --bg: #22212b;
      --surface: #2e2c39;
      --surface2: #3a3649;
      --border: #534d63;
      --text: #f2edf7;
      --muted: #cdc3d8;
      --accent: #d1baf6;
      --green: #a6d6b7;
      --yellow: #f4d28d;
      --red: #f4afb8;
    }}
  }}
  * {{ box-sizing: border-box; }}
  body {{ margin: 0; background: var(--bg); color: var(--text); font: 1rem/1.55 system-ui, sans-serif; }}
  .container {{ max-width: 68rem; margin: 0 auto; padding: clamp(1rem, 4vw, 2.75rem); }}
  h1, h2, h3, p, ul {{ margin: 0; }}
  h1 {{ color: var(--accent); font-size: clamp(1.8rem, 4vw, 2.5rem); line-height: 1.2; letter-spacing: -.025em; }}
  h2 {{ font-size: 1.25rem; line-height: 1.3; }}
  .header {{ margin-bottom: 1.5rem; }}
  .header p {{ margin-top: .55rem; }}
  .meta {{ color: var(--muted); font-size: .875rem; }}
  .section {{ background: var(--surface); border: 1px solid var(--border); border-radius: .75rem; }}
  #findings {{ padding: clamp(1rem, 3vw, 1.5rem); margin-bottom: 1.75rem; }}
  #findings h2 {{ margin-bottom: .75rem; }}
  .insight-list {{ list-style: none; display: grid; gap: .625rem; padding: 0; }}
  .insight-item {{ background: var(--surface2); border-inline-start: 3px solid var(--accent); border-radius: .375rem; padding: .65rem .875rem; overflow-wrap: anywhere; }}
  a {{ color: var(--accent); text-underline-offset: .2em; }}
  details {{ margin-bottom: .625rem; }}
  .section-body > details:last-child {{ margin-bottom: 0; }}
  summary {{ cursor: pointer; padding: .8rem 1rem; font-weight: 650; overflow-wrap: anywhere; }}
  summary::marker {{ color: var(--accent); }}
  summary:hover {{ background: var(--surface2); border-radius: .75rem; }}
  summary:focus-visible, a:focus-visible, .section-body:focus-visible {{ outline: 2px solid var(--accent); outline-offset: 2px; }}
  details:target {{ border-color: var(--accent); }}
  .section-body {{ overflow-x: auto; padding: 1rem; border-top: 1px solid var(--border); }}
  .section-body h3 {{ margin-bottom: .5rem; font-size: 1rem; }}
  .section-body > p {{ margin-bottom: .75rem; color: var(--muted); }}
  .section-body > p:last-child {{ margin-bottom: 0; }}
  .section--alert {{ border-inline-start: 3px solid var(--red); }}
  .section--caution {{ border-inline-start: 3px solid var(--yellow); }}
  .scores-grid {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: .625rem; margin-bottom: 1rem; }}
  .score-card {{ background: var(--surface2); border-radius: .5rem; padding: .75rem; }}
  .score-card .label {{ color: var(--muted); font-size: .875rem; }}
  .score-card .value {{ font-size: 1.35rem; font-weight: 700; font-variant-numeric: tabular-nums; }}
  .score-card .sub {{ color: var(--muted); font-size: .8125rem; }}
  table {{ width: 100%; border-collapse: collapse; font-size: .9rem; }}
  th, td {{ text-align: left; vertical-align: top; padding: .55rem .65rem; border-bottom: 1px solid var(--border); }}
  th {{ background: var(--surface2); color: var(--text); font-weight: 650; }}
  td {{ font-variant-numeric: tabular-nums; overflow-wrap: anywhere; }}
  tr:last-child td {{ border-bottom: none; }}
  tr:hover td {{ background: var(--surface2); }}
  .tag {{ display: inline-block; padding: .125rem .45rem; border-radius: .25rem; background: var(--surface2); color: var(--text); font-size: .8125rem; }}
  .pct-bar {{ background: var(--surface2); border: 1px solid var(--border); border-radius: 4px; height: 8px; width: 96px; display: inline-block; vertical-align: middle; margin-inline-start: 6px; }}
  .pct-fill {{ display: block; height: 100%; border-radius: 4px; }}
  .range-plot {{ position: relative; display: block; min-width: 100px; height: 16px; margin: 4px 0; }}
  .range-line {{ position: absolute; top: 7px; width: 100%; height: 2px; background: var(--muted); }}
  .quartile {{ position: absolute; top: 3px; height: 10px; background: var(--accent); border-radius: 2px; }}
  .median {{ position: absolute; top: 0; width: 2px; height: 16px; background: var(--yellow); }}
  .range-labels {{ display: flex; flex-wrap: wrap; justify-content: space-between; gap: .4rem .75rem; font-size: .8125rem; }}
  .empty {{ color: var(--muted); }}
  @media (max-width: 34rem) {{
    .scores-grid {{ grid-template-columns: 1fr; }}
  }}
</style>
</head>
<body>
<main class="container">

  <header class="header">
    <h1>NowEDA Report</h1>
    {scope_html}
    <p class="meta">Generated {generated_at}</p>
  </header>

  <section class="section" id="findings">
    <h2>Findings to review</h2>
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
    return f'<ul class="insight-list">{items}</ul>'


def _details(anchor, title, content, style=""):
    classes = f"section {style}" if style else "section"
    return f"""<details class="{classes}" id="{anchor}">
  <summary>{title}</summary>
  <div class="section-body" tabindex="0">
    {content}
  </div>
</details>"""


def _scores_section(scores, breakdown):
    breakdown_html = _score_breakdown_table(breakdown)
    if not scores:
        return _details("scores", "Score details", breakdown_html) if breakdown_html else ""

    metrics = (
        ("Data quality", scores.get("data_quality", 0), "out of 100", False),
        ("Risk score", scores.get("risk", 0), "0 = no signals detected", True),
        ("Model readiness", scores.get("model_readiness", 0), "out of 100", False),
    )
    cards = "".join(
        f"""<div class="score-card">
      <div class="label">{label}</div>
      <div class="value" style="color:{_score_color(value, invert=invert)}">{value}</div>
      <div class="sub">{scale}</div>
    </div>"""
        for label, value, scale, invert in metrics
    )
    content = f"""<p>These scores summarize automated data checks. Evaluate model performance
    on held-out data for your chosen target.</p>
    <div class="scores-grid">{cards}</div>
    {breakdown_html}"""
    return _details("scores", "Score details", content)


def _score_color(val, invert=False, max_val=100):
    """Return a CSS color (green/yellow/red) based on value."""
    ratio = val / max_val if max_val else 0
    if invert:
        ratio = 1 - min(ratio, 1)
    if ratio >= 0.75:
        return "var(--green)"
    elif ratio >= 0.4:
        return "var(--yellow)"
    return "var(--red)"


def _role_tag(role):
    mapping = {
        "id_candidate": "ID",
        "categorical": "Categorical",
        "categorical_numeric": "Cat. Numeric",
        "numeric": "Numeric",
        "text": "Text",
        "datetime": "Datetime",
        "unknown": "Unknown",
    }
    return f'<span class="tag">{_escape(mapping.get(role, role))}</span>'


def _schema_table(schema):
    if not schema:
        return ""
    rows = ""
    for col, info in schema.items():
        rows += (
            f"<tr>"
            f"<td>{_escape(col)}</td>"
            f"<td>{_escape(info.get('dtype', ''))}</td>"
            f"<td>{_role_tag(info.get('role', 'unknown'))}</td>"
            f"<td>{info.get('unique', '')}</td>"
            f"<td>{info.get('uniqueness_ratio', ''):.2%}</td>"
            f"</tr>"
        )
    table = f"""<table>
    <thead><tr><th>Column</th><th>Dtype</th><th>Role</th><th>Unique Values</th><th>Uniqueness</th></tr></thead>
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
            rows += f"<tr><td>{_escape(col)}</td><td>No observations</td></tr>"
            continue
        pct_int = int(pct * 100)
        bar_color = "var(--red)" if pct > 0.3 else "var(--yellow)"
        bar = (
            f'<span class="pct-bar" aria-hidden="true"><span class="pct-fill" '
            f'style="width:{pct_int}%;background:{bar_color}"></span></span>'
        )
        rows += f"<tr><td>{_escape(col)}</td><td>{pct:.1%} {bar}</td></tr>"
    table = f"""<table>
    <thead><tr><th>Column</th><th>Missing %</th></tr></thead>
    <tbody>{rows}</tbody>
  </table>"""
    return _details("missing", "Missing Values", table)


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
        if minimum == maximum:
            chart = f"<span>Constant value {median:,.5g}</span>"
        else:
            scale = max(abs(minimum), abs(maximum))
            span = maximum / scale - minimum / scale
            start, middle, end = (
                100 * (value / scale - minimum / scale) / span for value in values[1:4]
            )
            chart = (
                '<span class="range-plot" aria-hidden="true"><span class="range-line"></span>'
                f'<span class="quartile" style="left:{start:.2f}%;width:{end-start:.2f}%"></span>'
                f'<span class="median" style="left:{middle:.2f}%"></span></span>'
                f'<span class="range-labels"><span>Min {minimum:,.5g}</span>'
                f'<span>Max {maximum:,.5g}</span></span>'
            )
        rows.append(
            f"<tr><td>{_escape(column)}</td><td>{_escape(stats.get('count', '—'))}</td>"
            f"<td>{first_quartile:,.5g}</td><td>{median:,.5g}</td>"
            f"<td>{third_quartile:,.5g}</td><td>{chart}</td></tr>"
        )
    if not rows:
        return ""
    content = f"""
  <p>The purple box shows the middle half of the values. The yellow line marks the median.</p>
  <table>
    <thead><tr><th>Column</th><th>Observed</th><th>25%</th><th>Median</th><th>75%</th><th>Range</th></tr></thead>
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
    return _details("pii", "Possible personal information", table, style="section--alert")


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
    return _details("encoding", "Encoding Detection", table, style="section--caution")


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
