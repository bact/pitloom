# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Originator resolution for dependency enrichment.

The ``author`` entry of a dependency is a claim in the claim form
(:func:`dependency_author_claim`): the package's own metadata, relayed
(``originator``, ``declared``), read, or ``parsed`` with ``list-split``
when the fields name several people. The ``attribution_text`` entry of a
text read from the authors file of the repository is a claim of its own;
a sentence Pitloom composes in its place has no entry (it has no source).

See also: :mod:`pitloom.assemble.spdx3.deps`, which calls into this module
to populate a dependency package's ``originatedBy``;
:mod:`pitloom.assemble.spdx3._deps_authors_file`, the authors file and
the attribution text.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from importlib.metadata import PackageNotFoundError
from typing import TYPE_CHECKING, Any, Final, NamedTuple

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._deps_authors_file import (
    Attribution,
    attribution,
    resolve_remote_authors_file,
)
from pitloom.assemble.spdx3._deps_license_files import (
    installed_license_files,
    read_dist_info_file,
)
from pitloom.assemble.spdx3.provenance import (
    DEPLOYED_PACKAGE_SOURCE,
    INSTALLED_DEPENDENCY_SOURCE,
    ProvenanceEncoder,
    emit_provenance,
)
from pitloom.core import claim as cm
from pitloom.core.field_origin import split_claim
from pitloom.core.installed_packages import (
    installed_distribution as get_pkg_distribution,
)
from pitloom.core.internal_error import InternalError
from pitloom.core.legacy_entry import NO_FIELD, claim_entry, claims_entry
from pitloom.core.models import generate_spdx_id
from pitloom.core.provenance import ProvenanceConfig
from pitloom.core.stated_licence import LicenceFilesTried
from pitloom.core.value_strength import is_real
from pitloom.export.spdx3_json import (
    Spdx3JsonExporter,
    agent_key,
    require_spdx_id,
)
from pitloom.extract._core_metadata import parse_project_urls
from pitloom.extract._extract_utils import pkg_meta_get
from pitloom.extract._license_entries import LicenceOrigin
from pitloom.extract._license_outcomes import Unread, tried_files
from pitloom.extract.authors import is_contributor_group
from pitloom.extract.copyright_notices import copyright_claims, join_copyright_notices
from pitloom.extract.dependency_authors import dependency_originator_pairs
from pitloom.extract.remote.pypi_url import PYPI_JSON_API

if TYPE_CHECKING:
    from pitloom.extract._extract_utils import CoreMetadata

#: The kind of each record a dependency's metadata is read from.
_SOURCE_KINDS: Final[dict[str, cm.SourceKind]] = {
    INSTALLED_DEPENDENCY_SOURCE: cm.KIND_ENVIRONMENT,
    DEPLOYED_PACKAGE_SOURCE: cm.KIND_ENVIRONMENT,
    PYPI_JSON_API: cm.KIND_REGISTRY,
}


def _dependency_source(label: str, what: str) -> cm.SourceRef:
    """The record *label* a dependency's metadata is read from, as the
    source of a claim: its kind is ``environment`` for installed metadata,
    ``registry`` for the PyPI JSON API. *what* names the fact read from
    it (``authors``, ``licence``), for the error.

    Raises:
        pitloom.core.internal_error.InternalError: *label* is no record of
            a dependency's metadata (a constant of the caller).
    """
    kind = _SOURCE_KINDS.get(label)
    if kind is None:
        raise InternalError(f"no source of a dependency's {what}: {label}")
    return cm.SourceRef(label=label, kind=kind)


def dependency_author_claim(label: str, package: str) -> cm.Claim:
    """The claim that *label* states the authors of the dependency
    *package*: ``originator``, ``declared``, read, ``Package: <package>``,
    the kind of *label* (:func:`_dependency_source`). No location: the
    reader does not pass on which header the authors came from.

    Raises:
        pitloom.core.internal_error.InternalError: As
            :func:`_dependency_source`.
    """
    return cm.Claim(
        field="author",
        source=_dependency_source(label, "authors"),
        package=package,
        asserter=cm.ORIGINATOR,
        basis=cm.DECLARED,
    )


def dependency_licence_origin(label: str, package: str) -> LicenceOrigin:
    """The origin of the licence the metadata record *label* states for
    the dependency *package* (:func:`_dependency_source`); the header that
    states it is the reader's to name, and today's entry writes no
    ``Field`` for one.

    Raises:
        pitloom.core.internal_error.InternalError: As
            :func:`_dependency_source`.
    """
    source = _dependency_source(label, "licence")
    return LicenceOrigin(source, package=package, field=NO_FIELD)


def _resolve_author_or_maintainer(
    pkg_meta: CoreMetadata, package: str
) -> list[tuple[str | None, str | None]]:
    """Return a list of ``(name, email)`` tuples for the dependency
    *package*'s originator from installed metadata, or an empty list:
    ``Author``/``Author-email``, or ``Maintainer``/``Maintainer-email`` when
    neither author field is stated, each pair read as a package's own
    authors are
    (:func:`~pitloom.extract.dependency_authors.dependency_originator_pairs`).
    """
    return dependency_originator_pairs(
        package,
        (("Author", "Author-email"), ("Maintainer", "Maintainer-email")),
        lambda field: pkg_meta_get(pkg_meta, field),
    )


