"""Fail closed on an incomplete release before any upload is attempted."""
import ast
from email.parser import BytesParser
from functools import partial
import json
import os
from pathlib import Path
import runpy
import subprocess
from tarfile import open as open_tar
from urllib.error import HTTPError
from urllib.request import urlopen
from zipfile import ZipFile

from packaging.version import Version


def checked_files(dist, version, check_description=None):
    wheel, = dist.glob("*.whl")
    source, = dist.glob("*.tar.gz")
    if not wheel.name.startswith(f"noweda-{version}-") or source.name != f"noweda-{version}.tar.gz":
        raise ValueError(f"Distribution filenames do not match NowEDA {version}.")
    with ZipFile(wheel) as archive:
        metadata, = [n for n in archive.namelist() if n.endswith(".dist-info/METADATA")]
        message = BytesParser().parsebytes(archive.read(metadata))
        if message["Version"] != version or (message["Name"] or "").lower() != "noweda":
            raise ValueError(f"Wheel metadata does not match NowEDA {version}.")
        if check_description:
            check_description(message.get_payload(decode=True).decode("utf-8"))
    if check_description:
        with open_tar(source, "r:gz") as archive:
            source_root = f"noweda-{version}"
            with archive.extractfile(f"{source_root}/PKG-INFO") as metadata:
                message = BytesParser().parse(metadata)
                check_description(message.get_payload(decode=True).decode("utf-8"))
            with archive.extractfile(f"{source_root}/README.md") as readme:
                check_description(readme.read().decode("utf-8"))
    return {wheel.name, source.name}


def already_published(version, expected):
    try:
        with urlopen(f"https://pypi.org/pypi/noweda/{version}/json", timeout=20) as response:
            release = json.load(response)
    except HTTPError as error:
        if error.code == 404:
            return False
        raise

    missing = expected - {file["filename"] for file in release["urls"]}
    if missing:
        raise RuntimeError(
            f"Incomplete PyPI release {version}. Missing {', '.join(sorted(missing))}. "
            "Automatic upload stopped. Verify the original release artifacts and upload "
            "only the missing files from that build, then rerun the workflow."
        )
    return True


def is_release_commit(version):
    """Compare the checked-out commit to its first parent, also on a rerun."""
    previous = subprocess.check_output(
        ["git", "show", "HEAD^1:noweda/_version.py"], text=True,
    )
    # Read the parent version without executing code from another revision.
    assignment, = [
        node for node in ast.parse(previous).body
        if isinstance(node, ast.Assign) and len(node.targets) == 1
        and isinstance(node.targets[0], ast.Name) and node.targets[0].id == "__version__"
    ]
    return Version(version) > Version(ast.literal_eval(assignment.value))


def publication_status(version, expected, output):
    """The build and the serialized upload both consult PyPI independently."""
    published = already_published(version, expected)
    print(f"published={str(published).lower()}", file=output)
    if not published and is_release_commit(version):
        print(f"release_version={version}", file=output)


if __name__ == "__main__":
    from check_readme import release_assets, render_pypi_readme

    version = runpy.run_path("noweda/_version.py")["__version__"]
    asset_root, tracked = release_assets()
    check_description = partial(render_pypi_readme, asset_root=asset_root, tracked=tracked)
    expected = checked_files(Path("dist"), version, check_description)
    with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as handle:
        publication_status(version, expected, handle)
