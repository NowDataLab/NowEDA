"""Regenerate the HTML report examples with python -m scripts.generate_report_examples."""

from io import StringIO
from pathlib import Path

from lxml import html
import numpy as np
import pandas as pd

from noweda import read_eda
from noweda.report.html import _render_html_report, generate_html_report


ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "docs" / "tutorials" / "assets"
SCORE_BINS = np.linspace(1, 5, 9)
SAMPLE_STYLES = """
  .review-list {
    list-style: none;
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: .75rem;
    padding: 0;
  }
  .review-item { padding: .85rem; border-radius: .5rem; border: 1px solid var(--border); }
  .review-item:first-child { background: var(--surface2); border-inline-start: 3px solid var(--accent); }
  .review-item h3 { font-size: 1rem; line-height: 1.4; margin-bottom: .3rem; }
  .review-item p, .sample-panel p { color: var(--muted); }
  .sample-grid { display: grid; grid-template-columns: minmax(0, 1.2fr) minmax(0, 1fr); align-items: start; gap: 1rem; margin-bottom: 1rem; }
  .sample-panel { padding: clamp(.85rem, 2vw, 1.3rem); min-width: 0; }
  .sample-panel h2, .sample-panel p, .sample-panel table { margin-bottom: .65rem; }
  .sample-panel p:last-child { margin-bottom: 0; }
  .sample-panel th, .sample-panel td { padding: .33rem .45rem; }
  .sample-panel tbody th { background: transparent; }
  .sample-panel tbody tr:last-child th { border-bottom: none; }
  .histogram-table td { text-align: right; white-space: nowrap; }
  .histogram-table tbody th { white-space: nowrap; }
  .histogram-cell { display: grid; grid-template-columns: minmax(1.5rem, 1fr) 5ch; gap: .35rem; align-items: center; }
  .histogram-track { position: relative; height: .65rem; background: var(--surface2); }
  .histogram-bar, .histogram-flagged { position: absolute; inset: 0 auto 0 0; background: var(--accent); }
  .histogram-flagged { background: var(--yellow); }
  .histogram-key::before { content: ""; display: inline-block; width: .65rem; height: .65rem; margin-inline-end: .25rem; background: var(--yellow); }
  @media (max-width: 46rem) {
    .review-list, .sample-grid { grid-template-columns: 1fr; }
  }
"""


def satisfaction_chart(scores, flagged):
    counts, edges = np.histogram(scores, bins=SCORE_BINS)
    flagged_counts, _ = np.histogram(flagged, bins=edges)
    if not len(scores) or counts.sum() != len(scores):
        raise ValueError("The customer sample must include observed scores within the 1–5 scale.")
    maximum = counts.max()
    rows = []
    for left, right, count, flagged_count in zip(edges[:-1], edges[1:], counts, flagged_counts):
        upper_label = "&lt;" if right < edges[-1] else ""
        rows.append(f"""<tr>
      <th scope="row">{left:.1f}–{upper_label}{right:.1f}</th>
      <td>
        <span class="histogram-cell">
          <span class="histogram-track" aria-hidden="true">
            <span class="histogram-bar" style="width:{100 * count / maximum:.1f}%"></span>
            <span class="histogram-flagged" style="width:{100 * flagged_count / maximum:.1f}%"></span>
          </span>
          <span>{count:,}</span>
        </span>
      </td>
      <td>{flagged_count:,}</td>
    </tr>""")
    note = (
        f"The distribution check flagged {len(flagged):,} scores between "
        f"{flagged.min():.1f} and {flagged.max():.1f} for review."
        if len(flagged) else "The distribution check found no unusually low or high scores."
    )
    return f"""<section class="section sample-panel" aria-labelledby="satisfaction-title">
  <h2 id="satisfaction-title">Customer satisfaction scores</h2>
  <p>{note}</p>
  <table class="histogram-table" aria-label="Number of customers in each satisfaction score range">
    <thead><tr><th scope="col">Score range</th><th scope="col">Rows</th>
      <th scope="col"><span class="histogram-key">Flagged</span></th></tr></thead>
    <tbody>{"".join(rows)}</tbody>
  </table>
  <p>Check low scores against the survey scale. Keep valid low ratings when studying churn.</p>
</section>"""


