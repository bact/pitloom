# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The message review: run inputs with a known problem and compare the lines,
the exit status and the SBOM's records with what the docs promise.

Usage, from the checkout, in an environment where Pitloom is installed with
its ``ai``, ``build``, ``content-type`` and ``validate`` extras and the
LicenseID database is built::

    python scripts/message_review --out OUT [--only GLOB] [--surface NAME]
    python scripts/message_review --out OUT --questions

The first writes ``OUT/report.md`` and the runs into a folder that is new,
empty or an earlier report's; it exits 1 when a run
differs from its expectation in a way ``findings.yaml`` does not name, or a
finding named there is gone. The second also writes the scenarios' questions
as cases ``claude plugin eval`` reads; it never runs them.

See also: ``working-docs/design/message-review.md`` (the format, the rules),
``_mr_coverage.py`` (which codes have a scenario).
"""

from __future__ import annotations

import argparse
import fnmatch
import shutil
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

# pylint: disable=wrong-import-position
from _mr_coverage import coverage_table  # noqa: E402
from _mr_load import SURFACES, ScenarioError, load  # noqa: E402
from _mr_questions import write_cases  # noqa: E402
from _mr_report import findings, idle_pins, judge, write  # noqa: E402
from _mr_run import run_all  # noqa: E402

# pylint: enable=wrong-import-position


def _arguments(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="message_review", description=(__doc__ or "").split("\n\n", 1)[0]
    )
    parser.add_argument("--out", type=Path, required=True, help="the report's folder")
    parser.add_argument("--only", default="*", help="run the scenarios of this pattern")
    parser.add_argument("--surface", action="append", choices=SURFACES)
    parser.add_argument("--jobs", type=int, default=4, choices=range(1, 65))
    parser.add_argument("--questions", action="store_true", help="write the eval cases")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Run the review; return the exit status."""
    args = _arguments(argv)
    began = time.monotonic()
    try:
        everything, known = load(), findings()
    except ScenarioError as exc:
        sys.stderr.write(f"ERROR: {exc}\n")
        return 2
    if idle := idle_pins(everything, known):
        sys.stderr.write(f"ERROR: findings.yaml names no run: {'; '.join(idle)}\n")
        return 2
    scenarios = [one for one in everything if fnmatch.fnmatchcase(one.id, args.only)]
    if not scenarios:
        sys.stderr.write(f"ERROR: no scenario matches {args.only}\n")
        return 2
    surfaces = tuple(args.surface or SURFACES)
    if not any(name in surfaces for one in scenarios for name in one.on):
        sys.stderr.write(f"ERROR: none of these runs on {', '.join(surfaces)}\n")
        return 2
    out: Path = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    if any(out.iterdir()) and not (out / "report.md").is_file():
        sys.stderr.write(f"ERROR: {out} is not empty and holds no report\n")
        return 2
    for name in ("runs", "cases"):
        shutil.rmtree(out / name, ignore_errors=True)
    runs = run_all(scenarios, out / "work", args.jobs, surfaces)
    judged = judge(scenarios, runs, known, args.jobs)
    write(out, scenarios, runs, judged, known)
    (out / "coverage.md").write_text(coverage_table(everything), encoding="utf-8")
    if args.questions:
        write_cases(out / "cases", scenarios, runs)
    sys.stdout.write(
        f"SCENARIOS={len(scenarios)} RUNS={len(runs)} NEW={len(judged.new)} "
        f"KNOWN={len(judged.known)} GONE={len(judged.gone)}\n"
    )
    sys.stderr.write(f"INFO: {time.monotonic() - began:.0f} s; {out}/report.md\n")
    return 1 if judged.new or judged.gone else 0


if __name__ == "__main__":
    sys.exit(main())
