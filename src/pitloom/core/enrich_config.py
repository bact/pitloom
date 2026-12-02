# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Configuration dataclass for AI-model metadata enrichment."""

from __future__ import annotations

import os
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Union

from pitloom.core.bool_arguments import check_bool_fields
from pitloom.core.provenance_scan_options import ProvenanceScanOptions
from pitloom.messages.config import Parameter, invalid_type, invalid_value

#: A ``provenance_report`` argument, normalised: each report's path.
ReportPaths = tuple[Union[str, "os.PathLike[str]"], ...]
#: A ``provenance_report`` argument as a library caller gives it: a path,
#: or a list or tuple of paths.
ReportArgument = Union[
    str, "os.PathLike[str]", Sequence[Union[str, "os.PathLike[str]"]], None
]


@dataclass(frozen=True)
class EnrichConfig:
    """Configuration settings for ``[tool.pitloom] enrich``.

    Attributes:
        local: Whether to run local, no-network enrichment (README/model-card
            YAML frontmatter). Off by default -- enrichment is still
            immature (single source, frontmatter-only); opt in explicitly
            until more sources land.
        provenance_reports: Model Provenance Kit reports to read
            (``--provenance-report``, the ``provenance_report`` argument,
            ``[tool.pitloom] provenance-report``), as given: a relative one
            resolves against the project directory for a project, else the
            current directory (:mod:`pitloom.enrich.provenance_kit`). Each
            is read whenever it is given, whatever *local* says: naming a
            report is the opt-in.
        provenance_scan: Run the Model Provenance Kit on each local AI model
            folder (``--provenance-scan``), whatever *local* says; ``None``
            runs it not. Never from ``[tool.pitloom]``
            (:mod:`pitloom.core.provenance_scan_options`).
        offline: The run's resolved offline mode (``--offline``, else the
            config's ``offline``): a scan then passes the kit no Hugging
            Face model id, and tells it to fetch nothing.

    New sources (``openssf_scorecard``, ``huggingface``, ``pypi``, ...) each
    get their own field here when they're actually built -- not
    pre-declared ahead of the enricher that would use them.
    """

    local: bool = False
    provenance_reports: tuple[str | os.PathLike[str], ...] = ()
    provenance_scan: ProvenanceScanOptions | None = None
    offline: bool = False

    def __post_init__(self) -> None:
        """Refuse a ``bool`` field given another type.

        Raises:
            pitloom.messages.CodedTypeError: ``option-invalid``.
        """
        check_bool_fields(self)


def provenance_report_argument(value: object) -> ReportPaths | None:
    """The library argument ``provenance_report`` (a path, or a list or
    tuple of paths) as a tuple of paths; ``None`` when not given.

    Raises:
        pitloom.messages.CodedTypeError: It is of another type
            (``option-invalid``).
        pitloom.messages.CodedValueError: A path is empty, which
            :class:`pathlib.Path` would read as the current directory
            (``option-invalid``).
    """
    if value is None:
        return None
    where = Parameter("provenance_report")
    items = [value] if isinstance(value, (str, os.PathLike)) else value
    if not isinstance(items, (list, tuple)) or not all(
        isinstance(item, (str, os.PathLike)) for item in items
    ):
        raise invalid_type(where, "list-of-paths", value)
    for item in items:
        if not os.fspath(item):
            raise invalid_value(where, "non-empty", got=item)
    return tuple(items)
