# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Shared ``add_*_argument()`` flag definitions and the helpers that turn the
parsed flags into library values (:func:`build_options_from_args`,
:func:`byte_budget`).

Config-cascade resolution (parsed ``args`` plus ``[tool.pitloom]`` into
effective settings) is in :mod:`pitloom.cli.options_resolve`, re-exported
here.
"""

from __future__ import annotations

import argparse

# Re-exports, listed in ``__all__`` below (satisfies both mypy's
# explicit-reexport check and pyflakes); see the module docstring.
from pitloom.cli.options_resolve import (
    _load_pitloom_tool_section,
    _quote_optional,
    _resolve_creation_metadata,
    _resolve_describe_relationship,
    _resolve_hf_output_path,
    _resolve_model_output_path,
    _resolve_output_path,
    _resolve_output_source,
    _resolve_pretty,
    _resolve_project_generation_settings,
    _resolve_project_paths,
    _ResolvedCreationMetadata,
    _ResolvedCreators,
    _ResolvedTools,
    _ResolvedValue,
)
from pitloom.core._models_wheel_types import parse_build_timeout
from pitloom.core.build_options import BuildOptions
from pitloom.core.creation import iso_datetime_or_none
from pitloom.core.model_extract_limit import positive_problem
from pitloom.core.provenance import budget_problem
from pitloom.core.provenance_scan_options import MAX_SCAN_TIMEOUT_SECONDS
from pitloom.messages.config import must_be

__all__ = [
    "_load_pitloom_tool_section",
    "_quote_optional",
    "_resolve_creation_metadata",
    "_resolve_describe_relationship",
    "_resolve_hf_output_path",
    "_resolve_model_output_path",
    "_resolve_output_path",
    "_resolve_output_source",
    "_resolve_pretty",
    "_resolve_project_generation_settings",
    "_resolve_project_paths",
    "_ResolvedCreationMetadata",
    "_ResolvedCreators",
    "_ResolvedTools",
    "_ResolvedValue",
    "add_offline_argument",
    "add_use_lockfile_argument",
    "add_allow_build_argument",
    "add_no_build_isolation_argument",
    "add_build_timeout_argument",
    "build_options_from_args",
    "add_debug_argument",
    "byte_budget",
]


def add_offline_argument(parser: argparse.ArgumentParser, effect: str) -> None:
    """Add the shared ``--offline``/``--no-offline`` flag.

    The mechanics (``BooleanOptionalAction``, ``default=None`` so the CLI
    can defer to ``[tool.pitloom] offline`` when omitted) and the closing
    "Defers to..." sentence are identical for every command that offers
    this flag; only what "forbid network access" actually does differs by
    command/target. *effect* is spliced in verbatim right after "Forbid
    network access" (include its own leading punctuation and trailing
    period, e.g. ``" -- skip PyPI lookup, no error (...)."``) so each
    caller keeps its own accurate, command-specific wording instead of one
    generic sentence that would misdescribe some commands' actual behaviour.
    """
    parser.add_argument(
        "--offline",
        action=argparse.BooleanOptionalAction,
        default=None,
        help=(
            f"Forbid network access{effect} Defers to [tool.pitloom] "
            "offline (off by default) when omitted."
        ),
    )


def add_use_lockfile_argument(parser: argparse.ArgumentParser, effect: str) -> None:
    """Add the shared ``--use-lockfile``/``--no-use-lockfile`` flag.

    Unlike ``--offline``/``--enrich`` this is an *opt-out* flag: the lock/pin
    file cascade is on by default. ``default=None`` here still means
    "unset", deferring to ``[tool.pitloom] use-lockfile`` (itself on by
    default) when omitted.
    """
    parser.add_argument(
        "--use-lockfile",
        action=argparse.BooleanOptionalAction,
        default=None,
        help=(
            f"Resolve exact versions from a lock/pin file cascade{effect} "
            "Defers to [tool.pitloom] use-lockfile (on by default) when "
            "omitted."
        ),
    )


def add_allow_build_argument(parser: argparse.ArgumentParser) -> None:
    """Add the shared ``--allow-build`` flag.

    Unlike ``--offline``/``--use-lockfile`` above, this is a plain
    ``store_true`` flag with a literal ``False`` default, not a
    ``BooleanOptionalAction`` deferring to ``[tool.pitloom]`` when unset --
    deliberately: the config file being read lives in the (untrusted)
    project being scanned, and it must never be able to silently opt
    itself into third-party code execution. This always defaults to off
    and must be passed explicitly on every invocation that wants it.
    """
    parser.add_argument(
        "--allow-build",
        action="store_true",
        default=False,
        help=(
            "SECURITY: allow Pitloom to invoke a project's own PEP 517 "
            "build backend (subprocess; may install build-requires from "
            "the network) to discover a wheel's real file list -- either "
            "for a backend with no static-config discovery module of its "
            "own (currently: uv_build), or as a fallback when a "
            "supported backend's own static discovery fails on this "
            "project -- and to run the project's own code its build "
            "configuration names (a custom metadata hook, cmdclass, an "
            "attr version, pdm_build.py) while the files are listed, or "
            "for its version (PDM's version_format, or a version pattern of its "
            "own). "
            "Executes third-party build-time code. Off by default -- "
            "without it, an unhandled or failed backend falls back to the "
            "Hatchling-based heuristic, and the settings that name code are "
            "left out, with a WARNING:. Deliberately has no "
            "[tool.pitloom] equivalent, unlike --offline/--content-type "
            "above: a target project's "
            "own pyproject.toml must never be able to silently enable "
            "code execution for whoever scans it."
        ),
    )


def add_allow_signed_wheel_argument(parser: argparse.ArgumentParser) -> None:
    """Add the shared ``--allow-signed-wheel`` flag (``embed-wheel`` and
    ``wheel --embed``).

    A plain ``store_true`` with a literal ``False`` default, like
    ``--allow-build`` and ``--allow-mismatch``: removing a signature is a
    per-run decision, so no ``[tool.pitloom]`` key can make it ambient.
    """
    parser.add_argument(
        "--allow-signed-wheel",
        action="store_true",
        default=False,
        help=(
            "SECURITY: embed into a wheel that carries a RECORD signature "
            "(RECORD.jws, RECORD.p7s). The embed rewrites RECORD, so the "
            "signature would no longer verify: it is removed, and the wheel "
            "must be re-signed afterwards. Without this flag such a wheel "
            "is refused and left untouched. Deliberately has no "
            "[tool.pitloom] equivalent."
        ),
    )


def add_no_build_isolation_argument(parser: argparse.ArgumentParser) -> None:
    """Add the shared ``--no-build-isolation`` flag. No effect without
    ``--allow-build`` (the library warns if passed without it)."""
    parser.add_argument(
        "--no-build-isolation",
        action="store_true",
        default=False,
        help=(
            "With --allow-build, skip creating an isolated build "
            "environment and use the current Python environment's "
            "already-installed build backend instead (faster, no "
            "network) -- mirrors 'python -m build --no-isolation'. No "
            "effect without --allow-build (logs a WARNING: if passed "
            "alone)."
        ),
    )


def _build_timeout_arg(text: str) -> int:
    """``type=`` callable for ``--build-timeout``: parse *text* via the
    single shared duration parser
    (:func:`~pitloom.core._models_wheel_types.parse_build_timeout`) and
    convert its ``ValueError``/``TypeError`` into
    ``argparse.ArgumentTypeError`` so argparse reports it the normal way
    (``argument --build-timeout: ...``, exit code 2) instead of a raw
    traceback."""
    try:
        return parse_build_timeout(text)
    except (ValueError, TypeError) as exc:
        raise argparse.ArgumentTypeError(str(exc)) from exc


def add_build_timeout_argument(parser: argparse.ArgumentParser) -> None:
    """Add the shared ``--build-timeout`` flag.

    ``default=None`` (like ``--offline``/``--use-lockfile`` above) means
    "not given" -- needed to tell an explicit value apart from Pitloom's
    own default when warning about a stray flag without ``--allow-build``.
    """
    parser.add_argument(
        "--build-timeout",
        type=_build_timeout_arg,
        default=None,
        metavar="DURATION",
        help=(
            "With --allow-build, stop the build after DURATION -- "
            "seconds (e.g. 900) or h/m/s units (e.g. 90m, 1h30m); "
            "default 20m, max 7 days -- and fall back to static file "
            "discovery with a WARNING:. No effect without --allow-build."
        ),
    )


def build_options_from_args(args: argparse.Namespace) -> BuildOptions:
    """Bundle ``--allow-build``/``--no-build-isolation``/``--build-timeout``
    into one :class:`~pitloom.core.build_options.BuildOptions`, unsettled:
    the caller settles it for its target before reading any metadata."""
    return BuildOptions(
        allow=args.allow_build,
        no_isolation=args.no_build_isolation,
        timeout=args.build_timeout,
    )


def _flag_integer(text: str) -> int:
    """*text* as an ``int``, else the flag's refusal (``must be an integer``)."""
    try:
        return int(text)
    except ValueError:
        raise argparse.ArgumentTypeError(must_be("integer", text)) from None


