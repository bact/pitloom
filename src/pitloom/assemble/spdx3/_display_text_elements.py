# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The display escape of every element of one document: the one rule a
build's own document and a fragment being merged both go through.

A model's elements are escaped as they are built, with one warning per
model (:func:`pitloom.assemble.spdx3._ai_package.finish_display_text`).
Everything else of the types below (an author read from ``pyproject.toml``,
a licence text, a relationship) is escaped here: at the end of a build
(:func:`escape_built_display_text`) and in each fragment before it is
folded (:func:`escape_fragment_display_text`). A fragment merge then
compares escaped text with escaped text, exactly, in whatever order the
fragments come: a fragment restating a base element, raw or escaped,
agrees with it, and no fold puts a raw control back.

Of a ``software_Package`` only the version, and the PURL that holds it,
is escaped; of an element of any other type (a ``software_File``, whose
name is a path as on disk, an ``Annotation``, a licence of the
expandedLicensing profile) only the creation information, which every
element's is.

See also: :mod:`pitloom.assemble.spdx3._display_text` (the escape of one
element) and :mod:`pitloom.assemble.spdx3._fragments_read` (a fragment a
merge takes).
"""

from __future__ import annotations

import logging
from collections.abc import Iterable
from typing import cast

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._display_text import (
    escape_element_display_text,
    escape_held_display_text,
    escape_package_version,
)
from pitloom.assemble.spdx3._license_elements import LICENSE_TYPES
from pitloom.export.spdx3_json import Spdx3JsonExporter
from pitloom.messages.text import warn_text_unsafe

log = logging.getLogger(__name__)

#: The types whose display text is escaped, in a build's document and in a
#: fragment alike.
ESCAPED_TYPES: tuple[type, ...] = (
    spdx3.ai_AIPackage,
    spdx3.dataset_DatasetPackage,
    spdx3.Agent,
    spdx3.Tool,
    spdx3.Relationship,
    *LICENSE_TYPES,
)


def _element_id(element: spdx3.SHACLObject) -> str:
    return str(getattr(element, "_id", None) or "")


def _escape(objects: Iterable[spdx3.SHACLObject], file: str | None) -> None:
    """Escape each of *objects* that is of :data:`ESCAPED_TYPES`, and the
    creation information of every element, in id order, and say which
    properties of each held a control (``text-unsafe``): of the fragment
    *file*, or of the build's own document (``None``)."""
    where = {} if file is None else {"file": file}
    for element in sorted(objects, key=_element_id):
        changed = escape_held_display_text(element)
        if isinstance(element, ESCAPED_TYPES):
            changed += escape_element_display_text(cast(spdx3.Element, element))
        elif isinstance(element, spdx3.software_Package):
            changed += escape_package_version(element)
        if changed:
            warn_text_unsafe(log, changed, spdx_id=_element_id(element), **where)


def escape_built_display_text(exporter: Spdx3JsonExporter) -> Spdx3JsonExporter:
    """Escape the invisible and bidi controls in the display text of every
    element of :data:`ESCAPED_TYPES` a build put in *exporter*, and in the
    creation information of every element, in place, and say which
    properties of each held one (``text-unsafe``, by ``spdxId``). A
    model's elements, escaped and said as they were built, have none left.
    The ``spdxId`` is never touched. Returns *exporter*."""
    _escape(exporter.object_set.objects, None)
    return exporter


def escape_fragment_display_text(
    objects: Iterable[spdx3.SHACLObject], fragment_file: str
) -> None:
    """The same for *objects*, the elements of the fragment a line names
    *fragment_file*, before the fragment is folded."""
    _escape(objects, fragment_file)
