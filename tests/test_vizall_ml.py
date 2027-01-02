import warnings

import numpy as np
import pandas as pd
import pytest
import noweda  # noqa: F401  # Register the pandas accessors for isolated runs.


pytest.importorskip("matplotlib")
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt


@pytest.fixture(autouse=True)
def _close_figures(monkeypatch):
    monkeypatch.setattr(plt, "show", lambda: None)
    yield
    plt.close("all")


def _classification_frame(rows=240):
    rng = np.random.RandomState(7)
    signal = rng.normal(size=rows)
    return pd.DataFrame({
        "customer_id": np.arange(rows),
        "email": ["person{}@example.org".format(index) for index in range(rows)],
        "linear_signal": signal,
        "curved_signal": signal ** 2,
        "segment": np.where(signal > 0.5, "high", np.where(signal < -0.5, "low", "mid")),
        "fraud_flag": (signal + rng.normal(scale=0.35, size=rows) > 0).astype(int),
    })


def test_vizall_returns_ranked_classification_diagnostics():
    frame = _classification_frame()

    result = frame.eda.vizall(target="fraud_flag", max_plots=7)

    assert result["problem_type"] == "classification"
    assert result["target"] == "fraud_flag"
    assert result["plots_generated"] <= 7
    assert "Target class distribution" in result["plot_titles"]
    assert "customer_id" in result["excluded_features"]
    assert "email" in result["excluded_features"]
    assert "fraud_flag" not in result["selected_features"]
    assert result["model_signals"]
    assert len(result["figures"]) <= result["plots_generated"]


def test_vizall_fits_logistic_and_svm_visual_baselines():
    pytest.importorskip("sklearn")
    frame = _classification_frame(rows=360)

    result = frame.eda.vizall(target="fraud_flag", max_plots=10)

    models = {item["model"] for item in result["diagnostic_models"]}
    assert {"logistic_regression", "linear_svm", "rbf_svm"} <= models
    assert "Logistic probability curve" in result["plot_titles"]
    assert "Linear and nonlinear SVM boundaries" in result["plot_titles"]
    assert all("validation_score" in item for item in result["diagnostic_models"])
    assert all(item["validation_split"] == "stratified holdout" for item in result["diagnostic_models"])


@pytest.mark.parametrize("problem_type", ["classification", "regression"])
def test_diagnostic_holdout_keeps_exact_copies_together(problem_type):
    from noweda.visualization import _diagnostic_split, _sklearn_tools

    pytest.importorskip("sklearn")
    values = np.arange(40)
    if problem_type == "classification":
        target = pd.Categorical(values % 2, categories=[0, 1, 2])
    else:
        target = values * 1.5
    distinct = pd.DataFrame({"feature": values, "mostly_missing": np.nan, "target": target})
    frame = pd.concat([distinct] * 5)
    train, validation = _diagnostic_split(frame, "target", problem_type, _sklearn_tools())

    assert len(train) + len(validation) == len(frame)
    assert set(train["feature"]).isdisjoint(validation["feature"])
    if problem_type == "classification":
        assert set(train["target"]) == set(validation["target"]) == {0, 1}


def test_vizall_skips_validation_when_a_class_has_too_few_distinct_rows(capsys):
    pytest.importorskip("sklearn")
    distinct = pd.DataFrame({"feature": np.arange(30), "target": [0] * 29 + [1]})
    frame = pd.concat([distinct] * 10, ignore_index=True)

    result = frame.viz_eda(target="target", max_plots=4)

    assert not result["diagnostic_models"]
    assert "enough distinct labeled rows" in capsys.readouterr().out


def test_vizall_prefers_nonlinear_feature_for_svm_boundary():
    pytest.importorskip("sklearn")
    rng = np.random.RandomState(17)
    rows = 2_000
    linear = rng.normal(size=rows)
    curved = rng.normal(size=rows)
    target = ((linear ** 2 + curved ** 2) > 2.0).astype(int)
    frame = pd.DataFrame({
        "linear_feature": linear,
        "curved_feature": curved,
        "target": target,
    })

    result = frame.eda.vizall(target="target", max_plots=10)

    assert "nonlinear" in result["feature_shapes"].values()
    svm_models = [
        item for item in result["diagnostic_models"]
        if item["model"] in {"linear_svm", "rbf_svm"}
    ]
    assert svm_models
    assert all(
        any(result["feature_shapes"].get(feature) == "nonlinear" for feature in item["features"])
        for item in svm_models
    )


