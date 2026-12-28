# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The licence facade of the project readers, using the LicenseID library.

Gives a project its licence from the manifest's stated value and from its
own licence files (:func:`apply_in_package_license_files`), and re-exports
the shared ``licenseid.resolve`` reading of a declared value
(:func:`~pitloom.extract._license_resolve.resolve_declared_value`). Text
detection (:func:`~pitloom.extract._license_statement.read_statement`)
requires a populated database; the reading of
a declared value (``Apache2`` -> ``Apache-2.0``) uses the SPDX License List
packaged with LicenseID and needs none, as other sources
(``CITATION.cff``, ``codemeta.json``) do not.

Every LicenseID call runs inside
:func:`pitloom.extract._licenseid_relay.relay_licenseid_warnings`.

See Also:
    :mod:`pitloom.extract._license_text_match` for licence text detection,
    :mod:`pitloom.extract._license_detect` for file candidate scanning,
    :mod:`pitloom.extract._license_classify` for classifying a value
    (re-exported here), and :mod:`pitloom.extract._license_resolve` for
    the reading of a declared value.
"""

from __future__ import annotations

import logging
from collections.abc import Iterable, Mapping, Sequence
from pathlib import Path, PurePath

from pitloom.core.lfs_pointer import is_pointer_text
from pitloom.core.license_text_ref import is_plain_text
from pitloom.core.project import ProjectMetadata, is_sdist_archive
from pitloom.core.provenance import parse_provenance_value
from pitloom.core.stated_licence import (
    LicenceFilesTried,
    joined_licences,
    joined_tried,
)
from pitloom.extract._license_classify import (
    classify_license,
    empty_blank_lines,
    is_weak_licence,
    tag_deprecated_license_ids,
    tag_license_normalization,
    warn_unless_expression,
)
from pitloom.extract._license_detect import (
    LicenseCandidate,
    _looks_like_spdx_license_expression,
    _looks_like_spdx_license_id,
    candidate_licence,
    collect_license_candidates,
    license_candidates_from_members,
)
from pitloom.extract._license_entries import (
    DETECTION_METHOD,
    LicenceOrigin,
    matched_licence_entry,
    stated_licence_entry,
)
from pitloom.extract._license_resolve import (
    clear_resolution_cache,
    resolve_declared_value,
)
from pitloom.extract._license_rules import STATED_IN_FILE
from pitloom.extract._license_statement import StatementSource, read_statement
from pitloom.extract._license_text_match import read_license_text, say_reading
from pitloom.extract._licenseid_tool import with_tool
from pitloom.extract.copyright_notices import apply_in_package_copyright
from pitloom.messages import emit
from pitloom.messages.metadata_no_effect import (
    LICENCE_PLACEHOLDER_LINE,
    LICENCE_PLACEHOLDER_SDIST_LINE,
    METADATA_NO_EFFECT_PLACEHOLDER,
)

log = logging.getLogger(__name__)

__all__ = [
    "add_file_licences",
    "apply_in_package_license",
    "apply_in_package_license_files",
    "classify_license",
    "clear_resolution_cache",
    "detect_independent_license",
    "detect_license_for_project",
    "empty_blank_lines",
    "licence_file_text",
    "is_weak_licence",
    "resolve_declared_value",
    "stated_license",
    "stated_license_entry",
    "stating_file",
    "tag_deprecated_license_ids",
    "tag_license_normalization",
    "warn_unless_expression",
]


def licence_file_text(text: str | None) -> str | None:
    """*text*, of the file a ``[project]`` table's ``license.file`` names, as
    the package's licence: ``None`` when the file is no text (a PDF, RTF),
    as when it cannot be read, unless a known licence's words are in it."""
    if text is None or is_plain_text(text):
        return text
    found = read_statement(text, StatementSource("license"))
    named = found is not None and (found.expression or found.candidates)
    return text if named else None


def license_from_candidates(
    candidates: Sequence[LicenseCandidate], *, stated: str | None = None
) -> tuple[str, str] | None:
    """A dependency's licence from its own files: ``(id, provenance)``
    from the first of *candidates* (see
    :func:`~pitloom.extract._license_detect.license_candidates_from_members`)
    that states an id or expression, or whose text LicenseID identifies
    (the manifest's *stated* licence winning among the licences ranked
    first, see
    :func:`read_license_text`); ``None`` when none does, or when a licence
    file holding several licences comes first: a later file names one
    licence of several, not the project's. The provenance is the entry of
    the claim that the candidate's origin states or holds the licence
    (:mod:`pitloom.extract._license_entries`), with the rule that decided
    (``Rule``, :mod:`pitloom.extract._license_rules`). A file
    of several licences, or only a notice of a licence nothing stated
    agrees with, is said
    (:func:`~pitloom.extract._license_text_match.say_reading`); after a
    notice the search moves on.

    A file that states only a placeholder (``NOASSERTION``, ``UNKNOWN``:
    :func:`~pitloom.extract._license_classify.is_weak_licence`) is no
    claim: the search moves on, and the first such file is the answer only
    when no later file states a licence."""
    weak: tuple[str, str] | None = None
    for candidate in candidates:
        value, origin = candidate.value, candidate.origin
        if _looks_like_spdx_license_id(value) or _looks_like_spdx_license_expression(
            value
        ):
            entry = stated_licence_entry(origin, rule=STATED_IN_FILE)
            if not is_weak_licence(value.strip()):
                return value, entry
            weak = weak or (value, entry)
            continue
        reading = read_license_text(value, stated=stated)
        say_reading(reading, value, candidate.file)
        if reading.several_texts:
            return weak
        if reading.expression:
            entry = matched_licence_entry(origin, rule=reading.rule)
            return reading.expression, entry
    return weak


