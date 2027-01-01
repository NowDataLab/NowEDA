"""Tests for the single-method task-aware ML guidance API."""

import numpy as np
import pandas as pd
import pytest

import noweda  # noqa: F401 - registers the DataFrame accessor
from noweda.ml_tasks import PROBLEM_TYPES, build_ml_guidance


def _names(result):
    return [item["name"] for item in result["recommendations"]]


def _plan(df, *args, **kwargs):
    """Use the public structured-result option without duplicating test noise."""
    kwargs["plan"] = True
    return df.ml_eda(*args, **kwargs)


def test_mlall_is_the_only_public_ml_guidance_method():
    df = pd.DataFrame({"amount": [10, 20, 30]})
    assert hasattr(df.eda, "mlall")
    assert not hasattr(df.eda, "ml_plan")


def test_mlall_without_objective_assesses_dataset_and_returns_plan_on_request(capsys):
    df = pd.DataFrame({
        "customer_id": range(1000, 1040),
        "amount": np.arange(40, dtype=float),
        "frequency": np.arange(40) % 5,
        "country": ["us", "ca"] * 20,
    })

    result = _plan(df)
    output = capsys.readouterr().out

    assert result["problem_type"] is None
    assert result["supervised_unavailable"] is False
    assert "Requested supervised task is not ready" not in output
    assert result["assessment"]["unsupervised_readiness"] == "high"
    assert result["assessment"]["supervised_readiness"] == "not_assessed"
    assert "customer_id" in result["assessment"]["likely_identifiers"]
    assert "amount" in result["assessment"]["usable_features"]
    assert all(direction["problem_type"] in PROBLEM_TYPES for direction in result["assessment"]["directions"])
    assert "Dataset ML assessment" in output
    assert "Recommended analytical directions" in output
    assert "Estimated fit:" in output
    assert "/10" in output


def test_mlall_default_prints_without_returning_a_plan(capsys):
    df = pd.DataFrame({"x": range(40), "y": np.arange(40) % 5})

    result = df.eda.mlall()
    output = capsys.readouterr().out

    assert result is None
    assert "Dataset ML assessment" in output


@pytest.mark.parametrize(
    "data, usable",
    [
        ({"x": [], "y": []}, []),
        ({"x": [np.nan] * 4, "y": [None] * 4}, []),
        ({"x": [1] * 4, "y": ["a", None] * 2}, []),
        ({"x": range(4), "y": [1, None, None, None]}, ["x"]),
    ],
)
def test_automatic_assessment_needs_two_varying_features(data, usable, capsys):
    result = _plan(pd.DataFrame(data))
    output = capsys.readouterr().out

    assert result["features"] == result["assessment"]["usable_features"] == usable
    assert result["assessment"]["unsupervised_readiness"] == "low"
    assert result["assessment"]["directions"] == []
    assert result["recommendations"] == []
    assert "fewer than two distinct usable values" in output
    assert "Estimated fit:" not in output


def test_automatic_assessment_profiles_only_varying_features():
    df = pd.DataFrame({
        "amount": range(40),
        "missing": [np.nan] * 40,
        "constant": ["a"] * 40,
        "region": ["north", "south"] * 20,
    })

    result = _plan(df)

    assert result["features"] == ["amount", "region"]
    assert result["assessment"]["unsupervised_readiness"] == "high"
    assert result["assessment"]["directions"]
    assert result["recommendations"] == _plan(df[["amount", "region"]])["recommendations"]


def test_automatic_assessment_requires_distinct_finite_numeric_values():
    df = pd.DataFrame({
        "x": [np.inf, -np.inf, np.nan, np.nan],
        "y": pd.Series([1, 1, np.inf, None], dtype="Float64"),
        "z": [1, 2, -np.inf, np.nan],
        "object_values": pd.Series([np.inf, -np.inf, pd.NA, None], dtype=object),
        "categories": pd.Categorical([1, 1, np.inf, None]),
    })

    with np.errstate(invalid="ignore"):
        result = _plan(df)

    assert result["features"] == ["z"]
    assert result["assessment"]["unsupervised_readiness"] == "low"
    assert result["recommendations"] == []