def test_vizall_fitted_diagnostics_ignore_nonfinite_rows():
    pytest.importorskip("sklearn")
    frame = _classification_frame(rows=400)
    frame.loc[0, "linear_signal"] = np.inf
    frame.loc[1, "curved_signal"] = -np.inf

    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        result = frame.eda.vizall(target="fraud_flag", max_plots=10)

    assert result["diagnostic_models"]
    assert all(np.isfinite(item["validation_score"]) for item in result["diagnostic_models"])


def test_vizall_regression_ignores_nonfinite_target_rows():
    pytest.importorskip("sklearn")
    rng = np.random.RandomState(23)
    feature = np.linspace(-3, 3, 300)
    target = 2.5 * feature + rng.normal(scale=2.0, size=len(feature))
    target[[0, 1]] = [np.inf, -np.inf]
    frame = pd.DataFrame({"feature": feature, "target": target})

    with warnings.catch_warnings():
        warnings.simplefilter("ignore", RuntimeWarning)
        result = frame.eda.vizall(target="target", max_plots=5)

    assert result["target_summary"]["observed"] == 298
    assert result["diagnostic_models"][0]["model"] == "linear_regression"
    assert np.isfinite(result["diagnostic_models"][0]["validation_score"])


def test_vizall_returns_regression_relationships_and_signals():
    rng = np.random.RandomState(11)
    feature = np.linspace(-3, 3, 240)
    frame = pd.DataFrame({
        "feature": feature,
        "category": np.where(feature > 0, "positive", "negative"),
        "target": 4 * feature + rng.normal(scale=0.4, size=len(feature)),
    })

    result = frame.eda.vizall(target="target", max_plots=5)

    assert result["problem_type"] == "regression"
    assert "Regression target distribution" in result["plot_titles"]
    assert result["associations"][0]["column"] == "feature"
    assert any("linear regression" in signal for signal in result["model_signals"])
    assert result["diagnostic_models"][0]["model"] == "linear_regression"
    assert "Linear regression fit and residuals" in result["plot_titles"]
    assert result["plots_generated"] <= 5


def test_vizall_adds_exploratory_kmeans_projection_without_target():
    pytest.importorskip("sklearn")
    rng = np.random.RandomState(21)
    rows = []
    for center in [(-4, -4), (0, 4), (4, -2)]:
        cloud = rng.normal(loc=center, scale=0.45, size=(100, 2))
        rows.append(cloud)
    points = np.vstack(rows)
    frame = pd.DataFrame({
        "feature_one": points[:, 0],
        "feature_two": points[:, 1],
        "feature_three": points[:, 0] + rng.normal(scale=0.2, size=len(points)),
    })

    result = frame.eda.vizall(max_plots=2)

    assert result["plot_titles"] == ["PCA and K-Means cluster diagnostic"]
    assert result["plots_generated"] == 2
    diagnostic = result["diagnostic_models"][0]
    assert diagnostic["model"] == "kmeans_pca_preview"
    assert diagnostic["validation_metric"] == "silhouette"
    assert 2 <= diagnostic["best_k"] <= 6


@pytest.mark.parametrize("second", ["height", "0"])
def test_cluster_preview_preserves_mixed_column_labels(second):
    pytest.importorskip("sklearn")
    frame = pd.DataFrame({0: np.arange(60) % 12, second: np.arange(60) % 15})
    original = frame.copy(deep=True)
    control = frame.rename(columns={0: "first", second: "second"})

    expected = control.viz_eda(max_plots=2)
    result = frame.viz_eda(max_plots=2)

    assert result["plot_titles"] == expected["plot_titles"] == ["PCA and K-Means cluster diagnostic"]
    diagnostic = result["diagnostic_models"][0]
    reference = expected["diagnostic_models"][0]
    assert set(diagnostic["features"]) == {0, second}
    assert diagnostic["best_k"] == reference["best_k"]
    assert diagnostic["scores_by_k"] == pytest.approx(reference["scores_by_k"])
    pd.testing.assert_frame_equal(frame, original)


