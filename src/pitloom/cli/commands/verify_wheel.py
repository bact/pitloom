# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The ``verify-wheel`` subcommand: structural check of a wheel's embedded SBOM."""

from __future__ import annotations

import argparse
import logging
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from pitloom._sbom_document import one_sbom_check
from pitloom._sbom_format import check_spdx3_name_version
from pitloom._wheel_sbom_location import read_wheel_name_version_from_path
from pitloom.assemble import RECOMMENDED_EXTENSIONS, EmbeddedSbomLocation
from pitloom.cli._path_args import non_empty_name
from pitloom.cli.commands.utils import (
    _collect_wheel_paths,
    _locate_and_detect,
    cli_error_handler,
    report_wheel_failure,
)
from pitloom.cli.kv_output import print_kv
from pitloom.core.internal_error import reraise_internal
from pitloom.core.invocation import run_within
from pitloom.messages import say_summary
from pitloom.messages.wheel_sboms import (
    VERIFY_WHEEL_OK,
    VERIFY_WHEEL_WARNED,
    say_identity_mismatches,
    warn_cross_check_gaps,
    warn_not_spdx3,
    warn_wrong_extension,
)

log = logging.getLogger(__name__)


class _WarningCount(logging.Handler):
    """Counts Pitloom's ``WARNING:`` records, prints none."""

    def __init__(self) -> None:
        super().__init__(logging.WARNING)
        self.number = 0

    def emit(self, record: logging.LogRecord) -> None:
        self.number += record.levelno == logging.WARNING and (
            record.name.split(".", 1)[0] == "pitloom"
        )


@contextmanager
def _warnings_said() -> Iterator[Callable[[], bool]]:
    """While open, whether Pitloom said a ``WARNING:``, whichever check or
    read of the wheel said it. On the root logger, as a read may call
    :func:`~pitloom.logging_config.configure_logging`, which replaces the
    handlers of ``pitloom``."""
    counter = _WarningCount()
    logger = logging.getLogger()
    logger.addHandler(counter)
    try:
        yield lambda: counter.number > 0
    finally:
        logger.removeHandler(counter)


def _check_location(
    wheel_path: Path,
    location: EmbeddedSbomLocation,
    sbom_format: str | None,
) -> bool:
    """Check that the embedded SBOM's extension is the one recommended for its
    format; a mismatch, or an SBOM that is not SPDX 3 JSON-LD (its name and
    version are then not checked either, :func:`_check_name_version`), is a
    ``WARNING:``. Returns ``True`` always.

    *location* and *sbom_format* (``None`` for an unrecognised format) come
    from :func:`~pitloom.cli.commands.utils._locate_and_detect`, run once
    against the wheel on disk, so ``--verify`` and ``--validate`` share one
    read.
    """
    recommended = RECOMMENDED_EXTENSIONS.get(sbom_format) if sbom_format else None
    if recommended is None:
        warn_not_spdx3(log, wheel_path.name, location.arcname)
    elif not location.arcname.endswith(recommended):
        warn_wrong_extension(log, wheel_path.name, location.arcname, recommended)
    return True


def _check_name_version(
    wheel_path: Path,
    identity: tuple[str | None, str | None] | None,
    location: EmbeddedSbomLocation,
    sbom_format: str | None,
    *,
    fail_on_mismatch: bool,
) -> bool:
    """Cross-check the embedded SBOM's declared subject name/version
    against *identity*, the wheel's own ``.dist-info/METADATA`` name/version
    (see :func:`pitloom._sbom_format.check_spdx3_name_version`).

    Nothing is compared, or said again, where a line has already said why:
    *identity* is ``None`` (no ``METADATA`` was read) or *sbom_format* is
    (:func:`_check_location`).

    Non-fatal (`WARNING:`, returns ``True``) unless *fail_on_mismatch* --
    matches `_check_location`'s severity convention. Extraction failures
    (unsupported SBOM format, or SPDX3 with an unexpected graph shape) are
    always non-fatal `WARNING:`s regardless of *fail_on_mismatch* --
    "couldn't check" is a different finding than "checked and it's
    wrong," and shouldn't be escalated by a flag meant for the latter.

    Two sibling severity policies exist for this same comparison, each
    deliberately different because the risk profile differs -- see
    :func:`pitloom.embed._enforce_sbom_name_version` (fatal by default,
    since it runs *before* a wheel is written and refuses to write a
    known-wrong SBOM) and
    :func:`pitloom.cli.commands.embed_wheel._warn_on_name_version_mismatch`
    (always non-fatal, since it runs *after* an embed that either already
    passed this same pre-write check or was explicitly forced past it).
    """
    if identity is None or sbom_format is None:
        return True
    mismatches, gaps = check_spdx3_name_version(*identity, location.data, sbom_format)
    warn_cross_check_gaps(log, wheel_path.name, gaps)

    if not mismatches:
        return True

    if fail_on_mismatch:
        say_identity_mismatches(log, wheel_path.name, mismatches, level=logging.ERROR)
        return False
    say_identity_mismatches(log, wheel_path.name, mismatches)
    return True