def test_automatic_assessment_lists_only_possible_targets_not_selected_ones():
    df = pd.DataFrame({
        "amount": np.arange(40, dtype=float),
        "account_age": np.arange(40) % 10,
        "fraud_flag": [0] * 30 + [1] * 10,
    })

    result = _plan(df)
    candidate = result["assessment"]["target_candidates"][0]

    assert result["target"] is None
    assert candidate["column"] == "fraud_flag"
    assert candidate["problem_type"] == "classification"
    assert candidate["readiness"] == "ready"
    assert "fraud_flag" in result["assessment"]["excluded_candidate_targets"]


def test_binary_classification_is_inferred_and_target_is_excluded():
    df = pd.DataFrame({
        "amount": np.arange(40, dtype=float),
        "channel": ["web", "store"] * 20,
        "fraud_flag": [0] * 30 + [1] * 10,
    })

    result = _plan(df, target="fraud_flag")

    assert result["problem_type"] == "classification"
    assert result["problem_subtype"] == "binary"
    assert result["inferred"] is True
    assert "two distinct numeric" in result["inference_reason"]
    assert result["features"] == ["amount", "channel"]
    assert result["target_summary"]["class_counts"] == {"0": 30, "1": 10}
    assert result["target_summary"]["readiness"] == "ready"
    assert any("2:1" in warning for warning in result["warnings"])
    assert any("precision-recall AUC" in item for item in result["evaluation"])
    assert "Logistic Regression" in _names(result)
    assert not any("Regressor" in name for name in _names(result))


def test_ml_eda_prints_evidence_before_numeric_scores(capsys):
    rng = np.random.default_rng(42)
    x = rng.normal(size=600)
    df = pd.DataFrame({"x": x, "label": (x + rng.normal(size=len(x)) > 0).astype(int)})

    result = _plan(df, target="label")
    output = capsys.readouterr().out

    score = result["recommendations"][0]["score"]
    assert f"{score:.1f}/10" in output
    assert "★" not in output and "☆" not in output
    assert output.index("What the selected features suggest") < output.index("Candidate methods")
    assert "no models were trained or measured" in output


def test_ml_eda_ranking_responds_to_boundary_shape_and_shuffled_labels(capsys):
    rng = np.random.default_rng(17)
    x, y = rng.normal(size=(2, 1000))
    linear = (1.2 * x - y + rng.normal(scale=0.4, size=len(x)) > 0).astype(int)
    curved = (x ** 2 + y ** 2 + rng.normal(scale=0.2, size=len(x)) > 2).astype(int)

    def analyze(labels):
        return _plan(pd.DataFrame({"x": x, "y": y, "label": labels}), target="label")

    straight_plan = analyze(linear)
    curved_plan = analyze(curved)
    assert _names(straight_plan)[0] == "Logistic Regression"
    assert _names(curved_plan)[0] == "Gradient-Boosted Trees"
    for plan in (straight_plan, curved_plan):
        scores = [candidate["score"] for candidate in plan["recommendations"]]
        assert all(0 <= score <= 10 for score in scores)
        assert scores == sorted(scores, reverse=True)

    capsys.readouterr()
    shuffled = analyze(rng.permutation(linear))
    assert _names(shuffled) == ["Logistic Regression"]
    assert shuffled["recommendations"][0]["score"] is None
    assert shuffled["visual_diagnostics"]["supported_features"] == {}
    assert shuffled["visual_diagnostics"]["pairwise_signals"] == []
    output = capsys.readouterr().out
    assert "too limited to rank model families" in output
    assert "Estimated fit:" not in output