@pytest.mark.parametrize("dtype", ["Int64", "UInt64"])
def test_viz_eda_cluster_preview_accepts_nullable_integer_medians(dtype):
    pytest.importorskip("sklearn")
    frame = pd.DataFrame({
        "a": pd.array([*range(50), None], dtype=dtype),
        "b": np.arange(51.) % 13,
    })
    before = frame.copy(deep=True)

    result = frame.viz_eda()

    assert "PCA and K-Means cluster diagnostic" in result["plot_titles"]
    assert result["plots_generated"] > 0
    pd.testing.assert_frame_equal(frame, before)


def test_viz_eda_skips_kmeans_candidate_with_missing_sample_cluster():
    pytest.importorskip("sklearn")
    frame = pd.DataFrame({
        "a": np.r_[np.arange(2000.) % 13, 1e6],
        "b": np.arange(2001.) % 17,
    })

    result = frame.viz_eda()

    diagnostic = next(
        item for item in result["diagnostic_models"]
        if item["model"] == "kmeans_pca_preview"
    )
    scores = diagnostic["scores_by_k"]
    assert scores
    assert 2 not in scores
    assert all(np.isfinite(score) for score in scores.values())
    assert diagnostic["best_k"] in scores
    assert diagnostic["validation_score"] == max(scores.values())
    assert "PCA and K-Means cluster diagnostic" in result["plot_titles"]
    assert len(result["plot_titles"]) > 1


def test_vizall_plot_budget_counts_panels_not_only_figures():
    frame = _classification_frame()

    result = frame.eda.vizall(target="fraud_flag", max_plots=3)

    assert result["plots_generated"] == 3
    assert sum(len(figure.axes) for figure in result["figures"]) >= 3


@pytest.mark.parametrize("value", [0, -1, True, 2.5, "10"])
def test_vizall_rejects_invalid_plot_budget(value):
    frame = pd.DataFrame({"feature": [1, 2, 3], "target": [0, 1, 0]})

    with pytest.raises(ValueError, match="max_plots must be a positive integer"):
        frame.eda.vizall(target="target", max_plots=value)


@pytest.mark.parametrize("target", [[1] * 6, ["yes"] * 6, ["yes", None] * 3])
def test_viz_eda_explains_a_target_with_one_class(target):
    frame = pd.DataFrame({"x": [1, 4, 2, 1, 5, 3], "group": list("aabbab"), "y": target})

    result = frame.viz_eda(target="y", problem_type="classification", max_plots=4)

    assert result["target_summary"]["classes"] == 1
    assert "Target class distribution" in result["plot_titles"]
    rows = frame["y"].count()
    assert len(result["model_signals"]) == 1
    signal = result["model_signals"][0]
    assert signal.startswith(f"All {rows} labeled rows have the same class: {target[0]}.")
    assert "at least two classes" in signal
    assert "stratified" not in " ".join(result["model_signals"] + result["observations"])


def test_viz_eda_keeps_validation_advice_for_two_classes():
    frame = pd.DataFrame({"x": range(40), "y": [0, 1] * 20})

    signals = " ".join(frame.viz_eda(target="y", max_plots=1)["model_signals"])

    assert "stratified validation" in signals
    assert "same class" not in signals


def test_vizall_rejects_missing_or_empty_target():
    frame = pd.DataFrame({"feature": [1, 2, 3], "target": [None, None, None]})

    with pytest.raises(ValueError, match="Target column not found"):
        frame.eda.vizall(target="missing")
    with pytest.raises(ValueError, match="has no observed values"):
        frame.eda.vizall(target="target")


@pytest.mark.parametrize(("max_plots", "selected"), [(1, []), (2, ["x"])])
def test_association_observation_does_not_claim_a_displayed_panel(max_plots, selected):
    frame = pd.DataFrame({"x": [1, 4, 2, 1], "y": [0, 1, 0, 1]})
    view = frame.viz_eda(target="y", max_plots=max_plots)
    assert view["plots_generated"] == max_plots
    assert view["selected_features"] == selected
    assert "Strongest measured univariate association: x (0.41)." in view["observations"]
    assert not any("displayed" in note for note in view["observations"])