def byte_budget(text: str) -> int:
    """``--max-source-metadata-bytes``: ``0`` or at least 8, as
    :func:`~pitloom.core.provenance.budget_problem` says."""
    value = _flag_integer(text)
    problem = budget_problem(value)
    if problem is not None:
        raise argparse.ArgumentTypeError(must_be(problem, value))
    return value


def scan_timeout_seconds(text: str) -> int:
    """``--provenance-scan-timeout``: whole seconds, 1 to 7 days, as
    :func:`~pitloom.core.provenance_scan_options.validate_scan_timeout`
    checks them."""
    value = _flag_integer(text)
    if not 1 <= value <= MAX_SCAN_TIMEOUT_SECONDS:
        raise argparse.ArgumentTypeError(must_be("scan-timeout", value))
    return value


def positive_byte_ceiling(text: str) -> int:
    """A byte ceiling: a plain integer of at least 1, as
    :func:`~pitloom.core.model_extract_limit.positive_problem` says."""
    value = _flag_integer(text)
    problem = positive_problem(value)
    if problem is not None:
        raise argparse.ArgumentTypeError(must_be(problem, value))
    return value


def creation_datetime(text: str) -> str:
    """``--creation-datetime``: *text* as given when it is an ISO 8601
    date and time
    (:func:`~pitloom.core.creation.iso_datetime_or_none`)."""
    if iso_datetime_or_none(text) is None:
        raise argparse.ArgumentTypeError(must_be("datetime", text))
    return text


def add_debug_argument(parser: argparse.ArgumentParser) -> None:
    """Add the shared ``--debug``/``--no-debug`` flag.

    Same ``BooleanOptionalAction``/``default=None`` mechanics as
    :func:`add_offline_argument` -- ``None`` (the flag omitted) means
    "no explicit choice", letting :func:`pitloom.logging_config.apply_debug_override`
    leave an ambient ``PITLOOM_DEBUG`` as it found it, rather than the CLI
    silently forcing debug output off.
    """
    parser.add_argument(
        "--debug",
        action=argparse.BooleanOptionalAction,
        default=None,
        help=(
            "Surface DEBUG:-level diagnostics on stderr (developer detail, "
            "e.g. why an extraction step was skipped). Same effect as "
            "setting PITLOOM_DEBUG=1; --no-debug overrides an ambient "
            "PITLOOM_DEBUG back off for this invocation. Covers entry "
            "points that don't parse this flag (the Hatchling build hook, "
            "the library API) either way."
        ),
    )
