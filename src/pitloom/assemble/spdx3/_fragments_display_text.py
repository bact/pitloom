# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The display text a fragment brings into a merged document.

A build writes the display text of the elements a model brings (its
package, base model, datasets, their agents, licences and relationships)
with its invisible and bidi controls escaped
(:mod:`pitloom.assemble.spdx3._display_text`). A fragment may state such an
element with that text raw (one the loom SDK wrote, or another tool), so
the same escape is run on each fragment before it is folded: every
comparison of the merge (a value, a licence text, an agent's structure) is
then of escaped text with escaped text, exactly, in whatever order the
fragments come, and no fold puts a raw control back.

Not escaped: an element of any other type (a ``software_Package``, a
``software_File``, whose name is a path as on disk, an ``Annotation``) and
the base document's own elements, which are the build's.

See also: :mod:`pitloom.assemble.spdx3._fragments_unify` (the caller).
"""

from __future__ import annotations

import logging
from collections.abc import Iterable
from typing import cast

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._display_text import escape_element_display_text
from pitloom.assemble.spdx3._license_elements import LICENSE_TYPES
from pitloom.messages.text import warn_text_unsafe

log = logging.getLogger(__name__)

#: The elements whose display text a merge escapes in a fragment: the types
#: a build escapes for a model
#: (:func:`pitloom.assemble.spdx3._ai_package.finish_display_text`).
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


def escape_fragment_display_text(
    objects: Iterable[spdx3.SHACLObject], fragment_file: str
) -> None:
    """Escape the invisible and bidi controls in the display text of each
    of *objects*, the elements of the fragment *fragment_file*, that is of
    :data:`ESCAPED_TYPES`, in place, and say which properties of each held
    one (``text-unsafe``, by fragment and ``spdxId``, in id order). The
    ``spdxId`` is never touched."""
    elements = sorted(
        (obj for obj in objects if isinstance(obj, ESCAPED_TYPES)), key=_element_id
    )
    for element in elements:
        changed = escape_element_display_text(cast(spdx3.Element, element))
        if changed:
            warn_text_unsafe(
                log, changed, file=fragment_file, spdx_id=_element_id(element)
            )
