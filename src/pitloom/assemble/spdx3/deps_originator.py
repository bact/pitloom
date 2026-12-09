# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Originator resolution for dependency enrichment.

The ``originatedBy`` entry is a typed claim (:func:`dependency_author_claim`)
written as today's string through
:func:`~pitloom.core.legacy_entry.claim_entry`: the package's own metadata,
relayed (``originator``, ``declared``), read, or ``parsed`` with
``list-split`` when the fields name several people.

See also: :mod:`pitloom.assemble.spdx3.deps`, which calls into this module
to populate a dependency package's ``originatedBy``.
"""

from __future__ import annotations

import functools
import http.client
import re
import urllib.request
from importlib.metadata import PackageNotFoundError
from importlib.metadata import distribution as get_pkg_distribution
from typing import TYPE_CHECKING, Any, Final
from urllib.error import URLError
from urllib.parse import urlparse

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._deps_license_files import (
    dist_license_files,
    read_dist_info_text,
)
from pitloom.assemble.spdx3.provenance import (
    DEPLOYED_PACKAGE_SOURCE,
    INSTALLED_DEPENDENCY_SOURCE,
    ProvenanceEncoder,
    emit_provenance,
)
from pitloom.core import claim as cm
from pitloom.core.field_origin import split_claim
from pitloom.core.internal_error import InternalError, reraise_internal
from pitloom.core.legacy_entry import (
    NO_FIELD,
    PLAIN_FORM,
    LegacyForm,
    legacy_claim_entry,
)
from pitloom.core.models import generate_spdx_id
from pitloom.core.provenance import ProvenanceConfig, provenance_note
from pitloom.export.spdx3_json import (
    Spdx3JsonExporter,
    agent_key,
    require_spdx_id,
)
from pitloom.extract._core_metadata import parse_project_urls
from pitloom.extract._extract_utils import close_http_error, pkg_meta_get
from pitloom.extract._file_headers import guess_content_type
from pitloom.extract._license_entries import LicenceOrigin
from pitloom.extract.authors import is_contributor_group
from pitloom.extract.copyright_notices import join_copyright_notices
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
#: The form of an ``originatedBy`` entry for several people: today's
#: ``parsed_author_list`` (one person: :data:`PLAIN_FORM`).
_SPLIT_AUTHORS_FORM: Final = LegacyForm("parsed_author_list")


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
        field="originatedBy",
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


def _find_license_copyright(dist_name: str, pkg_meta: CoreMetadata) -> str | None:
    """The copyright notices in the dependency's installed ``License-File``
    files, found by exact path as the licence reader finds them
    (:func:`~pitloom.assemble.spdx3._deps_license_files.dist_license_files`),
    joined in ``License-File`` order
    (:func:`~pitloom.extract.copyright_notices.join_copyright_notices`);
    ``None`` when none holds one, or the package lists no ``License-File``
    (its root licence files are not searched)."""
    license_files = pkg_meta.get_all("License-File") or []
    if not license_files:
        return None
    try:
        dist = get_pkg_distribution(dist_name)
    except PackageNotFoundError:
        return None

    texts = (
        (str(path), text)
        for path in dist_license_files(dist, license_files)
        if (text := read_dist_info_text(path, dist)) is not None
    )
    found = join_copyright_notices(texts)
    return None if found is None else found[0]


def _parse_project_urls(pkg_meta: CoreMetadata) -> dict[str, str]:
    """Return a lowercased-label -> URL dict from ``Project-URL`` metadata
    entries. Delegates to the shared
    :func:`pitloom.extract._core_metadata.parse_project_urls` helper; this
    wrapper is kept since other code in this module imports it."""
    return parse_project_urls(pkg_meta, lowercase_labels=True, include_homepage=False)


def _resolve_metadata_url(
    core_value: str, project_urls: dict[str, str], labels: tuple[str, ...]
) -> str | None:
    """Return *core_value* if set and not ``"UNKNOWN"``, else the first
    *project_urls* entry matching one of *labels* (checked in order --
    *labels* must be an ordered sequence, not a set, so which one wins
    when several match is deterministic), else ``None``."""
    value = core_value
    if not value or value == "UNKNOWN":
        for label in labels:
            if label in project_urls:
                value = project_urls[label]
                break
    return value if value and value != "UNKNOWN" else None


@functools.lru_cache(maxsize=256)
def _resolve_remote_authors_file(
    repo_url: str,
    filename: str,
    offline: bool,
    content_type_detector: str,
) -> tuple[str, str | None, str | None]:
    """Resolve the URL locator and content type for a remote authors file."""
    base_url = repo_url[:-4] if repo_url.endswith(".git") else repo_url
    base_url = base_url.rstrip("/")
    parsed = urlparse(base_url)
    host = parsed.netloc.lower()
    path_parts = [p for p in parsed.path.split("/") if p]

    branch = "HEAD"

    if len(path_parts) >= 2:
        if host == "github.com":
            locator = f"{base_url}/blob/{branch}/{filename}"
            raw_url = (
                f"https://raw.githubusercontent.com/{path_parts[0]}/"
                f"{path_parts[1]}/{branch}/{filename}"
            )
        elif host == "gitlab.com":
            locator = f"{base_url}/-/blob/{branch}/{filename}"
            raw_url = f"{base_url}/-/raw/{branch}/{filename}"
        else:
            return base_url, None, None
    else:
        return base_url, None, None

    # A host of another scheme (an ssh:// GitLab URL) is not fetched.
    fetchable = raw_url.startswith(("http://", "https://"))
    if offline or content_type_detector == "extension" or not fetchable:
        ctype, _ = guess_content_type(b"", filename, method="extension")
        return locator, ctype, None

    try:
        req = urllib.request.Request(raw_url, headers={"User-Agent": "pitloom"})
        with urllib.request.urlopen(req, timeout=5) as res:  # nosec B310
            content = res.read(1024 * 64)
        ctype, _ = guess_content_type(content, filename, method=content_type_detector)
        return (
            locator,
            ctype,
            content.decode("utf-8", errors="replace"),
        )
    except (URLError, http.client.HTTPException, OSError, ValueError) as exc:
        reraise_internal(exc)
        close_http_error(exc)
        ctype, _ = guess_content_type(b"", filename, method="extension")
        return locator, ctype, None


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
) -> tuple[str, str | None]:
    """Get or create an Agent for a dependency's originator, deduped by
    :func:`~pitloom.export.spdx3_json.agent_key` so packages sharing an
    author reuse one Agent; a contributor group is an Organization, one per
    repository or package."""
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
    attribution_text = None
    if is_others and repo_url:
        match = re.search(r"see\s+([a-zA-Z0-9_.-]+)", str(name), re.IGNORECASE)
        filename = match.group(1) if match else "AUTHORS"

        locator, ctype, fetched_text = _resolve_remote_authors_file(
            repo_url, filename, offline, content_type_detector
        )

        ref_kwargs: dict[str, Any] = {
            "externalRefType": spdx3.ExternalRefType.documentation,
            "locator": [locator],
            "comment": f"Refers to {filename}",
        }
        if ctype:
            ref_kwargs["contentType"] = ctype

        agent.externalRef = [spdx3.ExternalRef(**ref_kwargs)]

        attribution_text = fetched_text
        if not attribution_text:
            attribution_text = (
                "Attribution: This package includes contributions from additional "
                f"authors detailed in the {filename} file at {repo_url}."
            )

    exporter.add_agent(agent, key=key)
    return require_spdx_id(agent), attribution_text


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
) -> list[str]:
    """Create originator agents and append attribution texts."""
    originator_ids = []
    for name, email in originators:
        if not (name or email):
            continue
        agent_id, attribution_text = get_or_create_originator_agent(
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
        if attribution_text:
            if not dep_package.software_attributionText:
                dep_package.software_attributionText = [attribution_text]
            else:
                dep_package.software_attributionText.append(attribution_text)
    return originator_ids


# pylint: disable-next=too-many-arguments,too-many-positional-arguments
def _emit_originator_provenance(
    dep_package: spdx3.software_Package,
    originators_count: int,
    author_claim: cm.Claim | None,
    repo_url: str | None,
    creation_info: spdx3.CreationInfo,
    doc_name: str,
    doc_uuid: str,
    exporter: Spdx3JsonExporter,
    provenance_config: ProvenanceConfig | None,
    encoder: ProvenanceEncoder | None,
) -> None:
    """Emit provenance annotations for originator assignment: *author_claim*
    (``None`` for none), split when *originators_count* is over one."""
    if author_claim is None:
        return
    if originators_count > 1:
        entry = legacy_claim_entry(split_claim(author_claim), _SPLIT_AUTHORS_FORM)
    else:
        entry = legacy_claim_entry(author_claim, PLAIN_FORM)
    prov_dict = {"originatedBy": entry}
    if dep_package.software_attributionText and repo_url:
        prov_dict["software_attributionText"] = provenance_note(
            f"Fetched from AUTHORS at {repo_url}"
        )
    emit_provenance(
        subject=dep_package,
        provenance=prov_dict,
        creation_info=creation_info,
        doc_name=doc_name,
        doc_uuid=doc_uuid,
        exporter=exporter,
        provenance_config=provenance_config,
        encoder=encoder,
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

    originator_ids = _collect_originator_agents(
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
        repo_url,
        creation_info,
        doc_name,
        doc_uuid,
        exporter,
        provenance_config,
        encoder,
    )
    return True
