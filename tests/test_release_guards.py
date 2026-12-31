import io
import json
from pathlib import Path
import subprocess
import tarfile
from urllib.error import HTTPError
from zipfile import ZipFile

import pytest

from scripts import check_release, check_release_artifacts
from scripts.check_readme import RAW_REPOSITORY, REPOSITORY_FILES, check_asset_urls


WHEEL = "noweda-1.0-py3-none-any.whl"
SOURCE = "noweda-1.0.tar.gz"
HEADERS = "Name: noweda\nVersion: 1.0"
PINNED = f"{REPOSITORY_FILES}{'a' * 40}/"
WORKFLOWS = Path(__file__).resolve().parents[1] / ".github" / "workflows"


def test_ci_prepares_readme_before_building_and_checks_before_upload():
    workflow = (WORKFLOWS / "ci.yml").read_text()
    build = workflow.split("\n  build:\n", 1)[1].split("\n  docs-and-linux-smoke:\n", 1)[0]
    assert build.index("python scripts/check_readme.py --prepare") < build.index("run: python -m build")
    offline = build.index("run: python scripts/check_release_artifacts.py")
    online = build.index("run: python scripts/check_release.py\n")
    assert build.index("run: python -m twine check") < offline < build.index("if: inputs.check_pypi")
    assert build.index("if: inputs.check_pypi") < online < build.index("uses: actions/upload-artifact@")


def test_clean_installs_only_run_for_unpublished_releases():
    workflow = (WORKFLOWS / "ci.yml").read_text()
    linux = workflow.split("\n  docs-and-linux-smoke:\n", 1)[1].split("\n  browser-demo:\n", 1)[0]
    smoke = linux.index("run: python scripts/check_release_artifacts.py --install")
    guard = linux.index("if: inputs.check_pypi && needs.build.outputs.published == 'false'")
    assert linux.index("uses: actions/download-artifact@") < guard < smoke


def write_artifacts(tmp_path, wheel=HEADERS, sdist=HEADERS, mutable_in=None):
    def description(artifact):
        root = RAW_REPOSITORY if artifact == mutable_in else PINNED
        return f'<img src="{root}docs/assets/logo.svg">'

    with ZipFile(tmp_path / WHEEL, "w") as archive:
        archive.writestr(
            "noweda-1.0.dist-info/METADATA",
            f"{wheel}\n\n{description('wheel')}",
        )
    with tarfile.open(tmp_path / SOURCE, "w:gz") as archive:
        files = {
            "PKG-INFO": f"{sdist}\n\n{description('sdist metadata')}",
            "README.md": description("sdist README"),
        }
        for name, content in files.items():
            payload = content.encode("utf-8")
            member = tarfile.TarInfo(f"noweda-1.0/{name}")
            member.size = len(payload)
            archive.addfile(member, io.BytesIO(payload))


def test_checked_artifacts(tmp_path):
    write_artifacts(tmp_path)
    assert check_release.checked_files(tmp_path, "1.0") == {WHEEL, SOURCE}
    with pytest.raises(ValueError, match="filenames"):
        check_release.checked_files(tmp_path, "1.1")


@pytest.mark.parametrize("artifact", ["wheel", "sdist"])
@pytest.mark.parametrize("validator", [None, str])
@pytest.mark.parametrize("headers", [
    "Name: other\nVersion: 1.0",
    "Name: noweda\nVersion: 1.1",
    "Name: noweda",
    "Version: 1.0",
    f"{HEADERS}\nVersion: 1.1",
])
def test_correct_filenames_do_not_override_bad_metadata(tmp_path, artifact, headers, validator):
    write_artifacts(tmp_path, **{artifact: headers})
    with pytest.raises(ValueError, match="metadata does not match"):
        check_release.checked_files(tmp_path, "1.0", validator)


@pytest.mark.parametrize("copies", [0, 2])
def test_source_metadata_must_be_unambiguous(tmp_path, copies):
    write_artifacts(tmp_path)
    with tarfile.open(tmp_path / SOURCE, "w:gz") as archive:
        for _ in range(copies):
            member = tarfile.TarInfo("noweda-1.0/PKG-INFO")
            member.size = len(HEADERS)
            archive.addfile(member, io.BytesIO(HEADERS.encode()))
    with pytest.raises(ValueError, match="one top-level PKG-INFO"):
        check_release.checked_files(tmp_path, "1.0")


@pytest.mark.parametrize("files", [
    [SOURCE], [WHEEL], [WHEEL, SOURCE, "other.whl"], [WHEEL, SOURCE, "other.tar.gz"], [WHEEL, SOURCE, "extra.zip"],
])
def test_exactly_one_of_each_artifact_is_required(tmp_path, files):
    for name in files:
        (tmp_path / name).touch()
    with pytest.raises(ValueError, match="one wheel and one source distribution"):
        check_release.checked_files(tmp_path, "1.0")


