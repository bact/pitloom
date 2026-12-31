# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Shared types for per-backend wheel file discovery.

See also: :mod:`pitloom.core._models_wheel_dispatch` (dispatch facade),
:mod:`pitloom.core._models_wheel_hatchling`,
:mod:`pitloom.core._models_wheel_setuptools`.
"""

from __future__ import annotations

import logging
import os
import re
import threading
from collections.abc import Callable, Iterable, Iterator, Mapping
from contextlib import contextmanager
from pathlib import Path
from types import MappingProxyType
from typing import TYPE_CHECKING, NamedTuple, Protocol, TypedDict

from pitloom.core._models_wheel_unlistable import is_said_unlistable
from pitloom.core._project_code import ProjectCode
from pitloom.core.claim import KIND_CONFIG, SourceRef
from pitloom.core.clone_mark import in_remote_clone
from pitloom.core.content_type_config import ConfigOrigin, ContentTypeOverride
from pitloom.core.content_type_failures import ContentTypeFailures
from pitloom.core.path_probe import is_missing_errno
from pitloom.core.quote_source import quote_source
from pitloom.core.source_path import source_names
from pitloom.logging_config import cut_text, one_line
from pitloom.messages import SURFACE_LIBRARY, CodedValueError
from pitloom.messages.build import BUILD_TIMEOUT_NAMES
from pitloom.messages.config import Parameter, invalid_type
from pitloom.messages.file_discovery import FAILED_LINE, warn_discovery
from pitloom.messages.options import OPTION_INVALID

if TYPE_CHECKING:
    from pitloom.extract._file_headers import FileHeaderMetadata

#: Whether :func:`warn_discovery_failed` ran on this thread since the last
#: :func:`take_discovery_failure`: a discoverer runs on its caller's thread,
#: so the caller can tell "gave up after a failure" from "found nothing
#: declared" without a second signal in the discoverer's return value.
_DISCOVERY_FAILURE = threading.local()


class DiscoveryTimeoutError(Exception):
    """A file discovery in a Git URL's clone took longer than its cap
    (:func:`pitloom.core._models_wheel_guard.discovery_deadline`), which
    already said so; *pitloom_code* is that warning's code."""

    def __init__(self, seconds: float, *, pitloom_code: str) -> None:
        super().__init__(f"file discovery stopped after {seconds:g} seconds")
        self.pitloom_code = pitloom_code


class BackendPieceMissingError(Exception):
    """The installed build backend lacks a private piece a discovery calls
    (a later setuptools without ``pyprojecttoml._apply``): a condition of
    the environment, not a bug in Pitloom, so the discovery fails, says so
    and the file list falls back. Its text is Pitloom's own."""


class DiscoveryExitError(Exception):
    """A ``sys.exit()`` while a discovery listed the files (of the project's
    code, or of a backend): the discovery fails, not the run."""

    def __init__(self, status: object) -> None:
        super().__init__(f"sys.exit({status!r}) while listing files")


class CloneCodeRefusedError(Exception):
    """A module of a Git URL's clone, or a program that takes its settings from
    the clone, was about to run in a discovery
    (:func:`pitloom.core._models_wheel_guard.discovery_deadline`). Its text is
    Pitloom's own."""


def discovery_failure_text(exc: BaseException, project_dir: Path) -> str:
    """What a ``WARNING:`` says of *exc*, the failure of a file discovery of
    *project_dir*: its text, on one line; a refusal of the system's is its
    cause and the place, less the place when a line of its own names it
    (:func:`~pitloom.core._models_wheel_unlistable.is_said_unlistable`); in a
    Git URL's clone its type alone, as a backend's text can quote a file it
    read (a ``.git/config``, a host file a setting names), unless Pitloom
    wrote it."""
    ours = (BackendPieceMissingError, CloneCodeRefusedError)
    if not in_remote_clone() or isinstance(exc, ours):
        if isinstance(exc, OSError) and not is_missing_errno(exc):
            return _refusal_text(exc, project_dir)
        return one_line(exc)
    return f"{type(exc).__name__} (text not shown for a downloaded repository)"