class LicenseFileNotices(NamedTuple):
    """The copyright notices of a dependency's licence files: the *text*,
    ``None`` when none holds one, its provenance *entry*, and the files
    *tried*, with the source outcome of each that was not read."""

    text: str | None = None
    entry: str = ""
    tried: LicenceFilesTried | None = None


def _find_license_copyright(
    dist_name: str, pkg_meta: CoreMetadata
) -> LicenseFileNotices:
    """The copyright notices in the dependency's installed ``License-File``
    files, found by exact path as the licence reader finds them
    (:func:`~pitloom.assemble.spdx3._deps_license_files.\
installed_license_files`),
    joined in ``License-File`` order
    (:func:`~pitloom.extract.copyright_notices.join_copyright_notices`), and
    their provenance entry, a claim for each file one is from; no text
    when none holds one, or the package lists no ``License-File`` (its
    root licence files are not searched). It is read before the licences, and
    says when the package's ``RECORD`` does not decode."""
    license_files = pkg_meta.get_all("License-File") or []
    if not license_files:
        return LicenseFileNotices()
    try:
        dist = get_pkg_distribution(dist_name)
    except PackageNotFoundError:
        return LicenseFileNotices()

    files = installed_license_files(dist, license_files, say_partial=dist_name)
    read = {str(path): read_dist_info_file(path, dist) for path in files.files}
    unread = {name: text for name, text in read.items() if isinstance(text, Unread)}
    unread.update(files.unread)
    tried = tried_files(read, unread)
    texts = ((name, text) for name, text in read.items() if isinstance(text, str))
    found = join_copyright_notices(texts)
    if found is None:
        return LicenseFileNotices(tried=tried)
    text, names = found
    entry = claims_entry(*copyright_claims(names, package=dist_name))
    return LicenseFileNotices(text, entry, tried)


def _parse_project_urls(pkg_meta: CoreMetadata) -> dict[str, str]:
    """Return a lowercased-label -> URL dict from ``Project-URL`` metadata
    entries. Delegates to the shared
    :func:`pitloom.extract._core_metadata.parse_project_urls` helper; this
    wrapper is kept since other code in this module imports it."""
    return parse_project_urls(pkg_meta, lowercase_labels=True, include_homepage=False)


def _resolve_metadata_url(
    core_value: str, project_urls: dict[str, str], labels: tuple[str, ...]
) -> str | None:
    """Return *core_value* if it states a URL, else the first
    *project_urls* entry matching one of *labels* (checked in order --
    *labels* must be an ordered sequence, not a set, so which one wins
    when several match is deterministic), else ``None``. A URL is stated
    when it is neither absent (empty, blank) nor the placeholder
    ``UNKNOWN`` (:func:`pitloom.core.value_strength.is_real`, the ``url``
    row)."""
    value = core_value
    if not _states_url(value):
        for label in labels:
            if label in project_urls:
                value = project_urls[label]
                break
    return value if _states_url(value) else None


def _states_url(value: str | None) -> bool:
    """Whether *value* states a URL: it is a real value of the ``url``
    field type, not absent and not a placeholder."""
    return is_real("url", value)


# pylint: disable-next=too-many-arguments,too-many-locals,too-many-positional-arguments
def get_or_create_originator_agent(
    name: str | None,
    email: str | None,
    creation_info: spdx3.CreationInfo,
    doc_name: str,
    doc_uuid: str,
    exporter: Spdx3JsonExporter,
    repo_url: str | None = None,
    package_name: str | None = None,
    *,
    offline: bool = False,
    content_type_detector: str = "auto",
) -> tuple[str, Attribution | None]:
    """Get or create an Agent for a dependency's originator, deduped by
    :func:`~pitloom.export.spdx3_json.agent_key` so packages sharing an
    author reuse one Agent; a contributor group is an Organization, one per
    repository or package. With the Agent's id, the attribution text of a
    new contributor group with a *repo_url*
    (:func:`~pitloom.assemble.spdx3._deps_authors_file.attribution`), else
    ``None``."""
    is_others = is_contributor_group(name)
    agent_cls: type[spdx3.Agent] = spdx3.Organization if is_others else spdx3.Person
    scope = (repo_url or package_name or "unknown") if is_others else ""
    key = agent_key(agent_cls, name, email, scope)
    existing = exporter.find_agent(key)
    if existing:
        return existing, None

    kwargs = {
        "spdxId": generate_spdx_id(
            agent_cls.__name__, doc_name=doc_name, doc_uuid=doc_uuid
        ),
        "name": name or email,
        "creationInfo": creation_info,
    }
    if is_others:
        kwargs["comment"] = (
            "Represents a group of additional contributors referenced externally."
        )
    agent = agent_cls(**kwargs)  # type: ignore[arg-type]
    if email:
        agent.externalIdentifier = [
            spdx3.ExternalIdentifier(
                externalIdentifierType=spdx3.ExternalIdentifierType.email,
                identifier=email,
            )
        ]
    attributed = None
    if is_others and repo_url:
        match = re.search(r"see\s+([a-zA-Z0-9_.-]+)", str(name), re.IGNORECASE)
        filename = match.group(1) if match else "AUTHORS"

        found = resolve_remote_authors_file(
            repo_url, filename, offline, content_type_detector
        )

        ref_kwargs: dict[str, Any] = {
            "externalRefType": spdx3.ExternalRefType.documentation,
            "locator": [found.locator],
            "comment": f"Refers to {filename}",
        }
        if found.content_type:
            ref_kwargs["contentType"] = found.content_type

        agent.externalRef = [spdx3.ExternalRef(**ref_kwargs)]
        attributed = attribution(repo_url, filename, found, package_name)

    exporter.add_agent(agent, key=key)
    return require_spdx_id(agent), attributed


# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def _collect_originator_agents(
    originators: list[tuple[str | None, str | None]],
    dep_package: spdx3.software_Package,
    creation_info: spdx3.CreationInfo,
    doc_name: str,
    doc_uuid: str,
    exporter: Spdx3JsonExporter,
    repo_url: str | None,
    offline: bool,
    content_type_detector: str,
) -> tuple[list[str], list[Attribution]]:
    """Create originator agents and append attribution texts; return the
    agents' ids and the attributions appended."""
    originator_ids = []
    attributions: list[Attribution] = []
    for name, email in originators:
        if not (name or email):
            continue
        agent_id, attributed = get_or_create_originator_agent(
            name,
            email,
            creation_info,
            doc_name,
            doc_uuid,
            exporter,
            repo_url=repo_url,
            package_name=dep_package.name,
            offline=offline,
            content_type_detector=content_type_detector,
        )
        originator_ids.append(agent_id)
        if attributed is not None:
            attributions.append(attributed)
            if not dep_package.software_attributionText:
                dep_package.software_attributionText = [attributed.text]
            else:
                dep_package.software_attributionText.append(attributed.text)
    return originator_ids, attributions


# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def _emit_originator_provenance(
    dep_package: spdx3.software_Package,
    originators_count: int,
    author_claim: cm.Claim | None,
    attributions: Sequence[Attribution],
    creation_info: spdx3.CreationInfo,
    doc_name: str,
    doc_uuid: str,
    exporter: Spdx3JsonExporter,
    provenance_config: ProvenanceConfig | None,
    encoder: ProvenanceEncoder | None,
) -> None:
    """Emit provenance annotations for originator assignment: *author_claim*
    (``None`` for none), split when *originators_count* is over one; the
    claim of each attribution text read from a file, and the outcome of
    each fetch that failed. A text Pitloom composed has no entry."""
    prov_dict: dict[str, str] = {}
    if author_claim is not None:
        claim = author_claim
        if originators_count > 1:
            claim = split_claim(author_claim)
        prov_dict["author"] = claim_entry(claim)
    read = [a.claim for a in attributions if a.claim is not None]
    if read:
        prov_dict["attribution_text"] = claims_entry(*read)
    outcomes = tuple(a.outcome for a in attributions if a.outcome is not None)
    if not prov_dict and not outcomes:
        return
    emit_provenance(
        subject=dep_package,
        provenance=prov_dict,
        creation_info=creation_info,
        doc_name=doc_name,
        doc_uuid=doc_uuid,
        exporter=exporter,
        provenance_config=provenance_config,
        encoder=encoder,
        source_outcome=outcomes,
    )


# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def _apply_originator(
    originators: list[tuple[str | None, str | None]],
    dep_package: spdx3.software_Package,
    creation_info: spdx3.CreationInfo,
    doc_name: str,
    doc_uuid: str,
    exporter: Spdx3JsonExporter,
    repo_url: str | None = None,
    *,
    provenance_config: ProvenanceConfig | None = None,
    encoder: ProvenanceEncoder | None = None,
    author_claim: cm.Claim | None = None,
    offline: bool = False,
    content_type_detector: str = "auto",
) -> bool:
    """Set ``originatedBy`` to a list of Agent(s) built from *originators*.
    Returns whether it was set."""
    if not originators:
        return False

    originator_ids, attributions = _collect_originator_agents(
        originators,
        dep_package,
        creation_info,
        doc_name,
        doc_uuid,
        exporter,
        repo_url,
        offline,
        content_type_detector,
    )
    if not originator_ids:
        return False

    dep_package.originatedBy = originator_ids
    _emit_originator_provenance(
        dep_package,
        len(originators),
        author_claim,
        attributions,
        creation_info,
        doc_name,
        doc_uuid,
        exporter,
        provenance_config,
        encoder,
    )
    return True
