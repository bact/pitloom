# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The licence facade of the project readers, using the LicenseID library.

Gives a project its licence from the manifest's stated value and from its
own licence files (:func:`apply_in_package_license_files`), and re-exports
the shared ``licenseid.resolve`` reading of a declared value
(:func:`~pitloom.extract._license_resolve.resolve_declared_value`). Text
detection (:func:`~pitloom.extract._license_text_match.\
detect_license_from_text`) requires a populated database; the reading of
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
from pitloom.core.project import ProjectMetadata
from pitloom.core.provenance import parse_provenance_value
from pitloom.core.stated_licence import joined_licences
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
from pitloom.extract._license_text_match import (
    detect_license_from_text,
    read_license_text,
    say_reading,
)
from pitloom.extract._licenseid_tool import with_tool
from pitloom.extract.copyright_notices import apply_in_package_copyright
from pitloom.messages import emit
from pitloom.messages.metadata import METADATA_NO_EFFECT_PLACEHOLDER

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
    "is_weak_licence",
    "resolve_declared_value",
    "resolve_license_concluded",
    "stated_license",
    "stated_license_entry",
    "stated_text_agrees",
    "tag_deprecated_license_ids",
    "tag_license_normalization",
    "warn_unless_expression",
]


def license_from_candidates(
    candidates: Sequence[LicenseCandidate], *, stated: str | None = None
) -> tuple[str, str] | None:
    """``(id, provenance)`` from the first of *candidates* (see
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
    notice the search moves on."""
    found = _licence_and_file(candidates, stated)
    return None if found is None else found[:2]


def _licence_and_file(
    candidates: Sequence[LicenseCandidate], stated: str | None
) -> tuple[str, str, str] | None:
    """:func:`license_from_candidates`, with the file the licence was read
    from (:attr:`~pitloom.extract._license_detect.LicenseCandidate.file`).

    A file that states only a placeholder (``NOASSERTION``, ``UNKNOWN``:
    :func:`~pitloom.extract._license_classify.is_weak_licence`) is no
    claim: the search moves on, and the first such file is the answer only
    when no later file states a licence."""
    weak: tuple[str, str, str] | None = None
    for candidate in candidates:
        value, origin = candidate.value, candidate.origin
        if _looks_like_spdx_license_id(value) or _looks_like_spdx_license_expression(
            value
        ):
            entry = stated_licence_entry(origin, rule=STATED_IN_FILE)
            if not is_weak_licence(value.strip()):
                return value, entry, candidate.file
            weak = weak or (value, entry, candidate.file)
            continue
        reading = read_license_text(value, stated=stated)
        say_reading(reading, value, candidate.file)
        if reading.several_texts:
            return weak
        if reading.expression:
            entry = matched_licence_entry(origin, rule=reading.rule)
            return reading.expression, entry, candidate.file
    return weak


def stated_text_agrees(text: str, detected: str, *, hint: str | None = None) -> bool:
    """Whether LicenseID reads the whole stated licence *text* (a ``License``
    header holding a licence body) as the licence *detected* from a file,
    *hint* (the licence the ``License ::`` classifiers name) winning
    among the licences ranked first, as for the file
    (:func:`read_license_text`). A name too short
    to be a licence body (``Apache Software License``) is read as nothing:
    ``False``. The caller passes text only: an id or expression is a claim
    of its own, never read as a body."""
    reading = read_license_text(text, stated=hint)
    return reading.expression == detected


def detect_independent_license(
    project_dir: Path, *, stated: str | None = None
) -> tuple[str | None, str | None]:
    """Detect a licence purely from project-directory files (*stated*: see
    :func:`license_from_candidates`)."""
    found = license_from_candidates(
        collect_license_candidates(project_dir), stated=stated
    )
    return found if found is not None else (None, None)


def resolve_license_concluded(
    candidates: Sequence[LicenseCandidate], *, stated: str | None
) -> tuple[str | None, str | None]:
    """``(concluded_id, concluded_provenance)`` from the project's own files
    (*candidates*), the second opinion on the declared licence *stated*
    (:func:`license_from_candidates`);
    ``(None, None)`` when the files state only a placeholder, as
    :func:`apply_in_package_license` reads them."""
    found = license_from_candidates(candidates, stated=stated)
    concluded, provenance = found or (None, None)
    if is_weak_licence((concluded or "").strip()):
        return None, None  # a file's placeholder concludes nothing
    return concluded, provenance