def test_ml_eda_regression_scores_strong_curvature_differently_from_a_straight_trend():
    rng = np.random.default_rng(25)
    x = rng.uniform(-3, 3, size=800)
    noise = rng.normal(scale=1.1, size=len(x))
    straight = _plan(pd.DataFrame({"x": x, "label": 2 * x + noise}),
                     target="label", problem_type="regression")
    curved = _plan(pd.DataFrame({"x": x, "label": x ** 2 + noise}),
                   target="label", problem_type="regression")
    assert _names(straight)[0] == "Ridge / Elastic Net Regression"
    assert _names(curved)[0] == "Gradient-Boosted Tree Regressor"
    assert straight["visual_diagnostics"]["feature_shapes"] == {"x": "linear"}
    assert curved["visual_diagnostics"]["feature_shapes"] == {"x": "nonlinear"}


def test_ml_eda_leaves_single_leakage_proxy_unscored():
    rng = np.random.default_rng(23)
    y = rng.normal(size=200)
    result = _plan(pd.DataFrame({"future_total": y, "amount": y}), target="amount")
    assert result["visual_diagnostics"]["leakage_candidates"] == ["future_total"]
    assert result["visual_diagnostics"]["feature_shapes"] == {}
    assert _names(result) == ["Median target baseline"]
    assert result["recommendations"][0]["score"] is None


@pytest.mark.parametrize(
    "problem_type, tree, baseline",
    [
        ("classification", "Random Forest Classifier", "Logistic Regression"),
        ("regression", "Random Forest Regressor", "Ridge / Elastic Net Regression"),
    ],
)
def test_ml_eda_finds_joint_signal_with_weak_individual_features(problem_type, tree, baseline, capsys):
    first = np.tile([False, False, True, True], 80)
    second = np.tile([False, True, False, True], 80)
    outcome = (first != second).astype(int)
    if problem_type == "regression":
        outcome = outcome * 4 + np.random.default_rng(13).normal(scale=0.4, size=len(outcome))
    df = pd.DataFrame({
        "plan_tier": np.where(first, "plus", "basic"),
        "first_visit": second,
        "outcome": outcome,
    }, index=[0] * len(first))

    result = _plan(df, target="outcome", problem_type=problem_type)
    evidence = result["visual_diagnostics"]
    assert evidence["supported_features"] == {}
    signal, = evidence["pairwise_signals"]
    assert set(signal["features"]) == {"plan_tier", "first_visit"}
    assert signal["rows"] == len(first)
    assert signal["strength"] > 0.9
    scores = {item["name"]: item["score"] for item in result["recommendations"]}
    assert scores[tree] == max(scores.values())
    assert scores[tree] > scores[baseline]
    output = capsys.readouterr().out
    assert output.index("show stronger target structure together") < output.index("Candidate methods")


def test_ml_eda_pair_screen_respects_feature_selection_and_excludes_identifiers():
    first = np.tile([0, 0, 1, 1], 60)
    second = np.tile([0, 1, 0, 1], 60)
    df = pd.DataFrame({
        "plan_tier": first,
        "first_visit": second,
        "account_id": second,
        "outcome": first ^ second,
    })
    restricted = _plan(df, target="outcome", features=["plan_tier", "account_id"])
    assert restricted["visual_diagnostics"]["pairwise_signals"] == []
    assert restricted["recommendations"][0]["score"] is None


def test_low_cardinality_integer_target_is_inferred_as_multiclass():
    df = pd.DataFrame({"x": np.arange(60), "label": [0, 1, 2] * 20})

    result = _plan(df, target="label")

    assert result["problem_type"] == "classification"
    assert result["problem_subtype"] == "multiclass"
    assert "low-cardinality integer" in result["inference_reason"]
    assert any("macro F1" in item for item in result["evaluation"])


def test_continuous_numeric_target_is_inferred_as_regression():
    df = pd.DataFrame({
        "x": np.linspace(0, 1, 50),
        "segment": ["a", "b"] * 25,
        "price": np.linspace(12.5, 95.0, 50),
    })

    result = _plan(df, target="price")

    assert result["problem_type"] == "regression"
    assert result["problem_subtype"] == "continuous"
    assert "high-cardinality numeric" in result["inference_reason"]
    assert "Ridge / Elastic Net Regression" in _names(result)
    assert not any("Classifier" in name for name in _names(result))
    assert any("RMSE" in item for item in result["evaluation"])


