# Review privacy and encoding signals

Use the synthetic customer export from the
[advanced playground](https://github.com/codewithdaniel1/NowEDA/blob/main/playground_advanced.ipynb)
to practice reviewing an export before sharing it. Run the examples from the
project folder. The first 5,000 rows include artificial contact fields, notes,
and an encoded reference.

## Check which columns match

```python
from noweda import read_eda

df = read_eda("test_data_large_with_pii.csv", nrows=5_000)
print(df.score_eda()["risk"])
print(df.pii_eda().to_string(index=False))
print(df.encoding_eda(include_confidence=True).to_string(index=False))
```

The risk score is 85. Five columns matched personal data patterns, including
`notes`, and add 15 points each. `encoded_reference` matched the Base64 check
in all 20 sampled values and adds 10 points. Review the column names and match
counts to decide which fields the recipient needs.

## Compare the fields you plan to share

For this exercise, the recipient needs only transaction count, satisfaction
score, and the churn label. Choose those columns explicitly, then review
the difference before exporting findings.

```python
review = df[["transaction_count", "satisfaction_score", "churned"]].copy()
df.compare_eda(review)
print(review.score_eda()["risk"])
```

In the synthetic sample, the selected fields produce a risk score of 0.
That score records what the built-in checks found. Read the selected data and
its report before sharing them.

## Export the review

```python
from noweda.report.html import generate_html_report

generate_html_report(review.report_eda(), "privacy-review.html")
```

For details about the checks, see [PII detection](../plugins/pii.md),
[encoding detection](../plugins/encoding.md), and [scoring](../scoring.md).