def _refusal_text(exc: OSError, project_dir: Path) -> str:
    cause = one_line(exc.strerror or exc)
    place = exc.filename
    if not isinstance(place, (str, bytes, os.PathLike)) or not exc.strerror:
        return cause
    if is_said_unlistable(place, project_dir):
        return cause
    return f"{cause}: {quote_source(place)}"


def warn_discovery_failed(
    log: logging.Logger, backend: str, project_dir: Path, exc: Exception
) -> None:
    """Log the one-line ``WARNING:`` for a backend discoverer whose own file
    discovery raised, just before it returns ``None`` (the caller then
    falls back), saying *exc* as :func:`discovery_failure_text` does; none
    for a :class:`DiscoveryTimeoutError`, already said. *backend* is the
    display name, e.g. ``"Hatchling"``. None either within
    :func:`failures_unsaid`."""
    if isinstance(exc, DiscoveryTimeoutError) or failure_is_unsaid():
        mark_discovery_failed()
        return
    warn_discovery(
        log,
        FAILED_LINE,
        dir=project_dir,
        discoverer=backend,
        error=discovery_failure_text(exc, project_dir),
    )
    mark_discovery_failed()


def mark_discovery_failed() -> None:
    """Record on this thread that a discoverer logged its own failure and is
    about to return ``None`` (:func:`warn_discovery_failed` does; a discoverer
    with a failure message of its own calls this)."""
    _DISCOVERY_FAILURE.reported = True


@contextmanager
def failures_unsaid() -> Iterator[None]:
    """Within it, on this thread, a discoverer that fails says nothing: it is
    asked again, after a failure that was said."""
    _DISCOVERY_FAILURE.unsaid = True
    try:
        yield
    finally:
        _DISCOVERY_FAILURE.unsaid = False


def failure_is_unsaid() -> bool:
    """Whether this thread is within :func:`failures_unsaid`."""
    return getattr(_DISCOVERY_FAILURE, "unsaid", False) is True


def take_discovery_failure() -> bool:
    """Whether a discoverer reported a failure on this thread since the last
    call, and forget it. Call it before a discoverer (to clear a stale
    report) and after it returns ``None``."""
    reported: bool = getattr(_DISCOVERY_FAILURE, "reported", False)
    _DISCOVERY_FAILURE.reported = False
    return reported


class IncludedFile(NamedTuple):
    """One file that belongs in the wheel, as resolved by a backend.

    Mirrors the two attributes every backend-specific discoverer and
    Hatchling's own ``hatchling.builders.plugin.interface.IncludedFile``
    both expose, so the shared per-file processing loop in
    :mod:`pitloom.core._models_wheel` can consume either uniformly.

    *built*: the file was extracted from a wheel a build just produced
    (``--allow-build``), not found in the project: a copy wherever the
    extraction directory lies, ``TMPDIR`` inside the project included.
    """

    path: str
    distribution_path: str
    built: bool = False


# pylint: disable-next=too-few-public-methods
class BackendDiscoverer(Protocol):
    """Call signature every backend discovery module's ``discover()`` must
    share, so the dispatch registry in
    :mod:`pitloom.core._models_wheel_dispatch` can call any of them
    uniformly -- adding a new backend is then one
    module implementing this signature plus one registry entry, never a
    special case at the call site. *pyproject_data*, when given, is the
    already-parsed ``pyproject.toml`` (see
    :func:`pitloom.extract.project.setuptools.read_pyproject_toml`); a backend
    that doesn't need it (e.g. Hatchling, which re-reads config itself via
    ``WheelBuilder``) still accepts and ignores the keyword. *build_dir*,
    given to a backend registered as needing one (PDM), is an empty
    directory Pitloom made and removes once the SBOM is written; every
    other backend accepts and ignores it. *code* says what a backend
    that would run the project's own code (Hatchling, PDM, setuptools) does
    with the settings that name it."""

    def __call__(
        self,
        project_dir: Path,
        *,
        pyproject_data: dict[str, object] | None = None,
        build_dir: Path | None = None,
        code: ProjectCode = ProjectCode.LEFT_OUT,
    ) -> list[IncludedFile] | None: ...


