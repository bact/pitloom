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

from pitloom.core.masked_cut import masked_start, masked_window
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

#: Most characters of a cut name kept before its mark and digest.
_KEPT_CHARS = (
    MAX_MODEL_NAME_CHARS - len(MODEL_NAME_CUT_MARK) - len("~") - MODEL_NAME_DIGEST_CHARS
)


def cap_model_name(name: str) -> str:
    """*name* as is when it has at most :data:`MAX_MODEL_NAME_CHARS` code
    points, else its start (:func:`~pitloom.core.masked_cut.masked_start`),
    :data:`MODEL_NAME_CUT_MARK`, ``~`` and the first
    :data:`MODEL_NAME_DIGEST_CHARS` hex digits of the SHA-256 of the whole
    *name* in UTF-8 (masked, when the cut would split a credential): at most
    that many code points in all, and different for two names that differ
    anywhere (but in what is masked). Every identity built from a model's
    name (its document, its ``spdxId``, the registry key, an enrichment's
    target) sees the same cut name. The display escape comes after, so the
    name shown can be longer than :data:`MAX_MODEL_NAME_CHARS`."""
    if len(name) <= MAX_MODEL_NAME_CHARS:
        return name
    start = masked_start(name, _KEPT_CHARS)
    whole = name
    if not name.startswith(start):
        whole = "".join(masked_window(name, _KEPT_CHARS))
    digest = hashlib.sha256(whole.encode("utf-8", "surrogatepass")).hexdigest()
    return f"{start}{MODEL_NAME_CUT_MARK}~{digest[:MODEL_NAME_DIGEST_CHARS]}"
