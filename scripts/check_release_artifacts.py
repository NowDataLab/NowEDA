"""Check the built distributions offline and optionally test each clean install."""

import argparse
from functools import partial
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import venv

if __package__:
    from .check_readme import release_assets, render_pypi_readme
    from .check_release import checked_files, release_version
else:
    from check_readme import release_assets, render_pypi_readme
    from check_release import checked_files, release_version


VERIFY_INSTALL = """
from importlib.metadata import version
from pathlib import Path
import sys
import noweda

Path(noweda.__file__).resolve().relative_to(Path(sys.prefix).resolve())
expected = sys.argv[1]
installed = version("noweda")
if installed != expected or noweda.__version__ != expected:
    sys.exit(f"Expected NowEDA {expected}, installed {installed}, imported {noweda.__version__}.")
print(f"Verified NowEDA {expected} from {noweda.__file__}.")
"""


def check_install(artifact, version):
    print(f"Testing a clean install of {artifact.name}", flush=True)
    with TemporaryDirectory(prefix="noweda-release-") as folder:
        # Match python -m venv. A copied POSIX interpreter can lose its libpython.
        venv.create(folder, with_pip=True, symlinks=os.name != "nt")
        python = Path(folder) / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
        # Ignore PYTHONPATH and keep the checkout off the import path.
        subprocess.run([python, "-I", "-m", "pip", "install", artifact.resolve()], cwd=folder, check=True)
        subprocess.run([python, "-I", "-m", "pip", "check"], cwd=folder, check=True)
        subprocess.run([python, "-I", "-c", VERIFY_INSTALL, version], cwd=folder, check=True)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dist", type=Path, default=Path("dist"))
    parser.add_argument("--install", action="store_true", help="Also install each artifact in a clean environment")
    args = parser.parse_args(argv)

    version = release_version()
    asset_root, tracked = release_assets()
    check_description = partial(render_pypi_readme, asset_root=asset_root, tracked=tracked)
    expected = checked_files(args.dist, version, check_description)
    print(f"Verified metadata and README for {', '.join(sorted(expected))}.")
    if args.install:
        for name in sorted(expected):
            check_install(args.dist / name, version)


if __name__ == "__main__":
    main()
