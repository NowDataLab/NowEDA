import argparse
import sys
import zlib
from pathlib import Path
from zipfile import BadZipFile

from noweda import read_eda
from noweda.dtypes import is_textual
from noweda.io import _DEFAULT_LARGE_SAMPLE
from noweda.insights.findings import findings_to_review
from noweda.report.html import generate_html_report
from noweda.report.json import generate_json_report


def _colors(stream):
    """Return the bold, cyan, green, yellow, red and reset codes, or empty text for a file or a pipe."""
    codes = ("\033[1m", "\033[36m", "\033[32m", "\033[33m", "\033[31m", "\033[0m")
    return codes if stream is not None and stream.isatty() else ("",) * len(codes)


def _check_paths(parser, args):
    paths = {}
    for name, value in (("input", args.file), ("--html", args.html), ("--json", args.json)):
        if value is None:
            continue
        try:
            path = Path(value).resolve()
            for other, previous in paths.items():
                if path == previous or (path.exists() and previous.exists() and path.samefile(previous)):
                    parser.error(f"{name} and {other} refer to the same file. Choose separate output paths.")
        except (OSError, RuntimeError) as error:
            parser.error(f"Cannot verify {name} path {value!r}: {error}")
        paths[name] = path


def main():
    # Keep the console usable when a redirected stream uses a legacy code page.
    if getattr(sys.stdout, "errors", None) == "strict" and hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="backslashreplace")

    parser = argparse.ArgumentParser(
        description="NowEDA — Automated Exploratory Data Analysis",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Examples:\n"
            "  noweda data.csv\n"
            "  noweda data.csv --html report.html\n"
            "  noweda data.csv --html report.html --json report.json\n"
            "  noweda data.csv.gz --mode large --sample 5000 --html report.html\n"
        ),
    )
    parser.add_argument("file", help="Dataset path. Only load pickle and HDF5 files from trusted sources.")
    parser.add_argument("--mode", choices=("small", "large"), default="small",
                        help="Load into pandas (default) or analyze a disk-backed file")
    parser.add_argument("--sample", type=int, metavar="ROWS",
                        help=f"Maximum analyzed rows in large mode (default: {_DEFAULT_LARGE_SAMPLE:,})")
    parser.add_argument("--html", help="Export HTML report to this path", default=None)
    parser.add_argument("--json", help="Export JSON report to this path", default=None)

    args = parser.parse_args()
    _check_paths(parser, args)
    if args.sample is not None:
        if args.sample <= 0:
            parser.error("--sample must be a positive integer")
        if args.mode != "large":
            parser.error("--sample requires --mode large")

    input_errors = (OSError, ValueError, ImportError, EOFError, BadZipFile, zlib.error)
    if args.mode == "large":
        try:
            from duckdb import Error as DuckDBError
        except ImportError:
            pass  # The loader explains the missing dependency.
        else:
            input_errors += (DuckDBError,)
    try:
        data = read_eda(args.file, mode=args.mode)
        if args.mode == "large":
            report = data.report_eda(sample=args.sample)
            # The terminal tables use the same cached sample as the exports.
            df = data._sample(args.sample)
        else:
            df = data
            report = df.noweda.report()
    except SyntaxError as error:
        # lxml is only required for XML here. Keep unrelated SyntaxErrors visible.
        if not args.file.lower().endswith(".xml"):
            raise
        from lxml.etree import XMLSyntaxError
        if not isinstance(error, XMLSyntaxError):
            raise
        line, column = error.position
        parser.exit(2, f"noweda: Invalid XML in {args.file!r} at line {line}, column {column}: {error.msg}\n")
    except FileNotFoundError as error:
        parser.exit(2, f"noweda: {error}. Check the path or run the command from the file's folder.\n")
    except input_errors as error:
        parser.exit(2, f"noweda: Could not analyze {args.file!r}. {error}\n")
    results = report["results"]
    scores  = report["scores"]
    insights = report["insights"]
    stats  = results.get("stats", {})
    schema = results.get("schema", {})

    bold, cyan, green, yellow, red, reset = _colors(sys.stdout)

    def score_color(val, low=40, mid=70):
        if not isinstance(val, (int, float)):
            return str(val)
        color = green if val >= mid else yellow if val >= low else red
        return f"{color}{val}{reset}"

    bar = "=" * 72
    thin = "-" * 60

    # ── Header ──────────────────────────────────────────────────────────────
    print(f"\n{bold}{cyan}{bar}{reset}")
    print(f"{bold}{cyan}  NowEDA · {args.file}{reset}")
    print(f"{bold}{cyan}{bar}{reset}")
    source_rows = report.get("large_mode", report["dimensions"])["rows"]
    print(f"  Rows    : {bold}{source_rows:,}{reset}")
    print(f"  Columns : {bold}{len(df.columns)}{reset}")
    if len(df) < source_rows:
        print(f"  Analyzed: {len(df):,} rows (sample-based findings)")

    print(f"\n{bold}Findings to review{reset}\n{thin}")
    if df.empty:
        print("  There are no observations to review.")
    else:
        findings = findings_to_review(results, len(df))
        for finding in findings:
            print(f"  • {finding}")
        if not findings:
            print("  See the detailed checks below for other findings.")

    # ── Scores ───────────────────────────────────────────────────────────────
    if not df.empty:
        print(f"\n{bold}Scores{reset}\n{thin}")
        dq   = scores.get("data_quality", "N/A")
        mr   = scores.get("model_readiness", "N/A")
        risk = scores.get("risk", "N/A")
        print(f"  Data Quality    : {score_color(dq)} out of 100")
        print(f"  Model Readiness : {score_color(mr)} out of 100")
        risk_col = f"{red}{risk}{reset}" if isinstance(risk, (int, float)) and risk > 0 else f"{green}{risk}{reset}"
        print(f"  Risk            : {risk_col}  (0 = no signals detected)")

    # ── Column Overview ───────────────────────────────────────────────────────
    print(f"\n{bold}Columns{reset}\n{thin}")
    col_w = max((len(str(c)) for c in df.columns), default=6) + 2
    role_w = 22
    print(f"  {'Column':<{col_w}} {'Dtype':<14} {'Role':<{role_w}} {'Unique':>8} {'Missing':>8}")
    print(f"  {'-'*col_w} {'-'*14} {'-'*role_w} {'--------':>8} {'--------':>8}")
    for col in df.columns:
        dtype  = str(df[col].dtype)
        role   = schema.get(col, {}).get("role", "unknown")
        uniq   = df[col].nunique()
        miss   = int(df[col].isna().sum())
        miss_s = f"{yellow}{miss}{reset}" if miss > 0 else f"{miss}"
        print(f"  {str(col):<{col_w}} {dtype:<14} {role:<{role_w}} {uniq:>8} {miss_s:>8}")

    # ── Numeric Stats ────────────────────────────────────────────────────────
    num_cols = [c for c in df.columns if df[c].dtype.kind in ("i", "u", "f") and c not in results.get("pii", {})]
    if num_cols:
        print(f"\n{bold}Numeric Statistics{reset}\n{thin}")
        print(f"  {'Column':<{col_w}} {'Count':>8} {'Mean':>12} {'Std':>12} {'Min':>10} {'25%':>10} {'50%':>10} {'75%':>10} {'Max':>10} {'Skew':>8}")
        print(f"  {'-'*col_w} {'--------':>8} {'------------':>12} {'------------':>12} {'----------':>10} {'----------':>10} {'----------':>10} {'----------':>10} {'----------':>10} {'--------':>8}")
        for col in num_cols:
            s    = stats.get(col, {})
            count = s.get("count", 0)
            mean  = s.get("mean", float("nan"))
            std   = s.get("std",  float("nan"))
            mn    = s.get("min",  float("nan"))
            q25   = s.get("q25",  float("nan"))
            med   = s.get("median", float("nan"))
            q75   = s.get("q75",  float("nan"))
            mx    = s.get("max",  float("nan"))
            skew  = s.get("skewness", float("nan"))
            skew_s = f"{skew:>8.2f}"
            if abs(skew) > 1:
                skew_s = f"{yellow}{skew_s}{reset}"
            print(f"  {str(col):<{col_w}} {count:>8,} {mean:>12.4g} {std:>12.4g} {mn:>10.4g} {q25:>10.4g} {med:>10.4g} {q75:>10.4g} {mx:>10.4g} {skew_s}")

    # ── Categorical Stats ─────────────────────────────────────────────────────
    cat_cols = [c for c in df.columns if is_textual(df[c])]
    if cat_cols:
        print(f"\n{bold}Categorical Statistics{reset}\n{thin}")
        print(f"  {'Column':<{col_w}} {'Count':>8} {'Unique':>8} {'Top Value':<30} {'Freq':>8}")
        print(f"  {'-'*col_w} {'--------':>8} {'--------':>8} {'-'*30} {'--------':>8}")
        for col in cat_cols:
            s     = stats.get(col, {})
            count = s.get("count", 0)
            uniq  = s.get("unique", 0)
            top   = str(s.get("top_value", "Hidden" if col in results.get("pii", {}) else "N/A"))[:28]
            freq  = s.get("top_freq", 0)
            print(f"  {str(col):<{col_w}} {count:>8,} {uniq:>8} {top:<30} {freq:>8,}")

    # ── Insights ─────────────────────────────────────────────────────────────
    print(f"\n{bold}Insights{reset}\n{thin}")
    if insights:
        for ins in insights:
            print(f"  • {ins}")
    else:
        print("  No issues detected.")

    print(f"\n{cyan}{bar}{reset}\n")

    # ── Exports ───────────────────────────────────────────────────────────────
    try:
        if args.json:
            generate_json_report(report, args.json)
            print(f"JSON report saved to {args.json}")

        if args.html:
            generate_html_report(report, args.html)
            print(f"HTML report saved to {args.html}")
    except (OSError, ValueError) as error:
        parser.exit(2, f"noweda: Could not write the report. {error}\n")