@pytest.mark.parametrize(
    "problem_type, expected_method, expected_evaluation",
    [
        ("clustering", "K-Means / MiniBatchKMeans", "silhouette"),
        ("anomaly_detection", "Isolation Forest", "alert volume"),
        ("dimensionality_reduction", "PCA", "explained variance"),
    ],
)
def test_unsupervised_tasks_return_task_specific_guidance(
    problem_type, expected_method, expected_evaluation
):
    df = pd.DataFrame({"x": np.arange(40), "y": np.arange(40) % 5})

    result = _plan(df, problem_type=problem_type)

    assert result["target"] is None
    assert expected_method in _names(result)
    assert any(expected_evaluation in item for item in result["evaluation"])
    scores = [candidate["score"] for candidate in result["recommendations"]]
    assert scores == sorted(scores, reverse=True)
    assert all(0 <= score <= 10 for score in scores)


def test_categorical_clustering_prioritizes_a_mixed_type_method(capsys):
    df = pd.DataFrame({
        "region": ["north", "south"] * 20,
        "tier": ["basic", "plus", "premium", "basic"] * 10,
    })
    result = _plan(df, problem_type="clustering")
    output = capsys.readouterr().out
    assert result["recommendations"][0]["name"] == "K-Modes / K-Prototypes"
    assert result["recommendations"][0]["score"] == 9.0
    assert "K-Modes or K-Prototypes" in output
    assert "K-Modes / K-Prototypes" not in output


@pytest.mark.parametrize(
    "alias, expected",
    [
        ("anomaly", "anomaly_detection"),
        ("outlier-detection", "anomaly_detection"),
        ("reduction", "dimensionality_reduction"),
    ],
)
def test_problem_type_aliases(alias, expected):
    df = pd.DataFrame({"x": range(10), "y": range(10, 20)})
    assert _plan(df, problem_type=alias)["problem_type"] == expected


def test_classification_alias_validates_requested_subtype():
    df = pd.DataFrame({"x": range(30), "label": [0, 1, 2] * 10})

    assert _plan(df, target="label", problem_type="multiclass")["problem_subtype"] == "multiclass"
    with pytest.raises(ValueError, match="Requested binary classification"):
        _plan(df, target="label", problem_type="binary")


def test_features_can_be_selected_and_must_not_include_target():
    df = pd.DataFrame({"keep": range(40), "drop": range(40), "label": [0, 1] * 20})

    result = _plan(df, target="label", features=["keep"])
    assert result["features"] == ["keep"]

    with pytest.raises(ValueError, match="target must not"):
        _plan(df, target="label", features=["keep", "label"])
    with pytest.raises(ValueError, match="not found"):
        _plan(df, target="label", features=["missing"])
    with pytest.raises(ValueError, match="at least one"):
        _plan(df, target="label", features=[])
    with pytest.raises(TypeError, match="not a string"):
        _plan(df, target="label", features="keep")


@pytest.mark.parametrize("label", [False, True])
@pytest.mark.parametrize("explicit", [False, True])
def test_boolean_feature_names_select_columns(label, explicit):
    frame = pd.DataFrame({label: [2, 4, 5, 8, 1, 3, 4, 5] * 5, "y": [0, 0, 1, 0, 1, 1, 1, 0] * 5})
    named = frame.rename(columns={label: "amount"})

    plan = frame.ml_eda(target="y", plan=True, features=[label] if explicit else None)
    expected = named.ml_eda(target="y", plan=True, features=["amount"] if explicit else None)

    assert plan["features"] == [label]
    assert plan["recommendations"] == expected["recommendations"]
    assert plan["target_summary"] == expected["target_summary"]


def test_non_string_column_labels_are_supported():
    df = pd.DataFrame({0: range(40), ("outcome", 1): [False, True] * 20})
    result = _plan(df, target=("outcome", 1), features=[0])
    assert result["target"] == ("outcome", 1)
    assert result["features"] == [0]


