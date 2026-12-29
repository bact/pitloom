# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Croissant JSON-LD dataset metadata extractor.

Parses metadata from Croissant-formatted JSON-LD documents (local files or
URLs) and returns a :class:`~pitloom.core.dataset_metadata.DatasetMetadata`.

Croissant is a JSON-LD extension of ``schema.org/Dataset`` adopted by
Hugging Face, Kaggle, and OpenML.
See: https://docs.mlcommons.org/croissant/docs/croissant-spec-1.1.html
See: https://docs.mlcommons.org/croissant/docs/croissant-rai-spec.html

This module is stdlib-only -- no third-party packages are required.
To work with Croissant RDF as Python dataclass,
we can use https://github.com/mlcommons/croissant/tree/main/python/mlcroissant

Key alias tables live in :mod:`pitloom.extract.dataset.croissant_key`.
Generic I/O and string utilities live in :mod:`pitloom.extract._extract_utils`.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, NamedTuple

from pitloom.core.dataset_metadata import (
    DATASET_CREATOR_KEY,
    DATASET_TYPE_KEY,
    DatasetMetadata,
)
from pitloom.core.internal_error import InternalError
from pitloom.core.quote_source import quote_source
from pitloom.core.source_path import single_file_source
from pitloom.core.untrusted_text import escape_lone_surrogates_in
from pitloom.extract._extract_utils import fetch_json, first_key, get_first
from pitloom.extract.dataset._claims import (
    ValuePath,
    dataset_claim,
    record_dataset_claim,
    record_dataset_word,
)
from pitloom.extract.dataset.croissant_key import (
    CREATOR_KEYS,
    DATA_TYPE_KEYS,
    DESCRIPTION_KEYS,
    KEYWORDS_KEYS,
    LICENSE_KEYS,
    NAME_KEYS,
    RAI_BIASES_KEYS,
    RAI_COLLECTION_KEYS,
    RAI_PREPROCESSING_KEYS,
    RAI_SENSITIVITY_KEYS,
    SCHEMA_TYPE_TO_DATASET_TYPE,
    URL_KEYS,
    VERSION_KEYS,
)
from pitloom.extract.dataset.licence import (
    CROISSANT_FILE,
    LICENSE_FIELD,
    apply_dataset_licence,
    dataset_licence,
)
from pitloom.extract.dataset.values import (
    stated_items,
    stated_name_at,
    stated_text,
    stated_texts,
    stated_texts_split,
    stated_url,
    stated_version,
    text_of,
)
from pitloom.messages import CodedValueError
from pitloom.messages.datasets import (
    DATASET_NAME_MISSING,
    NAME_ABSENT_LINE,
    NAME_NOT_TEXT_LINE,
)
from pitloom.messages.files import Cap
from pitloom.messages.text import warn_lone_surrogates

log = logging.getLogger(__name__)

#: The most seconds the body of a document given by URL may take in all.
_FETCH_TOTAL_SECONDS = 120.0

#: Most levels of arrays and objects a Croissant file may nest: real files
#: nest about ten. Checked before parsing, so a file is read or refused the
#: same on every Python version.
CROISSANT_MAX_NESTING = 64

CROISSANT_NESTING_CAP = Cap(CROISSANT_MAX_NESTING, "level", "Croissant-nesting")


def _sensitivity(value: Any, source: str = "Croissant") -> tuple[str | None, bool]:
    """A RAI sensitivity value (text, a boolean, ``0`` or ``1``) as
    ``"yes"``, ``"no"``, or ``"noAssertion"`` (other text), and whether
    *value* writes that word itself (in any case).

    The word is ``None`` when *value* is ``None`` or blank, and, with one
    ``WARNING:``, when it is of another type.
    """
    if isinstance(value, bool) or (isinstance(value, int) and value in (0, 1)):
        value = str(value)
    s = stated_text(value, source, "rai:personalSensitiveInformation")
    if s is None:
        return None, False
    s = s.lower()
    if s in ("yes", "no"):
        return s, True
    if s in ("true", "1"):
        return "yes", False
    if s in ("false", "0"):
        return "no", False
    return "noAssertion", False


class _At(NamedTuple):
    """The place of a node of the document: its *key* (or place in a list)
    in the node *above* it; the top has no place."""

    above: _At | None
    key: str | int

    def path(self) -> ValuePath:
        """The keys from the top to here."""
        keys: list[str | int] = []
        at: _At | None = self
        while at is not None:
            keys.append(at.key)
            at = at.above
        return tuple(reversed(keys))


