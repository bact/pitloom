# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Local installed metadata enrichment and PEP 508 parsing for dependencies.

See also: :mod:`pitloom.assemble.spdx3.deps` for the public facade and PyPI enrichment.
"""

from __future__ import annotations

import email
import logging
import re
from collections.abc import Iterable
from importlib.metadata import PackageNotFoundError, distribution
from importlib.metadata import version as get_package_version
from typing import Final, Literal

from packaging.requirements import InvalidRequirement, Requirement
from packaging.specifiers import InvalidSpecifier
from packaging.utils import canonicalize_name
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._deps_license_files import with_dist_license_files
from pitloom.assemble.spdx3._deps_pin_checks import (
    is_exact_pin_conflict,
    satisfies_constraint,
)
from pitloom.assemble.spdx3.deps_license import WeakLicense, _apply_license
from pitloom.assemble.spdx3.deps_originator import (
    _apply_originator,
    _find_license_copyright,
    _parse_project_urls,
    _resolve_author_or_maintainer,
    _resolve_metadata_url,
    dependency_author_claim,
    dependency_licence_origin,
)
from pitloom.assemble.spdx3.provenance import (
    INSTALLED_DEPENDENCY_SOURCE,
    ConflictCandidate,
    ProvenanceEncoder,
)
from pitloom.core.models import build_pypi_purl
from pitloom.core.pep440 import parse_specifier_set
from pitloom.core.pep508 import parse_requirement
from pitloom.core.provenance import (
    ProvenanceConfig,
    provenance_segment,
    provenance_source,
)
from pitloom.core.stand_in_values import UNKNOWN_VERSION
from pitloom.export.spdx3_json import Spdx3JsonExporter
from pitloom.extract._core_metadata_license import core_metadata_license_with_source
from pitloom.extract._extract_utils import pkg_meta_get
from pitloom.extract.lock.common import is_same_version, single_exact_pin
from pitloom.messages import emit
from pitloom.messages.dependencies import (
    DEPENDENCY_PIN_CONFLICT,
    EXACT_PIN_KEPT_LINE,
    LOCKED_KEPT_LINE,
    LOCKED_UNCHECKED_LINE,
    REQUIREMENT_INVALID,
)

_VERSION_OPERATORS = ("===", "~=", "!=", "==", ">=", "<=", ">", "<")

#: Where a dependency's version came from (:func:`_resolve_version`): an
#: exact pin of its requirement, the project's lock, or the environment
#: Pitloom runs in.
VersionFrom = Literal["pin", "lock", "environment"]
VERSION_FROM_PIN: Final = "pin"
VERSION_FROM_LOCK: Final = "lock"
VERSION_FROM_ENVIRONMENT: Final = "environment"
_HOMEPAGE_LABELS = ("homepage", "home page", "home")
_DOWNLOAD_LABELS = ("download",)

#: Shared fallback G2 ``source`` label for a dependency's locked-resolved
#: version candidate, when no real per-document provenance string is
#: available. Used by both :func:`_resolve_dependency_with_conflict` (via
#: its *locked_provenance* param) and
#: :mod:`pitloom.assemble.spdx3.document` (as the default for
#: ``metadata.provenance.get("locked_dependencies", ...)``) -- kept as one
#: constant so the two never hand-type diverging wording.
_DEFAULT_LOCKED_PROVENANCE = "Source: lock file | Method: resolved_lockfile"

log = logging.getLogger(__name__)


def package_provenance_source(source: str, dep_name: str) -> str:
    """``"Source: <source> | Package: <dep_name>"``, the provenance of a
    dependency's metadata. *dep_name* can be requirement text that did not
    parse (:func:`_parse_dep_name`): sanitised, so it adds no segment."""
    return provenance_segment(provenance_source(source), "Package", dep_name)


def get_pkg_metadata(dep_name: str) -> email.message.Message[str, str]:
    """*dep_name*'s installed Core Metadata, parsed from its raw ``METADATA``
    (else ``PKG-INFO``, else an old single-file ``.egg-info``) text as the
    wheel and sdist readers parse theirs:
    :attr:`importlib.metadata.Distribution.metadata` dedents every
    multi-line value, which also strips a licence text's own indent when
    it starts with a blank line (the Apache ``LICENSE``)."""
    dist = distribution(dep_name)
    text = (
        dist.read_text("METADATA")
        or dist.read_text("PKG-INFO")
        or dist.read_text("")
        or ""
    )
    return email.message_from_string(text)


#: A PEP 508 name: letters, digits, ``.``, ``_`` and ``-``, starting and ending
#: with a letter or digit, then the end or a character that opens a specifier,
#: extras, marker or URL (so ``invalid package name`` has no name).
_NAME_AT_START = re.compile(
    r"\s*([A-Za-z0-9](?:[A-Za-z0-9._-]*[A-Za-z0-9])?)(?=\s*(?:[<>=!~;@(\[,]|$))"
)


def _parse_dep_name(dep: str) -> str:
    """Return the bare package name from a PEP 508 dependency specifier."""
    try:
        return parse_requirement(dep).name
    except InvalidRequirement:
        pass
    # Unparseable (an over-long number in a marker, a stray operator): the
    # name is the run of name characters PEP 508 allows at the start.
    named = _NAME_AT_START.match(dep)
    return named.group(1) if named else dep.strip()


def _extract_pin_from_unparseable(dep: str) -> str | None:
    """Extract an exact pin (== or ===) from an unparseable requirement string."""
    dep_spec = dep.split(";", 1)[0] if ";" in dep else dep
    if not dep_spec or "," in dep_spec:
        return None
    for op in ("===", "=="):
        if op not in dep_spec:
            continue
        prefix, pin_part = dep_spec.split(op, 1)
        if any(other in prefix for other in _VERSION_OPERATORS):
            return None
        pin_part = pin_part.strip()
        if not pin_part or "*" in pin_part:
            return None
        try:
            exact = single_exact_pin(parse_specifier_set(f"{op}{pin_part}"))
            return exact[1] if exact is not None else None
        except InvalidSpecifier:
            return None
    return None


def _extract_exact_pin(dep: str) -> tuple[Requirement | None, str | None]:
    """Parse *dep* into a Requirement and extract an exact pin (== or ===),
    if any of its (possibly several) specifier clauses is one.

    Unlike :func:`pitloom.extract.lock.common.single_exact_pin` (which
    requires the *entire* specifier set to be one exact pin -- correct for
    a lock file's own ``version`` field, always a single specifier), a
    general PEP 508 dependency string can legitimately combine an exact
    pin with another clause (e.g. ``foo==1.2.3,!=1.2.3.dev0``) and still be
    fully determined by that pin. Requiring the specifier set to contain
    *only* the pin would wrongly treat such a dependency as unpinned,
    letting a conflicting *locked_version* override a declared exact
    version -- the opposite of "explicit pin beats local environment".
    """
    try:
        req = parse_requirement(dep)
    except InvalidRequirement:
        return None, _extract_pin_from_unparseable(dep)
    for spec in req.specifier:
        if spec.operator in ("==", "===") and "*" not in spec.version:
            return req, spec.version
    return req, None


def build_dependency_version_conflict(
    dep: str,
    locked_version: str,
    *,
    dep_source: str,
    locked_source: str,
) -> list[ConflictCandidate] | None:
    """Return the 2-candidate G2 conflict list for *dep* vs *locked_version*
    (G2, field ``"dependency_version"``), or ``None`` when they agree or the
    disagreement can't be determined.

    Deliberately re-derives the disagreement independently of
    :func:`_resolve_version`'s own winner-selection (re-parsing *dep* via
    :func:`_extract_exact_pin` and re-running
    :func:`is_exact_pin_conflict`/:func:`satisfies_constraint`) rather than
    being threaded through it -- widening `_resolve_version`'s
    ``tuple[str, str | None]`` return type would break every one of its
    ~24 existing 2-tuple-unpacking call sites in
    ``tests/assemble/test_deps_resolution_pins.py``,
    ``tests/assemble/test_deps_enrichment_names_versions.py``, and
    ``tests/assemble/test_assembly_edge_cases.py`` (a
    ``ValueError: too many values to unpack``), plus its 2 other production
    call sites in ``_document_locked_deps.py``. The small amount of
    duplicated parsing this costs is worth it for zero blast radius; do not
    "simplify" this later by merging it back into `_resolve_version`.

    Both candidates are ``role="declared"`` (see role-vocabulary.md: neither
    side is Pitloom's own independently-run detection procedure -- both are
    the subject's own stated claim, just from two different files -- this
    deviates from license's declared/detected split). No ``ref`` is set on
    either candidate: a dependency version has exactly one native slot
    (already filled by `_resolve_version`'s own winner-selection, unchanged
    here), not a second element to point at.

    Returns ``None`` (never ``[]``) when: there is no genuine disagreement,
    or when the declared constraint couldn't be parsed at all -- an
    inability to verify is not the same as a confirmed conflict, and must
    not be reported as one.
    """
    req, pinned = _extract_exact_pin(dep)
    if pinned is not None:
        if not is_exact_pin_conflict(req, pinned, locked_version):
            return None
        return [
            {"value": pinned, "role": "declared", "source": dep_source},
            {"value": locked_version, "role": "declared", "source": locked_source},
        ]

    satisfies = satisfies_constraint(req, locked_version)
    if satisfies is None or satisfies:
        # None = declared constraint unparseable, can't confirm a genuine
        # disagreement -- distinct from "confirmed no conflict" (satisfies
        # is True). Neither case gets a ConflictCandidate list.
        return None
    if req is None or not req.specifier:  # pragma: no cover
        # Unreachable: satisfies_constraint only returns False when req is
        # not None and req.specifier is non-empty. Kept for mypy narrowing
        # instead of an `assert` (production code, never test-only).
        return None
    declared_value = str(req.specifier)
    return [
        {"value": declared_value, "role": "declared", "source": dep_source},
        {"value": locked_version, "role": "declared", "source": locked_source},
    ]


def _resolve_dependency_with_conflict(
    dep: str,
    locked_versions: dict[str, str] | None,
    dep_provenance: str,
    locked_provenance: str | None,
) -> tuple[str, str, str, VersionFrom | None, list[ConflictCandidate] | None]:
    """Resolve one declared dependency string's name, authoritative version,
    where that version came from, and (when a lock file supplied a conflicting
    version) its G2 conflict candidates.

    Extracted out of :func:`~pitloom.assemble.spdx3.deps.add_dependencies`'s
    own loop body purely to keep that function's cognitive complexity under
    the repo's flake8 ceiling -- no independent reuse beyond that one caller.
    """
    dep_name = _parse_dep_name(dep)
    locked_ver = (
        locked_versions.get(canonicalize_name(dep_name))
        if locked_versions is not None
        else None
    )
    dep_version, version_from = _resolve_version(
        dep_name, dep, locked_version=locked_ver
    )
    conflict_candidates = (
        build_dependency_version_conflict(
            dep,
            locked_ver,
            dep_source=dep_provenance,
            locked_source=locked_provenance or _DEFAULT_LOCKED_PROVENANCE,
        )
        if locked_ver is not None
        else None
    )
    return dep, dep_name, dep_version, version_from, conflict_candidates


def merge_conflict_candidates(
    candidate_lists: Iterable[list[ConflictCandidate] | None],
) -> list[ConflictCandidate] | None:
    """Merge multiple 2-candidate G2 lists (one per raw declared dependency
    string that collapsed into the same grouped ``software_Package``) into
    one deduped list, or ``None`` if none of them conflicted.

    Without this, when more than one raw declared string for the same
    package resolves to the same locked version (e.g. two extras declaring
    different, individually-conflicting version ranges), only the first
    conflicting entry would be reported and any other genuinely-differing
    declared value would be silently dropped from the SBOM. Deduping by
    ``(value, role, source)`` naturally collapses the shared locked-side
    candidate (identical across every input list, since all resolve against
    the same locked version and provenance) down to one, while keeping each
    distinct declared-side value.
    """
    merged: list[ConflictCandidate] = []
    seen: set[tuple[str, str, str]] = set()
    for candidates in candidate_lists:
        if candidates is None:
            continue
        for candidate in candidates:
            key = (candidate["value"], candidate["role"], candidate["source"])
            if key not in seen:
                seen.add(key)
                merged.append(candidate)
    return merged or None


def _resolve_version(
    dep_name: str,
    dep: str,
    *,
    locked_version: str | None = None,
    warn: bool = True,
) -> tuple[str, VersionFrom | None]:
    """Resolve the authoritative version string for *dep* and where it came
    from (:data:`VersionFrom`; ``None`` for the stand-in ``unknown``).

    Honours the "explicit pin beats local environment" rule: an exact pin
    (``==`` or ``===``) declared directly on the dependency is authoritative;
    it cannot be silently overridden by whatever happens to be installed in
    Pitloom's own execution environment or a conflicting lock file entry.

    Likewise, a *locked_version* provided by a project lock file (PEP 751
    ``pylock.toml``, ``uv.lock``, ``poetry.lock``, etc.) for a direct dependency
    declared as a range or unpinned (e.g. ``requests>=2.0``) is authoritative
    over the host environment. When it does not satisfy the declared constraint
    in *dep*, a warning is emitted.

    The installed-environment lookup is a fallback for the case where neither
    pins an exact version.
    """
    req, pinned = _extract_exact_pin(dep)
    if pinned is not None:
        if (
            warn
            and locked_version is not None
            and is_exact_pin_conflict(req, pinned, locked_version)
        ):
            emit(
                log,
                DEPENDENCY_PIN_CONFLICT,
                logging.WARNING,
                line=EXACT_PIN_KEPT_LINE,
                package=dep_name,
                kept=pinned,
                dropped=locked_version,
            )
        return pinned, VERSION_FROM_PIN

    if locked_version is not None:
        if warn:
            satisfies = satisfies_constraint(req, locked_version)
            if satisfies is None:
                emit(
                    log,
                    REQUIREMENT_INVALID,
                    logging.WARNING,
                    line=LOCKED_UNCHECKED_LINE,
                    dependency=dep,
                    version=locked_version,
                )
            elif not satisfies:
                emit(
                    log,
                    DEPENDENCY_PIN_CONFLICT,
                    logging.WARNING,
                    line=LOCKED_KEPT_LINE,
                    package=dep_name,
                    kept=locked_version,
                    dropped=dep,
                )
        return locked_version, VERSION_FROM_LOCK

    try:
        return get_package_version(dep_name), VERSION_FROM_ENVIRONMENT
    except PackageNotFoundError:
        pass

    return UNKNOWN_VERSION, None


# pylint: disable-next=too-many-arguments,too-many-locals
def _enrich_from_installed(
    dep_name: str,
    dep_package: spdx3.software_Package,
    creation_info: spdx3.CreationInfo,
    doc_name: str,
    doc_uuid: str,
    exporter: Spdx3JsonExporter,
    *,
    expected_version: str | None = None,
    provenance_config: ProvenanceConfig | None = None,
    encoder: ProvenanceEncoder | None = None,
    offline: bool = False,
    content_type_detector: str = "auto",
    weak: WeakLicense | None = None,
    installed_source: str = INSTALLED_DEPENDENCY_SOURCE,
) -> set[str]:
    """Populate optional fields on a dependency package from installed metadata.

    *weak* holds an ``UNKNOWN``/``NOASSERTION`` licence for the caller to emit
    last (see :class:`~pitloom.assemble.spdx3.deps_license.WeakLicense`).
    *installed_source* names the record in provenance; a licence from it is
    declared, the package's own statement (see
    :func:`~pitloom.assemble.spdx3.provenance.is_license_concluded`)."""
    try:
        pkg_meta = get_pkg_metadata(dep_name)
    except PackageNotFoundError:
        return set()

    installed_version = pkg_meta_get(pkg_meta, "Version")
    target_version = expected_version or dep_package.software_packageVersion
    if (
        installed_version
        and target_version
        and target_version != UNKNOWN_VERSION
        and not is_same_version(installed_version, target_version)
    ):
        return set()

    filled: set[str] = set()
    project_urls = _parse_project_urls(pkg_meta)

    summary = pkg_meta_get(pkg_meta, "Summary")
    if summary and summary != "UNKNOWN":
        dep_package.description = summary

    home_page = _resolve_metadata_url(
        pkg_meta_get(pkg_meta, "Home-page"), project_urls, _HOMEPAGE_LABELS
    )
    if home_page:
        dep_package.software_homePage = home_page
    download_url = _resolve_metadata_url(
        pkg_meta_get(pkg_meta, "Download-URL"), project_urls, _DOWNLOAD_LABELS
    )
    if download_url:
        dep_package.software_downloadLocation = download_url

    repo_url = _resolve_metadata_url(
        "", project_urls, ("repository", "source", "source code")
    )
    if not repo_url:
        repo_url = home_page

    version = dep_package.software_packageVersion
    if version and version != UNKNOWN_VERSION:
        dep_package.software_packageUrl = build_pypi_purl(dep_name, version)

    originators = _resolve_author_or_maintainer(pkg_meta, dep_name)
    if _apply_originator(
        originators,
        dep_package,
        creation_info,
        doc_name,
        doc_uuid,
        exporter,
        repo_url=repo_url,
        provenance_config=provenance_config,
        encoder=encoder,
        author_claim=dependency_author_claim(installed_source, dep_name),
        offline=offline,
        content_type_detector=content_type_detector,
    ):
        filled.add("originator")

    copyright_text = _find_license_copyright(dep_name, pkg_meta)
    if copyright_text:
        dep_package.software_copyrightText = copyright_text
        filled.add("copyright")

    origin = dependency_licence_origin(installed_source, dep_name)
    license_id, provenance = core_metadata_license_with_source(pkg_meta, origin)
    license_id, provenance, other = with_dist_license_files(
        dep_name, pkg_meta, (license_id, provenance), installed_source
    )
    if _apply_license(
        license_id,
        provenance,
        dep_package,
        creation_info,
        doc_name,
        doc_uuid,
        exporter,
        weak=weak,
        other_declared_id=other[0],
        other_declared_provenance=other[1],
        provenance_config=provenance_config,
        encoder=encoder,
    ):
        filled.add("license")

    return filled
