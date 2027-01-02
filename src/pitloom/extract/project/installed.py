# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""In-tree ``.egg-info``/``.dist-info`` as a supplementary project-metadata
source (in-tree only: a build backend's editable-install byproduct left next
to ``pyproject.toml``, not the installed record in a venv's
``site-packages``; see ``working-docs/implementation/installed-dist-info-source.md``).

Three concerns:

- Discovery (:func:`find_installed_metadata_candidate`): bounded-glob
  search for an in-tree candidate whose declared ``Name`` matches the
  project already resolved by the static tiers (``pyproject.toml``/
  ``setup.cfg``/``setup.py``).
- Parsing (:func:`_parse_installed_metadata`): RFC 822 Core Metadata
  fields into a :class:`~pitloom.core.project.ProjectMetadata`.
- Reconciliation: folding the parsed installed metadata into the static
  metadata, in :mod:`pitloom.extract.project._installed_reconcile`
  (:func:`~pitloom.extract.project._installed_reconcile.reconcile_installed_metadata`);
  the versions of the candidates left out are recorded by
  :mod:`pitloom.extract.project._installed_copies`.
"""

from __future__ import annotations

import dataclasses
import email
import email.message
import logging
from pathlib import Path

from packaging.utils import canonicalize_name

from pitloom.core import wheel_dist_info
from pitloom.core.core_metadata_text import (
    CoreMetadataText,
    decode_core_metadata,
    say_core_metadata,
)
from pitloom.core.path_confine import open_regular_file
from pitloom.core.path_probe import is_missing_errno
from pitloom.core.placeholder_words import is_placeholder_word
from pitloom.core.project import ProjectMetadata
from pitloom.extract._core_metadata import (
    CoreMetadataSource,
    core_metadata_entry,
    core_metadata_urls_entry,
    parse_project_urls,
)
from pitloom.extract._core_metadata_license import (
    core_metadata_licence_origin,
    core_metadata_licences,
    core_metadata_license_with_source,
)
from pitloom.extract._extract_utils import field_declared, to_str_list
from pitloom.messages import emit
from pitloom.messages.files import Cap, warn_file_unreadable, warn_over_cap
from pitloom.messages.metadata import (
    CANDIDATES_LINE,
    INSTALLED_METADATA_AMBIGUOUS,
    INSTALLED_METADATA_UNUSABLE,
    INSTALLED_NAME_UNREAD_LINE,
    INSTALLED_NO_NAME_LINE,
    METADATA_USE,
    NO_MARKER_LINE,
    OTHER_NAME_LINE,
)

log = logging.getLogger(__name__)

#: Bounded, non-recursive glob patterns searched for an in-tree
#: ``.egg-info``/``.dist-info`` directory -- never ``rglob``/a recursive
#: walk (perf and safety: must not descend into an accidentally-vendored
#: ``node_modules``/``vendor/`` tree sitting inside the project directory).
#:
#: ``src/*.egg-info``/``src/*.dist-info`` (one path segment under ``src/``)
#: is where setuptools' ``egg_info`` command writes ``<name>.egg-info`` for a
#: ``package_dir={"": "src"}`` project (not inside a package-name directory).
#: ``src/*/*.egg-info``/``src/*/*.dist-info`` (two segments) covers a
#: layout or backend that nests it.
_CANDIDATE_GLOBS = (
    "*.egg-info",
    "*.dist-info",
    "src/*.egg-info",
    "src/*.dist-info",
    "src/*/*.egg-info",
    "src/*/*.dist-info",
)


def _marker_filename(candidate_dir: Path) -> str:
    """Return the defining marker filename for *candidate_dir*'s format."""
    return "PKG-INFO" if candidate_dir.name.endswith(".egg-info") else "METADATA"


def _read_marker_text(marker_path: Path) -> CoreMetadataText | OSError | Cap:
    """The regular file *marker_path* as :func:`~pitloom.core.core_metadata_text
    .decode_core_metadata` reads it, so a malformed/binary marker file never
    raises. Returns the ``OSError`` on a genuine access failure, and the cap
    (:data:`~pitloom.core.wheel_dist_info.MAX_METADATA_BYTES`) of one that is
    larger, its description included."""
    cap = Cap(wheel_dist_info.MAX_METADATA_BYTES, "byte", "installed-metadata")
    try:
        with open_regular_file(marker_path) as handle:
            raw = handle.read(cap.limit + 1)
    except OSError as exc:
        return exc
    if len(raw) > cap.limit:
        return cap
    return decode_core_metadata(raw)


