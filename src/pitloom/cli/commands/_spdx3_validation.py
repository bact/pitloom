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

import errno
import itertools
import json
import logging
import re
import traceback
import warnings
from collections.abc import Callable, Iterable, Iterator, Mapping
from contextlib import contextmanager
from functools import partial
from pathlib import Path
from types import MappingProxyType
from typing import Any, Final

from pitloom._log_text import loggable
from pitloom.core.internal_error import reraise_internal
from pitloom.messages.fragments import ValidationFileReplacedError, was_not_downloaded

__all__ = [
    "CORE_NAMES",
    "DocumentsNotLoadedError",
    "Finding",
    "validate_documents",
]

log = logging.getLogger(__name__)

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


#: The system errors that are the machine's, whatever is read.
_MACHINE_ERRNOS: Final = frozenset(
    {errno.EIO, errno.EMFILE, errno.ENFILE, errno.ENOMEM, errno.ENOSPC}
)
#: What a mistake in a program raises; ``rdflib`` and ``jsonschema`` raise them
#: too, on content they did not expect.
_MISTAKES: Final = (AttributeError, NameError, TypeError)
#: The ending :func:`_shape_texts` adds to a label: a number no other run in this
#: process has, then the document's, or ``merged``.
_ENDING: Final = "-loom-{}-{}"
_RUN_OF_ENDING: Final = re.compile(r"-loom-(?=([0-9]+)-)")
_RUNS: Final = itertools.count(1)
_OWN_PACKAGES: Final = ("pitloom", "spdx3_validate")


class DocumentsNotLoadedError(Exception):
    """The validator cannot load a document, or the documents are not all of
    one SPDX version: their own fault."""


def _first_cause(exc: BaseException) -> BaseException:
    """What *exc* was raised from first: the validator wraps some errors."""
    while exc.__cause__ is not None:
        exc = exc.__cause__
    return exc


def _is_machine_fault(exc: BaseException) -> bool:
    """Whether *exc* comes from want of memory, files or a working disk."""
    cause = _first_cause(exc)
    return isinstance(cause, MemoryError) or (
        isinstance(cause, OSError) and cause.errno in _MACHINE_ERRNOS
    )


def _is_own_fault(exc: BaseException) -> bool:
    """Whether *exc* is the machine's fault, or a mistake in Pitloom or the
    validator, by the place it was raised at: no file's content causes it."""
    cause = _first_cause(exc)
    if not isinstance(cause, _MISTAKES):
        return _is_machine_fault(exc)
    frames = [frame for frame, _ in traceback.walk_tb(cause.__traceback__)]
    module = str(frames[-1].f_globals.get("__name__")) if frames else ""
    return module.partition(".")[0] in _OWN_PACKAGES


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


def _is_read_by(document: Any) -> bool:
    """Whether the context gave *document* a class or property of its SPDX
    version, or it has nothing to give one to."""
    base = document.version.rdf_base
    named = _type_iris(document.graph) | {str(p) for p in document.graph.predicates()}
    has_content = document.data.get("@graph") or not {"@graph", "@context"}.issuperset(
        document.data
    )
    return not has_content or any(iri.startswith(base) for iri in named)


def _parsed(core: Any, path: str, raw: bytes) -> Any:
    """The document of the bytes *raw*, read from *path*.

    Raises:
        DocumentsNotLoadedError: It cannot be loaded, by the document's fault
            or the context's.
        Exception: What the validator raises for a download that failed, or
            the machine's fault (:func:`_is_machine_fault`)."""
    try:
        return core.Document.from_text(path, raw.decode("utf-8-sig"))
    except Exception as exc:  # pylint: disable=broad-exception-caught
        reraise_internal(exc)
        if was_not_downloaded(exc) or _is_machine_fault(exc):
            raise
        raise DocumentsNotLoadedError(str(exc) or type(exc).__name__) from exc


def _context_is_usable(core: Any, url: str) -> bool:
    """Whether the context at *url* gives a document of one element its
    class. A download that fails raises what :func:`_parsed` does."""
    probe = {"@context": url, "@graph": [{"type": _KNOWN_TYPE, "spdxId": "urn:x"}]}
    try:
        return _has_its_types(_parsed(core, "context", json.dumps(probe).encode()))
    except DocumentsNotLoadedError:
        return False


