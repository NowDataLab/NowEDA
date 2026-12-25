from datetime import datetime
from math import isfinite

from noweda.insights.findings import findings_to_review


def generate_html_report(report, output_path):
    scores = report.get("scores", {})
    insights = report.get("insights", [])
    results = report.get("results", {})

    quality = scores.get("data_quality", 0)
    risk = scores.get("risk", 0)
    readiness = scores.get("model_readiness", 0)

    quality_color = _score_color(quality, invert=False)
    risk_color = _score_color(risk, invert=True, max_val=100)
    readiness_color = _score_color(readiness, invert=False)

    insights_html = "".join(
        f'<li class="insight-item">{_escape(i)}</li>' for i in insights
    )
    dimensions = report.get("dimensions", {})
    rows, columns = dimensions.get("rows"), dimensions.get("columns")
    large_scope = report.get("large_mode")
    analyzed = large_scope["sample_rows"] if large_scope else rows
    findings = findings_to_review(results, analyzed) if analyzed != 0 else []
    findings_html = "".join(
        f'<li class="insight-item">{_escape(finding)}</li>' for finding in findings
    )
    if analyzed == 0 or columns == 0:
        findings_html = "<p class='empty'>There are no observations to review.</p>"
    elif not findings_html:
        findings_html = "<p class='empty'>See the detailed checks below for other findings.</p>"
    else:
        findings_html = f"<ul class='insight-list'>{findings_html}</ul>"

    schema_html = _schema_table(results.get("schema", {}))
    numeric_html = _numeric_table(results)
    missing_html = _missing_table(results.get("missing", {}))
    duplicates_html = _duplicates_section(results.get("duplicates", {}))
    outliers_html = _outliers_table(results.get("outliers", {}))
    pii_html = _pii_table(results.get("pii", {}))
    encoding_html = _encoding_table(results.get("encoding", {}), report.get("encoding_details", {}))
    breakdown_html = _score_breakdown_table(report.get("score_breakdown", []))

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

    links = [
        ("findings", "Findings to review", True),
        ("columns", "Column schema", schema_html),
        ("missing", "Missing values", missing_html),
        ("numeric", "Numeric distributions", numeric_html),
        ("duplicates", "Duplicates", duplicates_html),
    ]
    links_html = "".join(f'<a href="#{anchor}">{label}</a>' for anchor, label, section in links if section)

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>NowEDA Report</title>
<style>
  :root {{
    color-scheme: dark;
    --bg: #0f1117;
    --surface: #1a1d27;
    --surface2: #22263a;
    --border: #2e3250;
    --text: #e2e8f0;
    --muted: #8892b0;
    --accent: #7c6af7;
    --green: #4ade80;
    --yellow: #facc15;
    --red: #f87171;
  }}
  @media (prefers-color-scheme: light) {{
    :root {{
      color-scheme: light;
      --bg: #f7f5fc;
      --surface: #fff;
      --surface2: #f2edf9;
      --border: #d9cdeb;
      --text: #211637;
      --muted: #5c4b77;
      --accent: #5428a3;
      --green: #17643a;
      --yellow: #805400;
      --red: #a62b42;
    }}
  }}
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{ background: var(--bg); color: var(--text); font-family: 'Segoe UI', system-ui, sans-serif; font-size: 14px; }}
  .container {{ max-width: 1100px; margin: 0 auto; padding: 32px 24px; }}
  .header {{ margin-bottom: 36px; border-bottom: 1px solid var(--border); padding-bottom: 20px; }}
  .header h1 {{ font-size: 28px; font-weight: 700; color: var(--accent); letter-spacing: -0.5px; }}
  .header .meta {{ color: var(--muted); font-size: 12px; margin-top: 6px; }}
  .header p {{ margin-top: 8px; }}
  .jump-links {{ display: flex; flex-wrap: wrap; gap: 8px 18px; margin-top: 14px; }}
  .jump-links a {{ color: var(--text); text-underline-offset: 3px; }}
  .scores-grid {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 16px; margin-bottom: 36px; }}
  .score-card {{ background: var(--surface); border: 1px solid var(--border); border-radius: 12px; padding: 20px; text-align: center; }}
  .score-card .label {{ color: var(--muted); font-size: 11px; text-transform: uppercase; letter-spacing: 1px; margin-bottom: 8px; }}
  .score-card .value {{ font-size: 40px; font-weight: 800; line-height: 1; }}
  .score-card .sub {{ font-size: 11px; color: var(--muted); margin-top: 4px; }}
  .section {{ background: var(--surface); border: 1px solid var(--border); border-radius: 12px; padding: 24px; margin-bottom: 24px; overflow-x: auto; }}
  .section h2 {{ font-size: 16px; font-weight: 600; margin-bottom: 16px; color: var(--text); border-bottom: 1px solid var(--border); padding-bottom: 10px; }}
  .insight-list {{ list-style: none; display: flex; flex-direction: column; gap: 8px; }}
  .insight-item {{ background: var(--surface2); border-left: 3px solid var(--accent); border-radius: 4px; padding: 10px 14px; font-size: 13px; line-height: 1.5; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 13px; }}
  th {{ text-align: left; color: var(--muted); font-weight: 600; font-size: 11px; text-transform: uppercase; letter-spacing: 0.5px; padding: 8px 12px; border-bottom: 1px solid var(--border); }}
  td {{ padding: 8px 12px; border-bottom: 1px solid var(--border); color: var(--text); }}
  tr:last-child td {{ border-bottom: none; }}
  tr:hover td {{ background: var(--surface2); }}
  .tag {{ display: inline-block; padding: 2px 8px; border-radius: 4px; font-size: 11px; font-weight: 600; text-transform: uppercase; }}
  .tag-id {{ background: #312e81; color: #a5b4fc; }}
  .tag-cat {{ background: #164e63; color: #67e8f9; }}
  .tag-num {{ background: #14532d; color: #86efac; }}
  .tag-text {{ background: #44403c; color: #d6d3d1; }}
  .tag-dt {{ background: #4a1d96; color: #c4b5fd; }}
  .tag-unk {{ background: #2d2d2d; color: #9ca3af; }}
  .pct-bar {{ background: var(--surface2); border-radius: 4px; height: 6px; width: 100px; display: inline-block; vertical-align: middle; margin-left: 8px; }}
  .pct-fill {{ display: block; height: 100%; border-radius: 4px; }}
  .range-plot {{ position: relative; display: block; min-width: 100px; height: 16px; margin: 4px 0; }}
  .range-line {{ position: absolute; top: 7px; width: 100%; height: 2px; background: var(--muted); }}
  .quartile {{ position: absolute; top: 3px; height: 10px; background: var(--accent); border-radius: 2px; }}
  .median {{ position: absolute; top: 0; width: 2px; height: 16px; background: var(--yellow); }}
  .range-labels {{ display: flex; justify-content: space-between; gap: 12px; font-size: 12px; }}
  .empty {{ color: var(--muted); font-style: italic; font-size: 13px; }}
  .footer {{ text-align: center; color: var(--muted); font-size: 11px; margin-top: 40px; padding-top: 20px; border-top: 1px solid var(--border); }}
  @media (max-width: 640px) {{
    .container {{ padding: 20px 12px; }}
    .section {{ padding: 16px; }}
    .scores-grid {{ grid-template-columns: 1fr; }}
  }}
</style>
</head>
<body>
<div class="container">

  <div class="header">
    <h1>NowEDA Report</h1>
    <div class="meta">Generated: {generated_at}</div>
    {scope_html}
    <nav class="jump-links" aria-label="Report sections">{links_html}</nav>
  </div>

  <section class="section" id="findings">
    <h2>Findings to review</h2>
    {findings_html}
  </section>

  <div class="scores-grid">
    <div class="score-card">
      <div class="label">Data Quality</div>
      <div class="value" style="color:{quality_color}">{quality}</div>
      <div class="sub">out of 100</div>
    </div>
    <div class="score-card">
      <div class="label">Risk Level</div>
      <div class="value" style="color:{risk_color}">{risk}</div>
      <div class="sub">0 = no signals detected</div>
    </div>
    <div class="score-card">
      <div class="label">Model Readiness</div>
      <div class="value" style="color:{readiness_color}">{readiness}</div>
      <div class="sub">out of 100</div>
    </div>
  </div>

  <div class="section">
    <h2>Insights</h2>
    {"<ul class='insight-list'>" + insights_html + "</ul>" if insights else "<p class='empty'>No insights generated.</p>"}
  </div>

  {breakdown_html}
  {schema_html}
  {missing_html}
  {numeric_html}
  {duplicates_html}
  {outliers_html}
  {pii_html}
  {encoding_html}

  <div class="footer">
    Built with <strong>NowEDA</strong> — Automated EDA Framework
  </div>

</div>
</body>
</html>"""
    html = "\n".join(line.rstrip() for line in html.splitlines()) + "\n"

    with open(output_path, "w", encoding="utf-8") as f:
        f.write(html)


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
        "id_candidate": ("ID", "tag-id"),
        "categorical": ("Categorical", "tag-cat"),
        "categorical_numeric": ("Cat. Numeric", "tag-cat"),
        "numeric": ("Numeric", "tag-num"),
        "text": ("Text", "tag-text"),
        "datetime": ("Datetime", "tag-dt"),
        "unknown": ("Unknown", "tag-unk"),
    }
    label, css = mapping.get(role, (role, "tag-unk"))
    return f'<span class="tag {css}">{_escape(label)}</span>'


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
    return f"""<div class="section" id="columns">
  <h2>Column Schema</h2>
  <table>
    <thead><tr><th>Column</th><th>Dtype</th><th>Role</th><th>Unique Values</th><th>Uniqueness</th></tr></thead>
    <tbody>{rows}</tbody>
  </table>
</div>"""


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
        bar_color = "#f87171" if pct > 0.3 else ("#facc15" if pct > 0 else "#4ade80")
        bar = (
            f'<span class="pct-bar"><span class="pct-fill" '
            f'style="width:{pct_int}%;background:{bar_color}"></span></span>'
        )
        rows += f"<tr><td>{_escape(col)}</td><td>{pct:.1%} {bar}</td></tr>"
    return f"""<div class="section" id="missing">
  <h2>Missing Values</h2>
  <table>
    <thead><tr><th>Column</th><th>Missing %</th></tr></thead>
    <tbody>{rows}</tbody>
  </table>
</div>"""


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
    return f"""<section class="section" id="numeric">
  <h2>Numeric Distributions</h2>
  <p>The purple box shows the middle half of the values. The yellow line marks the median.</p>
  <table>
    <thead><tr><th>Column</th><th>Observed</th><th>25%</th><th>Median</th><th>75%</th><th>Range</th></tr></thead>
    <tbody>{''.join(rows)}</tbody>
  </table>
</section>"""


def _duplicates_section(duplicates):
    if not duplicates:
        return ""
    dup_rows = duplicates.get("duplicate_rows", 0)
    dup_pct = duplicates.get("duplicate_rows_pct", 0.0)
    const_cols = duplicates.get("constant_columns", [])
    const_str = ", ".join(map(str, const_cols)) if const_cols else "None"
    return f"""<div class="section" id="duplicates">
  <h2>Duplicates &amp; Constants</h2>
  <table>
    <thead><tr><th>Metric</th><th>Value</th></tr></thead>
    <tbody>
      <tr><td>Duplicate rows</td><td>{dup_rows} ({dup_pct:.1%})</td></tr>
      <tr><td>Constant columns</td><td>{_escape(const_str)}</td></tr>
    </tbody>
  </table>
</div>"""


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
    return f"""<div class="section">
  <h2>Outliers (IQR Method)</h2>
  <table>
    <thead><tr><th>Column</th><th>Outlier Count</th></tr></thead>
    <tbody>{rows}</tbody>
  </table>
</div>"""


def _pii_table(pii):
    if not pii:
        return ""
    rows = ""
    for col, info in pii.items():
        rows += f"<tr><td>{_escape(col)}</td><td>{_escape(str(info))}</td></tr>"
    return f"""<div class="section" style="border-color:#f87171">
  <h2>PII Detection</h2>
  <table>
    <thead><tr><th>Column</th><th>Finding</th></tr></thead>
    <tbody>{rows}</tbody>
  </table>
</div>"""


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
    return f"""<div class="section" style="border-color:#facc15">
  <h2>Encoding Detection</h2>
  <table>
    <thead><tr><th>Column</th><th>Detected Encoding</th><th>Sample matches / size</th></tr></thead>
    <tbody>{rows}</tbody>
  </table>
</div>"""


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
    return f"""<div class="section">
  <h2>Score Contributions</h2>
  <p>Starting values: quality 100, readiness 100, risk 0. Add each contribution below.</p>
  <table><thead><tr><th>Rule</th><th>Quality</th><th>Readiness</th><th>Risk</th></tr></thead>
    <tbody>{''.join(rows)}</tbody>
  </table>
</div>"""