def test_partial_labels_are_reported_without_claiming_a_model_can_use_unlabeled_rows():
    df = pd.DataFrame({"x": range(100), "label": [0, 1] * 20 + [None] * 60})
    result = _plan(df, target="label", problem_type="classification")
    assert result["target_summary"]["missing"] == 60
    assert result["target_summary"]["label_coverage"] == 0.40
    assert result["target_summary"]["readiness"] == "partial"
    assert any("Supervised training uses those rows only" in warning for warning in result["warnings"])


@pytest.mark.parametrize("rows", [160, 1000])
def test_supervised_scores_ignore_rows_without_targets(rows):
    x = np.arange(100, dtype=float)
    labeled = pd.DataFrame({"x": x, "y": x + 10 * np.sin(x)})
    expected = _plan(labeled, target="y")
    frame = labeled.reindex(range(rows))
    if rows == 1000:
        # Cross the small-data threshold without adding missing predictors.
        frame.loc[100:, "x"] = 42
    plan = _plan(frame, target="y")

    assert expected["recommendations"][0]["score"] is not None
    assert plan["recommendations"] == expected["recommendations"]
    assert plan["preprocessing"][1:] == expected["preprocessing"]
    assert "missing target" in plan["preprocessing"][0]
    assert plan["target_summary"]["usable_observations"] == 100
    assert plan["target_summary"]["label_coverage"] == pytest.approx(100 / rows)
    assert plan["visual_diagnostics"]["target_summary"]["missing"] == rows - 100
    assert frame.report_eda()["dimensions"]["rows"] == rows


@pytest.mark.parametrize("problem_type", ["clustering", "dimensionality_reduction"])
def test_boolean_features_get_the_same_guidance_as_categories(problem_type):
    flags = pd.DataFrame({"a": [True, True, False, False] * 30, "b": [True, False, True, False] * 30})

    plans = [flags.astype(dtype).ml_eda(problem_type=problem_type, plan=True)
             for dtype in ("bool", "boolean", "category")]

    assert plans[0]["recommendations"][0]["name"] in (
        "K-Modes / K-Prototypes", "Multiple Correspondence Analysis",
    )
    assert plans[0]["recommendations"] == plans[1]["recommendations"] == plans[2]["recommendations"]
    assert plans[0]["preprocessing"] == plans[1]["preprocessing"] == plans[2]["preprocessing"]


def test_boolean_features_count_next_to_numeric_ones():
    from noweda.ml_recommendations import _profile

    frame = pd.DataFrame({"flag": [True, False] * 20, "x": range(40), "z": [1.5, 2.5, 4.0, 1.0] * 10})

    profile = _profile(frame, {}, {}, {}, {})

    assert (profile["n_numeric"], profile["n_categorical"]) == (2, 1)
    assert profile["cat_cols"] == ["flag"]
    assert profile["mostly_numeric"] and profile["mixed"] and not profile["mostly_categorical"]


def test_classification_preprocessing_uses_only_labeled_predictors():
    frame = pd.DataFrame({
        "a": [0., 1., 2., 3.] * 20,
        "b": [1., 2., 3., 4.] * 10 + [3., 1., 2., 0.] * 10,
        "label": ["yes", "no"] * 20 + [None] * 40,
    }, index=[0] * 80)
    frame.iloc[0, 0] = np.nan
    steps = _plan(frame, target="label")["preprocessing"]
    assert any("imputers" in step for step in steps)
    assert any("correlated features" in step for step in steps)
    assert frame.report_eda()["results"]["missing"]["a"] == pytest.approx(1 / 80)


