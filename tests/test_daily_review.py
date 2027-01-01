"""Run the real checks on tiny data and exercise the reporting policy offline."""

from dataclasses import replace
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import subprocess

import pytest

from scripts import daily_review as bot, review_probes as probes


SHA = "a" * 40
ROWS = [-100, -50, 0, 50, 100]
UTC = timezone.utc
VERSIONS = ["3.11", "0.3.9", "2.3.3", "3.9.4", "1.5.5"]


def report(*keys):
    return {"findings": {key: [ROWS, 2, 1] for key in keys}, "versions": VERSIONS}


def item(number, title="", body="", **fields):
    return dict(number=number, title=title, body=body, created_at=datetime.now(UTC).isoformat(
        timespec="seconds"), **fields)


def test_reproducible_daily_inputs_and_bounded_suggestions():
    today = probes.cases("2026-12-31")
    assert today == probes.cases("2026-12-31")
    assert today != probes.cases("2027-01-01")
    extra = [0, -128, None, 127, None]
    assert probes.cases("2026-12-31", json.dumps({"cases": [extra]})) == today + [extra]
    assert all(map(probes.valid_values, today))


@pytest.mark.parametrize("extra", [
    [[0, None, None, None, 1]], [[1, 2, 3, 4, True]], [[1, 2, 3, 4, "run"]],
    [[-129, 1, 2, 3, 4]], [[0] * 13], [ROWS] * 6, {"command": "do something"},
])
def test_suggestions_are_only_small_integer_arrays(extra):
    with pytest.raises(ValueError):
        probes.cases("2026-12-30", json.dumps({"cases": extra}))


def test_real_probes_have_independent_baselines():
    rows = [1, None, 1, 2, None]
    assert probes.missing_count(rows) == (2, 2)
    assert probes.repeated_rows(rows) == (2, 2)
    assert probes.updated_count(rows) == (2, 2)
    assert probes.csv_preview(rows) == (True, True)
    assert probes.scaling([1, 2, 3, 4, 5]) == (False, False)
    # The chart may already be fixed on this branch. Keep detecting the old symptom too.
    expected, observed = probes.class_labels(ROWS)
    assert expected == 2 and observed in (1, 2)


def test_reproduce_twice_and_group_cases(monkeypatch):
    calls = []

    def count(values):
        calls.append(values)
        return 3, 1

    check = replace(probes.CHECKS["missing-count"], probe=count)
    monkeypatch.setattr(probes, "CHECKS", {"count": check})
    assert probes.scan([ROWS, [1] * 5]) == {"count": [ROWS, 3, 1]}
    assert calls == [ROWS, ROWS] and calls[0] is not calls[1]
    answers = iter([(2, 1), (2, 2)])
    monkeypatch.setitem(probes.CHECKS, "count", replace(check, probe=lambda _: next(answers)))
    with pytest.raises(RuntimeError, match="Inconsistent"):
        probes.scan([ROWS])


def test_match_old_issues_and_pending_fixes_without_matching_unrelated_reports():
    items = [item(170, "Prevent integer overflow from changing the scaling advice in stats_eda()"),
             item(239, "Avoid overflow in scaling advice for narrow integer columns", pull_request={}),
             item(208, "Keep long class names distinguishable in the target distribution"),
             item(233, "Shorten long class labels", pull_request={}),
             item(191, "Report unknown format names in missing_eda() and outliers_eda()"),
             item(42, "Closed", bot.marker("csv-preview"), state="closed")]
    assert bot.matches("integer-scaling", items) == [170, 239]
    assert bot.matches("class-labels", items) == [208, 233]
    assert bot.matches("csv-preview", items) == [42]
    assert bot.matches("missing-count", items) == []


def test_pagination_and_lookup_failures_stop_publication(monkeypatch):
    def pages(args, **kwargs):
        assert "--paginate" in args and "--slurp" in args and "state=all" in args[-1]
        return json.dumps([[item(1)], [item(2, body=bot.marker("duplicate-count"))]])

    monkeypatch.setattr(subprocess, "check_output", pages)
    assert bot.review(report("duplicate-count"), SHA, True, UTC) == ["duplicate-count already covered by #2"]

    def error(*args, **kwargs):
        raise subprocess.CalledProcessError(1, "gh")

    monkeypatch.setattr(subprocess, "check_output", error)
    with pytest.raises(subprocess.CalledProcessError):
        bot.review(report("duplicate-count"), SHA, True, UTC)


def test_daily_budget_counts_closed_reports_but_not_prs_across_midnight():
    zone = timezone(timedelta(hours=-5))
    stamp = datetime.fromisoformat("2026-12-31T04:59:59+00:00")
    items = [dict(item(1, body=bot.marker("earlier"), state="closed"), created_at=stamp.isoformat()),
             dict(item(2, body=bot.marker("other"), pull_request={}), created_at=stamp.isoformat())]
    assert bot.used_today(items, stamp.astimezone(zone).date(), zone) == 1
    assert bot.used_today(items, stamp.date(), zone) == 0


def test_preview_no_write_and_stale_main_guard(monkeypatch):
    monkeypatch.setattr(bot, "history", lambda: [])
    monkeypatch.setattr(bot, "github", lambda path: {"sha": SHA})
    assert "Preview only" in bot.review(report("class-labels"), SHA, False, UTC)[0]
    assert "Main changed" in bot.review(report("class-labels"), "b" * 40, True, UTC)[0]
    assert bot.review(report(), SHA, True, UTC) == ["No repeated differences."]