@run_within(one_sbom_check)
def _check_one_wheel(
    wheel_path: Path, sbom_filename: str | None, *, fail_on_mismatch: bool
) -> bool:
    """Verify one wheel's embedded SBOM location/extension and cross-check
    its declared name/version against the wheel's own METADATA. Returns
    success; a wheel Pitloom refuses is reported as one ``ERROR:`` and fails
    alone."""
    located = _locate_and_detect(wheel_path, sbom_filename)
    if located is None:
        return False
    location, sbom_format = located
    location_ok = _check_location(wheel_path, location, sbom_format)
    try:
        identity = read_wheel_name_version_from_path(wheel_path, report=True)
    except (ValueError, OSError) as exc:
        reraise_internal(exc)
        report_wheel_failure(exc, wheel_path)
        return False

    version_ok = _check_name_version(
        wheel_path,
        identity,
        location,
        sbom_format,
        fail_on_mismatch=fail_on_mismatch,
    )
    return location_ok and version_ok


@cli_error_handler
def _run_verify_wheel_command(args: argparse.Namespace) -> int:
    """Run `loom verify-wheel`.

    Structural check: is an SBOM present at the PEP 770 location
    (``.dist-info/sboms/``), does its extension match the recommendation
    for its detected format, and does its declared subject name/version
    match the wheel's own ``.dist-info/METADATA`` (PEP 503/440-normalised).
    A name/version mismatch is a `WARNING:` by default; pass
    `--fail-on-mismatch` to make it an `ERROR:` (exit 1) instead. See
    `validate-wheel` for schema/SHACL content validation.
    """
    wheel_paths = _collect_wheel_paths(args.wheel_files)
    if not wheel_paths:
        return 1

    all_ok = True
    warned = 0
    for wheel_path in wheel_paths:
        with _warnings_said() as said:
            ok = _check_one_wheel(
                wheel_path, args.sbom_filename, fail_on_mismatch=args.fail_on_mismatch
            )
        warned += said()
        print_kv(WHEEL=wheel_path.name, STATUS="ok" if ok else "failed")
        all_ok = all_ok and ok

    if all_ok and warned:
        say_summary(log, VERIFY_WHEEL_WARNED, number=len(wheel_paths), warned=warned)
    elif all_ok:
        say_summary(log, VERIFY_WHEEL_OK, number=len(wheel_paths))
    return 0 if all_ok else 1


def add_parser(subparsers: Any, _parent_parser: argparse.ArgumentParser) -> None:
    """Add the ``verify-wheel`` subcommand to the main parser."""
    verify_parser = subparsers.add_parser(
        "verify-wheel",
        help=(
            "Check a wheel's embedded SBOM is at the correct PEP 770 "
            "location, has the extension recommended for its format, and its "
            "declared name/version match the wheel's own METADATA."
        ),
    )
    verify_parser.add_argument(
        "wheel_files",
        type=str,
        nargs="+",
        help="Path(s) or glob pattern(s) of built .whl file(s) to check.",
    )
    verify_parser.add_argument(
        "--sbom-filename",
        type=non_empty_name,
        default=None,
        metavar="NAME",
        help="Expect this exact filename under .dist-info/sboms/.",
    )
    verify_parser.add_argument(
        "--fail-on-mismatch",
        action="store_true",
        help=(
            "Exit non-zero if the SBOM's declared name/version doesn't "
            "match the wheel's .dist-info/METADATA (default: WARNING only)."
        ),
    )
    verify_parser.set_defaults(func=_run_verify_wheel_command)
