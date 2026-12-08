# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Reader-side parameter count: warn on a rejection, record what a sum shows.

See also: :mod:`pitloom.core.model_parameters` (the bounded arithmetic).
"""

from __future__ import annotations

import logging
from collections.abc import Iterable, Sequence

from pitloom.core import claim as cm
from pitloom.core.ai_metadata import model_cap
from pitloom.core.legacy_entry import record_claim
from pitloom.core.model_parameters import (
    PARAMETER_COUNT_CAP,
    ParameterCountRejected,
    tensor_element_sum,
)
from pitloom.extract.ai_model._content_claims import tensor_sum_claim
from pitloom.messages import emit
from pitloom.messages.files import warn_over_cap
from pitloom.messages.model_fields import (
    PARAMETER_COUNT_INVALID,
    PARAMETER_COUNT_SKIPPED,
)

_log = logging.getLogger(__name__)


def warn_parameter_count(
    log: logging.Logger,
    exc: ParameterCountRejected,
    where: str,
    fmt: str | None = None,
) -> None:
    """The one ``WARNING:`` for a rejected parameter count. Over the cap
    (``over-cap``): with *fmt* it names the model (``FORMAT=<fmt>
    FILE=<where>``), without it *where* alone. Not a count
    (``parameter-count-invalid``): a tensor dimension's line is a reader's
    and names no model, *fmt* or not (the scanner names it when it relays
    the line); a stated count's names the model, so it needs *fmt*.

    Raises:
        ValueError: A stated count's rejection without *fmt*.
    """
    if exc.over_cap:
        cap = model_cap(PARAMETER_COUNT_CAP, fmt) if fmt else PARAMETER_COUNT_CAP
        warn_over_cap(log, cap, where, PARAMETER_COUNT_SKIPPED)
    elif exc.value is not None:
        emit(log, PARAMETER_COUNT_INVALID, logging.WARNING, value=exc.value)
    else:
        emit(log, PARAMETER_COUNT_INVALID, logging.WARNING, format=fmt, file=where)


def derived_parameter_count(
    shapes: Iterable[Sequence[object]],
    source: cm.SourceRef,
    provenance: dict[str, str],
    where: str,
    field: str | None = None,
) -> int | None:
    """The sum of the elements of *shapes*, with its provenance set; ``None``
    (and no provenance) when there is no element, or, with one
    :func:`warn_parameter_count` ``WARNING:`` (no *fmt*: the scanner names
    the model when relaying it), when a shape is rejected.

    Args:
        shapes: One shape per tensor; may be a generator.
        source: The file (its label as read) and, as its location, where
            the reader took the shapes from (a fixed literal).
        provenance: The reader's provenance map, set on a count.
        where: The model's path, for an over-cap warning.
        field: The ``Field`` text when it is not the source's location.
    """
    try:
        count = tensor_element_sum(shapes)
    except ParameterCountRejected as exc:
        warn_parameter_count(_log, exc, where)
        return None
    if count is not None:
        claim, form = tensor_sum_claim(source, field)
        record_claim(provenance, claim, form)
    return count
