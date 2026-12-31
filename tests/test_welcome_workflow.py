"""Run the welcome workflow's inline script with a local GitHub API stub."""

import json
from pathlib import Path
import shutil
import subprocess
import textwrap

import pytest


WORKFLOWS = Path(__file__).resolve().parents[1] / ".github" / "workflows"
WORKFLOW = (WORKFLOWS / "welcome-contributor.yml").read_text(encoding="utf-8")
RUN = {
    "event": "pull_request", "pull_requests": [], "head_repository": {"id": 11},
    "head_branch": "fix-5", "head_sha": "abc123",
}
MARKER = "<!-- noweda:first-pr-welcome -->"
WELCOME = {"user": {"login": "github-actions[bot]"}, "body": MARKER + "\nWelcome!"}


def test_requested_pr_checks_and_daily_sweep_share_a_queue():
    ci = (WORKFLOWS / "pr-ci.yml").read_text(encoding="utf-8")
    health = (WORKFLOWS / "repository-health.yml").read_text(encoding="utf-8")
    assert ci.startswith("name: Test and build\n")
    assert '  workflow_run:\n    workflows: ["Test and build"]\n    types: [requested]' in WORKFLOW
    assert "github.event.workflow_run.event == 'pull_request'" in WORKFLOW
    assert "  workflow_call:" in WORKFLOW and "github.event_name == 'schedule'" in WORKFLOW
    assert "uses: ./.github/workflows/welcome-contributor.yml" in health
    assert "group: noweda-welcome-comments\n      queue: max" in WORKFLOW
    assert "actions/checkout" not in WORKFLOW


def pull(number=5, author=1, **changes):
    return {
        "number": number, "user": {"id": author, "type": "User"},
        "state": "open", "base": {"ref": "main"},
        "head": {"repo": {"id": 11}, "ref": f"fix-{number}", "sha": "abc123"},
        **changes,
    }


def welcome(pulls, *, run=RUN, comments=None, current=None):
    if not shutil.which("node"):
        pytest.skip("GitHub Script requires Node.js")
    script = textwrap.dedent(WORKFLOW.split("script: |\n", 1)[1])
    stub = """
        const { pulls, run, comments, current } = JSON.parse(process.argv[1]);
        const context = {
          repo: {owner: "NowDataLab", repo: "NowEDA"},
          eventName: run ? "workflow_run" : "schedule",
          payload: run ? {workflow_run: run} : {},
        };
        const posted = [];
        const rest = {
          repos: { get: () => ({data: {default_branch: "main", html_url: "https://github.com/NowDataLab/NowEDA"}}) },
          pulls: {
            list: ({state, base}) => pulls.filter(p => p.state === state && (!base || p.base.ref === base)),
            get: ({pull_number}) => ({data: current ?? pulls.find(p => p.number === pull_number)}),
          },
          issues: {
            listComments: ({issue_number}) => comments[issue_number] ?? [],
            createComment: comment => posted.push(comment),
          },
        };
        const github = {rest, paginate: (method, options) => method(options)};
        github.paginate.iterator = async function* (method, options) {
          for (const pr of method(options)) yield {data: [pr]};
        };
    """
    program = stub + "\nasync function welcome() {\n" + script + "\n}\n"
    program += "await welcome(); console.log(JSON.stringify(posted));"
    data = json.dumps(dict(pulls=pulls, run=run, comments=comments or {}, current=current))
    output = subprocess.check_output(["node", "--input-type=module", "-e", program, data], text=True)
    posted = json.loads(output)
    for comment in posted:
        body = comment["body"]
        assert MARKER in body
        assert body.count("Consider starring [the repository on GitHub](https://github.com/NowDataLab/NowEDA)") == 1
    return sorted(comment["issue_number"] for comment in posted)


def test_fork_draft_gets_one_welcome_even_with_an_empty_run_pr_list():
    pulls = [pull(8, author=2), pull(draft=True)]
    human = {"user": {"login": "contributor"}, "body": MARKER}
    assert welcome(pulls, comments={5: [human]}) == [5]
    assert welcome(pulls, comments={5: [human, WELCOME]}) == []


@pytest.mark.parametrize("change", [
    {"head_repository": None}, {"head_repository": {"id": 12}},
    {"head_branch": "another"}, {"head_sha": "stale"},
])
def test_run_requires_the_same_repository_branch_and_commit(change):
    assert welcome([pull()], run={**RUN, **change}) == []


def test_second_open_pr_gets_its_own_welcome_before_the_first_merge():
    pulls = [pull(), pull(3, draft=True)]
    assert welcome(pulls) == [5]  # The CI request only covers PR 5.
    assert welcome(pulls, comments={3: [WELCOME]}) == [5]
    assert welcome(pulls, comments={3: [WELCOME], 5: [WELCOME]}) == []


def test_daily_sweep_retries_only_missing_welcomes_per_pr():
    pulls = [pull(3), pull(4, author=2), pull(draft=True), pull(6, base={"ref": "release"})]
    assert welcome(pulls, run=None) == [3, 4, 5]
    assert welcome(pulls, run=None, comments={3: [WELCOME], 4: [WELCOME]}) == [5]
    assert welcome(pulls, run=None, comments={n: [WELCOME] for n in (3, 4, 5)}) == []


def test_first_merge_stops_all_welcomes_for_only_that_author():
    pulls = [pull(3), pull(4, author=2), pull(), pull(2, state="closed", merged_at="2026-01-02")]
    assert welcome(pulls) == []
    assert welcome(pulls, run=None) == [4]


def test_only_a_previous_merge_stops_welcomes_on_replacements():
    previous = pull(2, state="closed", merged_at=None)
    pulls = [pull(), previous, pull(1, author=2, state="closed", merged_at="2026-01-01")]
    assert welcome(pulls) == [5]
    assert welcome(pulls + [pull(3, state="closed", merged_at="2026-01-02")]) == []


def test_skip_bots_and_recheck_the_target_before_posting():
    assert welcome([pull(user={"id": 1, "type": "Bot"})]) == []
    assert welcome([pull()], current=pull(state="closed")) == []
    newer = {**pull()["head"], "sha": "new-commit"}
    assert welcome([pull()], current=pull(head=newer)) == []
    assert welcome([pull()], current=pull(base={"ref": "release"})) == []
