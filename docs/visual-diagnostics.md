# Visual ML Diagnostics

Import NowEDA before running the examples.

```python
import noweda
```

`viz_eda()` is NowEDA's single visualization entry point. It ranks useful
charts within a fixed panel budget, so wide datasets do not produce an
unbounded wall of plots.

```python
# Explore general structure.
visuals = df.viz_eda(max_plots=15)

# Add diagnostics for a prediction objective chosen by you.
visuals = df.viz_eda(
    target="fraud_flag",
    max_plots=15,
)
```

The standard NowEDA install includes the chart dependencies and the fitted
visual diagnostics.

## Parameters

```python
df.viz_eda(sample=None, target=None, max_plots=15, problem_type=None)
```

| Parameter | Behavior |
|---|---|
| `sample` | In small mode, `None` uses every loaded row. In large mode, `None` uses the loader's `chunksize`, which defaults to 10,000. A positive integer sets the limit for this call. |
| `target` | Optional prediction-target column. NowEDA infers classification or regression from that column, but never chooses a target silently. |
| `max_plots` | Maximum number of individual chart panels, including panels inside a subplot grid. Must be a positive integer. |
| `problem_type` | With a target, choose `"classification"` or `"regression"` to override inference. For example, use `df.viz_eda(target="tickets", problem_type="regression")` to predict a small integer count. |

`max_plots` is a budget rather than a promise that every panel will be used.
NowEDA may generate fewer panels when the dataset does not contain suitable
numeric, categorical, missing, outlier, or temporal signals.

## General diagnostics

Without a target, `viz_eda()` selects applicable views of the dataset's
structure. These can include:

- ranked numeric and categorical distributions;
- missing-value rates;
- numeric correlations and the strongest numeric relationships;
- outlier prevalence;
- feature-scale differences;
- categorical association using Cramér's V; and
- temporal relationships when datetime and numeric fields are available; and
- an exploratory PCA projection with a K-Means preview and silhouette scores.

The method excludes detected PII and likely identifier columns from feature
diagnostics. This reduces noisy charts and helps avoid displaying sensitive
values, but it does not replace a privacy review.

## Classification diagnostics

When the target is categorical, boolean, or a low-cardinality integer,
`viz_eda()` adds classification-focused panels such as:

- target class counts;
- numeric distributions split by class; and
- class shares across categorical feature values;
- a one-feature logistic probability curve for binary targets; and
- three views of the same two features: the observed classes, a straight SVM
  boundary, and a curved SVM boundary. Boolean features appear as groups with
  their observed class shares and row counts.

The returned evidence can flag class imbalance, weak univariate separation,
possible leakage, approximately linear structure, and curved or threshold-like
structure. These are starting points for model comparison. For example, visible
linear structure may justify testing logistic regression or a linear SVM as a
baseline, while threshold-like structure may justify comparing tree-based or
nonlinear-kernel models.

**How to read the boundary charts.** Start with the dots on the left. Their
colors show the actual classes. The middle and right panels shade the class
each model predicts. A cross marks a wrong prediction on a held-out row.
Compare where the crosses fall. If the curved boundary corrects mistakes in a
particular region, that gives you a reason to test it on more data.

Both models use the same two features and the same rows. Balanced accuracy
averages the fraction correctly identified within each class, so a rare class
gets equal weight. The axes zoom to the central 98% of each feature. The score
includes valid held-out rows outside that view.

## Regression diagnostics

When the target is continuous numeric data, `viz_eda()` adds:

- the target distribution;
- feature-versus-target scatter plots;
- a linear trend and binned target means; and
- mean target values across categorical feature groups; and
- a fitted linear-regression baseline with validation residuals.

Roughly straight, monotonic relationships can support a linear-regression
baseline. Curves, thresholds, and plateaus suggest testing transformations or
nonlinear estimators. Final selection still depends on leakage-safe validation,
residual behavior, and prediction metrics.

## Fitted visual baselines