def _data_type_values(obj: Any) -> list[tuple[Any, _At]]:
    """Every ``dataType`` value in *obj* and its place, in document order,
    a list's items one by one. Walked with an explicit stack, so no nesting
    depth the JSON parser accepts can exhaust Python's recursion limit."""
    found: list[tuple[Any, _At]] = []
    stack: list[tuple[Any, _At | None]] = [(obj, None)]
    while stack:
        node, at = stack.pop()
        children: list[tuple[Any, _At | None]] = []
        if isinstance(node, dict):
            for key, val in node.items():
                here = _At(at, key)
                if key not in DATA_TYPE_KEYS:
                    children.append((val, here))
                elif isinstance(val, list):
                    found += ((item, _At(here, n)) for n, item in enumerate(val))
                else:
                    found.append((val, here))
        elif isinstance(node, list):
            children = [(item, _At(at, n)) for n, item in enumerate(node)]
        stack.extend(reversed(children))
    return found


def _dataset_types(
    data: dict[str, Any], source: str = "Croissant"
) -> dict[str, ValuePath]:
    """The ``dataset_types`` of *data*: each ``dataType`` text in it (an item
    of another shape left out, with one ``WARNING:`` for them all) mapped
    from its schema.org type to an SPDX ``dataset_DatasetType`` name
    (``"text"``, ``"image"``; ``"other"`` for a type not known), once each
    in the order first seen, with the first place that states it."""
    values = _data_type_values(data)
    texts = stated_items([value for value, _ in values], source, "dataType")
    found: dict[str, ValuePath] = {}
    for place, text in texts:
        mapped = SCHEMA_TYPE_TO_DATASET_TYPE.get(text, "other")
        if mapped not in found:
            found[mapped] = values[place][1].path()
    return found


class _Reader(NamedTuple):
    """A Croissant document (*data*) named *label*, whose fields are read
    with their claims, kept in *provenance*."""

    data: dict[str, Any]
    label: str
    provenance: dict[str, str]

    def at(self, keys: tuple[str, ...]) -> tuple[Any, str]:
        """The value of the first of *keys* (one name's spellings) the
        document has, and that key."""
        return get_first(self.data, *keys), first_key(self.data, *keys)

    def stated(self, field: str, value: Any, *path: str | int) -> None:
        """Record that the document states *field* at *path*, when *value*,
        as read, states something."""
        if value:
            record_dataset_claim(self.provenance, field, self.label, path)

    def text(self, field: str, keys: tuple[str, ...], said: str) -> str | None:
        """The text of *field* at *keys*; a warning names the field *said*."""
        value, key = self.at(keys)
        text = stated_text(value, self.label, said)
        self.stated(field, text, key)
        return text

    def texts(self, field: str, keys: tuple[str, ...], said: str) -> list[str]:
        """The texts of *field* at *keys*, a list or one text split at its
        commas; a warning names the field *said*."""
        value, key = self.at(keys)
        texts, split = stated_texts_split(value, self.label, said)
        if texts:
            record_dataset_claim(
                self.provenance, field, self.label, (key,), split=split
            )
        return texts


def _read_core_fields(doc: _Reader, meta: DatasetMetadata) -> None:
    """Set on *meta* the version, description, download URL, licence,
    keywords and creator *doc* states."""
    value, key = doc.at(VERSION_KEYS)
    meta.version = stated_version(value, doc.label, numbers=True)
    doc.stated("version", meta.version, key)

    meta.description = doc.text("description", DESCRIPTION_KEYS, "description")

    value, key = doc.at(URL_KEYS)
    meta.download_url = stated_url(value, doc.label, "url")
    doc.stated("download_url", meta.download_url, key)

    value, key = doc.at(LICENSE_KEYS)
    licence = dataset_licence(value, where=doc.label, lister=CROISSANT_FILE)
    apply_dataset_licence(
        meta, licence, lambda _: dataset_claim(LICENSE_FIELD, doc.label, [(key,)])
    )

    # No SBOM property holds the keywords, so they have no entry.
    meta.keywords = stated_texts(doc.at(KEYWORDS_KEYS)[0], doc.label, "keywords")

    value, key = doc.at(CREATOR_KEYS)
    meta.creator, where = stated_name_at(value, doc.label, "creator")
    doc.stated(DATASET_CREATOR_KEY, meta.creator, key, *where)


