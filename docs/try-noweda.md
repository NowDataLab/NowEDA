---
title: Try NowEDA in your browser
description: Edit and run a small Python example to see a NowEDA data quality report.
hide:
  - toc
---

<link rel="stylesheet" href="../assets/stylesheets/sandbox.css">
<script type="module" src="../assets/javascripts/sandbox.js"></script>

# Try NowEDA in your browser

Run the four-row orders example to find a repeated row and a missing total.
Edit the values and run it again to see how the report changes.

<div class="noweda-sandbox">
  <div class="sandbox-editor">
    <label for="sandbox-code">Example Python code</label>
    <textarea id="sandbox-code" rows="11" spellcheck="false" autocapitalize="off" autocorrect="off">import pandas as pd
import noweda

df = pd.DataFrame({
    "order_id": [101, 102, 102, 103],
    "total": [18.0, 25.0, 25.0, None],
    "channel": ["web", "store", "store", "web"],
})
df.stats_eda()</textarea>
    <div class="sandbox-actions">
      <button type="button" class="md-button md-button--primary" id="sandbox-run" disabled>Run example</button>
      <p id="sandbox-status" role="status">The first run loads Python and pandas in your browser.</p>
    </div>
    <noscript><p>Enable JavaScript to run Python here, or follow the <a href="../quickstart/">Quick Start</a>.</p></noscript>
  </div>
  <div class="sandbox-results">
    <h2 id="sandbox-output-label">Output</h2>
    <pre id="sandbox-output" tabindex="0" aria-labelledby="sandbox-output-label">Select Run example to see the report.</pre>
  </div>
</div>

The demo uses NowEDA 0.3.3 and is set up for in-memory pandas examples.
[See the installation guide](installation.md) to use NowEDA with your own files.
