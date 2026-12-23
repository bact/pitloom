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
from importlib.metadata import PackageNotFoundError, distribution
from importlib.metadata import version as get_package_version
from typing import TYPE_CHECKING, Final, Literal, NamedTuple

from packaging.requirements import InvalidRequirement, Requirement
from packaging.specifiers import InvalidSpecifier
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._deps_license_files import with_dist_license_files
from pitloom.assemble.spdx3._deps_pin_checks import (
    is_exact_pin_conflict,
    is_placeholder_pin,
    is_real_version,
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
    ProvenanceEncoder,
)
from pitloom.core.marker_here import is_false_here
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
    LOCKED_OVER_PLACEHOLDER_LINE,
    LOCKED_UNCHECKED_LINE,
    REQUIREMENT_INVALID,
    say_declared_placeholder,
    say_pin_not_here,
)

if TYPE_CHECKING:
    from packaging.specifiers import Specifier, SpecifierSet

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
#: available. Used by both :mod:`pitloom.assemble.spdx3._dep_version_conflict`
#: (``resolve_dependency_with_conflict``'s *locked_provenance*) and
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
    return req, _exact_pin_of(req.specifier)


def _is_exact(spec: Specifier) -> bool:
    """Whether *spec* is an exact pin: ``==`` or ``===``, no wildcard."""
    return spec.operator in ("==", "===") and "*" not in spec.version


def _exact_pin_of(specifier: SpecifierSet) -> str | None:
    """The version of the first exact pin (``==`` or ``===``, no
    wildcard) among *specifier*'s clauses in text order, else ``None``:
    sorted, as an older ``packaging`` iterates them in hash order."""
    for spec in sorted(specifier, key=str):
        if _is_exact(spec):
            return spec.version
    return None


class DeclaredPin(NamedTuple):
    """A dependency string's requirement and exact pin as compared with the
    lock (:func:`_declared_pin`); *dropped*: the placeholder pin's clause
    dropped from *req*, as written (``===unknown``), else ``None``;
    *excluded*: the version of the exact pin dropped from *req* as its
    marker is false here, else ``None``."""

    req: Requirement | None
    pinned: str | None
    dropped: str | None = None
    excluded: str | None = None

    @property
    def gave_way(self) -> bool:
        """Whether a placeholder pin's clause was dropped."""
        return self.dropped is not None

    def compared(self, dep: str) -> str:
        """What a line names as compared with the lock: *dep*, or the
        clauses left of it once one was dropped (``>=2``)."""
        if self.req is None or (self.dropped is None and self.excluded is None):
            return dep
        return str(self.req.specifier)


def _declared_pin(dep: str, locked_version: str | None) -> DeclaredPin:
    """The requirement and exact pin of *dep* that stand beside the lock's
    *locked_version*: a placeholder pin is no claim
    (:func:`_without_placeholder`), and an exact pin whose environment
    marker is false here (:func:`~pitloom.core.marker_here.is_false_here`)
    is not the version this environment takes, so its clause is dropped
    when the lock states a real version. With none it is held as declared:
    the environment Pitloom runs in does not stand over it."""
    declared = _without_placeholder(dep, locked_version)
    req, pinned = declared.req, declared.pinned
    if (
        req is None
        or pinned is None
        or not is_real_version(locked_version)
        or not is_false_here(req.marker)
    ):
        return declared
    rest = [str(spec) for spec in req.specifier if not _is_exact(spec)]
    # *req* is this call's own parse, each clause parsed once already.
    req.specifier = parse_specifier_set(",".join(sorted(rest)))
    return DeclaredPin(req, None, declared.dropped, pinned)


def _without_placeholder(dep: str, locked_version: str | None) -> DeclaredPin:
    """:func:`_extract_exact_pin` of *dep*, except that a placeholder pin
    (``===UNKNOWN``) is no claim: every placeholder clause, wherever it
    stands in *dep*, is dropped, and the rest of *dep* is read as declared,
    when the lock states a real *locked_version* or another clause remains
    (value-strength.md, rule 2). A lone placeholder with no lock is held as
    declared. *dep* that does not parse gives way only to a lock's real
    version, and then states no constraint that can be read."""
    req, pinned = _extract_exact_pin(dep)
    lock_is_real = is_real_version(locked_version)
    if req is None:
        if lock_is_real and is_placeholder_pin(pinned):
            return DeclaredPin(None, None, f"==={pinned}")
        return DeclaredPin(req, pinned)
    # Sorted: an older packaging iterates the clauses in hash order.
    placeholders = sorted(
        str(spec) for spec in req.specifier if is_placeholder_pin(spec.version)
    )
    rest = [str(spec) for spec in req.specifier if str(spec) not in placeholders]
    if not placeholders or not (lock_is_real or rest):
        return DeclaredPin(req, pinned)
    # *req* is this call's own parse: no caller holds it yet. Each clause
    # was parsed once already, so this parse cannot raise.
    req.specifier = parse_specifier_set(",".join(rest))
    return DeclaredPin(req, _exact_pin_of(req.specifier), placeholders[0])