def _known_context(core: Any, raw: bytes) -> str | None:
    """The context the document *raw* names, when the validator knows it
    and so downloads it; ``None`` when it stops before that."""
    try:
        data = json.loads(raw.decode("utf-8-sig"))
    except (ValueError, RecursionError) as exc:
        reraise_internal(exc)
        return None
    context = data.get("@context") if isinstance(data, dict) else None
    known = isinstance(context, str) and core.find_version(context) is not None
    return context if known else None


def _load(core: Any, path: str, raw: bytes) -> Any:
    """The document of the bytes *raw*, read from *path*. When it does not load, or
    has not the types it names, the context alone is tried: a usable one leaves the
    fault with the document, which is loaded once more and looked at again, as the
    context may have been another one only the first time, or the second.

    Raises:
        ValidationFileReplacedError: The context is not the SPDX one.
        Exception: As :func:`_parsed`."""
    context = _known_context(core, raw)
    loads = False
    try:
        document = _parsed(core, path, raw)
        loads = True
        if _has_its_types(document):
            return document
    except DocumentsNotLoadedError:
        if context is None:
            raise
    if not _context_is_usable(core, str(context)):
        raise ValidationFileReplacedError
    try:
        document = _parsed(core, path, raw)
    except DocumentsNotLoadedError:
        # The same bytes loaded before: only the context can differ.
        if loads or not _context_is_usable(core, str(context)):
            raise ValidationFileReplacedError from None
        raise
    if not _is_read_by(document) and not _context_is_usable(core, str(context)):
        raise ValidationFileReplacedError
    return document