def test_offline_checks_both_artifacts_without_publication_state(tmp_path, monkeypatch):
    write_artifacts(tmp_path)
    rendered = []
    monkeypatch.delenv("GITHUB_OUTPUT", raising=False)
    monkeypatch.setattr(check_release_artifacts, "release_version", lambda: "1.0")
    monkeypatch.setattr(check_release_artifacts, "release_assets", lambda: (PINNED, {"docs/assets/logo.svg"}))
    monkeypatch.setattr(check_release_artifacts, "render_pypi_readme", lambda text, **kw: rendered.append(text))
    monkeypatch.setattr(check_release, "urlopen", lambda *a, **kw: pytest.fail("Offline check queried PyPI"))
    check_release_artifacts.main(["--dist", str(tmp_path)])
    assert len(rendered) == 3


@pytest.mark.parametrize("mutable_in", [None, "wheel", "sdist metadata", "sdist README"])
def test_release_checks_the_readme_in_each_artifact(tmp_path, mutable_in):
    write_artifacts(tmp_path, mutable_in=mutable_in)

    def validate(text):
        check_asset_urls(text, "", PINNED, {"docs/assets/logo.svg"})

    if mutable_in:
        with pytest.raises(ValueError, match="must use the release commit"):
            check_release.checked_files(tmp_path, "1.0", validate)
    else:
        assert check_release.checked_files(tmp_path, "1.0", validate) == {WHEEL, SOURCE}


@pytest.mark.parametrize("runtime_version", ["1.0", "1.1"])
def test_clean_install_compares_imported_version(tmp_path, monkeypatch, runtime_version, capfd):
    # A dependency-free wheel can exercise the real isolated install without a network.
    monkeypatch.setenv("PIP_NO_INDEX", "1")
    monkeypatch.setenv("PYTHONPATH", str(WORKFLOWS.parents[1]))
    with ZipFile(tmp_path / WHEEL, "w") as archive:
        archive.writestr("noweda/__init__.py", f'__version__ = "{runtime_version}"\n')
        archive.writestr("noweda-1.0.dist-info/METADATA", f"Metadata-Version: 2.1\n{HEADERS}\n")
        archive.writestr("noweda-1.0.dist-info/WHEEL", "Wheel-Version: 1.0\nRoot-Is-Purelib: true\nTag: py3-none-any\n")
        archive.writestr("noweda-1.0.dist-info/RECORD", "")
    if runtime_version == "1.0":
        check_release_artifacts.check_install(tmp_path / WHEEL, "1.0")
    else:
        with pytest.raises(subprocess.CalledProcessError):
            check_release_artifacts.check_install(tmp_path / WHEEL, "1.0")
        assert "Expected NowEDA 1.0, installed 1.0, imported 1.1" in capfd.readouterr().err


@pytest.mark.parametrize("files", [[], [SOURCE], [WHEEL], [SOURCE, "other.whl"], [WHEEL, SOURCE]])
def test_release_completeness(monkeypatch, files):
    data = {"urls": [{"filename": name} for name in files]}
    monkeypatch.setattr(check_release, "urlopen", lambda *a, **kw: io.StringIO(json.dumps(data)))
    missing = {SOURCE, WHEEL} - set(files)
    if missing:
        with pytest.raises(RuntimeError, match="only the missing files") as error:
            check_release.already_published("1.0", {SOURCE, WHEEL})
        assert all(name in str(error.value) for name in missing)
    else:
        assert check_release.already_published("1.0", {SOURCE, WHEEL})


@pytest.mark.parametrize("status", [404, 403, 429, 500])
def test_only_absent_releases_can_upload(monkeypatch, status):
    def fail(url, timeout):
        raise HTTPError(url, status, "failed", {}, None)
    monkeypatch.setattr(check_release, "urlopen", fail)
    if status == 404:
        assert not check_release.already_published("1.0", {SOURCE, WHEEL})
    else:
        with pytest.raises(HTTPError):
            check_release.already_published("1.0", {SOURCE, WHEEL})


def test_release_only_on_version_bump_and_all_checks_use_the_same_push():
    source = (WORKFLOWS / "publish.yml").read_text()
    checks, production = source.split("\n  publish:\n")
    assert "  push:\n    branches: [main]\n    paths:\n      - noweda/_version.py\n\npermissions:" in checks
    assert "workflow_dispatch" not in source and "contents: write" not in source
    assert "    needs: version\n    if: needs.version.outputs.increased == 'true'" in checks
    assert "if version_increased(Path.cwd()):" in checks
    assert "check_pypi: ${{ github.ref == 'refs/heads/main' }}" in checks
    before = "NOWEDA_BEFORE: ${{ github.event.before }}"
    assert before in checks and before in production and before in (WORKFLOWS / "ci.yml").read_text()
    assert ("if: needs.checks.outputs.publish == 'true' && github.event_name == 'push' && "
            "github.ref == 'refs/heads/main'") in production