def has_resolvable_pyproject_config(
    pyproject_data: dict[str, object], backend: str
) -> bool:
    """Whether the parsed ``pyproject.toml`` declares enough for *backend*
    to resolve packages from: a PEP 621 ``[project]`` table (every
    registered backend's own zero-config auto-discovery applies here,
    even without an explicit ``[tool.<backend>]`` table) or an explicit
    ``[tool.<backend>]`` table. A ``pyproject.toml`` with only
    ``[build-system]`` (e.g. packages declared imperatively in
    ``setup.py`` instead) declares neither.

    Shared by :mod:`pitloom.core._models_wheel_setuptools` (deciding
    whether to attempt static discovery at all) and
    :mod:`pitloom.core._models_wheel_dispatch` (deciding what a failed
    discoverer's fallback ``WARNING:`` should say), so the two stay in
    sync rather than re-deriving the same check independently."""
    tool = pyproject_data.get("tool", {})
    return "project" in pyproject_data or (
        backend in tool if isinstance(tool, dict) else False
    )


_UV_BUILD_FILE_FILTER_KEYS = ("wheel-exclude", "wheel-include")
"""``[tool.uv.build-backend]`` keys that actually filter which files
reach the wheel -- deliberately narrower than every key that table can
hold. ``module-name``/``module-root``/``namespace`` change *where*
uv_build looks for the package, not which of its files it keeps, and
empirically make no difference to the resolved file set (the langfuse
fixture declares ``module-root`` and still matches the Hatchling
heuristic exactly -- see the validation round cited below); including
them here would warn on projects where the heuristic is already
correct, same false-positive-warning failure mode this check exists to
avoid on the *file list* itself."""


def has_uv_build_backend_overrides(pyproject_data: dict[str, object]) -> bool:
    """Whether the parsed ``pyproject.toml`` declares one of
    ``[tool.uv.build-backend]``'s file-filtering keys
    (:data:`_UV_BUILD_FILE_FILTER_KEYS`) with a non-empty value --
    uv_build-specific include/exclude directives that only uv_build
    itself understands.

    uv_build has no static discovery module of its own (see
    :mod:`pitloom.core._models_wheel_dispatch`), so the Hatchling-based
    heuristic fallback used in its place has no way to honour these --
    it can only see files that physically exist on disk, not a
    directive telling it to exclude some of them. Confirmed empirically
    (``working-docs/implementation/backend-file-discovery-validation.md``'s
    "``--allow-build`` build-and-read" round, 2026-09-15): a project
    with ``wheel-exclude`` populated is exactly the case where the
    fallback's file list diverges from the real wheel's (over-inclusion
    only, in the one case tested -- see that round's findings).

    Used only to sharpen the fallback's own ``WARNING:`` wording with a
    concrete pointer to ``--allow-build`` when this specific, known
    divergence risk is present -- never to change dispatch behaviour
    itself, and never consulted for any backend other than uv_build."""
    tool = pyproject_data.get("tool")
    if not isinstance(tool, dict):
        return False
    uv = tool.get("uv")
    if not isinstance(uv, dict):
        return False
    build_backend = uv.get("build-backend")
    if not isinstance(build_backend, dict):
        return False
    return any(build_backend.get(key) for key in _UV_BUILD_FILE_FILTER_KEYS)


def is_dist_info_path(distribution_path: str) -> bool:
    """Whether *distribution_path* falls under a wheel's own
    ``<name>-<version>.dist-info/`` directory -- build-generated,
    never a project source file.

    No existing static backend module needs this: each one's underlying
    library (``recurse_included_files()``, ``find_files_to_add()``,
    ``WheelBuilder.get_files()``, ``Module.iter_files()``, setuptools'
    ``build_py``) never surfaces ``.dist-info`` paths from its own
    file-discovery entry point in the first place. This is the first
    consumer -- :mod:`pitloom.core._models_wheel_build_and_read`, which
    reads an already-built wheel's real zip contents (which genuinely
    does contain ``.dist-info``) and must filter it back out to match
    every other backend's ``IncludedFile`` contract of pre-build source
    files only.

    *distribution_path* MUST already be POSIX-normalised (see
    :func:`to_posix_distribution_path`; for a wheel member name,
    :func:`pitloom.core.archive_member_names.zip_file_members`) -- this function does no
    normalisation of its own and will not recognise a
    backslash-separated path as a ``.dist-info`` path.
    """
    return "/" in distribution_path and distribution_path.split("/", 1)[0].endswith(
        ".dist-info"
    )


