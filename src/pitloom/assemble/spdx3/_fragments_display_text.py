# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The display text a fragment brings into a merged document.

A build writes the display text of a model's or a dataset's package with
its invisible and bidi controls escaped
(:mod:`pitloom.assemble.spdx3._display_text`) and says so once. A fragment
may state the same package with that text raw (one the loom SDK wrote, or
another tool): a merge compares the two as shown
(:data:`~pitloom.assemble.spdx3._fragments_props.shown_text`), so the
escaped value is kept, and whatever a fragment added is escaped here, once
the last fragment is folded, with one ``text-unsafe`` line per package.

See also: :mod:`pitloom.assemble.spdx3._fragments_unify` (the caller).
"""

from __future__ import annotations

import logging

from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3._display_text import escape_element_display_text
from pitloom.export.spdx3_json import Spdx3JsonExporter, require_spdx_id
from pitloom.messages.text import warn_text_unsafe

log = logging.getLogger(__name__)

#: The elements whose display text every build escapes: a merged document
#: holds none of them with a raw control.
_ESCAPED_TYPES = (spdx3.ai_AIPackage, spdx3.dataset_DatasetPackage)


def escape_merged_display_text(exporter: Spdx3JsonExporter) -> None:
    """Escape the invisible and bidi controls in the display text of every
    model and dataset package of *exporter*, in place, and say which
    properties of each held one (``text-unsafe``, by ``spdxId``, in id
    order). A package the base document built has none left, so only text
    a fragment brought is named; the ``spdxId`` is never touched."""
    packages = sorted(
        (
            obj
            for obj in exporter.object_set.objects
            if isinstance(obj, _ESCAPED_TYPES) and obj.spdxId
        ),
        key=require_spdx_id,
    )
    for package in packages:
        changed = escape_element_display_text(package)
        if changed:
            warn_text_unsafe(log, changed, spdx_id=require_spdx_id(package))
