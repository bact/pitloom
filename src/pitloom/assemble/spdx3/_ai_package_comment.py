# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The ``comment`` of a model's ``ai_AIPackage``: the facts SPDX 3.0.1 has
no property for, one line each (the file's format and its version: FG-39;
the tool that wrote it: FG-16).

See also: :mod:`pitloom.assemble.spdx3._ai_package` (the package) and
:func:`pitloom.core.model_parameters.with_parameter_count_note` (the
parameter-count line, always first).
"""

from __future__ import annotations

from pitloom.core.ai_metadata import (
    AiModelFormat,
    AiModelFormatInfo,
    AiModelMetadata,
)
from pitloom.core.model_name_cap import (
    cap_model_name,
)
from pitloom.core.model_parameters import with_parameter_count_note
from pitloom.core.unkept_params import mask_value

#: The line naming the model file's format (an
#: :class:`~pitloom.core.ai_metadata.AiModelFormat` value), and its version.
FORMAT_LINE = "Model file format: %s"
FORMAT_VERSION_LINE = "Model file format version: %s"
#: The line naming the tool that wrote the model file, as the file names it.
WRITING_TOOL_LINE = "Model file written by: %s"
#: The line listing the model's known biases, ``"; "``-joined.
KNOWN_BIASES_LINE = "Known biases: %s"


def _one_line(text: str | None) -> str:
    """*text* with its white-space runs one space, so it stays one line,
    capped as a model name is; ``""`` for none."""
    return cap_model_name(" ".join((text or "").split()))


def format_lines(info: AiModelFormatInfo) -> list[str]:
    """The :data:`FORMAT_LINE` of *info*'s format and the
    :data:`FORMAT_VERSION_LINE` of its version, each when known."""
    lines: list[str] = []
    if info.model_format != AiModelFormat.UNKNOWN:
        lines.append(FORMAT_LINE % info.model_format)
        version = _one_line(info.format_version)
        if version:
            lines.append(FORMAT_VERSION_LINE % version)
    return lines


def writing_tool_line(info: AiModelFormatInfo) -> str | None:
    """The :data:`WRITING_TOOL_LINE` of *info*'s writing tool and its
    version (one line, capped as a model name is: :func:`_one_line`), or
    ``None`` when the file names no tool."""
    # Each masked alone: one line of both would read the version as the value.
    tool, version = info.writing_tool or "", info.writing_tool_version or ""
    named = _one_line(f"{mask_value(tool)} {mask_value(version)}")
    return WRITING_TOOL_LINE % named if named else None


def package_comment(ai_model: AiModelMetadata, has_count: bool) -> str | None:
    """The comment of *ai_model*'s package before provenance appends its
    own: the parameter-count note when *has_count*, the file's format and
    its version, the writing tool, that its card does not say how several
    licences combine, then the known biases; ``None`` with none of them."""
    biases = ai_model.usage.known_biases
    licences, beside = ai_model.further_licenses, ai_model.beside_licences
    lines = [
        *format_lines(ai_model.format_info),
        writing_tool_line(ai_model.format_info),
        licences.comment if licences else None,
        beside.comment if beside else None,
        KNOWN_BIASES_LINE % "; ".join(biases) if biases else None,
    ]
    return with_parameter_count_note(
        "\n".join(line for line in lines if line) or None, has_count
    )