def _read_rai_fields(doc: _Reader, meta: DatasetMetadata) -> None:
    """Set on *meta* the RAI collection, preprocessing, bias and sensitivity
    fields *doc* states."""
    meta.data_collection_process = doc.text(
        "data_collection_process", RAI_COLLECTION_KEYS, "rai:dataCollection"
    )
    meta.data_preprocessing = doc.texts(
        "data_preprocessing", RAI_PREPROCESSING_KEYS, "rai:dataPreprocessingProtocol"
    )
    meta.known_bias = doc.texts("known_bias", RAI_BIASES_KEYS, "rai:dataBiases")

    value, key = doc.at(RAI_SENSITIVITY_KEYS)
    word, as_written = _sensitivity(value, doc.label)
    meta.has_sensitive_personal_information = word
    if word is not None:
        field = "has_sensitive_personal_information"
        if as_written:
            doc.stated(field, word, key)
        else:
            record_dataset_word(doc.provenance, field, doc.label, [(key,)])


def read_croissant(source: str | Path, *, label: str | None = None) -> DatasetMetadata:
    """Extract metadata from a Croissant JSON-LD document, named *label*
    in its provenance, as given. Without one a URL is named as given and a
    file by its POSIX path from the current directory, else (outside it)
    by its file name alone
    (:func:`~pitloom.core.source_path.single_file_source`): never by an
    absolute or OS-native path. A lone surrogate (a
    JSON ``\\ud800``) in its text is written as ``\\uXXXX``, with one
    ``WARNING:``.

    Raises:
        ValueError: *source* cannot be read, is not a Croissant document,
            nests over :data:`CROISSANT_MAX_NESTING` levels, or states no
            dataset name; the message names it and carries its
            ``pitloom_code`` (:func:`pitloom.messages.code_of`):
            ``file-unreadable``, ``over-cap``, ``json-malformed`` or
            ``dataset-name-missing``.
        pitloom.core.internal_error.InternalError: (a ``ValueError``)
            reading the document failed in a way no input is known to
            reach; it names the exception's type and *source*.
    """
    data = fetch_json(
        source,
        max_nesting=CROISSANT_NESTING_CAP,
        use="for the Croissant document",
        input_kind="Croissant document",
        total_seconds=_FETCH_TOTAL_SECONDS,
    )
    src_label = _default_label(source) if label is None else label
    try:
        return _metadata(data, source, src_label)
    except ValueError:
        raise
    # No input is known to reach this (60,000 fuzzed documents did not): a
    # bug, said as one, still the documented ValueError. Its text names the
    # type only: an exception's text may quote the document.
    except Exception as exc:
        raise InternalError(
            f"reading Croissant source {quote_source(source)} raised "
            f"{type(exc).__name__}"
        ) from exc


def _is_url(source: str | Path) -> bool:
    """Whether *source* is fetched as a URL, not opened as a file."""
    return isinstance(source, str) and source.startswith(("http://", "https://"))


def _default_label(source: str | Path) -> str:
    """How provenance names *source* when the caller gave no label."""
    return str(source) if _is_url(source) else single_file_source(source)


def _name(data: dict[str, Any], source: str | Path) -> str:
    """The document's ``name``.

    Raises:
        pitloom.messages.CodedValueError: It has none, or one that is not
            text (``dataset-name-missing``).
    """
    raw = get_first(data, *NAME_KEYS)
    name, holds_text = text_of(raw)
    if not holds_text:
        raise CodedValueError(
            DATASET_NAME_MISSING,
            line=NAME_NOT_TEXT_LINE,
            file=source,
            dataset_value_type=raw,
        )
    if name is None:
        raise CodedValueError(DATASET_NAME_MISSING, line=NAME_ABSENT_LINE, file=source)
    return name


def _metadata(
    data: dict[str, Any], source: str | Path, src_label: str
) -> DatasetMetadata:
    """The :class:`DatasetMetadata` the Croissant *data* read from *source*
    states."""
    meta = DatasetMetadata(name=_name(data, source))
    doc = _Reader(data, src_label, meta.provenance)
    doc.stated("name", meta.name, first_key(data, *NAME_KEYS))
    _read_core_fields(doc, meta)
    types = _dataset_types(data, src_label)
    if types:
        meta.dataset_types = list(types)
        record_dataset_word(
            meta.provenance, DATASET_TYPE_KEY, src_label, types.values()
        )
    _read_rai_fields(doc, meta)
    meta.croissant_url = str(source) if _is_url(source) else None
    if escape_lone_surrogates_in(meta)[1]:
        warn_lone_surrogates(log, file=src_label or str(source), once=True)
    return meta