@pytest.mark.parametrize("problem_type", [None, "classification", "regression"])
def test_unlabeled_target_falls_back_to_unsupervised_assessment(capsys, problem_type):
    df = pd.DataFrame({
        "amount": np.arange(40, dtype=float),
        "frequency": np.arange(40) % 5,
        "fraud_flag": [None] * 40,
    })
    result = _plan(df, target="fraud_flag", problem_type=problem_type)
    output = capsys.readouterr().out

    assert result["problem_type"] == problem_type
    assert result["supervised_unavailable"] is True
    assert result["target_summary"]["readiness"] == "unlabeled"
    assert result["assessment"]["directions"]
    assert "Requested supervised task is not ready" in output
    assert "No labeled observations" in output


def test_unlabeled_candidate_without_selected_target_is_not_a_supervised_fallback(capsys):
    df = pd.DataFrame({
        "amount": np.arange(40, dtype=float),
        "frequency": np.arange(40) % 5,
        "fraud_flag": [None] * 40,
    })
    result = _plan(df)
    output = capsys.readouterr().out

    assert result["target"] is None
    assert result["target_summary"] is None
    assert result["assessment"]["target_candidates"][0]["readiness"] == "unlabeled"
    assert result["supervised_unavailable"] is False
    assert "Requested supervised task is not ready" not in output


def test_unlabeled_target_without_features_reports_low_unsupervised_readiness():
    df = pd.DataFrame({"fraud_flag": [None] * 4})
    result = _plan(df, target="fraud_flag", problem_type="classification")

    assert result["supervised_unavailable"] is True
    assert result["assessment"]["usable_features"] == []
    assert result["assessment"]["unsupervised_readiness"] == "low"


def test_plan_names_the_rows_it_is_based_on(tmp_path):
    frame = pd.DataFrame({"v": [1, 4, 5, 2, 7, 1, 3, 8, 2, 3], "y": [1, 1, 1, 0, 1, 0, 1, 0, 1, 1]})
    path = tmp_path / "example.csv"
    frame.to_csv(path, index=False)
    large = noweda.read_eda(path, mode="large")

    sampled = {"rows": 10, "sample_rows": 6, "sample_based": True}
    for arguments in ({"target": "y"}, {"problem_type": "clustering"}, {}):
        assert frame.ml_eda(plan=True, sample=6, **arguments)["scope"] == sampled
        assert large.ml_eda(plan=True, sample=6, **arguments)["scope"] == sampled

    assert frame.ml_eda(target="y", plan=True)["scope"] == {"rows": 10, "sample_based": False}
    assert large.ml_eda(target="y", plan=True)["scope"] == {
        "rows": 10, "sample_rows": 10, "sample_based": False,
    }
    assert frame.ml_eda(target="y", sample=6) is None
    assert large.ml_eda(target="y", sample=6) is None


def test_tiny_class_and_possible_target_leakage_are_reported():
    df = pd.DataFrame({
        "source_value": np.arange(30, dtype=float),
        "derived_value": np.arange(30, dtype=float) * 2,
        "event_timestamp": pd.date_range("2025-01-01", periods=30, freq="D"),
        "label": ["rare"] + ["common"] * 29,
    })
    classification = _plan(df, target="label", problem_type="classification")
    assert classification["target_summary"]["smallest_class_count"] == 1
    assert any("stratified splitting is not possible" in warning for warning in classification["warnings"])
    assert any("time-aware validation" in warning for warning in classification["warnings"])

    regression = _plan(
        df,
        target="derived_value",
        problem_type="regression",
        features=["source_value"],
    )
    assert any("near-perfect correlation" in warning for warning in regression["warnings"])


@pytest.mark.parametrize("positives", [1, 3, 100])
def test_validation_guidance_uses_smallest_class(positives):
    df = pd.DataFrame({
        "amount": [1, 3, 2, 4] * 250,
        "target": [0] * (1000 - positives) + [1] * positives,
    })
    plan = _plan(df, target="target")
    warnings = " ".join(plan["warnings"])
    assert "Only 1000 labeled rows" not in warnings
    visual = plan["visual_diagnostics"]
    advice = " ".join(visual["observations"] + visual["model_signals"]).lower()
    if positives == 1:
        assert "prefer stratified validation" not in advice
        assert "with stratified validation" not in advice
        assert "more examples" in advice
        assert "stratified splitting is not possible" in warnings
        assert "use stratified" not in warnings.lower()
        assert "stratified" not in " ".join(plan["evaluation"]).lower()
        assert any("precision-recall AUC" in item for item in plan["evaluation"])
    elif positives == 3:
        assert "prefer stratified validation" in advice
        assert "smallest class has only 3 rows" in warnings
    else:
        assert "use stratified splits" in warnings.lower()