def _licence_and_file(
    candidates: Sequence[LicenseCandidate],
) -> tuple[str, str, str] | None:
    """``(licence, provenance, file)`` of the first of *candidates*, the
    project's own files, that declares a licence, each read alone
    (:func:`~pitloom.extract._license_statement.read_statement`): an id or
    expression as written, or the licence LicenseID matches its text to, a
    variant the text does not state left out (``GPL-2.0``). The provenance
    is the entry of the claim that the candidate's origin states or holds
    the licence (:mod:`pitloom.extract._license_entries`); the file is
    :attr:`~pitloom.extract._license_detect.LicenseCandidate.file`.

    When no candidate declares a licence, the first that states a value
    naming none (``Proprietary``) is the answer, else the first that states
    a placeholder (``NOASSERTION``, ``UNKNOWN``:
    :func:`~pitloom.extract._license_classify.is_weak_licence`), which is
    no claim."""
    named: tuple[str, str, str] | None = None
    weak: tuple[str, str, str] | None = None
    for candidate in candidates:
        value, origin = candidate.value, candidate.origin
        read = read_statement(value, StatementSource(origin.ref.label, candidate.file))
        if read is not None and read.expression is not None:
            if read.written is not None:
                return value, stated_licence_entry(origin), candidate.file
            return read.expression, matched_licence_entry(origin), candidate.file
        if _looks_like_spdx_license_id(value) or _looks_like_spdx_license_expression(
            value
        ):
            found = value, stated_licence_entry(origin), candidate.file
            if is_weak_licence(value.strip()):
                weak = weak or found
            else:
                named = named or found
    return named or weak


def detect_independent_license(project_dir: Path) -> tuple[str | None, str | None]:
    """Detect a licence purely from project-directory files
    (:func:`_licence_and_file`)."""
    found = _licence_and_file(collect_license_candidates(project_dir))
    return found[:2] if found is not None else (None, None)


def add_file_licences(
    metadata: ProjectMetadata, candidates: Iterable[LicenseCandidate]
) -> None:
    """Add what each of *candidates*, the project's own files, says of the
    licence to *metadata*'s stated licences: every file, not only the one
    :func:`_licence_and_file` stops at."""
    metadata.stated_licences = joined_licences(
        metadata.stated_licences, map(candidate_licence, candidates)
    )


def apply_in_package_license(
    metadata: ProjectMetadata,
    candidates: Sequence[LicenseCandidate],
    project: PurePath | str,
    tried: LicenceFilesTried | None = None,
) -> None:
    """Record what the project's own licence files say (*candidates*, see
    :func:`_licence_and_file`) on *metadata*, the one rule for every
    project reader (:func:`apply_in_package_license_files`): each is added
    to the stated licences (:func:`add_file_licences`), and when the
    manifest is silent (``license_name`` blank) the first that declares a
    licence is the declared licence. A stated licence stays as it is;
    what the statements conclude is decided when the SBOM is written
    (:func:`~pitloom.extract._license_root.read_root_licences`).
    A placeholder (``UNKNOWN``, ``NOASSERTION``:
    :func:`~pitloom.extract._license_classify.is_weak_licence`) is no claim:
    it gives way to a file's licence, as a dependency's does to its own
    licence files, with one ``INFO:``
    (``metadata-no-effect/placeholder``) naming *project*, the project
    directory or archive, once per project, file and value. A file that
    states only a placeholder never replaces one. *tried*: the files the
    reader went to, those not read included, for their source outcomes."""
    add_file_licences(metadata, candidates)
    metadata.licence_files_tried = joined_tried(metadata.licence_files_tried, tried)
    stated = (metadata.license_name or "").strip()
    placeholder = is_weak_licence(stated)
    if stated and not placeholder:
        return
    found = _licence_and_file(candidates)
    if found is None:
        return
    detected, provenance, file = found
    if stated and is_weak_licence(detected.strip()):
        return
    if placeholder:
        is_sdist = is_sdist_archive(Path(project))
        emit(
            log,
            METADATA_NO_EFFECT_PLACEHOLDER,
            logging.INFO,
            line=LICENCE_PLACEHOLDER_SDIST_LINE
            if is_sdist
            else LICENCE_PLACEHOLDER_LINE,
            once=f"licence-placeholder|{project}|{file}|{stated}",
            **{"archive" if is_sdist else "dir": project},
            field="license",
            license=stated,
            source=stating_file(metadata.provenance.get("license")),
            expression=detected.strip(),
            file=file,
        )
    metadata.license_name = detected
    metadata.provenance["license"] = provenance