def test_vizall_sampling_scope_is_returned(capsys):
    frame = _classification_frame(rows=100)

    result = frame.eda.vizall(sample=40, target="fraud_flag", max_plots=2)

    assert result["scope"] == {"rows": 100, "sample_rows": 40, "sample_based": True}
    assert "40 of 100 rows" in capsys.readouterr().out


def test_vizall_preserves_the_notebook_plot_style(monkeypatch):
    frame = _classification_frame(rows=40)
    caller_color = "#f2f2f2"
    with plt.rc_context({"axes.facecolor": caller_color}):
        result = frame.viz_eda(target="fraud_flag", max_plots=1)
        assert result["figures"][0].axes[0].get_facecolor() == matplotlib.colors.to_rgba("black")
        assert plt.rcParams["axes.facecolor"] == caller_color

        def fail_plot(*args, **kwargs):
            raise RuntimeError("unable to create figure")

        monkeypatch.setattr(plt, "subplots", fail_plot)
        with pytest.raises(RuntimeError, match="unable to create figure"):
            frame.viz_eda(target="fraud_flag", max_plots=1)
        assert plt.rcParams["axes.facecolor"] == caller_color


@pytest.mark.parametrize("empty", [
    [None, float("nan"), None], [np.inf, -np.inf, None], pd.array([None] * 3, dtype="Int64"),
])
def test_viz_eda_skips_histograms_without_finite_values(empty):
    frame = pd.DataFrame({"empty": empty})
    frame["empty"] = frame["empty"].astype("Int64" if hasattr(empty, "dtype") else float)

    alone = frame.viz_eda()

    assert alone["plot_titles"] == ["Missing values"]
    assert alone["plots_generated"] == 1

    frame["amount"] = [1.0, 2.0, 5.0]
    both = frame.viz_eda()
    histograms = both["figures"][both["plot_titles"].index("Selected numeric distributions")]
    assert [axis.get_title() for axis in histograms.axes if axis.patches] == ["amount"]
    assert both["plots_generated"] == sum(
        sum(axis.get_label() != "<colorbar>" and axis.get_visible() for axis in figure.axes)
        for figure in both["figures"]
    )


def test_vizall_can_override_integer_target_inference():
    frame = _classification_frame(rows=100)

    result = frame.viz_eda(
        target="fraud_flag", problem_type="regression", sample=60, max_plots=1
    )

    assert result["problem_type"] == "regression"
    assert result["plot_titles"] == ["Regression target distribution"]
    assert result["scope"]["sample_rows"] == 60


@pytest.mark.parametrize(("target", "problem_type", "message"), [
    (None, "regression", "requires target="),
    ("label", "clustering", "problem_type must be"),
    ("label", "regression", "requires a numeric, non-boolean target"),
])
def test_vizall_rejects_incompatible_task_overrides(target, problem_type, message):
    frame = pd.DataFrame({"label": ["a", "b"]})

    with pytest.raises(ValueError, match=message):
        frame.viz_eda(target=target, problem_type=problem_type)


def test_large_vizall_forwards_target_and_plot_budget(tmp_path):
    import noweda as eda

    path = tmp_path / "classification.csv"
    _classification_frame(rows=80).to_csv(path, index=False)

    result = eda.read(path, mode="large", chunksize=30).viz_eda(
        target="fraud_flag", max_plots=4, sample=30, problem_type="regression"
    )

    assert result["problem_type"] == "regression"
    assert result["plots_generated"] <= 4
    assert result["scope"] == {"rows": 80, "sample_rows": 30, "sample_based": True}


@pytest.mark.parametrize("label", [float("nan"), 0, "amount"])
def test_viz_eda_scores_a_feature_with_any_column_label(label):
    frame = pd.DataFrame({
        label: [2, 4, 5, 8, 1, 3, 4, 5], "other": [1, None, 3, 4, 4, 2, 1, 1],
        "y": [0, 0, 1, 0, 1, 1, 1, 0],
    })

    result = frame.viz_eda(target="y", max_plots=4)

    chart = result["figures"][result["plot_titles"].index("Top numeric target relationships")]
    named = frame.rename(columns={label: "amount"}) if label == label else frame.set_axis(["amount", "other", "y"], axis=1)
    scores = {item["column"]: item["score"] for item in named.viz_eda(target="y", max_plots=1)["associations"]}
    titles = {axis.get_title() for axis in chart.axes if axis.get_title()}
    assert titles == {f"{label} (association {scores['amount']:.2f})", f"other (association {scores['other']:.2f})"}


