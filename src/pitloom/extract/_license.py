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
from collections.abc import Collection, Iterable, Mapping, Sequence
from pathlib import Path, PurePath
from typing import Any

from pitloom.core.claim import LICENSE_FIELD, location_text
from pitloom.core.invalid_claim import given_claims
from pitloom.core.lfs_pointer import is_pointer_text
from pitloom.core.license_text_ref import is_plain_text
from pitloom.core.project import ProjectMetadata, is_sdist_archive
from pitloom.core.stated_licence import (
    LicenceFilesTried,
    joined_licences,
    joined_tried,
)
from pitloom.core.wheel_dist_info import is_wheel_path
from pitloom.extract._license_classify import (
    classify_license,
    is_sentence,
    is_weak_licence,
    warn_unless_expression,
)
from pitloom.extract._license_detect import (
    LicenseCandidate,
    candidate_licence,
    license_candidates_from_members,
)
from pitloom.extract._license_entries import (
    LicenceOrigin,
    matched_licence_entry,
    stated_licence_entry,
)
from pitloom.extract._license_further_terms import read_with_terms
from pitloom.extract._license_resolve import (
    clear_resolution_cache,
    resolve_declared_value,
)
from pitloom.extract._license_statement import StatementSource, read_statement
from pitloom.extract._license_written_id import (
    looks_like_license_expression,
    looks_like_license_id,
)
from pitloom.extract.copyright_notices import apply_in_package_copyright
from pitloom.messages import emit
from pitloom.messages.metadata_no_effect import METADATA_NO_EFFECT_PLACEHOLDER

log = logging.getLogger(__name__)

__all__ = [
    "add_file_licences",
    "apply_in_package_license",
    "apply_in_package_license_files",
    "classify_license",
    "clear_resolution_cache",
    "licence_file_text",
    "is_weak_licence",
    "resolve_declared_value",
    "stated_license_entry",
    "stating_file",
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
        read = read_with_terms(value, StatementSource(origin.ref.label, candidate.file))
        if read is not None and read.expression is not None:
            if read.written is not None:
                return value, stated_licence_entry(origin), candidate.file
            return read.expression, matched_licence_entry(origin), candidate.file
        if looks_like_license_id(value) or (
            looks_like_license_expression(value)
            # a file's sentence, not the value of a key of one
            and (origin.ref.location is not None or not is_sentence(value))
        ):
            found = value, stated_licence_entry(origin), candidate.file
            if is_weak_licence(value.strip()):
                weak = weak or found
            else:
                named = named or found
    return named or weak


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
        # Any: emit() also has typed keywords, which a dict cannot match.
        named: dict[str, Any]
        path = Path(project)
        is_archive = is_sdist_archive(path) or is_wheel_path(path)
        named = {"archive" if is_archive else "dir": project}
        emit(
            log,
            METADATA_NO_EFFECT_PLACEHOLDER,
            logging.INFO,
            once=f"licence-placeholder|{project}|{file}|{stated}",
            field="license",
            license=stated,
            source=stating_file(metadata.provenance.get("license")),
            expression=detected.strip(),
            file=file,
            **named,
        )
    metadata.license_name = detected
    metadata.provenance["license"] = provenance


#: What a line names as the file stating a licence its provenance does not
#: name.
_UNNAMED_SOURCE = "the project metadata"

#: The ``pyproject.toml`` tables a licence's provenance location can name.
_PYPROJECT_TABLES = ("project.", "tool.")


def stating_file(entry: str | None) -> str:
    """The file that states the licence of the provenance *entry*, relative to
    the project directory or archive: ``demo.egg-info/PKG-INFO`` for an
    in-tree installed copy (its folder by name: a ``src/`` before it is not
    known), ``PKG-INFO`` for an sdist's, ``pyproject.toml``
    for a key of its tables (the Hatchling hook names its backend as the
    source), else the source (``setup.py``)."""
    claims = given_claims(entry, LICENSE_FIELD)
    source = claims[0].source if claims else None
    if source is None:
        return _UNNAMED_SOURCE
    if source.container and source.container.endswith((".egg-info", ".dist-info")):
        return f"{source.container}/{source.label}"
    if (location_text(source.location) or "").startswith(_PYPROJECT_TABLES):
        return "pyproject.toml"
    return source.label


def apply_in_package_license_files(
    metadata: ProjectMetadata,
    members: Mapping[str, bytes],
    archive: str | None = None,
    *,
    project: PurePath | str,
    tried: LicenceFilesTried | None = None,
    listed: Collection[str] = (),
) -> None:
    """Record what the project's own licence sources say on *metadata*,
    the one call each route (directory, Hatchling hook, sdist, wheel) makes once
    every metadata source is settled, so a licence file never fills a
    placeholder another source states a licence over: its licence
    (:func:`apply_in_package_license`) and the copyright notices found
    (:func:`~pitloom.extract.copyright_notices.\
apply_in_package_copyright`). *members* maps a root-level name to its bytes
    (:func:`~pitloom.extract._license_detect.read_license_sources` for a
    directory), *tried* every file the reader went to; *archive* names the
    archive they come from; *project* is the project directory or archive,
    which a line names; *listed* are the names the metadata lists as licence
    files, whatever they are."""
    apply_in_package_license(
        metadata,
        license_candidates_from_members(
            members, archive, project=project, listed=listed
        ),
        project,
        tried,
    )
    apply_in_package_copyright(metadata, members, archive, listed)


def stated_license_entry(
    license_hint: str | None, origin: LicenceOrigin
) -> tuple[str | None, str | None]:
    """``(licence, entry)`` for the licence a manifest states at *origin*,
    *license_hint*: an id or an expression stripped, or other text as written,
    with no entry; of a text that LicenseID identifies, the id, with no variant
    the text does not state
    (:func:`~pitloom.extract._license_statement.read_statement`), and the entry
    of the claim that it was matched
    (:func:`~pitloom.extract._license_entries.matched_licence_entry`). No
    licence when blank, or when the whole hint is a Git LFS pointer (a licence
    file not pulled, read by a build backend as its text)."""
    hint = (license_hint or "").strip()
    if not hint or is_pointer_text(license_hint or ""):
        return None, None
    if looks_like_license_id(hint) or looks_like_license_expression(hint):
        return hint, None
    read = read_with_terms(hint, StatementSource("license"))
    if read is not None and read.written is None and read.expression is not None:
        return read.expression, matched_licence_entry(origin)
    return license_hint, None
