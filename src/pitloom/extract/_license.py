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

from collections.abc import Mapping, Sequence
from importlib.metadata import PackageNotFoundError
from importlib.metadata import version as _pkg_version
from pathlib import Path

from pitloom.core.lfs_pointer import is_pointer_text
from pitloom.core.project import ProjectMetadata
from pitloom.core.provenance import provenance_segment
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
    collect_license_candidates,
    license_candidates_from_members,
)
from pitloom.extract._license_resolve import (
    clear_resolution_cache,
    resolve_declared_value,
)
from pitloom.extract._license_text_match import (
    detect_license_from_text,
    read_license_text,
    say_notice_not_concluded,
)
from pitloom.extract.copyright_notices import apply_in_package_copyright

try:
    _LICENSEID_VERSION: str | None = _pkg_version("licenseid")
except PackageNotFoundError:
    _LICENSEID_VERSION = None

__all__ = [
    "_LICENSEID_VERSION",
    "_with_tool_tag",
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
    "stated_text_agrees",
    "tag_deprecated_license_ids",
    "tag_license_normalization",
    "warn_unless_expression",
]


def _with_tool_tag(provenance: str) -> str:
    """Append the LicenseID library version to a detection provenance string."""
    if _LICENSEID_VERSION is None:
        return provenance
    return provenance_segment(provenance, "Tool", f"licenseid=={_LICENSEID_VERSION}")


def license_from_candidates(
    candidates: Sequence[LicenseCandidate], *, stated: str | None = None
) -> tuple[str, str] | None:
    """``(id, provenance)`` from the first of *candidates* (see
    :func:`~pitloom.extract._license_detect.license_candidates_from_members`)
    that states an id or expression, or whose text LicenseID identifies
    (the manifest's *stated* licence winning among the licences ranked
    first, see
    :func:`read_license_text`); ``None`` when none does, or when a licence
    file holding the texts of several licences comes first: a later file
    names one licence of several, not the project's. A file that is only a
    notice of a licence nothing stated agrees with is said
    (:func:`~pitloom.extract._license_text_match.say_notice_not_concluded`)
    and the search moves on."""
    for candidate in candidates:
        value, source = candidate.value, candidate.source
        if _looks_like_spdx_license_id(value) or _looks_like_spdx_license_expression(
            value
        ):
            return value, source
        reading = read_license_text(value, stated=stated)
        if reading.several_texts:
            return None
        if reading.expression:
            return reading.expression, _with_tool_tag(
                provenance_segment(source, "Method", "licenseid_detection")
            )
        say_notice_not_concluded(reading, value, candidate.file)
    return None


def stated_text_agrees(text: str, detected: str, *, hint: str | None = None) -> bool:
    """Whether LicenseID reads the stated licence *text* (a ``License``
    header or ``project.license.text`` holding a licence body or notice)
    as the licence *detected* from the same package's own licence files,
    *hint* (the licence the ``License ::`` classifiers name) winning
    among the licences ranked first, as for the file
    (:func:`read_license_text`). *detected* is passed as ``file_licence``:
    a notice of the files' licence agrees with it. A name too short
    to be a licence body (``Apache Software License``) is read as nothing:
    ``False``. The caller passes text only: an id or expression is a claim
    of its own, never read as a body."""
    reading = read_license_text(text, stated=hint, file_licence=detected)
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
    has_declared_license: bool, project_dir: Path, *, stated: str | None = None
) -> tuple[str | None, str | None]:
    """Return ``(concluded_id, concluded_provenance)`` (G2 second opinion;
    *stated*, the declared licence: see :func:`license_from_candidates`)."""
    if not has_declared_license:
        return None, None
    return detect_independent_license(project_dir, stated=stated)


def apply_in_package_license(
    metadata: ProjectMetadata, candidates: Sequence[LicenseCandidate]
) -> None:
    """Record what the project's own licence files say (*candidates*, see
    :func:`license_from_candidates`) on *metadata*, the one rule for every
    project reader (:func:`apply_in_package_license_files`): when the manifest
    states a licence (``license_name`` not blank), the detection is the
    concluded second opinion (G2); when it is silent, the declared licence.
    A stated licence text that agrees with the detection
    (:func:`stated_text_agrees`: the Apache 2.0 notice beside the whole
    Apache 2.0 text) is declared as that licence too, read by LicenseID.
    Nothing changes when no candidate gives a licence."""
    stated = (metadata.license_name or "").strip()
    found = license_from_candidates(candidates, stated=stated)
    if found is None:
        return
    detected, provenance = found
    if stated:
        metadata.license_concluded = detected
        metadata.provenance["license_concluded"] = provenance
        classified = classify_license(stated, warn=False)
        if (
            classified is not None
            and classified.kind == "text"
            and stated_text_agrees(stated, detected)
        ):
            base = metadata.provenance.get("license", provenance)
            metadata.license_name = detected
            metadata.provenance["license"] = _with_tool_tag(
                provenance_segment(base, "Method", "licenseid_detection")
            )
    else:
        metadata.license_name = detected
        metadata.provenance["license"] = provenance


def apply_in_package_license_files(
    metadata: ProjectMetadata,
    members: Mapping[str, bytes],
    archive: str | None = None,
) -> None:
    """Record what the project's own licence sources say on *metadata*,
    the one call every project reader (directory, Hatchling hook, sdist)
    makes: its licence (:func:`apply_in_package_license`) and the copyright
    notices found (:func:`~pitloom.extract.copyright_notices.\
apply_in_package_copyright`). *members* maps a root-level name to its bytes
    (:func:`~pitloom.extract._license_detect.read_license_members` for a
    directory); *archive* names the archive they come from."""
    apply_in_package_license(
        metadata, license_candidates_from_members(members, archive)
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


def stated_license(
    license_hint: str | None, hint_source: str = ""
) -> tuple[str | None, str | None]:
    """``(id, provenance)`` for the licence a manifest states, *license_hint*:
    an id or an expression stripped; text that LicenseID identifies, the
    id, with *hint_source* and the method in the provenance; other text as
    written, with no provenance. ``(None, None)`` when blank, or when the
    whole hint is a Git LFS pointer (a licence file not pulled, read by a
    build backend as its text: no licence text); the project's own files
    are not read here (:func:`apply_in_package_license`)."""
    hint = (license_hint or "").strip()
    if not hint or is_pointer_text(license_hint or ""):
        return None, None
    if _looks_like_spdx_license_id(hint) or _looks_like_spdx_license_expression(hint):
        return hint, None
    detected = detect_license_from_text(hint)
    if detected:
        method = "Method: licenseid_detection"
        return detected, _with_tool_tag(
            f"{hint_source} | {method}" if hint_source else method
        )
    return license_hint, None
