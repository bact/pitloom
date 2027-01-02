# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Every catalogued message, by code.

See also: :mod:`pitloom.messages` (the public names).
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from types import MappingProxyType
from typing import Final

from pitloom.messages import (
    _archive_members,
    _authors,
    _build,
    _card_malformed,
    _config,
    _config_unsafe,
    _datasets,
    _dependency,
    _dependency_licences,
    _environment,
    _file_discovery,
    _file_unreadable,
    _file_unwritable,
    _fragments,
    _fragments_merge,
    _fragments_provenance,
    _git,
    _git_decisions,
    _hook,
    _hub,
    _input_not_found,
    _installed_package,
    _json_malformed,
    _lfs_pointer,
    _license_conflict,
    _license_db,
    _license_expression,
    _license_family,
    _license_file_conflict,
    _license_file_read,
    _license_record_invalid,
    _license_relationship_invalid,
    _lock_entry,
    _lock_file,
    _loom_sdk,
    _metadata_dynamic,
    _metadata_placeholder,
    _metadata_read,
    _model_field,
    _model_field_lineage,
    _model_stub,
    _no_reader,
    _options,
    _over_cap,
    _provenance_match,
    _provenance_scan,
    _pypi,
    _pypi_info,
    _pypi_metadata,
    _reference_type_invalid,
    _registry_conflict,
    _registry_file,
    _registry_keys,
    _registry_save,
    _remote_fetch,
    _sbom_input,
    _sbom_name,
    _sbom_target,
    _sdists,
    _serialisation_ambiguous,
    _target_input,
    _text_malformed,
    _text_unsafe,
    _url_credentials,
    _url_credentials_git,
    _url_moves,
    _usage_unparseable,
    _usage_unusable,
    _validation_network,
    _wheel_sboms,
    _wheels,
    claims,
)
from pitloom.messages._summary import Summary
from pitloom.messages._types import Message


def _by_code(entries: Iterable[Message]) -> Mapping[str, Message]:
    """*entries* keyed by code, read-only.

    Raises:
        ValueError: Two entries share a code, or two of one family name
            different conditions (a variant never changes the condition).
    """
    found: dict[str, Message] = {}
    conditions: dict[str, str] = {}
    for entry in entries:
        if entry.code in found:
            raise ValueError(f"message code {entry.code!r} is catalogued twice")
        held = conditions.setdefault(entry.family, entry.condition)
        if held != entry.condition:
            raise ValueError(
                f"{entry.code}: condition {entry.condition!r}, its family's is {held!r}"
            )
        found[entry.code] = entry
    return MappingProxyType(found)


#: Every catalogued message, by code.
MESSAGES: Final = _by_code(
    (
        *_lfs_pointer.ENTRIES,
        *_over_cap.ENTRIES,
        *_model_stub.ENTRIES,
        *_no_reader.ENTRIES,
        *_serialisation_ambiguous.ENTRIES,
        *_model_field.ENTRIES,
        *_model_field_lineage.ENTRIES,
        *_file_unreadable.ENTRIES,
        *_file_unwritable.ENTRIES,
        *_usage_unparseable.ENTRIES,
        *_usage_unusable.ENTRIES,
        *_text_malformed.ENTRIES,
        *_card_malformed.ENTRIES,
        *_lock_file.ENTRIES,
        *_lock_entry.ENTRIES,
        *_dependency.ENTRIES,
        *_environment.ENTRIES,
        *_json_malformed.ENTRIES,
        *_sbom_target.ENTRIES,
        *_input_not_found.ENTRIES,
        *_config_unsafe.ENTRIES,
        *_provenance_match.ENTRIES,
        *_provenance_scan.ENTRIES,
        *_pypi.ENTRIES,
        *_remote_fetch.ENTRIES,
        *_hub.ENTRIES,
        *_pypi_info.ENTRIES,
        *_pypi_metadata.ENTRIES,
        *_url_moves.ENTRIES,
        *_git.ENTRIES,
        *_git_decisions.ENTRIES,
        *_license_record_invalid.ENTRIES,
        *_license_relationship_invalid.ENTRIES,
        *_license_expression.ENTRIES,
        *_license_db.ENTRIES,
        *_license_family.ENTRIES,
        *_license_conflict.ENTRIES,
        *_license_file_conflict.ENTRIES,
        *_license_file_read.ENTRIES,
        *_options.ENTRIES,
        *_config.ENTRIES,
        *_sbom_input.ENTRIES,
        *_validation_network.ENTRIES,
        *_target_input.ENTRIES,
        *_registry_file.ENTRIES,
        *_registry_conflict.ENTRIES,
        *_registry_keys.ENTRIES,
        *_registry_save.ENTRIES,
        *_url_credentials.ENTRIES,
        *_url_credentials_git.ENTRIES,
        *_metadata_read.ENTRIES,
        *_metadata_dynamic.ENTRIES,
        *_installed_package.ENTRIES,
        *_metadata_placeholder.ENTRIES,
        *_file_discovery.ENTRIES,
        *_build.ENTRIES,
        *_hook.ENTRIES,
        *_fragments.ENTRIES,
        *_fragments_merge.ENTRIES,
        *_fragments_provenance.ENTRIES,
        *_reference_type_invalid.ENTRIES,
        *_sdists.ENTRIES,
        *_wheels.ENTRIES,
        *_archive_members.ENTRIES,
        *_wheel_sboms.ENTRIES,
        *_authors.ENTRIES,
        *_loom_sdk.ENTRIES,
        *_sbom_name.ENTRIES,
        *_datasets.ENTRIES,
        *_text_unsafe.ENTRIES,
        *claims.ENTRIES,
    )
)

#: Every summary: an ``INFO:`` line of no condition, printed without a code.
SUMMARIES: Final[tuple[Summary, ...]] = (
    *_registry_keys.SUMMARIES,
    *_registry_save.SUMMARIES,
    *_environment.SUMMARIES,
    *_git.SUMMARIES,
    *_hook.SUMMARIES,
    *_fragments_merge.SUMMARIES,
    *_wheel_sboms.SUMMARIES,
    *_dependency_licences.SUMMARIES,
    *_license_file_read.SUMMARIES,
    *_usage_unusable.SUMMARIES,
    *_provenance_match.SUMMARIES,
    *_provenance_scan.SUMMARIES,
)
