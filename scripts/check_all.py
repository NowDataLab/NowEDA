"""Run the NowEDA checks available on the current machine."""

import os
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import venv


ROOT = Path(__file__).resolve().parents[1]
BROWSERS = ("chromium", "firefox", "webkit")


def prepare_source(source):
    for name in ("pyproject.toml", "setup.py", "MANIFEST.in", "LICENSE", "README.md"):
        shutil.copy2(ROOT / name, source / name)
    shutil.copytree(ROOT / "noweda", source / "noweda", ignore=shutil.ignore_patterns("__pycache__"))
    (source / "examples").mkdir()
    shutil.copy2(ROOT / "examples/sample.csv", source / "examples/sample.csv")


def wheel_environment(folder):
    venv.create(folder, with_pip=True)
    python = folder / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    output = subprocess.check_output(
        [str(python), "-c", "import sysconfig; print(sysconfig.get_path('purelib'))"],
        text=True,
    )
    # Install the new wheel separately while reusing this environment's test dependencies.
    packages = Path(output.strip())
    dependency_paths = [
        path for path in sys.path if Path(path).name in {"site-packages", "dist-packages"}
    ]
    (packages / "local-check-dependencies.pth").write_text(
        "\n".join(dependency_paths) + "\n", encoding="utf-8",
    )
    return python


def main():
    if sys.version_info < (3, 11):
        sys.exit("The local checks need Python 3.11 or later.")

    results = {}
    environment = {**os.environ, "MPLBACKEND": "Agg"}

    def check(name, *args, cwd=ROOT, python=sys.executable):
        print(f"\n--- {name} ---", flush=True)
        command = [str(python), *map(str, args)]
        passed = subprocess.run(command, cwd=cwd, env=environment).returncode == 0
        results[name] = "passed" if passed else "failed"
        return passed

    check("Refresh package badges", "scripts/generate_badges.py")
    check("Ruff", "-m", "ruff", "check", "--select", "E9,F", "noweda", "tests", "browser_tests", "scripts")

    with TemporaryDirectory(prefix="noweda-checks-") as folder:
        work = Path(folder)
        coverage_file = work / "python.coverage"
        if check(
            "Python tests", "-m", "coverage", "run", "--data-file", coverage_file,
            "--source=noweda", "-m", "pytest", "tests/", "-q",
        ):
            check("Python coverage", "-m", "coverage", "report", "--data-file", coverage_file)
        else:
            results["Python coverage"] = "blocked"
        site_dir = work / "site"
        docs_ready = check("Strict docs build", "-m", "mkdocs", "build", "--strict", "--site-dir", site_dir)
        browsers_ready = check("Install Playwright browsers", "-m", "playwright", "install", *BROWSERS)
        if docs_ready and browsers_ready:
            from playwright.sync_api import sync_playwright

            with sync_playwright() as playwright:
                chrome = playwright.chromium.executable_path
            check("Light and dark assets", "scripts/check_theme_assets.py", "--site-dir", site_dir, "--chrome", chrome)
            browser_args = [arg for browser in BROWSERS for arg in ("--browser", browser)]
            check(
                "Browser demo", "-m", "pytest", "browser_tests/", "-q", *browser_args,
                "--site-dir", site_dir, "--tracing", "retain-on-failure",
                "--screenshot", "only-on-failure", "--output", ROOT / "build" / "browser-check-results",
            )
        else:
            results["Light and dark assets"] = "blocked"
            results["Browser demo"] = "blocked"

        source = work / "source"
        source.mkdir()
        prepare_source(source)
        readme = source / "README.md"
        readme_ready = check("Prepare PyPI README", "scripts/check_readme.py", "--prepare", "--readme", readme)
        if docs_ready and readme_ready:
            check("PyPI README", "scripts/check_readme.py", "--readme", readme, "--site-dir", site_dir)
        else:
            results["PyPI README"] = "blocked"

        distributions = work / "dist"
        if readme_ready and check(
            "Build distributions", "-m", "build", "--no-isolation", "--outdir", distributions, source,
        ):
            check("Package metadata", "-m", "twine", "check", "--strict", *sorted(distributions.iterdir()))
            check("Release artifacts", "scripts/check_release_artifacts.py", "--dist", distributions)
            wheel, = distributions.glob("*.whl")
            wheel_python = wheel_environment(work / "wheel-env")
            if check(
                "Install built wheel", "-m", "pip", "install", "--no-index", "--no-deps", "--ignore-installed",
                wheel, cwd=work, python=wheel_python,
            ):
                check("Installed quick starts", ROOT / "scripts/check_quickstart.py", cwd=work, python=wheel_python)
                check("Documentation examples", ROOT / "scripts/check_doc_examples.py", cwd=work, python=wheel_python)
                check(
                    "Installed CLI and notebooks", ROOT / "scripts/check_installed_workflow.py",
                    cwd=work, python=wheel_python,
                )
            else:
                results["Installed quick starts"] = "blocked"
                results["Documentation examples"] = "blocked"
                results["Installed CLI and notebooks"] = "blocked"
        else:
            results["Package metadata"] = "blocked"
            results["Release artifacts"] = "blocked"
            results["Installed quick starts"] = "blocked"
            results["Documentation examples"] = "blocked"
            results["Installed CLI and notebooks"] = "blocked"

    print("\nLocal check results")
    for name, result in results.items():
        print(f"  {name}: {result}")
    return 0 if all(result == "passed" for result in results.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
