# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The settings of one run for its run record: from the resolved
configuration, the kind of its target, and what no configuration holds (the
ID registry found, the build options, the gate of a wheel's model readers).

The one constructor every route that writes a run record calls, so that no
route records a value it did not run with.

See also: :mod:`pitloom.core.run_settings` and
:mod:`pitloom.core.output_settings` (the settings and their names), and
:mod:`pitloom.core.inert_options` (which options a target cannot act on).
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from pitloom.core.build_options import BuildOptions
from pitloom.core.inert_options import HF, INERT
from pitloom.core.licence_settings import require_license_variant
from pitloom.core.model_extract_limit import (
    require_max_dataset_hash_bytes,
    require_max_download_bytes,
    require_max_model_extract_bytes,
)
from pitloom.core.output_settings import (
    PROJECT_BUILD_ENVIRONMENT,
    PROJECT_BUILD_ISOLATED,
    SETTING_OFF,
    OutputSettings,
)
from pitloom.core.run_settings import (
    ModelReaders,
    RunSettings,
    model_readers_in_force,
)
from pitloom.messages.config import Parameter

if TYPE_CHECKING:
    from pitloom.core.config import PitloomConfig

__all__ = ["run_settings_of"]


def _project_build(options: BuildOptions | None) -> str:
    if options is None or not options.allow:
        return SETTING_OFF
    return PROJECT_BUILD_ENVIRONMENT if options.no_isolation else PROJECT_BUILD_ISOLATED


def run_settings_of(
    config: PitloomConfig,
    kind: str,
    *,
    has_registry: bool,
    build_options: BuildOptions | None,
    model_readers: ModelReaders | None = None,
) -> RunSettings:
    """What was in force during a run with *config* (flags, arguments and
    configuration resolved) on a target of *kind* (a key of
    :data:`pitloom.core.inert_options.INERT`).

    A setting is written as *config* has it, also one the route cannot act
    on (``use-lockfile`` for a wheel). An optional step, off unless asked
    for (enrichment, content types, the scan for model usage, relationship
    descriptions, the provenance scan), and the read of a dependency's licence
    files, is off on a kind that never takes it, whatever *config* says. An
    option left out with a "has no effect" line never reached *config*, but
    ``offline`` on a local model.

    *has_registry* is whether the route resolved an ID registry;
    *build_options* those of the file discovery, settled, ``None`` for a
    route that never builds; *model_readers* the gate of a wheel's route
    (default: as the reading of a remote clone has it now,
    :func:`pitloom.core.run_settings.model_readers_in_force`). A run on a
    Hugging Face Hub model is the one that asks the Hub.

    Raises:
        pitloom.messages.CodedTypeError: A cap (dataset hash, model extract,
            download) was set to no integer after *config* was made, which
            checks each itself (``option-invalid``).
        pitloom.messages.CodedValueError: One of them was set so to an
            integer its option does not take (``option-invalid``).
    """
    inert = INERT[kind]
    scan = None if "provenance_scan" in inert else config.provenance_scan
    output = OutputSettings(
        content_type_detection=(
            config.content_type_enabled and "content_type" not in inert
        ),
        content_type_detector=config.content_type_detector,
        download_size=require_max_download_bytes(
            config.max_download_bytes, Parameter("PitloomConfig.max_download_bytes")
        ),
        file_header_read=config.extract_file_header,
        id_registry=has_registry,
        license_variant=require_license_variant(config.license_variant),
        local_enrichment=config.enrich_local and "enrich" not in inert,
        lock_file_use=config.use_lockfile,
        model_usage_scan=(
            config.scan_model_usage is True and "scan_model_usage" not in inert
        ),
        network_access=not config.offline,
        project_build=_project_build(build_options),
        provenance_detail=config.provenance_detail,
        provenance_format=config.provenance_format,
        provenance_scan_seconds=None if scan is None else scan.seconds,
        dependency_license_file_read=(
            config.read_dependency_license_files
            and "read_dependency_license_files" not in inert
        ),
        relationship_description=(
            config.describe_relationship is True
            and "describe_relationship" not in inert
        ),
        source_metadata=config.provenance_preserve_source_metadata,
        source_metadata_size=config.provenance_max_source_metadata_bytes,
    )
    return RunSettings(
        output=output,
        dataset_hash_size=require_max_dataset_hash_bytes(
            config.max_dataset_hash_bytes,
            Parameter("PitloomConfig.max_dataset_hash_bytes"),
        ),
        model_extract_size=require_max_model_extract_bytes(
            config.max_model_extract_bytes,
            Parameter("PitloomConfig.max_model_extract_bytes"),
        ),
        model_readers=(
            model_readers_in_force() if model_readers is None else model_readers
        ),
        asks_hub=kind == HF,
    )