def add_file_licences(
    metadata: ProjectMetadata, candidates: Iterable[LicenseCandidate]
) -> None:
    """Add what each of *candidates*, the project's own files, says of the
    licence to *metadata*'s stated licences: every file, not only the one
    :func:`license_from_candidates` stops at."""
    metadata.stated_licences = joined_licences(
        metadata.stated_licences, map(candidate_licence, candidates)
    )


def apply_in_package_license(
    metadata: ProjectMetadata,
    candidates: Sequence[LicenseCandidate],
    project: PurePath | str,
) -> None:
    """Record what the project's own licence files say (*candidates*, see
    :func:`license_from_candidates`) on *metadata*, the one rule for every
    project reader (:func:`apply_in_package_license_files`): when the manifest
    states a licence (``license_name`` not blank), the detection is the
    concluded second opinion (G2); when it is silent, the declared licence.
    A placeholder (``UNKNOWN``, ``NOASSERTION``:
    :func:`~pitloom.extract._license_classify.is_weak_licence`) is no claim:
    it gives way to the detection as the declared licence, as a
    dependency's does to its own licence files, with one ``INFO:``
    (``metadata-no-effect/placeholder``) naming *project*, the project
    directory or archive, once per project, file and value. A file that
    states only a placeholder is no second opinion: against a stated
    licence (real, none or placeholder) it changes nothing, silently.
    No licence changes when no candidate gives one; each candidate is
    added to the stated licences (:func:`add_file_licences`)."""
    add_file_licences(metadata, candidates)
    stated = (metadata.license_name or "").strip()
    placeholder = is_weak_licence(stated)
    found = _licence_and_file(candidates, "" if placeholder else stated)
    if found is None:
        return
    detected, provenance, file = found
    if stated and is_weak_licence(detected.strip()):
        return  # a file's placeholder concludes nothing, and never gives way
    if stated and not placeholder:
        metadata.license_concluded = detected
        metadata.provenance["license_concluded"] = provenance
        return
    if placeholder:
        emit(
            log,
            METADATA_NO_EFFECT_PLACEHOLDER,
            logging.INFO,
            once=f"licence-placeholder|{project}|{file}|{stated}",
            dir=project,
            field="license",
            license=stated,
            source=_stating_file(metadata.provenance.get("license")),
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


def _stating_file(provenance: str | None) -> str:
    """The file that states the licence *provenance* records, relative to
    the project directory or archive: ``demo.egg-info/PKG-INFO`` for an
    in-tree installed copy, ``PKG-INFO`` for an sdist's, ``pyproject.toml``
    for a key of its tables (the Hatchling hook names its backend as the
    source), else the source (``setup.py``)."""
    record = parse_provenance_value(provenance or "")
    source, member = record.get("source", ""), record.get("file")
    if member and source.endswith((".egg-info", ".dist-info")):
        return f"{source}/{member}"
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
) -> None:
    """Record what the project's own licence sources say on *metadata*,
    the one call each route (directory, Hatchling hook, sdist) makes once
    every metadata source is settled, so a licence file never fills a
    placeholder another source states a licence over: its licence
    (:func:`apply_in_package_license`) and the copyright notices found
    (:func:`~pitloom.extract.copyright_notices.\
apply_in_package_copyright`). *members* maps a root-level name to its bytes
    (:func:`~pitloom.extract._license_detect.read_license_members` for a
    directory); *archive* names the archive they come from; *project* is
    the project directory or archive, which a line names."""
    apply_in_package_license(
        metadata, license_candidates_from_members(members, archive), project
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
    project directory is read only when no hint is stated: against a stated
    licence it is the G2 second opinion (:func:`resolve_license_concluded`),
    not a replacement.
    """
    if not (license_hint or "").strip():
        return detect_independent_license(project_dir)
    return stated_license(license_hint, hint_source)


def _stated_reading(license_hint: str | None) -> tuple[str | None, bool]:
    """``(licence, matched)`` for the licence a manifest states,
    *license_hint*: an id or an expression stripped; text that LicenseID
    identifies, the id, *matched*; other text as written. ``None`` when
    blank, or when the whole hint is a Git LFS pointer (a licence file not
    pulled, read by a build backend as its text: no licence text)."""
    hint = (license_hint or "").strip()
    if not hint or is_pointer_text(license_hint or ""):
        return None, False
    if _looks_like_spdx_license_id(hint) or _looks_like_spdx_license_expression(hint):
        return hint, False
    detected = detect_license_from_text(hint)
    if detected:
        return detected, True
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