def _load_all(
    core: Any, paths: Iterable[str], contents: Mapping[str, bytes]
) -> list[Any]:
    """The documents at *paths*, of their bytes in *contents* where it has them.

    Raises:
        DocumentsNotLoadedError: One cannot be loaded, or they are not all of
            one SPDX version.
        Exception: As :func:`_load`."""
    documents: list[Any] = []
    for path in paths:
        raw = contents[path] if path in contents else Path(path).read_bytes()
        document = _load(core, path, raw)
        if documents and document.version != documents[0].version:
            raise DocumentsNotLoadedError(
                f"{loggable(path)} has incompatible version {document.version.pretty}. "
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


def _of_file(step: Callable[[], Any]) -> Any:
    """What *step* gives, which reads a file to check with.

    Raises:
        ValidationFileReplacedError: It cannot be read: not the SPDX file.
        Exception: As :func:`_rules`."""
    try:
        return step()
    except Exception as exc:  # pylint: disable=broad-exception-caught
        reraise_internal(exc)
        if was_not_downloaded(exc) or _is_own_fault(exc):
            raise
        log.debug("A file to validate with cannot be read", exc_info=True)
        raise ValidationFileReplacedError from exc


def _of_document(source: str, check: Callable[[], Iterable[str]]) -> list[str]:
    """What *check* finds in the document *source*.

    Raises:
        DocumentsNotLoadedError: It cannot be checked (nested too deeply).
        Exception: A fault that is not its own (:func:`_is_own_fault`)."""
    try:
        return list(check())
    except Exception as exc:  # pylint: disable=broad-exception-caught
        reraise_internal(exc)
        if _is_own_fault(exc):
            raise
        raise DocumentsNotLoadedError(f"{source}: {exc or type(exc).__name__}") from exc


def _rules(core: Any, version: Any) -> tuple[Any, Any]:
    """The schema validator and the shapes of *version*.

    Raises:
        ValidationFileReplacedError: One is not the SPDX file: no document has
            a part in how it reads.
        Exception: What the validator raises for a download that failed, or a
            fault that is no file's (:func:`_is_own_fault`)."""
    with _libraries_quiet():
        loaded = _of_file(lambda: core.load_validation_data(version))
        schema, shapes = loaded
        if not isinstance(schema, dict):
            raise ValidationFileReplacedError
        validator = _of_file(lambda: core.schema_validator(schema))
        usable = _of_file(lambda: _schema_is_usable(validator, version))
    if not (usable and _shapes_are_usable(shapes, version)):
        raise ValidationFileReplacedError
    return validator, shapes


def _texts_of(term: Any) -> Iterator[str]:
    """What a message may write of *term*: itself, and a literal's datatype and
    language."""
    yield term
    for name in ("datatype", "language"):
        if text := getattr(term, name, None):
            yield text


def _unused_run(documents: Iterable[Any]) -> int:
    """A number for :data:`_ENDING` that no text of *documents* has there, so
    that an added ending can be told from what a document states."""
    used = {
        found[1]
        for document in documents
        for triple in document.graph
        for term in triple
        for text in _texts_of(term)
        for found in _RUN_OF_ENDING.finditer(text)
    }
    return next(run for run in _RUNS if str(run) not in used)


def _relabel(graph: Any, label: Callable[[str], str]) -> None:
    """Give each blank node of *graph* the *label* of its own."""
    # pylint: disable-next=import-outside-toplevel
    from rdflib import BNode

    def own(term: Any) -> Any:
        return BNode(label(term)) if isinstance(term, BNode) else term

    # In place: a copy takes as much memory as the graph.
    held = [
        (s, p, o) for s, p, o in graph if isinstance(s, BNode) or isinstance(o, BNode)
    ]
    for s, p, o in held:
        graph.remove((s, p, o))
    for s, p, o in held:
        graph.add((own(s), p, own(o)))


def _shape_texts(
    core: Any, graph: Any, shapes: Any, version: Any, ending: str, alone: bool
) -> Iterator[str]:
    """What *shapes* find in *graph*, one document's (*alone*) or the merged one,
    with the labels it has.

    ``pyshacl`` keeps the text of a blank node by its label and the address of
    its graph, which Python gives to a later graph again. So *graph* is checked
    with *ending* added to each label: with labels that no other graph has, a
    message never describes a node of another document, or of one checked
    earlier in the process."""
    _relabel(graph, lambda label: label + ending)
    for text in core.check_graph(graph, shapes, version, alone):
        yield text.replace(ending, "")
    if alone:  # It may be merged with others.
        _relabel(graph, lambda label: label.removesuffix(ending))


def _schema_text(error: Any) -> str:
    """The text of a schema finding, as the validator words it."""
    said = error.message if isinstance(error.instance, str) else "Is not valid"
    return f"{error.json_path}: {said}"


def validate_documents(
    core: Any,
    paths: Iterable[str],
    *,
    check_merged: bool,
    contents: Mapping[str, bytes] = MappingProxyType({}),
) -> list[Finding]:
    """What ``spdx3_validate.validate`` finds in the documents at *paths*, by
    *core* (``spdx3_validate.core``): none when they are valid. With
    *check_merged*, several that have no finding are checked merged too. One in
    *contents*, its bytes by path, is not read again.

    Raises:
        ValidationFileReplacedError: A file the check needs is not the SPDX
            one, so nothing was checked.
        DocumentsNotLoadedError: As :func:`_load_all` and :func:`_of_document`.
        Exception: What the validator raises: a download that failed
            (:func:`~pitloom.messages.fragments.was_not_downloaded`); any other
            is a fault of the program, not of a document."""
    documents = _load_all(core, paths, contents)
    if not documents:
        return []
    version = documents[0].version
    validator, shapes = _rules(core, version)
    findings: list[Finding] = []

    def schema_texts(data: Any) -> Iterator[str]:
        return map(_schema_text, validator.iter_errors(data))

    def judge(source: str, kind: str, check: Callable[[], Iterable[str]]) -> None:
        findings.extend((source, kind, text) for text in _of_document(source, check))

    run = _unused_run(documents)
    for number, document in enumerate(documents):
        judge(document.source, "schema", partial(schema_texts, document.data))
        ending = _ENDING.format(run, number)
        check = partial(
            _shape_texts, core, document.graph, shapes, version, ending, True
        )
        judge(document.source, "shacl", check)
    if check_merged and len(documents) > 1 and not findings:
        # Joined on the labels as stated: documents that share one mean one node.
        merged = documents[0].graph
        for document in documents[1:]:
            merged += document.graph
        ending = _ENDING.format(run, "merged")
        check = partial(_shape_texts, core, merged, shapes, version, ending, False)
        judge("(merged)", "shacl", check)
    return findings
