# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The one mapping from a dataset source's licence to
:attr:`~pitloom.core.dataset_metadata.DatasetMetadata.license` and its
provenance, for every dataset reader (Croissant, a local dataset card, a Hub
dataset card), so the weak-value list and the wording cannot drift.

- An SPDX expression or any other text is kept as read (stripped).
- Absent, blank, ``unknown``, ``NOASSERTION`` or ``N/A`` (any case): no
  licence; a placeholder is not a claim.
- ``other`` (any case): the source's ``license_name`` and ``license_link``,
  name first, as one text, each left out when it is a placeholder (a name
  of ``other`` too); none left: no licence. With only a link, the link. With
  a name that reads as an SPDX expression
  (:func:`~pitloom.extract._license_classify.classify_license`, the
  writer's own reading), the name alone is the text, unless the link reads
  as a different expression (a conflict). A link of the same licence is
  named in the provenance with the name; an unknown link or a path is
  ignored and left out of it (no provenance segment fits an ignored
  field), so the provenance names only the fields used. A name that does not read
  (``Modified MIT License``) stays with its link as ``name (link)``,
  whatever the link: the link is often the licence it derives from.
- A list of several: each text by the rules above, in order, once each
  (letter case ignored); an ``other`` among them states nothing of its own
  and is left out. Two or more kept are the first licence and
  :class:`~pitloom.core.dataset_metadata.FurtherLicences`.

See also: :mod:`pitloom.assemble.spdx3.dataset` (the writer) and
:func:`~pitloom.extract._license_classify.is_weak_licence` (the weak values).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final, NamedTuple

from pitloom.core.dataset_metadata import DatasetMetadata, FurtherLicences
from pitloom.core.internal_error import InternalError
from pitloom.core.licence_list import read_list
from pitloom.core.provenance import provenance_segment, provenance_source
from pitloom.extract._license_classify import classify_license, is_weak_licence
from pitloom.extract.dataset.values import (
    is_placeholder,
    stated_text,
    stated_texts,
)

__all__ = [
    "CROISSANT_FILE",
    "LOCAL_CARD",
    "HUB_CARD",
    "LICENSE_FIELD",
    "LICENSE_LINK_FIELD",
    "LICENSE_NAME_FIELD",
    "DatasetLicence",
    "Lister",
    "apply_dataset_licence",
    "dataset_licence",
    "stated_text",
]

#: The source fields a licence is read from (Croissant has only the first).
LICENSE_FIELD = "license"
LICENSE_NAME_FIELD = "license_name"
LICENSE_LINK_FIELD = "license_link"

#: The value that defers to :data:`LICENSE_NAME_FIELD` and
#: :data:`LICENSE_LINK_FIELD` (Hugging Face card convention).
_OTHER = "other"


class Lister(NamedTuple):
    """A source that may list several licences: its *name* in the comment
    on them (``The <name> lists several licences...``), and the *kind* of
    its list in :data:`pitloom.core.licence_list.LIST_READINGS`."""

    name: str
    kind: str


CROISSANT_FILE: Final = Lister("Croissant file", "croissant")
LOCAL_CARD: Final = Lister("dataset card", "huggingface-dataset-card")
HUB_CARD: Final = Lister("Hugging Face dataset card", "huggingface-dataset-card")


@dataclass(frozen=True)
class DatasetLicence:
    """A dataset licence as its source states it."""

    #: The licence text for ``DatasetMetadata.license``.
    text: str
    #: Its ``provenance["license"]`` entry.
    provenance: str
    #: The licences the source lists after :attr:`text`, if any.
    further: FurtherLicences | None = None


def _is_weak(text: str) -> bool:
    """Whether *text* is a placeholder, not a licence claim."""
    return is_weak_licence(text) or is_placeholder(text)


def apply_dataset_licence(
    meta: DatasetMetadata, licence: DatasetLicence | None
) -> None:
    """Set on *meta* the licence, further licences and provenance
    *licence* states; nothing when ``None``."""
    if licence is None:
        return
    meta.license = licence.text
    meta.further_licenses = licence.further
    meta.provenance[LICENSE_FIELD] = licence.provenance


def _expression_of(text: str) -> str | None:
    """The canonical SPDX expression *text* reads as, else ``None``."""
    found = classify_license(text, warn=False)
    return found.value if found and found.kind == "expression" else None


def _name_decides(name: str, link: str) -> list[str] | None:
    """The fields the licence is read from when *name* reads as an SPDX
    expression and *link* does not contradict it, else ``None``: both when
    the link reads as the same licence, the name alone otherwise."""
    from_name = _expression_of(name)
    if not from_name:
        return None
    from_link = _expression_of(link)
    if not from_link:
        return [LICENSE_NAME_FIELD]
    if from_name == from_link:
        return [LICENSE_NAME_FIELD, LICENSE_LINK_FIELD]
    return None


def _named_text(name: object, link: object, where: str) -> tuple[str, list[str]]:
    """The text of an ``other`` licence, its name then its link, and the
    fields it came from; ``("", [])`` when the source gives neither."""
    parts: list[tuple[str, str]] = []
    for field, value in ((LICENSE_NAME_FIELD, name), (LICENSE_LINK_FIELD, link)):
        text = stated_text(value, where, field)
        if text and not _is_weak(text) and text.lower() != _OTHER:
            parts.append((field, text))
    if len(parts) == 2:
        used = _name_decides(parts[0][1], parts[1][1])
        if used:
            return parts[0][1], used
        return f"{parts[0][1]} ({parts[1][1]})", [f for f, _ in parts]
    return (parts[0][1], [parts[0][0]]) if parts else ("", [])


def field_provenance(source: str, field: str) -> str:
    """``"Source: <source> | Field: <field>"``, *source* (a label read from
    the caller or a file) and *field* through
    :func:`~pitloom.core.provenance.sanitize_provenance_text`: the
    provenance of a dataset licence, for every dataset reader."""
    return provenance_segment(provenance_source(source), "Field", field)


def _listed_licences(
    value: list[object], where: str, by: Lister | None, provenance: str
) -> DatasetLicence | None:
    """The licences a list of several *value* states (see the module
    rules), as :mod:`pitloom.core.licence_list` reads the lists of *by*."""
    unique: dict[str, str] = {}
    for text in stated_texts(value, where, LICENSE_FIELD, split=False):
        if not _is_weak(text) and text.lower() != _OTHER:
            unique.setdefault(text.lower(), text)
    if len(unique) < 2:
        return next((DatasetLicence(t, provenance) for t in unique.values()), None)
    if by is None:
        raise InternalError(f"no lister for the licences of {where!r}")
    listed = read_list(by.kind, unique.values())
    if listed.joined is not None:
        return DatasetLicence(listed.joined, provenance)
    first, *others = listed.statements
    return DatasetLicence(first, provenance, FurtherLicences(tuple(others), by.name))


# pylint: disable-next=too-many-arguments
def dataset_licence(
    value: object,
    *,
    source: str,
    name: object = None,
    link: object = None,
    field_prefix: str = "",
    where: str | None = None,
    lister: Lister | None = None,
) -> DatasetLicence | None:
    """The licence a dataset source states in its ``license`` *value*, with
    ``license_name`` *name* and ``license_link`` *link* where the source has
    them; *source* names it in the provenance (``Source: <source> | Field:
    <field_prefix>license``), *where* (default *source*) in a warning,
    *lister* says how several are read and named, for a source that can
    list them. ``None`` when it states none (see the module rules).

    Raises:
        InternalError: a list of several licences, and no *lister*.
    """
    shown = source if where is None else where
    if isinstance(value, list) and len(value) > 1:
        return _listed_licences(
            value,
            shown,
            lister,
            field_provenance(source, f"{field_prefix}{LICENSE_FIELD}"),
        )
    text = stated_text(value, shown, LICENSE_FIELD)
    if text is None or _is_weak(text):
        return None
    fields = [LICENSE_FIELD]
    if text.lower() == _OTHER:
        text, named = _named_text(name, link, shown)
        if not text:
            return None
        fields += named
    return DatasetLicence(
        text, field_provenance(source, f"{field_prefix}{', '.join(fields)}")
    )