def test_vizall_supports_mixed_hashable_column_labels():
    frame = pd.DataFrame({
        ("feature", "one"): np.arange(60, dtype=float),
        "feature_two": np.arange(60, dtype=float) ** 2,
        ("target", "flag"): [0, 1] * 30,
    })

    result = frame.eda.vizall(target=("target", "flag"), max_plots=5)

    assert result["problem_type"] == "classification"
    assert result["target"] == ("target", "flag")


def test_mlall_reuses_visual_diagnostic_evidence():
    frame = _classification_frame()

    plan = frame.eda.mlall(target="fraud_flag", plan=True)

    assert plan["visual_diagnostics"]["problem_type"] == "classification"
    assert plan["visual_diagnostics"]["associations"]
    assert plan["visual_diagnostics"]["model_signals"]


def test_vizall_flags_near_deterministic_features_as_possible_leakage():
    target = np.array([0, 1] * 80)
    frame = pd.DataFrame({
        "leaked_score": target.astype(float),
        "ordinary_feature": np.linspace(0, 1, len(target)),
        "target": target,
    })

    result = frame.eda.vizall(target="target", max_plots=3)

    assert any("Possible target leakage" in signal for signal in result["model_signals"])


def test_vizall_excludes_leakage_from_fitted_diagnostics():
    pytest.importorskip("sklearn")
    rng = np.random.RandomState(4)
    signal_one = rng.normal(size=300)
    signal_two = rng.normal(size=300)
    target = (signal_one + 0.4 * signal_two > 0).astype(int)
    frame = pd.DataFrame({
        "target_probability": target.astype(float),
        "signal_one": signal_one,
        "signal_two": signal_two,
        "target": target,
    })

    result = frame.eda.vizall(target="target", max_plots=10)

    assert "target_probability" in result["leakage_candidates"]
    assert result["diagnostic_models"]
    assert all(
        "target_probability" not in item["features"]
        for item in result["diagnostic_models"]
    )


def test_vizall_ignores_unused_target_categories_for_imbalance():
    labels = pd.Categorical(["a", "b"] * 40, categories=["a", "b", "unused"])
    frame = pd.DataFrame({"feature": np.arange(80), "target": labels})

    result = frame.eda.vizall(target="target", max_plots=2)

    assert result["target_summary"]["classes"] == 2
    assert not any("Class imbalance" in item for item in result["observations"])


def test_mlall_visual_evidence_honors_selected_task_and_features():
    frame = pd.DataFrame({
        "sales": np.linspace(0, 2, 120), "rating": [1, 2, 3, 4] * 30,
        "future_outcome": [1, 2, 3, 4] * 30,
    })
    plan = frame.eda.mlall(target="rating", problem_type="regression", features=["sales"], plan=True)
    evidence = plan["visual_diagnostics"]
    assert evidence["problem_type"] == "regression"
    assert [item["column"] for item in evidence["associations"]] == ["sales"]
    assert "future_outcome" not in str(evidence)


def test_model_feature_selection_cannot_use_validation_labels():
    from sklearn.model_selection import train_test_split

    rng = np.random.RandomState(8)
    y = rng.normal(size=240)
    _, holdout = train_test_split(np.arange(len(y)), test_size=0.25, random_state=42)
    # On training rows this is a copy of the target. On all rows it looks like
    # an ordinary strong predictor. Only training rows should drive selection.
    proxy = y.copy()
    proxy[holdout] = rng.normal(size=len(holdout))
    frame = pd.DataFrame({"proxy": proxy, "input": y + rng.normal(size=len(y)) * 2, "outcome": y},
                         index=[0] * len(y))
    result = frame.eda.vizall(target="outcome", max_plots=3)
    assert result["associations"][0]["column"] == "proxy"
    model, = result["diagnostic_models"]
    assert model["features"] == ["input"]
    assert model["validation_rows"] == len(holdout)