def test_deploy_only_validated_main_after_docs_push_or_successful_release():
    source = (WORKFLOWS / "docs.yml").read_text()
    checks, production = source.split("\n  deploy:\n")
    assert "workflow_dispatch" not in source and "contents: write" not in checks
    assert "  push:\n    branches: [main]" in checks and "      - changelog.d/**" in checks
    assert "      - noweda/_version.py" not in checks
    name = (WORKFLOWS / "publish.yml").read_text().splitlines()[0].split(": ", 1)[1]
    assert f'workflows: ["{name}"]\n    types: [completed]\n    branches: [main]' in checks
    assert "github.event.workflow_run.event == 'push' && github.event.workflow_run.conclusion == 'success'" in checks
    assert "ref: refs/heads/main" in checks and "ref: ${{ needs.validate.outputs.revision }}" in production
    assert "if: needs.validate.outputs.revision != '' && github.ref == 'refs/heads/main'" in production
    assert "docs_revision(" in checks and "mkdocs build --strict" in checks
    assert checks.count("fetch-depth: 0") == production.count("fetch-depth: 0") == 1
    assert "group: noweda-docs-main" in checks and "cancel-in-progress: true" not in source


def test_publication_rechecks_inside_a_version_specific_lock():
    ci = (WORKFLOWS / "ci.yml").read_text()
    assert "release_version: ${{ steps.pypi.outputs.release_version }}" in ci
    assert "value: ${{ jobs.build.outputs.release_version }}" in ci
    assert "RELEASE_VERSION: ${{ needs.build.outputs.release_version }}" in ci
    publish = (WORKFLOWS / "publish.yml").read_text().split("\n  publish:\n", 1)[1]
    job, steps = publish.split("    steps:\n")
    assert "group: noweda-pypi-${{ needs.checks.outputs.release_version }}" in job
    assert "cancel-in-progress: false" in job
    setup, upload = steps.split("run: python scripts/check_release.py")
    assert "fetch-depth: 2" in setup
    assert "actions/download-artifact@" in setup
    assert "id: recheck" in setup
    conditions, _ = upload.split("run: python -m twine upload")
    assert "steps.recheck.outputs.published == 'false'" in conditions
    assert "steps.recheck.outputs.release_version != ''" in conditions
    assert "steps.recheck.outputs.release_version == needs.checks.outputs.release_version" in conditions


def test_release_and_followup_finish_out_of_order(monkeypatch, tmp_path):
    # Both runs initially see a 404. Only the version bump can take the upload lock.
    def absent(url, timeout):
        raise HTTPError(url, 404, "not found", {}, None)

    monkeypatch.setattr(check_release, "urlopen", absent)
    monkeypatch.setattr(check_release, "ROOT", tmp_path)
    (tmp_path / "noweda").mkdir()
    (tmp_path / "noweda/_version.py").write_text('__version__ = "1.0.0"')
    monkeypatch.delenv("NOWEDA_BEFORE", raising=False)

    def status(parent):
        def show(command, **kwargs):
            assert command[-2:] == ["show", "HEAD^1:noweda/_version.py"]
            return f'__version__ = "{parent}"\n'

        monkeypatch.setattr(check_release.subprocess, "check_output", show)
        output = io.StringIO()
        check_release.publication_status("1.0.0", {SOURCE, WHEEL}, output)
        return output.getvalue()

    with pytest.raises(ValueError, match="literal"):
        status("1.0")
    assert status("1.0.0") == "published=false\n"
    assert status("1.1.0") == "published=false\n"
    release = status("0.9.0")
    assert release == "published=false\nrelease_version=1.0.0\n"
    assert status("0.9.0") == release  # Retry the same commit before any upload.

    def on_pypi(*files):
        payload = {"urls": [{"filename": name} for name in files]}
        monkeypatch.setattr(check_release, "urlopen", lambda *a, **kw: io.StringIO(json.dumps(payload)))

    on_pypi(WHEEL)
    with pytest.raises(RuntimeError, match="Incomplete PyPI release"):
        status("0.9.0")
    on_pypi(WHEEL, SOURCE)
    assert status("0.9.0") == "published=true\n"


def test_withdrawn_distributions_never_count_as_complete(monkeypatch):
    response = {"urls": [{"filename": SOURCE}, {"filename": WHEEL, "yanked": True}]}
    monkeypatch.setattr(check_release, "urlopen", lambda *a, **kw: io.StringIO(json.dumps(response)))
    with pytest.raises(RuntimeError, match="Incomplete PyPI release"):
        check_release.already_published("1.0", {SOURCE, WHEEL})