#: What a line names as the file stating a licence its provenance does not
#: name.
_UNNAMED_SOURCE = "the project metadata"

#: The ``pyproject.toml`` tables a licence's provenance location can name.
_PYPROJECT_TABLES = ("project.", "tool.")


def stating_file(provenance: str | None) -> str:
    """The file that states the licence *provenance* records, relative to
    the project directory or archive: ``demo.egg-info/PKG-INFO`` for an
    in-tree installed copy (its folder by name: a ``src/`` before it is not
    known), ``PKG-INFO`` for an sdist's, ``pyproject.toml``
    for a key of its tables (the Hatchling hook names its backend as the
    source), else the source (``setup.py``)."""
    record = parse_provenance_value(provenance or "")
    source, member = record.get("source", ""), record.get("file")
    if member and source.endswith((".egg-info", ".dist-info")):
        return f"{source}/{member}"
    if member and member.endswith((".egg-info", ".dist-info")):
        return f"{member}/{source}"
    if record.get("location", "").startswith(_PYPROJECT_TABLES):
        return "pyproject.toml"
    sdist, _, name = source.partition(" ")
    if sdist == "sdist" and name:
        return name
    return source or _UNNAMED_SOURCE


def apply_in_package_license_files(
    metadata: ProjectMetadata,
    members: Mapping[str, bytes],
    archive: str | None = None,
    *,
    project: PurePath | str,
    tried: LicenceFilesTried | None = None,
) -> None:
    """Record what the project's own licence sources say on *metadata*,
    the one call each route (directory, Hatchling hook, sdist) makes once
    every metadata source is settled, so a licence file never fills a
    placeholder another source states a licence over: its licence
    (:func:`apply_in_package_license`) and the copyright notices found
    (:func:`~pitloom.extract.copyright_notices.\
apply_in_package_copyright`). *members* maps a root-level name to its bytes
    (:func:`~pitloom.extract._license_detect.read_license_sources` for a
    directory), *tried* every file the reader went to; *archive* names the
    archive they come from; *project* is the project directory or archive,
    which a line names."""
    apply_in_package_license(
        metadata,
        license_candidates_from_members(members, archive, project=project),
        project,
        tried,
    )
    apply_in_package_copyright(metadata, members, archive)


def detect_license_for_project(
    project_dir: Path,
    license_hint: str | None = None,
    hint_source: str = "",
) -> tuple[str | None, str | None]:
    """Detect an SPDX license ID for a project, returning ``(id, provenance)``.

    A stated *license_hint* is the manifest's own licence: an id or an
    expression is returned stripped; text that LicenseID identifies gives
    the id, with *hint_source* and the method in the provenance; other text
    is returned as written, with no provenance (no detection happened). The
    project directory is read only when no hint is stated.
    """
    if not (license_hint or "").strip():
        return detect_independent_license(project_dir)
    return stated_license(license_hint, hint_source)


def _stated_reading(license_hint: str | None) -> tuple[str | None, bool]:
    """``(licence, matched)`` for the licence a manifest states,
    *license_hint*: an id or an expression stripped; text that LicenseID
    identifies, the id, *matched*, with no variant the text does not state
    (:func:`~pitloom.extract._license_statement.read_statement`); other
    text as written. ``None`` when
    blank, or when the whole hint is a Git LFS pointer (a licence file not
    pulled, read by a build backend as its text: no licence text)."""
    hint = (license_hint or "").strip()
    if not hint or is_pointer_text(license_hint or ""):
        return None, False
    if _looks_like_spdx_license_id(hint) or _looks_like_spdx_license_expression(hint):
        return hint, False
    read = read_statement(hint, StatementSource("license"))
    if read is not None and read.written is None and read.expression is not None:
        return read.expression, True
    return license_hint, False


def stated_license(
    license_hint: str | None, hint_source: str = ""
) -> tuple[str | None, str | None]:
    """``(id, provenance)`` for the licence a manifest states, *license_hint*
    (:func:`_stated_reading`), for a caller that holds its source as a
    string, *hint_source*: the provenance is that string with the method
    and the tool (:func:`~pitloom.extract._licenseid_tool.with_tool`)
    when LicenseID identified the text, else ``None``. The project's own
    files are not read here (:func:`apply_in_package_license`)."""
    value, matched = _stated_reading(license_hint)
    if not matched:
        return value, None
    method = f"Method: {DETECTION_METHOD}"
    return value, with_tool(f"{hint_source} | {method}" if hint_source else method)


def stated_license_entry(
    license_hint: str | None, origin: LicenceOrigin
) -> tuple[str | None, str | None]:
    """:func:`stated_license` for a caller that names where the manifest
    states the licence, *origin*: the provenance is the entry of the claim
    that LicenseID matched its text
    (:func:`~pitloom.extract._license_entries.matched_licence_entry`)."""
    value, matched = _stated_reading(license_hint)
    if not matched:
        return value, None
    return value, matched_licence_entry(origin)
