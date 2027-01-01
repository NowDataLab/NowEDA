"""Fail closed on an incomplete release before any upload is attempted."""
from email.parser import BytesParser
from functools import partial
import json
import os
from pathlib import Path
import subprocess
from tarfile import open as open_tar
import time
from urllib.error import HTTPError
from urllib.request import urlopen
from zipfile import ZipFile

if __package__:
    from .changelog import VERSION_FILE, current_version, parse_release_version, version_increased
else:
    from changelog import VERSION_FILE, current_version, parse_release_version, version_increased


ROOT = Path(__file__).resolve().parents[1]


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
    return ".".join(map(str, current_version(ROOT)))


def check_metadata(data, kind, version, check_description):
    message = BytesParser().parsebytes(data)
    names = [name.lower() for name in message.get_all("Name", [])]
    if names != ["noweda"] or message.get_all("Version") != [version]:
        raise ValueError(f"{kind} metadata does not match NowEDA {version}.")
    if check_description:
        check_description(message.get_payload(decode=True).decode("utf-8"))


def published_files(version):
    try:
        with urlopen(f"https://pypi.org/pypi/noweda/{version}/json", timeout=20) as response:
            release = json.load(response)
    except HTTPError as error:
        if error.code == 404:
            return None
        raise
    return {item["filename"] for item in release["urls"] if not item.get("yanked")}


def already_published(version, expected):
    files = published_files(version)
    if files is None:
        return False
    missing = expected - files
    if missing:
        raise RuntimeError(
            f"Incomplete PyPI release {version}. Missing {', '.join(sorted(missing))}. "
            "Automatic upload stopped. Verify the original release artifacts and upload "
            "only the missing files from that build, then rerun the workflow."
        )
    return True


def docs_revision(release_sha):
    """Keep the live badge and changelog on the last confirmed release."""
    version = release_version()
    # New commits can have landed during release checks. Compare versions, not
    # commit IDs, so unrelated merges don't suppress post-upload retries.
    after_upload = False
    if release_sha:
        source = subprocess.check_output(["git", "show", f"{release_sha}:{VERSION_FILE}"], text=True)
        after_upload = parse_release_version(source) == current_version(ROOT)
    # A docs change can land during release checks or between the two uploads.
    # Only the post-release run needs to wait for PyPI's JSON cache.
    delays = (0, 5, 10, 20, 30) if after_upload else (0,)
    for delay in delays:
        if delay:
            time.sleep(delay)
        files = published_files(version) or set()
        if f"noweda-{version}.tar.gz" in files and any(
            name.startswith(f"noweda-{version}-") and name.endswith(".whl") for name in files
        ):
            return subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    if after_upload:
        raise RuntimeError(f"PyPI has not confirmed both distributions for NowEDA {version}.")
    return ""


def publication_status(version, expected, output):
    """The build and the serialized upload both consult PyPI independently."""
    published = already_published(version, expected)
    print(f"published={str(published).lower()}", file=output)
    if not published and version_increased(ROOT):
        print(f"release_version={version}", file=output)


if __name__ == "__main__":
    from check_readme import release_assets, render_pypi_readme

    version = release_version()
    asset_root, tracked = release_assets()
    check_description = partial(render_pypi_readme, asset_root=asset_root, tracked=tracked)
    expected = checked_files(Path("dist"), version, check_description)
    with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as handle:
        publication_status(version, expected, handle)