def test_validation_guidance_still_flags_small_labeled_samples():
    df = pd.DataFrame({"amount": [1, 3, 2, 4] * 4, "target": [0, 1] * 8})
    plan = _plan(df, target="target")
    assert any("Only 16 labeled rows" in warning for warning in plan["warnings"])


def test_temporal_guidance_uses_schema_roles_not_name_substrings():
    df = pd.DataFrame({
        "monthly_income": np.arange(30, dtype=float),
        "lifetime_value": np.arange(30, dtype=float) * 5,
        "event_timestamp": pd.date_range("2025-01-01", periods=30, freq="D"),
        "label": ["yes", "no"] * 15,
    })

    result = _plan(df, target="label", problem_type="classification")
    warning = next(item for item in result["warnings"] if "Temporal feature" in item)

    assert "event_timestamp" in warning
    assert "monthly_income" not in warning
    assert "lifetime_value" not in warning


def test_likely_identifier_target_is_flagged_for_review():
    df = pd.DataFrame({"x": range(40), "case_id": range(1000, 1040)})
    result = _plan(df, target="case_id")
    assert any("target is marked as a likely identifier" in warning for warning in result["warnings"])


def test_constant_targets_are_rejected():
    df = pd.DataFrame({"x": range(3), "target": [1, 1, 1]})
    with pytest.raises(ValueError, match="constant"):
        _plan(df, target="target")


def test_regression_requires_finite_numeric_target():
    report = {
        "results": {"missing": {}, "outliers": {}, "correlation": {}, "stats": {}, "schema": {}},
        "scores": {},
    }
    text_target = pd.DataFrame({"x": range(3), "target": ["low", "medium", "high"]})
    with pytest.raises(ValueError, match="numeric"):
        build_ml_guidance(text_target, report, target="target", problem_type="regression")

    infinite_target = pd.DataFrame({"x": range(3), "target": [1.0, 2.0, np.inf]})
    with pytest.raises(ValueError, match="infinite"):
        build_ml_guidance(infinite_target, report, target="target", problem_type="regression")


def test_problem_type_and_target_contract_errors_are_clear():
    df = pd.DataFrame({"x": range(10), "label": [0, 1] * 5})

    with pytest.raises(ValueError, match="requires target"):
        _plan(df, problem_type="classification")
    with pytest.raises(ValueError, match="only accepted"):
        _plan(df, problem_type="clustering", target="label")
    with pytest.raises(ValueError, match="Forecasting is planned"):
        _plan(df, problem_type="forecasting")
    with pytest.raises(ValueError, match="Unsupported problem_type"):
        _plan(df, problem_type="ranking")
    with pytest.raises(ValueError, match="Target column not found"):
        _plan(df, target="absent")


def test_large_supervised_guidance_omits_quadratic_kernel_candidates():
    size = 100_000
    df = pd.DataFrame({"x": np.arange(size), "label": np.arange(size) % 2})
    report = {
        "results": {"missing": {}, "outliers": {}, "correlation": {}, "stats": {}, "schema": {}},
        "scores": {},
    }

    result = build_ml_guidance(df, report, target="label", problem_type="classification")
    assert not any("Support Vector Classifier" in name for name in _names(result))


def test_mlall_does_not_mutate_the_dataframe():
    df = pd.DataFrame({"x": [1.0, np.nan, 3.0], "label": [0, 1, 0]})
    before = df.copy(deep=True)
    _plan(df, target="label")
    pd.testing.assert_frame_equal(df, before)