def _warn_name(
    project_dir: Path, label: str, name: str | None, *, unread: bool
) -> None:
    """The ``WARNING:`` that the directory *label* of *project_dir* declares
    *name*, not the project's, or none at all (``None`` or empty), or one that
    cannot be read (*unread*)."""
    if name:
        emit(
            log,
            INSTALLED_METADATA_UNUSABLE,
            logging.WARNING,
            line=OTHER_NAME_LINE,
            dir=project_dir,
            entry=label,
            name=name,
        )
    else:
        emit(
            log,
            INSTALLED_METADATA_UNUSABLE,
            logging.WARNING,
            line=INSTALLED_NAME_UNREAD_LINE if unread else INSTALLED_NO_NAME_LINE,
            dir=project_dir,
            entry=label,
        )


def _warn_unread(exc: OSError | Cap, marker_path: Path, project_dir: Path) -> None:
    """The ``WARNING:`` for the marker file *marker_path* (in a directory
    of *project_dir*) that *exc* stopped Pitloom reading: ``file-unreadable``,
    ``over-cap``, or, for a file gone since the check, the same line as one
    never there."""
    if isinstance(exc, Cap):
        warn_over_cap(log, exc, str(marker_path), "not read")
    elif is_missing_errno(exc):
        emit(
            log,
            INSTALLED_METADATA_UNUSABLE,
            logging.WARNING,
            line=NO_MARKER_LINE,
            dir=project_dir,
            entry=marker_path.parent.name,
            file=marker_path.name,
        )
    else:
        warn_file_unreadable(log, exc, file=marker_path, use=METADATA_USE)


@dataclasses.dataclass
class _Candidate:
    """One surviving in-tree metadata candidate: its marker file, human
    label, and already-parsed message (kept in memory so the winner
    doesn't need re-parsing by a second discovery pass). *passed_over*: of
    the winner, the other candidates, in the order of the tie-break."""

    marker_path: Path
    label: str
    message: email.message.Message
    passed_over: tuple[_Candidate, ...] = ()


def _sort_key(candidate: _Candidate) -> tuple[int, str]:
    """Deterministic tie-break: ``.dist-info`` before ``.egg-info``
    (rank 0 vs 1), then alphabetical marker path -- never filesystem/glob
    iteration order."""
    is_egg_info = candidate.marker_path.parent.name.endswith(".egg-info")
    return (1 if is_egg_info else 0, str(candidate.marker_path))


def _evaluate_candidate_dir(
    candidate_dir: Path, resolved_name: str, project_dir: Path, *, quiet: bool
) -> _Candidate | None:
    """Evaluate one glob-matched directory: marker-file presence,
    readability, and name match. Returns ``None`` (after logging the
    appropriate ``WARNING:`` unless *quiet*) for anything that doesn't
    survive to become a genuine candidate.

    """
    label = candidate_dir.name
    marker_name = _marker_filename(candidate_dir)
    marker_path = candidate_dir / marker_name
    if not marker_path.exists():
        if not quiet:
            emit(
                log,
                INSTALLED_METADATA_UNUSABLE,
                logging.WARNING,
                line=NO_MARKER_LINE,
                dir=project_dir,
                entry=label,
                file=marker_name,
            )
        return None
    read = _read_marker_text(marker_path)
    if isinstance(read, (OSError, Cap)):
        if not quiet:
            _warn_unread(read, marker_path, project_dir)
        return None
    msg = email.message_from_string(read.text)
    candidate_name = msg.get("Name") if field_declared(msg, "Name") else None
    if not candidate_name or (
        canonicalize_name(candidate_name) != canonicalize_name(resolved_name)
    ):
        if not quiet:
            unread = read.no_headers or "name" in read.unstated
            _warn_name(project_dir, label, candidate_name, unread=unread)
        return None
    if not quiet:
        say_core_metadata(log, read, file=str(marker_path))
    return _Candidate(marker_path=marker_path, label=label, message=msg)


