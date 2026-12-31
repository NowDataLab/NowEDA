"""Measure a bounded large-mode read and report in a fresh Linux or macOS process."""

import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from time import perf_counter

from noweda import read_eda


ROWS = 1_000_000
SAMPLE = 10_000
# Generous limits catch large regressions without timing normal runner jitter.
MAX_SECONDS = 45
MAX_PEAK_MIB = 256


def write_csv(path):
    # Unique, wide strings make accidentally materializing the file expensive.
    payload = "x" * 192
    with path.open("w", encoding="utf-8") as output:
        output.write("event,amount,note\n")
        for row in range(ROWS):
            output.write(f"{row},{row % 100},note-{row}-{payload}\n")


def peak_mib():
    import resource

    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return peak / (1024 ** 2 if sys.platform == "darwin" else 1024)


def check_limits(seconds, peak_growth):
    if seconds > MAX_SECONDS or peak_growth > MAX_PEAK_MIB:
        raise RuntimeError(
            f"Large-mode check exceeded its limits of {MAX_SECONDS} seconds or "
            f"{MAX_PEAK_MIB} MiB of additional peak memory."
        )


def main():
    with TemporaryDirectory() as folder:
        path = Path(folder) / "events.csv"
        write_csv(path)
        baseline = peak_mib()
        start = perf_counter()
        dataset = read_eda(path, mode="large", chunksize=SAMPLE)
        assert dataset.shape == (ROWS, 3)
        assert list(dataset.head(3)["event"]) == [0, 1, 2]
        report = dataset.report_eda()
        seconds = perf_counter() - start
        peak_growth = peak_mib() - baseline
        summary = (
            f"Large mode processed {ROWS:,} rows with a {SAMPLE:,}-row sample "
            f"in {seconds:.2f} seconds. Peak memory grew by {peak_growth:.1f} MiB."
        )
        print(summary)
        if os.environ.get("GITHUB_STEP_SUMMARY"):
            with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as handle:
                print(summary, file=handle)
        assert report["large_mode"]["rows"] == ROWS
        assert report["large_mode"]["sample_rows"] == report["dimensions"]["rows"] == SAMPLE
        assert report["results"]["stats"]["amount"]["count"] == SAMPLE
        check_limits(seconds, peak_growth)


if __name__ == "__main__":
    main()