The regression, logistic, SVM, and K-Means overlays fit small diagnostic
estimators on deterministic bounded samples. Supervised diagnostics reserve
about a quarter of distinct rows for validation, keeping every exact copy in
the same split. The resulting share of rows can vary when there are duplicates.
Only training rows choose features, fit scaling, and fit the models. The score
uses held-out rows with complete values for those features. The result records
`validation_split`, `training_rows`, and `validation_rows` per supervised model.
The fit uses up to 2,000 rows for classification or 3,000 for regression.
Classification uses a stratified split and requires at least five distinct rows
per class in the diagnostic sample. For repeated customers with different
records or time-ordered predictions, evaluate your chosen model with a
customer- or time-based split. K-Means compares silhouette scores over a small
range of `k` values.

These scores describe the displayed feature projection and sample. They are
not expected production performance, a full benchmark, hyperparameter search,
or permission to use a feature that will not exist at prediction time. The
estimators are discarded after rendering.

## Returned result

`viz_eda()` renders the charts and returns a concise dictionary-like
`VizResult`. Keep it when you want to inspect the evidence or reuse the figures.

```python
visuals = df.viz_eda(target="fraud_flag", max_plots=15)

print(visuals["problem_type"])
print(visuals["target_summary"])
print(visuals["associations"][:5])
print(visuals["model_signals"])
print(visuals["diagnostic_models"])
print(visuals["scope"])

first_figure = visuals["figures"][0]
```

Useful fields include:

| Field | Meaning |
|---|---|
| `target` | Selected target column label, or `None` |
| `problem_type` | Inferred or explicitly selected `classification` or `regression` for a target. Otherwise `None`. |
| `target_summary` | Observed labels, missingness, inferred type reason, and class or numeric summary |
| `associations` | Ranked univariate feature-target evidence, or general feature rankings without a target |
| `numeric_features` / `categorical_features` / `datetime_features` | Candidate features by type |
| `selected_features` | Fields used in rendered panels |
| `excluded_features` | Likely identifiers, detected PII, and unsupported fields omitted from feature diagnostics |
| `leakage_candidates` | Feature labels to review for possible leakage |
| `feature_shapes` / `numeric_scales` | Supported linear or nonlinear target relationships and standard deviations of numeric features |
| `supported_features` | Screened single-feature relationships with a `pattern` and a descriptive effect `strength` from 0 to 1 |
| `plot_titles` / `figures` | Generated panel groups and Matplotlib figures |
| `model_signals` | Cautious, data-specific interpretations for model families to validate |
| `diagnostic_models` | Disposable fitted baseline, selected features, fitted rows, validation metric, score, and projection scope |
| `observations` | Other findings such as imbalance or feature-scale differences |
| `scope` | Source rows, sampled rows when applicable, and whether results are sample-based |
| `plots_generated` / `max_plots` | Used panel count and requested panel budget |

## Sampling and large mode

Small mode uses all loaded rows unless `sample=` is supplied:

```python
from noweda import read_eda

df = read_eda("data.csv")
visuals = df.viz_eda(target="churned", sample=25_000)
```

Large mode keeps the source on disk and uses 10,000 rows by default. Change the
sample explicitly when the analysis needs a different speed-versus-coverage
tradeoff:

```python
from noweda import read_eda

data = read_eda("large.csv", mode="large")
visuals = data.viz_eda(
    target="churned",
    sample=50_000,
    max_plots=15,
)

print(visuals["scope"])
```

Large-mode output announces the sample size, and `scope["sample_based"]`
identifies whether the result represents a sample. Large mode draws rows from across the file with a fixed seed. A small sample can
still miss a rare class. Increase `sample` to explore it in more detail.

## How this relates to `ml_eda()`

`ml_eda(target=...)` reuses the same association and model-shape evidence in its
structured plan. Its evidence follows the `features` and `problem_type` you
choose for `ml_eda()`.

```python
plan = df.ml_eda(target="fraud_flag", plan=True)
print(plan["visual_diagnostics"]["model_signals"])
```

`ml_eda()` remains model-free. `viz_eda()` may fit the disposable visual baselines
described above, but does not return a production estimator or claim expected
accuracy. Use their output to choose sensible candidates and preprocessing,
then compare those candidates with validation that matches the real prediction
task.
