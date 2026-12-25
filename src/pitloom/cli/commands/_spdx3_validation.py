# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Running ``spdx3-validate`` on documents, and telling a check that ran from
one that had other files than the SPDX ones.

The validator downloads the SPDX 3 context, schema and shapes on every run. A
sign-in or proxy page that comes in place of one (HTTP 200) leaves it with
nothing to check by, or with an error it words as the document's. So the steps
of ``spdx3_validate.validate`` are run here one by one, through the same
functions, with a look at what each file holds before it is used:

- the *context* gives a document's types as SPDX terms;
- the *schema* accepts an empty document and refuses one that has no context;
- the *shapes* describe ``SpdxDocument``, and every class they refer to.

No file is compared with a known copy, so a mirror's or a later edition's
passes, and a run where all is well downloads nothing twice.

See also: :mod:`pitloom.messages._sbom_validation_say` (what is said),
:mod:`pitloom.cli.commands.utils` (the caller).
"""

from __future__ import annotations

import json
import logging
import warnings
from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from typing import Any, Final

from pitloom.core.internal_error import reraise_internal
from pitloom.messages.fragments import ValidationFileReplacedError, was_not_downloaded

__all__ = ["CORE_NAMES", "Finding", "validate_documents"]

#: One finding: its source (a path, or
#: :data:`~pitloom.messages._sbom_validation_say.MERGED_SOURCE`), kind and text.
Finding = tuple[str, str, str]

#: What is used of ``spdx3_validate.core``.
CORE_NAMES: Final = (
    "Document",
    "check_graph",
    "find_version",
    "load_validation_data",
    "schema_validator",
)

_RDF_TYPE: Final = "http://www.w3.org/1999/02/22-rdf-syntax-ns#type"
#: The predicates of the shapes whose object is a class or a property.
_REFERENCES: Final = (
    "http://www.w3.org/2000/01/rdf-schema#subClassOf",
    "http://www.w3.org/ns/shacl#class",
    "http://www.w3.org/ns/shacl#path",
)
#: A class every SPDX 3 version has, in its namespace and in a document.
_KNOWN_CLASS: Final = "Core/SpdxDocument"
_KNOWN_TYPE: Final = "SpdxDocument"


class SpdxVersionsDifferError(Exception):
    """The documents to check are not all of one SPDX version."""


def _type_iris(graph: Any) -> set[str]:
    """Every class something in *graph* is of."""
    return {str(o) for _, p, o in graph if str(p) == _RDF_TYPE}


def _types_of(data: dict[str, Any]) -> set[str]:
    """The types the objects of the document *data* name by a term."""
    graph = data.get("@graph")
    objects = graph if isinstance(graph, list) else [data]
    types = (item.get("type") for item in objects if isinstance(item, dict))
    return {t for t in types if isinstance(t, str) and ":" not in t}


def _has_its_types(document: Any) -> bool:
    """Whether the context gave each type *document* names as a class of its
    SPDX version (``software_Package`` as ``.../terms/Software/Package``);
    ``False`` for a document that names none, which shows nothing."""
    base = document.version.rdf_base
    found = {
        iri.removeprefix(base).lower()
        for iri in _type_iris(document.graph)
        if iri.startswith(base)
    }
    types = {t.lower() for t in _types_of(document.data)}
    return bool(types) and all(
        (t.replace("_", "/", 1) if "_" in t else f"core/{t}") in found for t in types
    )


def _context_is_usable(core: Any, url: str) -> bool:
    """Whether the context at *url* gives a document of one element its
    class. A download that fails raises what the validator does."""
    probe = {"@context": url, "@graph": [{"type": _KNOWN_TYPE, "spdxId": "urn:x"}]}
    try:
        document = core.Document.from_text("context", json.dumps(probe))
    except Exception as exc:  # pylint: disable=broad-exception-caught
        reraise_internal(exc)
        if was_not_downloaded(exc):
            raise
        return False
    return _has_its_types(document)


def _known_context(core: Any, path: str) -> str | None:
    """The context the document at *path* names, when the validator knows it
    and so downloads it; ``None`` when it stops before that."""
    try:
        with open(path, encoding="utf-8-sig") as file:
            data = json.load(file)
    except (OSError, ValueError, RecursionError):
        return None
    context = data.get("@context") if isinstance(data, dict) else None
    known = isinstance(context, str) and core.find_version(context) is not None
    return context if known else None


def _load(core: Any, path: str) -> Any:
    """The document at *path*. When it does not load, or has not the types it
    names, the context alone is tried: a usable one leaves the fault with the
    document, which is loaded once more (the context may have been bad only the
    first time).

    Raises:
        ValidationFileReplacedError: The context is not the SPDX one.
        Exception: What the validator raises for a document it cannot load, or
            a download that failed."""
    try:
        document = core.Document.load(path)
    except Exception as exc:  # pylint: disable=broad-exception-caught
        reraise_internal(exc)
        if was_not_downloaded(exc):
            raise
        context = _known_context(core, path)
        if context is None:
            raise
        if not _context_is_usable(core, context):
            raise ValidationFileReplacedError from exc
    else:
        if _has_its_types(document):
            return document
        if not _context_is_usable(core, document.version.context_url):
            raise ValidationFileReplacedError
    return core.Document.load(path)


def _load_all(core: Any, paths: Iterable[str]) -> list[Any]:
    """The documents at *paths*.

    Raises:
        SpdxVersionsDifferError: They are not all of one SPDX version.
        Exception: As :func:`_load`."""
    documents: list[Any] = []
    for path in paths:
        document = _load(core, path)
        if documents and document.version != documents[0].version:
            raise SpdxVersionsDifferError(
                f"{path} has incompatible version {document.version.pretty}. "
                f"Other documents are {documents[0].version.pretty}"
            )
        documents.append(document)
    return documents


@contextmanager
def _libraries_quiet() -> Iterator[None]:
    """Keep what ``rdflib`` logs and the validator warns about a file that is
    not the SPDX one off stderr: the file is judged here."""
    logger, silent = logging.getLogger("rdflib"), logging.NullHandler()
    before = logger.propagate
    logger.addHandler(silent)
    logger.propagate = False
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", UserWarning)
            yield
    finally:
        logger.propagate = before
        logger.removeHandler(silent)


def _schema_is_usable(validator: Any, version: Any) -> bool:
    """Whether *validator* checks SPDX documents of *version*: it accepts an
    empty one, and refuses one without a context and an element without a
    type."""
    context = {"@context": version.context_url}
    accepted: dict[str, Any] = {**context, "@graph": []}
    refused: tuple[dict[str, Any], ...] = ({"@graph": []}, {**context, "@graph": [{}]})
    return validator.is_valid(accepted) and not any(map(validator.is_valid, refused))


def _shapes_are_usable(shapes: Any, version: Any) -> bool:
    """Whether *shapes* are those of *version*, and whole: they describe
    ``SpdxDocument``, and each class and property they refer to."""
    base = version.rdf_base
    described = {str(s) for s in shapes.subjects()}
    referred = {str(o) for _, p, o in shapes if str(p) in _REFERENCES}
    return base + _KNOWN_CLASS in described and all(
        iri in described for iri in referred if iri.startswith(base)
    )


def _rules(core: Any, version: Any) -> tuple[Any, Any]:
    """The schema validator and the shapes of *version*.

    Raises:
        ValidationFileReplacedError: One is not the SPDX file: no document has
            a part in how it reads.
        Exception: What the validator raises for a download that failed."""
    try:
        with _libraries_quiet():
            schema, shapes = core.load_validation_data(version)
            validator = core.schema_validator(schema)
            usable = _schema_is_usable(validator, version)
    except Exception as exc:  # pylint: disable=broad-exception-caught
        reraise_internal(exc)
        if was_not_downloaded(exc):
            raise
        raise ValidationFileReplacedError from exc
    if not (usable and _shapes_are_usable(shapes, version)):
        raise ValidationFileReplacedError
    return validator, shapes


def _schema_text(error: Any) -> str:
    """The text of a schema finding, as the validator words it."""
    said = error.message if isinstance(error.instance, str) else "Is not valid"
    return f"{error.json_path}: {said}"


def validate_documents(
    core: Any, paths: Iterable[str], *, check_merged: bool
) -> list[Finding]:
    """What ``spdx3_validate.validate`` finds in the documents at *paths*, by
    *core* (``spdx3_validate.core``): none when they are valid. With
    *check_merged*, several that have no finding are checked merged too.

    Raises:
        ValidationFileReplacedError: A file the check needs is not the SPDX
            one, so nothing was checked.
        Exception: What the validator raises: a download that failed
            (:func:`~pitloom.messages.fragments.was_not_downloaded`), or a
            document it cannot load."""
    documents = _load_all(core, paths)
    if not documents:
        return []
    version = documents[0].version
    validator, shapes = _rules(core, version)
    findings: list[Finding] = []
    for document in documents:
        findings += (
            (document.source, "schema", _schema_text(error))
            for error in validator.iter_errors(document.data)
        )
        findings += (
            (document.source, "shacl", text)
            for text in core.check_graph(document.graph, shapes, version, True)
        )
    if check_merged and len(documents) > 1 and not findings:
        merged = documents[0].graph
        for document in documents[1:]:
            merged += document.graph
        findings += (
            ("(merged)", "shacl", text)
            for text in core.check_graph(merged, shapes, version, False)
        )
    return findings
