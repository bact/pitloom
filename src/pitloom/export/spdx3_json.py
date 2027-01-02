# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""SPDX 3 JSON-LD exporter for generating SBOM documents.

See also: :mod:`pitloom.export._spdx3_credentials` (the refusal of a URL
field of the exported graph that holds a credential) and
:mod:`pitloom.export._spdx3_graph` (the ``@graph`` as written).
"""

from __future__ import annotations

import io
import json
import logging
from typing import TYPE_CHECKING, Any, NamedTuple

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.core.canonical_json import canonical_json_indented
from pitloom.core.credential_policy import CredentialPolicy
from pitloom.core.file_hash import HexDigests
from pitloom.core.internal_error import InternalError
from pitloom.core.lfs_pointer import size_text
from pitloom.core.rfc8785_text import rfc8785_text
from pitloom.core.scalar_text import DECIMAL_PROPERTIES, decimal_text
from pitloom.core.spdx_object_set import PitloomObjectSet
from pitloom.core.unkept_params import mask_value
from pitloom.core.untrusted_text import unescape_display_controls
from pitloom.export._spdx3_credentials import (
    Limits,
    check_graph_credentials,
    mask_graph_values,
)
from pitloom.export._spdx3_graph import (
    annotate_relationships,
    check_no_duplicate_spdx_ids,
    deduplicate_creation_infos,
    deduplicate_named_elements,
    escape_lone_surrogates_in_graph,
    graph_sort_key,
)
from pitloom.export.spdx3_describe import describe_value

if TYPE_CHECKING:
    from pitloom.core.lfs_pointer import LfsPointer

log = logging.getLogger(__name__)

# Pitloom's own file-naming convention for this exporter's output -- SPDX 3
# itself doesn't mandate an extension. Canonical home for every module that
# needs to name or recognise an SPDX3 JSON-LD SBOM file.
SPDX3_JSONLD_EXTENSION = ".spdx3.json"

#: The default of :meth:`Spdx3JsonExporter.to_json`: the ``warn`` mode, no
#: credential accepted.
_ACCEPT_NONE = CredentialPolicy()


def is_text_wrapper(element: spdx3.simplelicensing_LicenseExpression) -> bool:
    """Whether *element* is the ``LicenseExpression`` wrapping a licence text:
    its expression is one ``LicenseRef-`` that its ``customIdToUri`` maps.
    A user's own expression spelled the same maps nothing, so it is none, and
    the two are kept apart (kinds ``"text-ref"`` and ``"expression"``)."""
    expression = element.simplelicensing_licenseExpression
    entries: list[Any] = list(element.simplelicensing_customIdToUri or [])
    return bool(expression) and any(
        isinstance(e, spdx3.DictionaryEntry) and e.key == expression for e in entries
    )


def require_spdx_id(element: spdx3.Element) -> str:
    """Return *element*'s ``spdxId``, narrowing away the ``None`` case.

    ``spdxId`` is typed ``str | None`` upstream because the SHACL model
    allows an Element to be constructed without one, but every element
    pitloom builds is always given an explicit ``spdxId`` at construction
    time (see :func:`pitloom.core.models.generate_spdx_id`). This helper
    exists only to satisfy mypy at the many call sites that pass an
    element's ``spdxId`` on to APIs expecting a plain ``str``.

    Raises:
        pitloom.core.internal_error.InternalError: If *element* has no
            ``spdxId`` assigned, which would
            indicate a bug in how the element was constructed.
    """
    if element.spdxId is None:
        raise InternalError(f"{describe_value(element)} has no spdxId assigned")
    return str(element.spdxId)


def sha256_hash(hex_digest: str, *, comment: str | None = None) -> spdx3.Hash:
    """Build a ``verifiedUsing`` SHA-256 ``Hash`` element for *hex_digest*.

    Single source of truth for the ``algorithm=sha256`` convention used by
    every ``verifiedUsing`` assertion pitloom emits (package files, dependency
    packages, and the main package's own Merkle-root hash), so the convention
    only needs fixing in one place.
    """
    return _hash(spdx3.HashAlgorithm.sha256, hex_digest, comment)


def sha512_hash(hex_digest: str, *, comment: str | None = None) -> spdx3.Hash:
    """Build a ``verifiedUsing`` SHA-512 ``Hash`` element for *hex_digest*:
    the :func:`sha256_hash` convention, ``algorithm=sha512``."""
    return _hash(spdx3.HashAlgorithm.sha512, hex_digest, comment)


def file_hashes(digests: HexDigests) -> list[spdx3.Hash]:
    """The ``verifiedUsing`` of a file whose bytes Pitloom read (or of the
    package standing for it): its SHA-256, then its SHA-512 when known, in
    that order. A dependency's copied hash or a Merkle root is not a file's
    digest: build those with :func:`sha256_hash` alone."""
    hashes = [sha256_hash(digests.sha256)]
    if digests.sha512 is not None:
        hashes.append(sha512_hash(digests.sha512))
    return hashes


def lfs_pointer_hashes(pointer: LfsPointer) -> list[spdx3.Hash]:
    """The ``verifiedUsing`` of a checkout's Git LFS pointer, whose content
    Pitloom did not read: the ``oid`` as the SHA-256, no SHA-512, and a
    comment saying so with the stated size (SPDX 3 has no file size)."""
    comment = f"Git LFS pointer oid; content not read; size {size_text(pointer.size)}"
    return [sha256_hash(pointer.oid, comment=comment)]


def _hash(algorithm: str, hex_digest: str, comment: str | None) -> spdx3.Hash:
    hash_element = spdx3.Hash(algorithm=algorithm, hashValue=hex_digest.lower())
    if comment:
        hash_element.comment = comment
    return hash_element


class AgentKey(NamedTuple):
    """An Agent's identity in :class:`Spdx3JsonExporter`'s Agent index;
    build one with :func:`agent_key`."""

    agent_type: str
    name: str
    email: str
    scope: str


def agent_key(
    agent_cls: type[spdx3.Agent],
    name: str | None,
    email: str | None,
    scope: str = "",
) -> AgentKey:
    """The identity two Agents share when they are the same agent: the
    SPDX 3 class (a Person and an Organization of one name are two agents),
    the stripped name as the SBOM states it
    (:func:`~pitloom.core.unkept_params.mask_value`) and email, and *scope*
    (e.g. the package a contributor group belongs to)."""
    stated = mask_value((name or "").strip())
    return AgentKey(agent_cls.__name__, stated, (email or "").strip(), scope)


def _write_decimals(node: object) -> None:
    """Each decimal property in *node* (the decoded JSON-LD, its nested
    objects too) rewritten by
    :func:`~pitloom.core.scalar_text.decimal_text`: the bindings write a
    float with ``str()``, which gives an exponent the schema refuses."""
    if isinstance(node, dict):
        for key, value in node.items():
            if key in DECIMAL_PROPERTIES and isinstance(value, str):
                node[key] = decimal_text(value)
            else:
                _write_decimals(value)
    elif isinstance(node, list):
        for item in node:
            _write_decimals(item)


class Spdx3JsonExporter:
    """Exports SPDX 3 data structures to JSON-LD format using spdx-python-model."""

    def __init__(self) -> None:
        self.object_set: spdx3.SHACLObjectSet = PitloomObjectSet()
        # Maps (kind, value) -> spdxId for licence deduplication: kind is
        # "expression", "text-body" or "text-ref", so the same string as each
        # stays apart.
        self._license_index: dict[tuple[str, str], str] = {}
        # Maps an agent_key() -> spdxId, for deduplicating Agents built
        # from external metadata (e.g. two dependencies sharing an author).
        self._agent_index: dict[AgentKey, str] = {}
        #: spdxIds of packages built without an ID registry lookup because
        #: another package of this document owns their name (see
        #: :mod:`pitloom.assemble.spdx3._package_ids`). Run auto-harvest
        #: neither counts nor writes them.
        self.registry_non_readers: set[str] = set()
        #: spdxId -> (compact type, raw key) the document's registry
        #: lookups recorded (``IdRegistrySession.recorded_keys``): run
        #: auto-harvest writes each element under its id's key here, else
        #: under its name. Empty when no registry applies.
        self.registry_keys: dict[str, tuple[str, str]] = {}
        #: spdxId -> the SHA-256 run auto-harvest records for it in place
        #: of the one its element states (a Git LFS pointer's ``oid``:
        #: ``IdRegistrySession.recorded_hashes``). Empty when no registry
        #: applies.
        self.registry_hashes: dict[str, str] = {}
        #: The spdxId of each conflict record whose credentials are masked in
        #: its own copy alone, and the texts whose credentials are masked
        #: wherever the SBOM states them
        #: (:class:`pitloom.export._spdx3_credentials.Limits`).
        self.own_masked: set[str] = set()
        self.masked_texts: list[str] = []

    def add_creation_info(self, creation_info: spdx3.CreationInfo) -> None:
        """Add creation info to the document.

        Args:
            creation_info: The CreationInfo object
        """
        self.object_set.add(creation_info)

    def add_person(self, person: spdx3.Person) -> None:
        """Add a person to the document.

        Args:
            person: The Person object
        """
        self.object_set.add(person)

    def add_agent(self, agent: spdx3.Agent, *, key: AgentKey | None = None) -> None:
        """Add a creator Agent (Person, Organization, SoftwareAgent, or the
        generic Agent).

        Args:
            agent: Any ``Agent`` subclass used in ``CreationInfo.createdBy``
                or elsewhere (e.g. a dependency's ``suppliedBy``).
            key: Optional dedup key from :func:`agent_key`. When given,
                updates the internal agent index so a subsequent
                :meth:`find_agent` call with the same key returns this
                agent's spdxId instead of a caller minting a duplicate.
        """
        self.object_set.add(agent)
        if key:
            self._agent_index[key] = require_spdx_id(agent)

    def find_agent(self, key: AgentKey) -> str | None:
        """Return the spdxId of an existing Agent registered under *key* via
        :meth:`add_agent`, or ``None`` if not yet added."""
        return self._agent_index.get(key)

    def add_package(self, package: spdx3.software_Package) -> None:
        """Add a software package to the document.

        Args:
            package: The software_Package object
        """
        self.object_set.add(package)

    def add_file(self, file_obj: spdx3.software_File) -> None:
        """Add a software file to the document.

        Args:
            file_obj: The software_File object
        """
        self.object_set.add(file_obj)

    def find_license(self, kind: str, value: str) -> str | None:
        """Return the spdxId of an existing licence element of *kind*
        (``"expression"`` for a ``LicenseExpression``, ``"text-body"`` for a
        ``SimpleLicensingText``, ``"text-ref"`` for the ``LicenseExpression``
        wrapping one: see :func:`is_text_wrapper`) holding *value*, or
        ``None``.

        Args:
            kind: ``"expression"``, ``"text-body"`` or ``"text-ref"``.
            value: The expression, or the text stripped (a text is indexed
                by its stripped form, though stored as written). Either as
                read or with its display escapes
                (:func:`~pitloom.core.untrusted_text.escape_display_controls`):
                the index is by the value as read, so a licence is found
                before and after its element is escaped.
        """
        return self._license_index.get((kind, unescape_display_controls(value)))

    def add_license(
        self,
        license_element: (
            spdx3.simplelicensing_LicenseExpression
            | spdx3.simplelicensing_SimpleLicensingText
        ),
        *,
        key: tuple[str, str] | None = None,
    ) -> None:
        """Add a licence element and index it for :meth:`find_license`.

        Args:
            license_element: A ``LicenseExpression`` or ``SimpleLicensingText``.
            key: The ``(kind, value)`` to index it under; by default its own
                expression, or its text stripped. A fragment merge passes the
                canonical key (see
                :func:`pitloom.assemble.spdx3._license_elements.license_key`).
        """
        self.object_set.add(license_element)
        if key is not None:
            self._license_index.setdefault(key, require_spdx_id(license_element))
            return
        if isinstance(license_element, spdx3.simplelicensing_LicenseExpression):
            kind, value = (
                "text-ref" if is_text_wrapper(license_element) else "expression",
                license_element.simplelicensing_licenseExpression,
            )
        else:
            kind = "text-body"
            value = (license_element.simplelicensing_licenseText or "").strip()
        if value:
            self._license_index[(kind, unescape_display_controls(value))] = (
                require_spdx_id(license_element)
            )

    def add_relationship(self, relationship: spdx3.Relationship) -> None:
        """Add a relationship to the document.

        Args:
            relationship: The Relationship object
        """
        self.object_set.add(relationship)

    def add_annotation(self, annotation: spdx3.Annotation) -> None:
        """Add a provenance (or other) annotation to the document.

        Args:
            annotation: The Annotation object
        """
        self.object_set.add(annotation)

    def add_sbom(self, sbom: spdx3.software_Sbom) -> None:
        """Add an SBOM to the document.

        Args:
            sbom: The software_Sbom object
        """
        self.object_set.add(sbom)

    def add_document(self, document: spdx3.SpdxDocument) -> None:
        """Add an SPDX document to the graph.

        Args:
            document: The SpdxDocument object
        """
        self.object_set.add(document)

    def to_json(
        self,
        pretty: bool = False,
        describe_relationship: bool = False,
        *,
        credentials: CredentialPolicy = _ACCEPT_NONE,
    ) -> str:
        """Export to JSON-LD string, a ``WARNING:`` per URL-typed field
        value that holds a credential *credentials* does not accept, or
        refused for one in its ``refuse`` mode
        (:func:`pitloom.export._spdx3_credentials.check_graph_credentials`,
        run last, on the graph as written).

        Args:
            pretty: If True, indent output with 2 spaces for human readability,
                    with keys sorted alphabetically within each object.
                    If False (default), produce RFC 8785 (JCS) canonical output:
                    compact, no extra whitespace, keys lexicographically sorted --
                    suitable for machine consumption, hashing, and PEP 770
                    wheel embedding.
            describe_relationship: If True, add a ``description`` of the form
                ``<from name> <relationship type>: <to names>`` to every
                ``Relationship``.
            credentials: The credentials the output may hold and the mode;
                the default accepts none in the ``warn`` mode, so a caller
                that forgets to pass the run's policy warns, never fails a
                build the user did not ask to fail.

        Returns:
            str: JSON-LD representation

        Raises:
            pitloom.messages.CodedValueError: ``credentials-unsafe/refused``
                (the ``refuse`` mode), after one ``ERROR:`` line per refused
                value.
            pitloom.core.internal_error.InternalError: two elements share
                an ``spdxId`` (a construction
                bug).
        """
        out_f = io.BytesIO()
        serializer = spdx3.JSONLDSerializer()
        serializer.write(self.object_set, out_f)
        data = json.loads(out_f.getvalue())
        _write_decimals(data)
        graph = data.get("@graph", [data])
        escape_lone_surrogates_in_graph(graph)
        if "@graph" in data:
            data["@graph"] = deduplicate_creation_infos(data["@graph"])
            data["@graph"] = deduplicate_named_elements(data["@graph"])
            graph = data["@graph"]
            check_no_duplicate_spdx_ids(graph)
        # Before a description quotes a name; a lone element is written
        # without a graph, and masked and checked as well.
        stated = mask_graph_values(graph, Limits(self.own_masked, self.masked_texts))
        if "@graph" in data:
            if describe_relationship:
                annotate_relationships(graph)
            graph.sort(key=graph_sort_key)
        # Last, on the graph as written.
        check_graph_credentials(graph, credentials, stated=stated)
        if pretty:
            return canonical_json_indented(data)
        return rfc8785_text(data)
