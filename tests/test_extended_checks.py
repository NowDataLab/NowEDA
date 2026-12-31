"""Keep slow checks off PRs and exercise the daily measurement with a tiny file."""

from pathlib import Path

import pytest

from scripts import check_large_data


ROOT = Path(__file__).resolve().parents[1]


def test_daily_report_measures_a_bounded_sample(monkeypatch, tmp_path):
    summary = tmp_path / "summary.md"
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summary))
    monkeypatch.setattr(check_large_data, "ROWS", 150)
    monkeypatch.setattr(check_large_data, "SAMPLE", 20)
    times = iter([2.0, 3.5])
    peaks = iter([150, 170])
    monkeypatch.setattr(check_large_data, "perf_counter", lambda: next(times))
    monkeypatch.setattr(check_large_data, "peak_mib", lambda: next(peaks))
    check_large_data.main()
    result = summary.read_text(encoding="utf-8")
    assert "150 rows with a 20-row sample" in result
    assert "1.50 seconds" in result and "20.0 MiB" in result


def test_daily_limits_fail_independently():
    seconds = check_large_data.MAX_SECONDS
    memory = check_large_data.MAX_PEAK_MIB
    check_large_data.check_limits(seconds, memory)
    with pytest.raises(RuntimeError, match="limits"):
        check_large_data.check_limits(seconds + 1, 0)
    with pytest.raises(RuntimeError, match="limits"):
        check_large_data.check_limits(0, memory + 1)


def test_daily_and_pr_workflows_run_the_intended_checks():
    workflows = ROOT / ".github" / "workflows"
    ci = (workflows / "ci.yml").read_text(encoding="utf-8")
    daily = (workflows / "repository-health.yml").read_text(encoding="utf-8")
    local = (ROOT / "scripts/check_all.py").read_text(encoding="utf-8")
    assert ci.index("noweda-distributions/*.whl") < ci.index("scripts/check_doc_examples.py")
    assert "scripts/check_doc_examples.py" in local
    assert "scripts/check_large_data.py" not in ci
    assert "scripts/check_release_artifacts.py" in local
    compatibility = daily.split("\n  compatibility:", 1)[1].split("\n  welcome:", 1)[0]
    assert "pandas>=1.5,<2" in compatibility
    assert "tests/test_data_consistency.py tests/test_method_consistency.py" in compatibility
    assert compatibility.index("import tables, pyreadstat") < compatibility.index("tests/test_optional_readers.py")
    assert "scripts/check_large_data.py" in compatibility