def to_posix_distribution_path(path: str) -> str:
    """Normalise *path* to forward-slash separators for use as an
    ``IncludedFile.distribution_path`` -- a wheel's internal paths are
    always ``/``-separated regardless of the platform Pitloom runs on.

    Shared so this one-line normalisation doesn't keep getting
    hand-copied per backend discovery module (setuptools, Hatchling,
    Poetry, Flit each needed it independently) -- see AGENTS.md's note
    that a pattern repeated across 3+ call sites drifts. A wheel's own ZIP
    member names need more than this (``./``, ``..``, absolute names): use
    :func:`pitloom.core.archive_member_names.zip_file_members`."""
    return path.replace("\\", "/")


class FileScanConfig(NamedTuple):
    """Optional per-file header/content-type scanner config, bundled so
    it threads through :mod:`pitloom.core._models_wheel`'s per-file
    helpers as one object instead of four separate parameters each.

    ``parse_header``/``detect_content`` are ``None`` when their
    respective scan (``scan_file_headers``/``detect_content_type``) is
    off -- see :func:`~pitloom.core._models_wheel_header._resolve_file_header_extras`,
    the sole consumer. ``bytes_as_is``: record a Git LFS pointer's own
    digests, not its ``oid`` (see :func:`~pitloom.core.file_hash.digest_fields`).
    ``override_sources``: how a claim names the file each override was read
    from (:func:`override_sources`). ``failures`` collects the files the
    detection failed on, for the scan to say.
    """

    parse_header: Callable[[bytes, str, str], FileHeaderMetadata | None] | None
    detect_content: (
        Callable[
            [bytes, str, str, ContentTypeFailures | None, str],
            tuple[str | None, str | None],
        ]
        | None
    )
    content_type_overrides: tuple[ContentTypeOverride, ...]
    content_type_detector: str
    bytes_as_is: bool = False
    override_sources: Mapping[ConfigOrigin, SourceRef] = MappingProxyType({})
    failures: ContentTypeFailures | None = None


class FileHeaderExtras(TypedDict):
    """Keyword arguments for :class:`~pitloom.core.project.ProjectFile`'s
    header/content-type fields."""

    copyright_text: str | None
    copyright_source: str | None
    file_contributors: list[str]
    file_type: str | None
    spdx_license_identifier: str | None
    content_type: str | None
    content_type_method: str | None
    content_type_source: SourceRef | None


def override_sources(
    overrides: Iterable[ContentTypeOverride], project_dir: Path
) -> dict[ConfigOrigin, SourceRef]:
    """The source a claim names for each place *overrides* were read from:
    the configuration file by its path below *project_dir*, else by its name
    alone (never a path of this machine), at the table."""
    found: dict[ConfigOrigin, SourceRef] = {}
    for origin in {o.origin for o in overrides if o.origin is not None}:
        names = source_names(origin.file, project_dir)
        found[origin] = SourceRef(
            label=names.label,
            kind=KIND_CONFIG,
            location=origin.location,
            listed=names.listed,
        )
    return found


DEFAULT_BUILD_TIMEOUT_SECONDS = 1200
"""``--build-timeout`` default (20 minutes) when the caller gives none."""

MAX_BUILD_TIMEOUT_SECONDS = 604_800
"""``--build-timeout`` upper bound (7 days). There is no "0 = unlimited":
an unbounded build is exactly the hang the timeout exists to prevent."""


class BuildSettings(NamedTuple):
    """``--allow-build`` options, bundled so they thread through
    :mod:`pitloom.core._models_wheel_dispatch` as one value (``None`` there
    means ``--allow-build`` is off)."""

    isolated: bool
    timeout: int


# Out-of-range values of this magnitude are described, never formatted:
# str() of an int beyond sys.get_int_max_str_digits() raises ValueError.
_ECHO_LIMIT = 10**12


def _out_of_range(shown: str) -> ValueError:
    return CodedValueError(OPTION_INVALID, limit=MAX_BUILD_TIMEOUT_SECONDS, value=shown)