def _check_locked(
    dep_name: str, dep: str, declared: DeclaredPin, locked_version: str
) -> bool:
    """Say when *locked_version*, which stands, does not meet *dep*'s
    constraint (*declared*, as :func:`_declared_pin` reads it), or cannot
    be checked against it; whether the line said that a placeholder pin
    gave way. The line names what was compared (:meth:`DeclaredPin.compared`),
    as the conflict record holds it."""
    satisfies = satisfies_constraint(declared.req, locked_version)
    if satisfies:
        return False
    if satisfies is None:
        emit(
            log,
            REQUIREMENT_INVALID,
            logging.WARNING,
            line=LOCKED_UNCHECKED_LINE,
            dependency=dep,
            version=locked_version,
        )
        return False
    emit(
        log,
        DEPENDENCY_PIN_CONFLICT,
        logging.WARNING,
        line=LOCKED_OVER_PLACEHOLDER_LINE if declared.gave_way else LOCKED_KEPT_LINE,
        package=dep_name,
        kept=locked_version,
        dropped=declared.compared(dep),
    )
    return declared.gave_way


def _say_locked(
    dep_name: str,
    dep: str,
    declared: DeclaredPin,
    locked_version: str,
    *,
    said: set[str],
) -> None:
    """Say what *locked_version* stands over: the constraint it does not
    meet (:func:`_check_locked`), then the exact pin whose marker is false
    here when the two differ, else the placeholder pin dropped unless the
    first line already says it."""
    said_by_check = _check_locked(dep_name, dep, declared, locked_version)
    excluded = declared.excluded
    if excluded is not None and not is_same_version(excluded, locked_version):
        say_pin_not_here(log, dep_name, excluded, kept=locked_version, said=said)
    elif declared.dropped is not None and not said_by_check:
        say_declared_placeholder(
            log, dep_name, declared.dropped, said=said, kept=locked_version
        )


def _resolve_version(
    dep_name: str,
    dep: str,
    *,
    locked_version: str | None = None,
    warn: bool = True,
    said: set[str] | None = None,
) -> tuple[str, VersionFrom | None]:
    """Resolve the authoritative version string for *dep* and where it came
    from (:data:`VersionFrom`; ``None`` for the stand-in ``unknown``).

    Honours the "explicit pin beats local environment" rule: an exact pin
    (``==`` or ``===``) declared directly on the dependency is authoritative;
    it cannot be silently overridden by whatever happens to be installed in
    Pitloom's own execution environment or a conflicting lock file entry.
    An exact pin whose environment marker is false here leaves the cascade
    when the lock states a version (:func:`_declared_pin`), said once per
    package in *said* when the two differ:
    ``dependency-pin-conflict/marker``.

    Likewise, a *locked_version* provided by a project lock file (PEP 751
    ``pylock.toml``, ``uv.lock``, ``poetry.lock``, etc.) for a direct dependency
    declared as a range or unpinned (e.g. ``requests>=2.0``) is authoritative
    over the host environment. When it does not satisfy the declared constraint
    in *dep*, a warning is emitted.

    A placeholder pin (``===UNKNOWN``) dropped from *dep*
    (:func:`_declared_pin`) is said once per package in the memo *said*
    (one of its own when ``None``): ``dependency-pin-conflict/placeholder``,
    unless the ``dependency-pin-conflict`` line that says it gave way is
    said instead.

    The installed-environment lookup is a fallback for the case where neither
    pins an exact version.
    """
    declared = _declared_pin(dep, locked_version)
    req, pinned = declared.req, declared.pinned
    memo = set() if said is None else said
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
        if warn and declared.dropped is not None:
            say_declared_placeholder(
                log,
                dep_name,
                declared.dropped,
                said=memo,
                kept=pinned,
                kept_from="declared",
            )
        return pinned, VERSION_FROM_PIN

    if locked_version is not None:
        if warn:
            _say_locked(dep_name, dep, declared, locked_version, said=memo)
        return locked_version, VERSION_FROM_LOCK

    if warn and declared.dropped is not None:
        say_declared_placeholder(log, dep_name, declared.dropped, said=memo)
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
