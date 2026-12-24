# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The settings that shape an SBOM, as the run record lists them: their
names, the shape of each value, and one run's values.

Each value is a closed word, the word asked for and never what it resolved
to on the machine (``content_type_detector`` is ``auto`` with and without
``magika`` installed), or an exact number with its unit. No path,
credential, clock or environment value is one: the ID registry is ``on``
or ``off``. A merge's own record has none of these
(:class:`pitloom.core.run_settings.RunSettings`).

See also: :mod:`pitloom.core.run_settings` (the limits, and the whole
``setting`` map) and :mod:`pitloom.core.run_route` (the one constructor,
from a resolved configuration and the route).
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import Final

from pitloom.core._setting_text import (
    SECONDS_PATTERN,
    SIZE_PATTERN,
    seconds_text,
    size_text,
)
from pitloom.core.licence_settings import LICENSE_VARIANTS

__all__ = [
    "OUTPUT_SETTING_NAMES",
    "OUTPUT_SETTING_SHAPES",
    "PROJECT_BUILD_ENVIRONMENT",
    "PROJECT_BUILD_ISOLATED",
    "SETTING_OFF",
    "SETTING_ON",
    "SETTING_UNBOUNDED",
    "OutputSettings",
    "on_off",
]

#: The two words of a setting that is a choice between two.
SETTING_ON: Final = "on"
SETTING_OFF: Final = "off"
#: A size with no cap (``max-source-metadata-bytes`` 0, the default).
SETTING_UNBOUNDED: Final = "unbounded"
#: ``--allow-build``: the build in its own environment, or
#: (``--no-build-isolation``) in the running one.
PROJECT_BUILD_ISOLATED: Final = "isolated"
PROJECT_BUILD_ENVIRONMENT: Final = "environment"

_ON_OFF: Final = f"{SETTING_ON}|{SETTING_OFF}"

#: Each setting, in its written (RFC 8785) order, with the pattern its
#: value matches whole.
OUTPUT_SETTING_SHAPES: Final[Mapping[str, str]] = MappingProxyType(
    {
        "content_type_detection": _ON_OFF,
        "content_type_detector": "auto|magika|extension",
        "download_size": SIZE_PATTERN,
        "file_header_read": _ON_OFF,
        "id_registry": _ON_OFF,
        "license_variant": "|".join(LICENSE_VARIANTS),
        "local_enrichment": _ON_OFF,
        "lock_file_use": _ON_OFF,
        "model_usage_scan": _ON_OFF,
        "network_access": _ON_OFF,
        "project_build": (
            f"{SETTING_OFF}|{PROJECT_BUILD_ISOLATED}|{PROJECT_BUILD_ENVIRONMENT}"
        ),
        "provenance_detail": "minimal|full",
        "provenance_format": "annotation|comment|both",
        "provenance_scan": _ON_OFF,
        "provenance_scan_timeout": SECONDS_PATTERN,
        "read_dependency_license_files": _ON_OFF,
        "relationship_description": _ON_OFF,
        "source_metadata": "auto|always|never",
        "source_metadata_size": f"{SETTING_UNBOUNDED}|{SIZE_PATTERN}",
    }
)
#: Every setting that shapes the output, in its written order.
OUTPUT_SETTING_NAMES: Final[tuple[str, ...]] = tuple(OUTPUT_SETTING_SHAPES)


def on_off(value: bool) -> str:
    """*value* as the word the run record writes."""
    return SETTING_ON if value else SETTING_OFF


@dataclass(frozen=True)
# pylint: disable-next=too-many-instance-attributes
class OutputSettings:
    """What shaped one run's SBOM. No attribute has a default, so a route
    that leaves one out fails instead of recording a value it did not use;
    :func:`pitloom.core.run_route.run_settings_of` makes it.

    Attributes:
        content_type_detection: ``content-type.enabled``.
        content_type_detector: ``content-type.detector``, the word asked
            for; also with no detection, as it steers whether and how a
            dependency's authors file is fetched and typed.
        download_size: ``max-download-bytes``, in bytes.
        file_header_read: ``extract-file-header``.
        id_registry: Whether the run has an ID registry (never its path).
        license_variant: ``license-variant``.
        local_enrichment: ``enrich``.
        lock_file_use: ``use-lockfile``.
        model_usage_scan: ``scan-model-usage``.
        network_access: Not ``offline``.
        project_build: :data:`SETTING_OFF`, :data:`PROJECT_BUILD_ISOLATED`
            or :data:`PROJECT_BUILD_ENVIRONMENT`.
        provenance_detail: ``provenance.detail``.
        provenance_format: ``provenance.format``.
        provenance_scan_seconds: The time limit of the Model Provenance
            Kit's runs, in seconds; ``None`` when it is not run (the limit
            is then not written).
        read_dependency_license_files: ``read-dependency-license-files``.
        relationship_description: ``describe-relationship``.
        source_metadata: ``provenance.preserve-source-metadata``.
        source_metadata_size: ``provenance.max-source-metadata-bytes``, in
            bytes; 0 is no cap.
    """

    content_type_detection: bool
    content_type_detector: str
    download_size: int
    file_header_read: bool
    id_registry: bool
    license_variant: str
    local_enrichment: bool
    lock_file_use: bool
    model_usage_scan: bool
    network_access: bool
    project_build: str
    provenance_detail: str
    provenance_format: str
    provenance_scan_seconds: int | None
    read_dependency_license_files: bool
    relationship_description: bool
    source_metadata: str
    source_metadata_size: int

    def written(self) -> dict[str, str]:
        """Each setting by name, as the run record writes it, in the order
        of :data:`OUTPUT_SETTING_NAMES`."""
        scan = self.provenance_scan_seconds
        written = {
            "content_type_detection": on_off(self.content_type_detection),
            "content_type_detector": self.content_type_detector,
            "download_size": size_text(self.download_size),
            "file_header_read": on_off(self.file_header_read),
            "id_registry": on_off(self.id_registry),
            "license_variant": self.license_variant,
            "local_enrichment": on_off(self.local_enrichment),
            "lock_file_use": on_off(self.lock_file_use),
            "model_usage_scan": on_off(self.model_usage_scan),
            "network_access": on_off(self.network_access),
            "project_build": self.project_build,
            "provenance_detail": self.provenance_detail,
            "provenance_format": self.provenance_format,
            "provenance_scan": on_off(scan is not None),
            "read_dependency_license_files": on_off(self.read_dependency_license_files),
            "relationship_description": on_off(self.relationship_description),
            "source_metadata": self.source_metadata,
            "source_metadata_size": (
                size_text(self.source_metadata_size)
                if self.source_metadata_size
                else SETTING_UNBOUNDED
            ),
        }
        if scan is not None:
            written["provenance_scan_timeout"] = seconds_text(scan)
        return dict(sorted(written.items()))