def test_new_issue_body_labels_and_budget_even_with_delayed_visibility(monkeypatch):
    existing = [item(2, body=bot.marker("some-other-check"), state="closed")]
    sent = []

    def github(path, data=None):
        if path == "commits/main":
            return {"sha": SHA}
        if path == "issues":
            sent.append(data)
            return {"number": 7}
        assert path == "issues/7"
        return sent[-1]

    monkeypatch.setattr(bot, "history", lambda: existing)
    monkeypatch.setattr(bot, "github", github)
    findings = report("class-labels", "duplicate-count")
    messages = bot.review(findings, SHA, True, UTC)
    assert len(sent) == 1
    assert "Opened #7" in messages[0] and "daily limit" in messages[1]
    assert sent[0]["labels"] == ["bug", "needs-triage", "area: charts"]
    body = sent[0]["body"]
    assert "Expected `2`, got `1`" in body and "print(class_labels(" in body
    assert SHA in body and "### Where did you run into the problem?\n\nCharts" in body
    existing.append(item(7, body=body))
    messages = bot.review(findings, SHA, True, UTC)
    assert "covered by #7" in messages[0] and len(sent) == 1


def test_recheck_history_before_second_write(monkeypatch):
    snapshots = iter([[], [item(1, body=bot.marker("duplicate-count"))]])
    monkeypatch.setattr(bot, "history", lambda: next(snapshots))
    monkeypatch.setattr(bot, "github", lambda path: {"sha": SHA})
    result = bot.review(report("class-labels", "duplicate-count"), SHA, False, UTC)
    assert "covered by #1" in result[1]


def test_uncertain_write_not_retried(monkeypatch):
    calls = []

    def github(path, data=None):
        calls.append(path)
        if data:
            raise TimeoutError
        return {"sha": SHA}

    monkeypatch.setattr(bot, "history", lambda: [])
    monkeypatch.setattr(bot, "github", github)
    with pytest.raises(TimeoutError):
        bot.review(report("class-labels"), SHA, True, UTC)
    assert calls == ["commits/main", "issues"]


def test_malformed_evidence_stops_before_api_calls(monkeypatch):
    monkeypatch.setattr(bot, "history", lambda: pytest.fail("unexpected API call"))
    data = report("class-labels", "missing-count")
    data["findings"]["missing-count"][2] = "@someone"
    with pytest.raises(ValueError):
        bot.review(data, SHA, True, UTC)


def test_daily_job_permissions_and_manual_default():
    workflow = Path(".github/workflows/daily-review.yml").read_text()
    suggest, rest = workflow.split("\n  scan:")
    scan, publish = rest.split("\n  report:")
    assert "workflow_dispatch:" in workflow and "default: false" in workflow
    assert "pull_request" not in workflow and "push:" not in workflow
    assert "github.ref == 'refs/heads/main'" in scan
    assert "NOWEDA_CODEX_REVIEW == 'true'" in suggest and ":read-only" in suggest
    assert "issues: write" not in suggest + scan and "GH_TOKEN" not in suggest + scan
    assert "OPENAI_API_KEY" not in scan + publish
    assert "issues: write" in publish and "needs.scan.result == 'success'" in publish
    assert "pip install" not in publish and "persist-credentials: true" not in workflow


def test_only_main_schedule_or_explicit_manual_run_can_publish():
    env = dict(GITHUB_REPOSITORY=bot.REPO, GITHUB_REF="refs/heads/main", GITHUB_EVENT_NAME="workflow_dispatch")
    assert not bot.publishing_enabled(env)
    assert not bot.publishing_enabled(dict(env, PUBLISH="false"))
    assert bot.publishing_enabled(dict(env, PUBLISH="true"))
    env["GITHUB_EVENT_NAME"] = "schedule"
    assert bot.publishing_enabled(env)
    assert not bot.publishing_enabled(dict(env, GITHUB_REPOSITORY="fork/NowEDA"))
    assert not bot.publishing_enabled(dict(env, GITHUB_REF="refs/heads/other"))
    assert not bot.publishing_enabled(dict(env, GITHUB_EVENT_NAME="pull_request", PUBLISH="true"))


def test_invalid_model_output_keeps_the_builtin_checks(monkeypatch, tmp_path):
    checked = []
    output = tmp_path / "review.txt"
    monkeypatch.setenv("CODEX_CASES", "not a JSON object")
    monkeypatch.setenv("GITHUB_OUTPUT", str(output))
    monkeypatch.setattr(probes, "scan", lambda rows: checked.extend(rows) or {})
    probes.main()
    assert ROWS in checked
    assert json.loads(output.read_text().split("=", 1)[1])["findings"] == {}


def test_no_more_than_two_writes_and_no_retries_on_bad_readback(monkeypatch):
    created = []
    monkeypatch.setattr(bot, "history", lambda: [])

    def github(path, data=None):
        if path == "commits/main":
            return {"sha": SHA}
        if path == "issues":
            created.append(data)
            return {"number": len(created)}
        return created[int(path.split("/")[1]) - 1]

    monkeypatch.setattr(bot, "github", github)
    result = bot.review(report("class-labels", "missing-count", "duplicate-count"), SHA, True, UTC)
    assert len(created) == 2 and "daily limit" in result[-1]
    monkeypatch.setattr(bot, "github", lambda path, data=None: (
        github(path, data) if not path.startswith("issues/") else {"body": "wrong issue"}
    ))
    with pytest.raises(RuntimeError, match="verify"):
        bot.review(report("csv-preview"), SHA, True, UTC)
    assert len(created) == 3