def _discover_candidate(
    project_dir: Path, resolved_name: str, *, quiet: bool = False
) -> _Candidate | None:
    """Search *project_dir* for an in-tree ``.egg-info``/``.dist-info``
    directory whose declared ``Name`` canonically matches *resolved_name*,
    returning the winning :class:`_Candidate` -- marker path, human label,
    and its already-parsed :class:`email.message.Message` -- so a caller
    that needs the parsed metadata (``reader.py``'s
    ``_apply_installed_metadata``) does not read and parse the same bytes
    again. :func:`find_installed_metadata_candidate`
    is the public, tuple-returning wrapper for callers that only need the
    path/label.

    A name-mismatched candidate is rejected entirely -- before the
    dist-info-vs-egg-info tie-break ever runs, not after -- so a
    wrong-name ``.dist-info`` can never out-rank a correct-name
    ``.egg-info`` on format alone (see "Name/identity safety gate" in
    ``working-docs/implementation/installed-dist-info-source.md``).

    Silent when nothing was found at all in the initial glob (the normal,
    common case). Every candidate that *was* found but rejected (missing
    marker file, unreadable marker file, name mismatch) gets its own
    ``WARNING:`` unless *quiet*.
    """
    found_dirs = sorted(
        {d for pattern in _CANDIDATE_GLOBS for d in project_dir.glob(pattern)}
    )

    survivors: list[_Candidate] = []
    for candidate_dir in found_dirs:
        if not candidate_dir.is_dir():
            continue
        candidate = _evaluate_candidate_dir(
            candidate_dir, resolved_name, project_dir, quiet=quiet
        )
        if candidate is not None:
            survivors.append(candidate)

    if not survivors:
        return None
    if len(survivors) == 1:
        return survivors[0]

    survivors.sort(key=_sort_key)
    winner = dataclasses.replace(survivors[0], passed_over=tuple(survivors[1:]))
    if not quiet:
        emit(
            log,
            INSTALLED_METADATA_AMBIGUOUS,
            logging.WARNING,
            line=CANDIDATES_LINE,
            dir=project_dir,
            files=", ".join(c.label for c in survivors),
            entry=winner.label,
        )
    return winner


def find_installed_metadata_candidate(
    project_dir: Path, resolved_name: str, *, quiet: bool = False
) -> tuple[Path, str] | None:
    """Search *project_dir* for an in-tree ``.egg-info``/``.dist-info``
    directory whose declared ``Name`` canonically matches *resolved_name*.

    Returns ``(marker_file_path, human_label)`` for the single winning
    candidate (e.g. ``(Path(".../mypkg.egg-info/PKG-INFO"),
    "mypkg.egg-info")``), or ``None`` when nothing usable was found. See
    :func:`_discover_candidate` for the full behaviour this wraps.
    """
    candidate = _discover_candidate(project_dir, resolved_name, quiet=quiet)
    if candidate is None:
        return None
    return candidate.marker_path, candidate.label


def _parse_installed_urls(msg: email.message.Message) -> dict[str, str]:
    """Extract ``urls`` from ``Project-URL`` (multiple, ``Label, URL``)
    plus legacy ``Home-page`` mapped to key ``"Homepage"`` only if no
    ``Project-URL`` already used that key.

    Splits each ``Project-URL`` value on the first comma only (as
    :mod:`pitloom.extract.wheel` does), since a URL's query string can hold
    commas. Delegates to
    :func:`pitloom.extract._core_metadata.parse_project_urls`.
    """
    return parse_project_urls(msg)