def cleanup_comparison(customers, cleaned, repeated, missing):
    metrics = [
        ("Rows", len(customers), len(cleaned)),
        ("Exact duplicates", repeated, int(cleaned.duplicated().sum())),
        ("Missing login times", missing, int(cleaned["last_login_timestamp"].isna().sum())),
    ]
    rows = "".join(
        f'<tr><th scope="row">{label}</th><td>{before:,}</td><td>{after:,}</td></tr>'
        for label, before, after in metrics
    )
    return f"""<section class="section sample-panel" aria-labelledby="cleanup-title">
  <h2 id="cleanup-title">Before and after cleanup</h2>
  <p>After confirming the {repeated:,} rows were exact copies, remove them and rerun the checks.</p>
  <table aria-label="Customer data checks before and after removing exact duplicates">
    <thead><tr><th scope="col">Check</th><th scope="col">Before</th><th scope="col">After</th></tr></thead>
    <tbody>{rows}</tbody>
  </table>
  <p>Investigate the remaining missing login times before using time since last login
     to predict churn.</p>
</section>"""


def customer_preview(customers):
    report = customers.report_eda()
    repeated = report["results"]["duplicates"]["duplicate_rows"]
    missing = int(customers["last_login_timestamp"].isna().sum())
    scores = customers["satisfaction_score"].dropna()
    statistics = report["results"]["stats"]["satisfaction_score"]
    first, third = statistics["q25"], statistics["q75"]
    iqr = third - first
    flagged = scores[(scores < first - 1.5 * iqr) | (scores > third + 1.5 * iqr)]
    if len(flagged) != report["results"]["outliers"]["satisfaction_score"]:
        raise ValueError("The chart must include the same flagged values as the NowEDA report.")

    page = html.document_fromstring(_render_html_report(report))
    page.find("head/title").text = "Customer churn data review | NowEDA"
    page.find("head/style").text += SAMPLE_STYLES
    header = page.find(".//header")
    header.find("h1").text = "Customer churn data review"
    header.find("p").text = (
        f"{len(customers):,} rows and {len(customers.columns):,} columns analyzed."
        " Synthetic customer data."
    )
    header.find("p[@class='meta']").text = "Review this export before using it to predict churn."

    findings = page.get_element_by_id("findings")
    findings.replace(findings.find("ul"), html.fragment_fromstring(f"""<ul class="review-list">
      <li class="review-item">
        <h3>{missing:,} missing login times ({missing / len(customers):.1%})</h3>
        <p>Find out why login times are missing before using login recency as a predictor.</p>
      </li>
      <li class="review-item">
        <h3>{repeated:,} repeated rows ({repeated / len(customers):.1%})</h3>
        <p>Compare the original records before dropping exact copies.</p>
      </li>
      <li class="review-item">
        <h3>{len(flagged):,} flagged satisfaction scores</h3>
        <p>Review the flagged values in the distribution below.</p>
      </li>
    </ul>"""))

    comparison = cleanup_comparison(customers, customers.drop_duplicates(), repeated, missing)
    findings.addnext(html.fragment_fromstring(
        f'<div class="sample-grid">{comparison}{satisfaction_chart(scores, flagged)}</div>'
    ))
    return html.tostring(page, encoding="unicode", doctype="<!DOCTYPE html>") + "\n"


def main():
    orders = pd.read_csv(StringIO("order_id,total,channel\n101,18,web\n102,25,store\n102,25,store\n103,,web\n"))
    generate_html_report(orders.report_eda(), ASSETS / "orders-report.html")
    customers = read_eda(ROOT / "examples" / "customers.csv")
    (ASSETS / "customers-report.html").write_text(customer_preview(customers), encoding="utf-8")


if __name__ == "__main__":
    main()
