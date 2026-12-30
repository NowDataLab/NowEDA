"""Fail closed on an incomplete release before any upload is attempted."""
from email.parser import BytesParser
from functools import partial
import json
import os
from pathlib import Path
import runpy
from tarfile import open as open_tar
from urllib.error import HTTPError
from urllib.request import urlopen
from zipfile import ZipFile


def checked_files(dist, version, check_description=None):
    # The upload step passes the entire dist/* glob to Twine.
    files = [path for path in dist.glob("*") if not path.name.startswith(".")]
    wheels = [path for path in files if path.suffix == ".whl"]
    sources = [path for path in files if path.name.endswith(".tar.gz")]
    if len(files) != 2 or len(wheels) != 1 or len(sources) != 1:
        raise ValueError(f"Expected one wheel and one source distribution in {dist}.")
    wheel, source = wheels[0], sources[0]
    if not wheel.name.startswith(f"noweda-{version}-") or source.name != f"noweda-{version}.tar.gz":
        raise ValueError(f"Distribution filenames do not match NowEDA {version}.")
    with ZipFile(wheel) as archive:
        metadata, = [n for n in archive.namelist() if n.endswith(".dist-info/METADATA")]
        check_metadata(archive.read(metadata), "Wheel", version, check_description)
    with open_tar(source, "r:gz") as archive:
        source_root = f"noweda-{version}"
        metadata_path = f"{source_root}/PKG-INFO"
        if archive.getnames().count(metadata_path) != 1:
            raise ValueError("Expected one top-level PKG-INFO in the source distribution.")
        with archive.extractfile(metadata_path) as metadata:
            check_metadata(metadata.read(), "Source distribution", version, check_description)
        if check_description:
            with archive.extractfile(f"{source_root}/README.md") as readme:
                check_description(readme.read().decode("utf-8"))
    return {wheel.name, source.name}


def release_version():
    path = Path(__file__).resolve().parents[1] / "noweda/_version.py"
    return runpy.run_path(str(path))["__version__"]


def check_metadata(data, kind, version, check_description):
    message = BytesParser().parsebytes(data)
    names = [name.lower() for name in message.get_all("Name", [])]
    if names != ["noweda"] or message.get_all("Version") != [version]:
        raise ValueError(f"{kind} metadata does not match NowEDA {version}.")
    if check_description:
        check_description(message.get_payload(decode=True).decode("utf-8"))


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


if __name__ == "__main__":
    from check_readme import release_assets, render_pypi_readme

    version = release_version()
    asset_root, tracked = release_assets()
    check_description = partial(render_pypi_readme, asset_root=asset_root, tracked=tracked)
    expected = checked_files(Path("dist"), version, check_description)
    published = already_published(version, expected)
    with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as handle:
        print(f"published={str(published).lower()}", file=handle)
