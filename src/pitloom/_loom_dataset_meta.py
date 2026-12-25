# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What a loom dataset's own sources state about it: a licence declared on
the call, a local Croissant file named by ``croissant=``, and the dataset
card (``README.md`` frontmatter) of a directory dataset, in that order,
field by field. Written onto the dataset's package when the run ends,
through the same writer a model's datasets use.

The loom call's own values win: the package keeps the declared name and
types, ``data_preprocessing=`` beats a source's, and a ``license_declared=``
on any declaration of the dataset beats every Croissant file and card (of
two declared licences, the first declaration's). A Croissant URL is not
read: loom has no network switch.

See also: :mod:`pitloom._loom_dataset` (the package),
:mod:`pitloom.extract.dataset` (the readers) and
:mod:`pitloom.assemble.spdx3.dataset` (the writer).
"""

from __future__ import annotations

import dataclasses
import logging
import os
from pathlib import Path

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom._loom_caller import cwd_relative_label
from pitloom.assemble.spdx3._display_text import DATASET, escaped_properties
from pitloom.assemble.spdx3.dataset import (
    add_dataset_creator_agent,
    add_dataset_license,
    set_dataset_fields,
    written_provenance,
)
from pitloom.core import invocation
from pitloom.core.claim import ORIGINATOR
from pitloom.core.dataset_metadata import (
    FOLLOWER_FIELDS,
    DatasetMetadata,
    provenance_key,
)
from pitloom.core.internal_error import reraise_internal
from pitloom.core.legacy_entry import NO_FIELD, LegacyForm, legacy_claim_entry
from pitloom.core.model_name_cap import (
    MODEL_NAME_CAP,
    cap_model_name,
)
from pitloom.core.provenance import ProvenanceConfig, provenance_segment
from pitloom.core.url_masking import URL_AS_PATH_RE
from pitloom.core.value_strength import LICENCE_NOASSERTION
from pitloom.enrich.readme import DATASET_CARD
from pitloom.export.spdx3_json import Spdx3JsonExporter, require_spdx_id
from pitloom.extract.dataset import read_croissant, read_dataset_card
from pitloom.extract.dataset.licence import dataset_licence
from pitloom.messages import emit
from pitloom.messages.config import Parameter, loom_sdk_invalid_value
from pitloom.messages.files import DIR_READ_LINE, FILE_UNREADABLE, warn_over_cap
from pitloom.messages.text import warn_text_unsafe

log = logging.getLogger("pitloom.loom")

__all__ = [
    "DatasetDoc",
    "DatasetSources",
    "escape_display_text",
    "merge_metadata",
    "read_sources",
    "write_metadata",
]

#: Fields the loom call itself sets: never taken from a source.
_DECLARED_FIELDS = frozenset({"name", "dataset_types", "provenance"})
#: Fields taken only with the one they follow.
_FOLLOWERS = frozenset(FOLLOWER_FIELDS.values())

#: A URL of any scheme, also as a ``Path`` writes it (not a Windows drive).
_URL_RE = URL_AS_PATH_RE


@dataclasses.dataclass(frozen=True)
class DatasetDoc:
    """The document a loom dataset's metadata is written into."""

    exporter: Spdx3JsonExporter
    creation_info: spdx3.CreationInfo
    doc_uuid: str
    provenance_config: ProvenanceConfig


@dataclasses.dataclass
class DatasetSources:
    """What the declarations of one loom dataset state, each list in
    declaration order: what the caller declared (*declared*) and what the
    files read state (*read*). A merge takes every declared one first."""

    declared: list[DatasetMetadata] = dataclasses.field(default_factory=list)
    read: list[DatasetMetadata] = dataclasses.field(default_factory=list)

    def extend(self, later: DatasetSources) -> None:
        """Add what a *later* declaration of the dataset states, after
        what this one holds."""
        self.declared += later.declared
        self.read += later.read

    def merged(self, name: str) -> DatasetMetadata | None:
        """The merged metadata (:func:`merge_metadata`) named *name*."""
        return merge_metadata(name, [*self.declared, *self.read])


def _declared_licence(value: str | None) -> str | None:
    """The licence the caller's ``license_declared=`` *value* (checked at
    the call) states: their own ``NOASSERTION`` (any case) as given; a
    placeholder (blank, ``unknown``, a bare ``other``) none, as from any
    source."""
    if value is None:
        return None
    if value.strip().upper() == LICENCE_NOASSERTION:
        return value.strip()
    licence = dataset_licence(value, source="license_declared")
    return None if licence is None else licence.text


def _is_stdlib_file(path: str) -> bool:
    """Whether *path* is a file of the standard library, not of a package
    installed below it (``site-packages``, ``dist-packages``). An
    interpreter whose ``os`` has no file shows none."""
    library = getattr(os, "__file__", None)
    if library is None:
        return False
    root, file = Path(library).resolve().parent, Path(path).resolve()
    return invocation.under(file, root) and not (
        {"site-packages", "dist-packages"} & set(file.parts[len(root.parts) :])
    )


def _script_text() -> str:
    """The start of a declared licence's entry when the loom caller was not
    found, printed as every licence entry is: the script that called
    Pitloom, told from the package's own files by its folder, so a script
    named as a loom module (``loom.py``) is found; no function is named.
    Empty, no entry, when only the interpreter's or the standard library's
    own code called (the import system, a thread's runner), or the
    interpreter hides its frames."""
    path = invocation.find_caller_file()
    if path is None or path.startswith("<frozen ") or _is_stdlib_file(path):
        return ""
    claim = invocation.caller_claim("license", asserter=ORIGINATOR)
    return legacy_claim_entry(claim, LegacyForm(field=NO_FIELD))


def read_sources(
    name: str,
    *,
    croissant: str | os.PathLike[str] | None,
    license_declared: str | None,
    caller_info: str,
) -> DatasetSources:
    """What the sources of the loom dataset *name* state, unmerged. Each
    file is opened as given; its provenance names it from the current
    directory (:func:`~pitloom._loom_caller.cwd_relative_label`).
    *caller_info* starts the entry of *license_declared*
    (:func:`~pitloom._loom_claims.licence_caller_text`); empty, the entry
    names the calling script alone (:func:`_script_text`).

    Raises:
        ValueError: *croissant* is a URL (``option-invalid``), or cannot be
            read as Croissant.
    """
    sources = DatasetSources()
    licence = _declared_licence(license_declared)
    if licence is not None:
        provenance = {}
        started = caller_info or _script_text()
        if started:
            entry = provenance_segment(started, "Field", "license_declared")
            provenance["license"] = entry
        sources.declared.append(
            DatasetMetadata(name, license=licence, provenance=provenance)
        )
    if croissant is not None:
        location = os.fspath(croissant)
        if _URL_RE.match(location):
            raise loom_sdk_invalid_value(
                Parameter("croissant"), "local-file", got=location
            )
        label = cwd_relative_label(location)
        sources.read.append(read_croissant(location, label=label))
    if os.path.isdir(name):
        card = _optional_card(name)
        if card is not None:
            sources.read.append(card)
    return sources


def _optional_card(name: str) -> DatasetMetadata | None:
    """What the card of the directory dataset *name* states. The caller did
    not name the card: any failure to read it skips it, with one
    ``WARNING:``, and never fails the declaration. The reader says each
    problem with the card itself; what reaches here names no file of it,
    said as ``file-unreadable``'s directory line. A current directory gone
    leaves the card its bare name as label, and it is still read."""
    label = cwd_relative_label(name)
    try:
        return read_dataset_card(Path(name), label=label)
    # pylint: disable-next=broad-exception-caught
    except Exception as exc:
        reraise_internal(exc)
        emit(
            log,
            FILE_UNREADABLE,
            logging.WARNING,
            line=DIR_READ_LINE,
            dir=name,
            use=DATASET_CARD.use,
            failure=exc,
        )
        return None


def _states(value: object) -> bool:
    """Whether a field's *value* states something. A reader leaves a field
    it did not read at its default (``None``, ``[]``), so an empty value
    is not told from an absent one: neither states anything."""
    return value is not None and value != [] and value != ""


def merge_metadata(name: str, sources: list[DatasetMetadata]) -> DatasetMetadata | None:
    """One :class:`DatasetMetadata` named *name*: each field from the first
    of *sources* stating it, with that source's provenance; ``None`` when
    none states any field."""
    merged = DatasetMetadata(name)
    stated = False
    for field in dataclasses.fields(DatasetMetadata):
        if field.name in _DECLARED_FIELDS or field.name in _FOLLOWERS:
            continue
        for source in sources:
            value = getattr(source, field.name)
            if _states(value):
                setattr(merged, field.name, value)
                follower = FOLLOWER_FIELDS.get(field.name)
                if follower:
                    setattr(merged, follower, getattr(source, follower))
                key = provenance_key(field.name)
                if key in source.provenance:
                    merged.provenance[key] = source.provenance[key]
                stated = True
                break
    return merged if stated else None


def write_metadata(
    package: spdx3.dataset_DatasetPackage,
    meta: DatasetMetadata,
    doc: DatasetDoc,
    *,
    preprocessing_declared: bool = False,
) -> tuple[dict[str, str], list[tuple[str, spdx3.Element]]]:
    """Write *meta* onto *package* (its fields, a ``publishedBy`` creator,
    a declared licence); return the provenance of what was written, for the
    package's one provenance record, and the elements holding the sources'
    text, labelled for :func:`escape_display_text`. With
    *preprocessing_declared* (``data_preprocessing=`` given on the call,
    even ``[]``), *package*'s own is kept. The creator's name is cut as a
    model's is (:func:`~pitloom.core.model_name_cap.cap_model_name`). Keywords
    are not written: an SPDX 3.0.1 dataset has no such property."""
    meta = dataclasses.replace(meta, provenance=written_provenance(meta))
    meta.name = str(package.name)
    if preprocessing_declared:
        meta.data_preprocessing = []
        meta.provenance.pop("data_preprocessing", None)
    set_dataset_fields(package, meta)
    elements: list[tuple[str, spdx3.Element]] = [(DATASET, package)]
    context = (doc.creation_info, "loom", doc.doc_uuid)
    given = str(meta.creator or "").strip()  # a blank creator names no one
    if given:
        creator = cap_model_name(given)
        if creator != given:
            # The name cap, naming the dataset whose creator name it cut.
            cap = dataclasses.replace(MODEL_NAME_CAP, subject="DATASET")
            warn_over_cap(log, cap, meta.name, "dataset creator name cut")
        elements += add_dataset_creator_agent(
            require_spdx_id(package), creator, *context, doc.exporter
        )
    elements += add_dataset_license(
        package, meta, context, doc.exporter, doc.provenance_config
    )
    return meta.provenance, elements


def escape_display_text(name: str, elements: list[tuple[str, spdx3.Element]]) -> None:
    """Escape the invisible and bidi controls in the display text of
    *elements*, written for the dataset *name*, and say once which
    properties had one (``text-unsafe``); quiet when none had."""
    changed = escaped_properties(elements)
    if changed:
        warn_text_unsafe(log, changed, dataset=name)