@pytest.mark.parametrize("dtype", ["bool", "boolean"])
def test_boolean_feature_shows_observed_shares_and_group_sizes(dtype, monkeypatch):
    def unavailable_pandas_plot(*args, **kwargs):
        raise ImportError("pandas plotting backend is unavailable")

    monkeypatch.setattr(pd.DataFrame, "plot", unavailable_pandas_plot)
    feature = pd.Series([True, False] * 30, dtype=dtype)
    if dtype == "boolean":
        feature.iloc[0] = pd.NA
    frame = pd.DataFrame({"member": feature, "renewed": [0, 0, 1, 1] * 15})
    frame.index = [0] * len(frame)
    result = frame.eda.vizall(target="renewed", max_plots=2)
    assert result["categorical_features"] == ["member"]
    ax = result["figures"][1].axes[0]
    assert ax.get_ylabel() == "Observed class share"
    assert [label.get_text() for label in ax.get_xticklabels()] == [
        "False (n=30)", "True (n={})".format(feature.sum())
    ]
    assert [item.get_text() for item in ax.get_legend().get_texts()] == ["0", "1"]
    np.testing.assert_allclose(
        [sum(series.patches[group].get_height() for series in ax.containers) for group in range(2)],
        [1, 1],
    )


def test_svm_comparison_draws_same_held_out_rows_and_marks_mistakes():
    frame = _classification_frame(rows=360)
    result = frame.eda.vizall(target="fraud_flag", max_plots=5)
    models = [m for m in result["diagnostic_models"] if m["model"] in {"linear_svm", "rbf_svm"}]
    assert len(models) == 2
    assert models[0]["features"] == models[1]["features"]
    assert [m["validation_rows"] for m in models] == [90, 90]
    fig = result["figures"][result["plot_titles"].index("Linear and nonlinear SVM boundaries")]
    observed, linear, curved = fig.axes
    assert result["plots_generated"] == 5
    for ax in (linear, curved):
        assert ax.get_xlim() == observed.get_xlim()
        for group in observed.collections:
            shown = next(item for item in ax.collections if item.get_label() == group.get_label())
            np.testing.assert_array_equal(shown.get_offsets(), group.get_offsets())
        assert len(ax.collections[-1].get_offsets()) > 0


def test_bounded_classifier_diagnostics_keep_rare_observed_classes():
    rng = np.random.RandomState(23)
    frame = pd.DataFrame({
        "activity": rng.normal(size=6000),
        "outcome": [None] * 10 + ["ordinary"] * 5985 + ["rare"] * 5,
    })
    result = frame.eda.vizall(target="outcome", max_plots=2)
    model, = result["diagnostic_models"]
    assert model["model"] == "logistic_regression"
    assert model["rows"] == 2000


@pytest.mark.parametrize(("frame", "title", "undefined"), [
    ({"a": [1.0, 1.0, 1.0, 1.0], "b": [1.0, 3.0, 2.0, 1.0]}, "Correlation heatmap", 3),
    ({"a": ["a"] * 4, "b": ["a", "b", "c", "c"]}, "Categorical association", 2),
])
def test_heatmaps_label_unavailable_values_in_a_readable_color(frame, title, undefined):
    view = pd.DataFrame(frame).viz_eda()
    axis = view["figures"][view["plot_titles"].index(title)].axes[0]
    labels = {text.get_position(): text for text in axis.texts}
    unavailable = [text for text in labels.values() if text.get_text() == "N/A"]
    assert len(labels) == 4 and len(unavailable) == undefined
    assert labels[(1, 0)] in unavailable and labels[(0, 1)] in unavailable
    assert {text.get_text() for text in labels.values()} == {"N/A", "1.00"}
    background = np.array(matplotlib.colors.to_rgb(axis.get_facecolor()))
    for text in unavailable:
        assert np.abs(np.array(matplotlib.colors.to_rgb(text.get_color())) - background).min() > 0.5
    # The matrix keeps the undefined values.
    assert np.ma.masked_invalid(axis.images[0].get_array()).mask.sum() == undefined
