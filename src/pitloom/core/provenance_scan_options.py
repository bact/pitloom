# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The ``--provenance-scan`` opt-in as one value: run Cisco's Model
Provenance Kit (``provenancekit``) on each local AI model folder
(:mod:`pitloom.enrich.provenance_kit._runner`).

The library takes ``provenance_scan=True``, or a
:class:`ProvenanceScanOptions` naming the command and the time limit
(``--provenance-kit-command``, ``--provenance-scan-timeout``). It is no
``[tool.pitloom]`` key, on purpose, as ``--trust-model-files`` is none: the
kit loads the model's weights and opens network connections, so the
scanned project's own configuration must never opt itself in, and the
Hatchling build hook (which reads only that configuration) never runs it.
:class:`~pitloom.core.config_cascade.ConfigOverrides` carries it to
:attr:`pitloom.core.config.PitloomConfig.provenance_scan`, which no
configuration file sets.

See also: :mod:`pitloom.core.enrich_config` (where the enricher reads it).
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Final, Union

from pitloom.messages.config import Parameter, invalid_type, invalid_value

__all__ = [
    "DEFAULT_SCAN_TIMEOUT_SECONDS",
    "MAX_SCAN_TIMEOUT_SECONDS",
    "ProvenanceScanOptions",
    "ScanArgument",
    "provenance_scan_argument",
    "validate_scan_timeout",
]

#: Seconds one run of the kit (one ``compare`` or ``scan``) may take when
#: the caller gives no limit: the kit loads whole weights below 20 GB.
DEFAULT_SCAN_TIMEOUT_SECONDS: Final = 600
#: The longest limit taken (7 days, as ``--build-timeout``). There is no
#: "0 = unlimited": an unbounded run is the hang the limit exists to stop.
MAX_SCAN_TIMEOUT_SECONDS: Final = 604_800


def validate_scan_timeout(value: object, where: str) -> int:
    """*value*, a time limit in whole seconds given as *where*, checked.

    Raises:
        pitloom.messages.CodedTypeError: *value* is no ``int`` (a ``bool``
            is none): ``option-invalid``.
        pitloom.messages.CodedValueError: It is outside
            1..:data:`MAX_SCAN_TIMEOUT_SECONDS` (``option-invalid``).
    """
    if isinstance(value, bool) or not isinstance(value, int):
        raise invalid_type(Parameter(where), "integer", value)
    if not 1 <= value <= MAX_SCAN_TIMEOUT_SECONDS:
        raise invalid_value(Parameter(where), "scan-timeout", got=value)
    return value


@dataclass(frozen=True)
class ProvenanceScanOptions:
    """Run the Model Provenance Kit on each local AI model folder.

    Attributes:
        command: The kit's executable (``--provenance-kit-command``): an
            existing file, run without a shell; ``None`` finds
            ``provenancekit`` on ``PATH``.
        timeout: Whole seconds one run may take
            (``--provenance-scan-timeout``); ``None`` is
            :data:`DEFAULT_SCAN_TIMEOUT_SECONDS`.

    Raises:
        pitloom.messages.CodedTypeError: *command* is no ``str`` or
            ``os.PathLike``, or *timeout* no ``int`` (``option-invalid``).
        pitloom.messages.CodedValueError: *command* is empty (which
            :class:`pathlib.Path` would read as the current directory), or
            *timeout* is out of range (``option-invalid``).
    """

    command: str | os.PathLike[str] | None = None
    timeout: int | None = None

    def __post_init__(self) -> None:
        if self.command is not None:
            where = Parameter("ProvenanceScanOptions.command")
            if not isinstance(self.command, (str, os.PathLike)):
                raise invalid_type(where, "path", self.command)
            if not os.fspath(self.command):
                raise invalid_value(where, "non-empty", got=self.command)
        if self.timeout is not None:
            validate_scan_timeout(self.timeout, "ProvenanceScanOptions.timeout")

    @property
    def seconds(self) -> int:
        """The time limit of one run."""
        return DEFAULT_SCAN_TIMEOUT_SECONDS if self.timeout is None else self.timeout


#: A ``provenance_scan`` argument as a library caller gives it.
ScanArgument = Union[bool, "ProvenanceScanOptions", None]


def provenance_scan_argument(value: object) -> ProvenanceScanOptions | None:
    """The library argument ``provenance_scan`` (``True``, ``False`` or a
    :class:`ProvenanceScanOptions`) as the options of the scan, ``None``
    for none (``False`` or not given).

    Raises:
        pitloom.messages.CodedTypeError: It is of another type (a truthy
            string is never read as ``True``): ``option-invalid``.
    """
    if value is None or value is False:
        return None
    if value is True:
        return ProvenanceScanOptions()
    if isinstance(value, ProvenanceScanOptions):
        return value
    raise invalid_type(Parameter("provenance_scan"), "provenance-scan", value)