def _parse_installed_metadata(
    msg: email.message.Message, source: CoreMetadataSource
) -> ProjectMetadata:
    """Map RFC 822 Core Metadata fields from *msg* into a
    :class:`~pitloom.core.project.ProjectMetadata`, each field's entry a
    claim of *source*.

    Presence is gated via :func:`~pitloom.extract._extract_utils.field_declared`
    (works on :class:`email.message.Message` via ``in``), never via the
    resolved value's truthiness -- an explicit ``Keywords:`` header with
    an empty value is a declared-empty, not absent. ``urls`` is the one
    exception: it's gated on whether :func:`_parse_installed_urls`
    produced any entries, since a ``Project-URL``/``Home-page`` header
    that fails to parse (e.g. no comma) has no value worth gap-filling
    or comparing -- see :func:`_parse_installed_urls`'s own docstring.

    Not extracted in V1 (see
    ``working-docs/implementation/installed-dist-info-source.md``):
    ``License-File`` (no :class:`ProjectMetadata` field to fill: an SBOM
    does not list a distribution's own ``.dist-info`` files), ``authors``
    (collapsing PEP 621's structured ``project.authors`` list down to one
    flat ``Author`` string is lossy in a way that can't be cleanly
    reversed), and
    ``dependencies`` (``Requires-Dist`` mixes base dependencies and
    extras, needing marker inspection to separate).
    """
    name_declared = field_declared(msg, "Name")
    name = msg.get("Name", "") if name_declared else ""
    metadata = ProjectMetadata(name=name)
    provenance = metadata.provenance

    if name_declared:
        provenance["name"] = core_metadata_entry("name", source)
    # A placeholder version (UNKNOWN) states none: not declared.
    if is_placeholder_word("version", msg.get("Version")):
        metadata.version_placeholder_files = (source.file,)
    elif field_declared(msg, "Version"):
        # Collapse a declared-but-empty value to None, matching every
        # static producer's convention (`str(x) if x else None`) --
        # provenance still records it as declared either way.
        metadata.version = msg.get("Version", "") or None
        provenance["version"] = core_metadata_entry("version", source)
    if field_declared(msg, "Summary"):
        metadata.description = msg.get("Summary")
        provenance["description"] = core_metadata_entry("description", source)
    if field_declared(msg, "Requires-Python"):
        # Collapse a declared-but-empty value to None, matching every
        # static producer's "no constraint" convention (`str(x) if x else
        # None`) -- provenance still records it as declared either way.
        metadata.requires_python = msg.get("Requires-Python", "") or None
        provenance["requires_python"] = core_metadata_entry("requires_python", source)

    origin = core_metadata_licence_origin(source)
    metadata.stated_licences = core_metadata_licences(msg, origin)
    license_name, license_source = core_metadata_license_with_source(msg, origin)
    if license_name is not None:
        # A declared-but-empty header collapses to None; provenance still
        # records it as declared.
        metadata.license_name = license_name or None
        provenance["license"] = license_source

    if field_declared(msg, "Keywords"):
        metadata.keywords = to_str_list(msg.get("Keywords"))
        provenance["keywords"] = core_metadata_entry("keywords", source)

    urls = _parse_installed_urls(msg)
    if urls:
        metadata.urls = urls
        provenance["urls"] = core_metadata_urls_entry(msg, source)

    return metadata


def read_installed_metadata(
    marker_path: Path, source: CoreMetadataSource, *, quiet: bool = False
) -> ProjectMetadata | None:
    """Read and parse *marker_path* (the winning candidate returned by
    :func:`find_installed_metadata_candidate`) into a
    :class:`~pitloom.core.project.ProjectMetadata`.

    Returns ``None`` on a genuine read failure -- discovery already
    confirmed the file was readable moments earlier, so a failure here is
    a real disruption (the file vanished/became unreadable between calls),
    not an expected absence; logged as a ``WARNING:`` unless *quiet*, never
    raised (installed metadata is always optional enrichment).
    """
    read = _read_marker_text(marker_path)
    if isinstance(read, (OSError, Cap)):
        if not quiet:
            _warn_unread(read, marker_path, marker_path.parent.parent)
        return None
    return parse_marker_file(email.message_from_string(read[0]), source, marker_path)


def parse_marker_file(
    msg: email.message.Message, source: CoreMetadataSource, marker_path: Path
) -> ProjectMetadata:
    """:func:`_parse_installed_metadata` of *msg*, read from *marker_path*,
    which a placeholder version names
    (:attr:`~pitloom.core.project.ProjectMetadata.version_placeholder_files`)."""
    metadata = _parse_installed_metadata(msg, source)
    if metadata.version_placeholder_files:
        metadata.version_placeholder_files = (str(marker_path),)
    return metadata


__all__ = [
    "find_installed_metadata_candidate",
    "parse_marker_file",
    "read_installed_metadata",
]
