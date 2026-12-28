# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Local installed metadata enrichment and version resolution for dependencies.

See also: :mod:`pitloom.assemble.spdx3.deps` for the public facade and PyPI
enrichment, :mod:`pitloom.assemble.spdx3._dep_name` for a dependency's name.
"""

from __future__ import annotations

import email
import logging
from collections.abc import Collection
from importlib.metadata import PackageNotFoundError
from typing import Final, Literal

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._dep_declared_pin import (
    DeclaredPin,
    _declared_pin,
)
from pitloom.assemble.spdx3._deps_license_files import dist_licences
from pitloom.assemble.spdx3._deps_pin_checks import (
    is_exact_pin_conflict,
    is_outside_range,
    satisfies_constraint,
)
from pitloom.assemble.spdx3.deps_license import WeakLicense, apply_dependency_license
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
from pitloom.core import claim as cm
from pitloom.core.core_metadata_text import (
    CoreMetadataText,
    distribution_metadata_text,
    located,
    say_core_metadata,
)
from pitloom.core.installed_packages import (
    installed_distribution as distribution,
)
from pitloom.core.installed_packages import misnamed_distributions
from pitloom.core.invocation import caller_claim
from pitloom.core.legacy_entry import claims_entry
from pitloom.core.licence_settings import DEFAULT_LICENCE_SETTINGS, LicenceSettings
from pitloom.core.models import build_pypi_purl
from pitloom.core.pep508 import is_over_cap
from pitloom.core.placeholder_words import stated_version
from pitloom.core.provenance import (
    ProvenanceConfig,
)
from pitloom.core.stand_in_values import UNKNOWN_VERSION
from pitloom.core.stated_licence import joined_tried
from pitloom.export.spdx3_json import Spdx3JsonExporter
from pitloom.extract._core_metadata_license import (
    core_metadata_licences,
    core_metadata_license_with_source,
)
from pitloom.extract._dependency_licences import DependencyLicence
from pitloom.extract._extract_utils import pkg_meta_get
from pitloom.extract.copyright_notices import COPYRIGHT_FIELD
from pitloom.extract.env_left_out import unread_metadata
from pitloom.extract.lock.common import is_same_version
from pitloom.messages import emit
from pitloom.messages.dependencies import (
    DEPENDENCY_PIN_CONFLICT,
    EXACT_PIN_KEPT_LINE,
    INSTALLED_KEPT_LINE,
    LOCKED_KEPT_LINE,
    LOCKED_OVER_PLACEHOLDER_LINE,
    LOCKED_UNCHECKED_LINE,
    REQUIREMENT_INVALID,
    say_declared_placeholder,
)
from pitloom.messages.metadata import (
    warn_dependency_metadata_other_name,
    warn_dependency_metadata_unread,
)

#: Where a dependency's version came from (:func:`_resolve_version`): an
#: exact pin of its requirement, the project's lock, or the environment
#: Pitloom runs in.
VersionFrom = Literal["pin", "lock", "environment"]
VERSION_FROM_PIN: Final = "pin"
VERSION_FROM_LOCK: Final = "lock"
VERSION_FROM_ENVIRONMENT: Final = "environment"
_HOMEPAGE_LABELS = ("homepage", "home page", "home")
_DOWNLOAD_LABELS = ("download",)

log = logging.getLogger(__name__)


def caller_list_entry(field: str) -> str:
    """The entry of a project's declared (*field* ``dependencies``) or
    locked (``locked_dependencies``) list when its metadata has none: the
    library caller that gave the list, handing on what the project states.
    It walks the stack for the caller's file: ask only for a list that is
    not empty."""
    return claims_entry(caller_claim(field, asserter=cm.ORIGINATOR))


def list_entry(given: str | None, field: str, items: Collection[object] | None) -> str:
    """The entry of the list *field* that holds *items*: *given*, else, for
    one that is not empty, :func:`caller_list_entry`; else ``""``."""
    return given or (caller_list_entry(field) if items else "")


def get_pkg_metadata(dep_name: str) -> email.message.Message[str, str]:
    """*dep_name*'s installed Core Metadata, parsed from its raw ``METADATA``
    (else ``PKG-INFO``, else an old single-file ``.egg-info``) text as the
    wheel and sdist readers parse theirs:
    :attr:`importlib.metadata.Distribution.metadata` dedents every
    multi-line value, which also strips a licence text's own indent when
    it starts with a blank line (the Apache ``LICENSE``). No text is said here
    only where no file can be named (:func:`_say_unread`)."""
    read = distribution_metadata_text(distribution(dep_name))
    if read == CoreMetadataText("") and unread_metadata(dep_name) is None:
        # In a ZIP archive, or of a finder of its own: missing, empty or refused.
        read = read._replace(no_headers=True)
    say_core_metadata(log, read, package=dep_name)
    return email.message_from_string(read.text)


def say_misnamed(dep_name: str) -> None:
    """The ``WARNING:`` of each folder named for the package *dep_name* that
    is ignored, as its metadata states the name of another
    (:func:`~pitloom.core.installed_packages.misnamed_distributions`)."""
    said = {
        (str(located(dist, "") or "unknown"), stated)
        for dist, stated in misnamed_distributions(dep_name)
    }
    for folder, stated in sorted(said):
        warn_dependency_metadata_other_name(
            log, folder=folder, package=dep_name, stated=stated
        )


def get_package_version(dep_name: str) -> str | None:
    """The version the installed *dep_name*'s metadata states, as written;
    ``None`` for none.

    Raises:
        importlib.metadata.PackageNotFoundError: It is not installed.
    """
    # A text that is not UTF-8 is not said here: get_pkg_metadata() reads the
    # same file, and says it.
    read = distribution_metadata_text(distribution(dep_name))
    return email.message_from_string(read.text).get("Version")


def _environment_version(dep_name: str) -> str | None:
    """The version of the installed *dep_name*; ``None`` when it is not
    installed, or its metadata states none or a placeholder."""
    try:
        version = stated_version(get_package_version(dep_name))
    except PackageNotFoundError:
        return None
    return version if isinstance(version, str) and version.strip() else None


def _say_unread(
    pkg_meta: email.message.Message[str, str], dep_name: str, version: str | None
) -> None:
    """The ``WARNING:`` that the metadata file of the installed *dep_name*,
    to be recorded with *version*, cannot be opened, if that is why
    *pkg_meta* states nothing, not even a name."""
    unread = None if pkg_meta_get(pkg_meta, "Name") else unread_metadata(dep_name)
    if unread is not None:
        file, problem = unread
        warn_dependency_metadata_unread(
            log,
            file=file,
            problem=problem,
            version_known=version not in (None, UNKNOWN_VERSION),
        )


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
        if not is_over_cap(dep):  # its parse said the cap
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
    meet (:func:`_check_locked`), then the placeholder pin dropped unless
    that line says it. An exact pin whose marker is false here, when the
    two differ, is left to the caller that knows the package's other
    strings (:func:`~pitloom.assemble.spdx3._dep_groups.group_dependencies`)."""
    said_by_check = _check_locked(dep_name, dep, declared, locked_version)
    if (
        declared.dropped is not None
        and not said_by_check
        and not declared.left_for(locked_version)
    ):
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
    when the lock states a version (:func:`_declared_pin`).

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
    pins an exact version. The installed version stands over a constraint in
    *dep* it does not meet, with a warning.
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
    installed = _environment_version(dep_name)
    if installed is not None:
        if warn and is_outside_range(req, installed):
            emit(
                log,
                DEPENDENCY_PIN_CONFLICT,
                logging.WARNING,
                line=INSTALLED_KEPT_LINE,
                package=dep_name,
                kept=installed,
                dropped=declared.compared(dep),
            )
        return installed, VERSION_FROM_ENVIRONMENT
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
    licence_settings: LicenceSettings = DEFAULT_LICENCE_SETTINGS,
    weak: WeakLicense | None = None,
    installed_source: str = INSTALLED_DEPENDENCY_SOURCE,
    entries: dict[str, str] | None = None,
) -> set[str]:
    """Populate optional fields on a dependency package from installed metadata.

    *weak* holds an ``UNKNOWN``/``NOASSERTION`` licence for the caller to emit
    last (see :class:`~pitloom.assemble.spdx3.deps_license.WeakLicense`;
    ``None``: it is left out).
    *installed_source* names the record in provenance; *entries*, the
    package's own provenance entries, takes those of its copyright
    text and licences."""
    try:
        pkg_meta = get_pkg_metadata(dep_name)
    except PackageNotFoundError:
        return set()

    target_version = expected_version or dep_package.software_packageVersion
    _say_unread(pkg_meta, dep_name, target_version)
    installed_version = pkg_meta_get(pkg_meta, "Version")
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
    purl = build_pypi_purl(dep_name, version)
    if purl is not None and version and version != UNKNOWN_VERSION:
        dep_package.software_packageUrl = purl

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

    notices = _find_license_copyright(dep_name, pkg_meta)
    if notices.text is not None:
        dep_package.software_copyrightText = notices.text
        if entries is not None:
            entries[COPYRIGHT_FIELD] = notices.entry
        filled.add("copyright")

    origin = dependency_licence_origin(installed_source, dep_name)
    metadata = DependencyLicence(
        *core_metadata_license_with_source(pkg_meta, origin),
        core_metadata_licences(pkg_meta, origin),
    )
    own = dist_licences(
        dep_name,
        pkg_meta,
        metadata.value,
        installed_source,
        beside_stated=licence_settings.read_dependency_files,
    )
    if apply_dependency_license(
        metadata,
        own.files,
        dep_package,
        (creation_info, doc_name, doc_uuid),
        exporter,
        variant=licence_settings.variant,
        weak=weak,
        entries=entries,
        tried=joined_tried(own.tried, notices.tried),
    ):
        filled.add("license")

    return filled
