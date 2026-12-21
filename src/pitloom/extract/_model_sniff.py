# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""A model candidate's format, from its header: the one sniff of every
surface, which says how the format was decided
(:class:`~pitloom.core.model_format_recognition.FormatRecognition`).

See also: :mod:`pitloom.extract.scanner` (the read rule) and
:mod:`pitloom.extract.ai_model.format_recognition` (the recogniser).
"""

from __future__ import annotations

import os

from pitloom.core.ai_metadata import AiModelFormat
from pitloom.core.model_format_recognition import FormatRecognition
from pitloom.extract.ai_model import (
    NotAModel,
    contradicted_format,
    not_a_model_reason,
    refusal_reason,
)
from pitloom.extract.ai_model.format_recognition import recognise_model_format
from pitloom.extract.scan_candidates import ModelCandidate

__all__ = ["sniff_model_format", "sniff_recognition"]


def sniff_recognition(candidate: ModelCandidate) -> FormatRecognition:
    """The candidate's format from its header, and how it was decided.

    Raises:
        NotAModel: The header does not confirm a model format.
        OSError: The header cannot be read.
    """
    header = candidate.sniff()
    name = candidate.distribution_path
    found = recognise_model_format(header, name, sibling=candidate.beside.sibling)
    if found is not None:
        return found
    path = candidate.read_path
    message = refusal_reason(
        header, name, is_file=path is not None and os.path.isfile(path)
    )
    raise NotAModel(
        contradicted_format(header, name), not_a_model_reason(header, name), message
    )


def sniff_model_format(candidate: ModelCandidate) -> AiModelFormat:
    """The candidate's format from its header (:func:`sniff_recognition`)."""
    return sniff_recognition(candidate).model_format