def validate_build_timeout(value: object) -> int:
    """Return *value* if it is a valid build timeout in whole seconds.

    Raises a :class:`~pitloom.messages.CodedTypeError` for a non-``int``
    (``bool`` included, even though it subclasses ``int``), named
    ``BuildOptions.timeout`` (argparse hands over an ``int`` only), and
    a :class:`~pitloom.messages.CodedValueError` outside
    ``1..MAX_BUILD_TIMEOUT_SECONDS``, whose line carries no ``Build:``
    prefix: argparse prefixes its own ``argument --build-timeout:``.
    Both are ``option-invalid``.
    """
    # bool subclasses int; True must not pass as a one-second timeout.
    if isinstance(value, bool) or not isinstance(value, int):
        # Only a library caller can pass one: argparse hands over an int.
        where = Parameter(BUILD_TIMEOUT_NAMES[SURFACE_LIBRARY])
        raise invalid_type(where, "integer", value)
    if value > MAX_BUILD_TIMEOUT_SECONDS:
        shown = (
            str(value)
            if value < _ECHO_LIMIT
            else f"more than {MAX_BUILD_TIMEOUT_SECONDS}"
        )
        raise _out_of_range(shown)
    if value < 1:
        raise _out_of_range(str(value) if value > -_ECHO_LIMIT else "less than 1")
    return value


def resolve_build_timeout(value: int | None) -> int:
    """Return :data:`DEFAULT_BUILD_TIMEOUT_SECONDS` for ``None``, else the
    validated *value* (see :func:`validate_build_timeout`)."""
    if value is None:
        return DEFAULT_BUILD_TIMEOUT_SECONDS
    return validate_build_timeout(value)


# [0-9], not \d: \d also matches non-ASCII digits such as Arabic-Indic ones.
_BARE_SECONDS_RE = re.compile(r"[0-9]+")
_DURATION_RE = re.compile(r"(?:([0-9]+)h)?(?:([0-9]+)m)?(?:([0-9]+)s)?")
_UNIT_SECONDS = (3600, 60, 1)
_MAX_SIGNIFICANT_DIGITS = len(str(MAX_BUILD_TIMEOUT_SECONDS))


def parse_build_timeout(text: str) -> int:
    """Parse a CLI/GitHub Action duration string into validated seconds.

    Accepted: bare ASCII digits (seconds, e.g. ``900``), or ``h``/``m``/``s``
    units in that order, each at most once (``90m``, ``1h30m``,
    ``1h30m45s``). Every unit-bearing value accepted here means the same
    in Go's ``time.ParseDuration``. Components are not capped individually
    (``1h90m`` is fine); only the total is range-checked
    (see :func:`validate_build_timeout`).

    Rejected with :class:`ValueError`: decimals, ``ms``/``d`` units,
    upper-case units, signs, whitespace (never stripped), repeated or
    out-of-order units, and non-ASCII digits.
    """
    shown = cut_text(text, 40)
    invalid = ValueError(
        f"invalid duration {shown!r} (use seconds, or h/m/s units like 1h30m)"
    )
    # No strip(): surrounding whitespace is an error, not trimmed.
    if _BARE_SECONDS_RE.fullmatch(text):
        parts: tuple[str | None, ...] = (None, None, text)
    else:
        match = _DURATION_RE.fullmatch(text)
        # The all-optional pattern also matches "", which is not a duration.
        if match is None or not any(match.groups()):
            raise invalid
        parts = match.groups()
    # int() refuses digit strings beyond sys.get_int_max_str_digits(), so
    # drop leading zeros first; a component with more significant digits
    # than the maximum is out of range whatever its unit.
    digits = [None if part is None else part.lstrip("0") or "0" for part in parts]
    if any(part and len(part) > _MAX_SIGNIFICANT_DIGITS for part in digits):
        raise _out_of_range(f"more than {MAX_BUILD_TIMEOUT_SECONDS}")
    seconds = sum(
        int(part) * unit
        for part, unit in zip(digits, _UNIT_SECONDS, strict=True)
        if part is not None
    )
    return validate_build_timeout(seconds)
