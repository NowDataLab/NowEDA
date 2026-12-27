---
title: Share a NowEDA HTML Report
description: Generate an offline HTML report from a CSV, review findings, and share them with a teammate.
---

<div class="ndl-tutorial" markdown>

<div class="ndl-hero ndl-lesson-hero" markdown>

[All tutorials](index.md){ .ndl-back }

# Share an HTML report

Use the four-row `orders.csv` from [Check a CSV](check-a-csv.md#1-save-the-sample-and-install-noweda)
to create a report a teammate can open in their browser.

</div>

## 1. Export from the terminal

Run this from the folder that contains `orders.csv` after installing NowEDA.

```bash
noweda orders.csv --html report.html
```

Open the generated `report.html` in your browser. You can open the file offline.

## 2. Review the findings

[Open the sample orders report](assets/orders-report.html){ .md-button .md-button--primary }

The standalone sample follows your device’s light or dark appearance.

- Start with **Findings to review** for the duplicate and the missing total.
- Open **Detailed checks**, then expand **Duplicates & Constants** to confirm the repeated row count.
- Expand **Missing Values** to see the missing rate for `total`.

The report summarizes the file you analyzed. Share the HTML with an explanation
of what still needs checking. For these orders, ask the recipient to confirm
whether order 102 was imported twice and to look up order 103’s total. When
using real data, open and review the report for sensitive information before
sending it.

[Next tutorial · Explore customer churn](explore-customer-churn.md){ .ndl-next }

[Read the HTML report guide](../html-reports.md)

</div>
