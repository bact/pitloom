# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The families of the message reference page "SBOM fragments"
(``fragments`` in :data:`~pitloom.messages.TOPIC_TITLES`): their entries,
their lines, the summaries of the fragment commands and the helpers that
say them.

See also: :mod:`pitloom.messages` (the mechanism) and
:mod:`pitloom.messages._topics` (which family is on which page).
"""

from __future__ import annotations

from pitloom.messages._fragments import (
    DATETIME_MISSING,
    DIGEST_MISMATCH_LINE,
    FRAGMENT_DIGEST_INVALID,
    FRAGMENT_INVALID,
    FRAGMENT_MISSING,
    FRAGMENT_UNREADABLE,
    FRAGMENT_UNUSABLE,
    MERGE_PREFIX,
    MERGE_WILL_FAIL,
    NO_CREATED_LINE,
    NONE_MERGED_LINE,
    NOT_JSON_LINE,
    NOT_MERGED,
    NOT_SPDX_LINE,
    REFERENCE_LINE,
    REFERENCE_NOT_FOUND,
    REFERENCES_LINE,
    REQUIRED_MISSING_LINE,
    REQUIRED_NOT_JSON_LINE,
    REQUIRED_NOT_SPDX_LINE,
    REQUIRED_SAME_DOCUMENT_LINE,
    REQUIRED_UNREADABLE_LINE,
    SAME_DOCUMENT_LINE,
    UNREADABLE_LINE,
)
from pitloom.messages._fragments_merge import (
    ENRICH_REGISTER_HINT,
    FRAGMENT_LIST_NONE,
    FRAGMENT_VALIDATE_VALID,
    MERGE_MERGED,
)
from pitloom.messages._fragments_provenance import (
    FRAGMENT_INVALID_PROVENANCE,
    RUN_RECORD_EMPTY_LINE,
    RUN_RECORD_MALFORMED_LINE,
    RUN_RECORD_OUTSIDE_LINE,
    SOURCE_OUTCOME_INVALID_LINE,
    STATEMENT_KEY_UNKNOWN_LINE,
)
from pitloom.messages._fragments_say import (
    READ_STAGES,
    SHOWN_FILES,
    FragmentReadError,
    missing_files_text,
    warn_fragment_unread,
    warn_reference_not_found,
    warn_run_record,
    warn_same_document,
    warn_source_outcome_dropped,
    warn_statement_key_unknown,
)
from pitloom.messages._loom_sdk import (
    DATASET_REFERENCE_LINE,
    REFERENCE_NOT_FOUND_DATASET,
)
from pitloom.messages._sbom_input import (
    DOCUMENT_INVALID_LINE,
    MERGED_INVALID_LINE,
    NONE_VALIDATED_LINE,
    NOT_SPDX3_LINE,
    NOT_VALIDATED_LINE,
    SBOM_DUPLICATE_KEY_LINE,
    SBOM_GRAPH_ELEMENT_LINE,
    SBOM_GRAPH_NOT_LIST_LINE,
    SBOM_INVALID,
    SBOM_NAMESPACE_LINE,
    SBOM_NOT_VALID_LINE,
    SBOM_UNREADABLE_LINE,
    SBOM_WRONG_FORMAT,
    VALIDATOR_PREFIX,
)
from pitloom.messages._sbom_validation_say import (
    MERGED_SOURCE,
    VALIDATOR_LINE_CHARS,
    relay_validator_text,
    say_validation_findings,
    say_validator_failure,
)

__all__ = [
    "DATASET_REFERENCE_LINE",
    "DATETIME_MISSING",
    "DIGEST_MISMATCH_LINE",
    "DOCUMENT_INVALID_LINE",
    "ENRICH_REGISTER_HINT",
    "FRAGMENT_DIGEST_INVALID",
    "FRAGMENT_INVALID",
    "FRAGMENT_INVALID_PROVENANCE",
    "FRAGMENT_LIST_NONE",
    "FRAGMENT_MISSING",
    "FRAGMENT_UNREADABLE",
    "FRAGMENT_UNUSABLE",
    "FRAGMENT_VALIDATE_VALID",
    "MERGED_INVALID_LINE",
    "MERGED_SOURCE",
    "MERGE_MERGED",
    "MERGE_PREFIX",
    "MERGE_WILL_FAIL",
    "NONE_MERGED_LINE",
    "NONE_VALIDATED_LINE",
    "NOT_JSON_LINE",
    "NOT_MERGED",
    "NOT_SPDX3_LINE",
    "NOT_SPDX_LINE",
    "NOT_VALIDATED_LINE",
    "NO_CREATED_LINE",
    "READ_STAGES",
    "REFERENCES_LINE",
    "REFERENCE_LINE",
    "REFERENCE_NOT_FOUND",
    "REFERENCE_NOT_FOUND_DATASET",
    "REQUIRED_MISSING_LINE",
    "REQUIRED_NOT_JSON_LINE",
    "REQUIRED_NOT_SPDX_LINE",
    "REQUIRED_SAME_DOCUMENT_LINE",
    "REQUIRED_UNREADABLE_LINE",
    "RUN_RECORD_EMPTY_LINE",
    "RUN_RECORD_MALFORMED_LINE",
    "RUN_RECORD_OUTSIDE_LINE",
    "SAME_DOCUMENT_LINE",
    "SBOM_DUPLICATE_KEY_LINE",
    "SBOM_GRAPH_ELEMENT_LINE",
    "SBOM_GRAPH_NOT_LIST_LINE",
    "SBOM_INVALID",
    "SBOM_NAMESPACE_LINE",
    "SBOM_NOT_VALID_LINE",
    "SBOM_UNREADABLE_LINE",
    "SBOM_WRONG_FORMAT",
    "SHOWN_FILES",
    "SOURCE_OUTCOME_INVALID_LINE",
    "STATEMENT_KEY_UNKNOWN_LINE",
    "UNREADABLE_LINE",
    "VALIDATOR_LINE_CHARS",
    "VALIDATOR_PREFIX",
    "FragmentReadError",
    "missing_files_text",
    "relay_validator_text",
    "say_validation_findings",
    "say_validator_failure",
    "warn_fragment_unread",
    "warn_reference_not_found",
    "warn_run_record",
    "warn_same_document",
    "warn_source_outcome_dropped",
    "warn_statement_key_unknown",
]
