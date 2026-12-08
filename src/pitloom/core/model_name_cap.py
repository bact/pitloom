# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The bound on the name shown for a model, and how a longer name is cut.

See also: :mod:`pitloom.core.ai_metadata` (whose
:meth:`~pitloom.core.ai_metadata.AiModelMetadata.resolve_name` applies it).
"""

from __future__ import annotations

import hashlib

from pitloom.messages.files import Cap

#: Most code points of the name shown for a model
#: (:meth:`pitloom.core.ai_metadata.AiModelMetadata.resolve_name`), which
#: also seeds its ``spdxId``: a name read from a file is untrusted and
#: unbounded. A longer name is cut by :func:`cap_model_name`. The bound
#: applies before the display escape, so the name shown can be longer: each
#: escaped code point adds five characters.
MAX_MODEL_NAME_CHARS = 1024

#: :data:`MAX_MODEL_NAME_CHARS` as a model warning names it.
MODEL_NAME_CAP = Cap(MAX_MODEL_NAME_CHARS, "character", "name")

#: What ends a name :func:`cap_model_name` cut, before its digest.
MODEL_NAME_CUT_MARK = "..."

#: Hex digits of the SHA-256 of the full name that end a cut name, after
#: ``~``: two long names sharing their first characters still differ.
MODEL_NAME_DIGEST_CHARS = 8

#: The ``Note`` added to the ``name`` provenance of a cut name.
MODEL_NAME_CUT_NOTE = f"cut to {MAX_MODEL_NAME_CHARS} characters"


def cap_model_name(name: str) -> str:
    """*name* as is when it has at most :data:`MAX_MODEL_NAME_CHARS` code
    points, else its start, :data:`MODEL_NAME_CUT_MARK`, ``~`` and the first
    :data:`MODEL_NAME_DIGEST_CHARS` hex digits of the SHA-256 of the whole
    *name* in UTF-8: that many code points in all, and different for two
    names that differ anywhere. Every identity built from a model's name
    (its document, its ``spdxId``, the registry key, an enrichment's
    target) sees the same cut name. The display escape comes after, so
    the name shown can be longer than :data:`MAX_MODEL_NAME_CHARS`."""
    if len(name) <= MAX_MODEL_NAME_CHARS:
        return name
    digest = hashlib.sha256(name.encode("utf-8", "surrogatepass")).hexdigest()
    tail = f"{MODEL_NAME_CUT_MARK}~{digest[:MODEL_NAME_DIGEST_CHARS]}"
    return name[: MAX_MODEL_NAME_CHARS - len(tail)] + tail
