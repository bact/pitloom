# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The families of the message reference page "SBOM fragment merges"
(``fragment-merges`` in :data:`~pitloom.messages.TOPIC_TITLES`): what
folding fragments into one document says (what a later Pitloom wrote among
it), their lines and the helpers that say them.

See also: :mod:`pitloom.messages.fragments` (a fragment that is not merged,
a reference to nothing) and :mod:`pitloom.messages._topics` (which family
is on which page).
"""

from __future__ import annotations

from pitloom.messages._field_writers import DescribedValue
from pitloom.messages._fragment_merges_say import (
    say_conclusion_dropped,
    say_conclusion_replaced,
    say_generated_value_replaced,
    say_model_name_replaced,
    say_not_measured_dropped,
    say_relationship_both_kept,
    say_relationship_comments_joined,
    say_run_records_differ,
    warn_ambiguous_reference,
    warn_commits_kept,
    warn_hash_conflict,
    warn_id_conflict,
    warn_property_conflict,
)
from pitloom.messages._fragments_merge import (
    AMBIGUOUS_REFERENCE_LINE,
    AMBIGUOUS_REFERENCES_LINE,
    COMMITS_KEPT_LINE,
    CONCLUSION_DROPPED_LINE,
    CONCLUSION_REPLACED_LINE,
    ENTRY_CONFLICT_LINE,
    FRAGMENT_CONFLICT,
    FRAGMENT_CONFLICT_RUN_RECORD,
    FRAGMENT_HASH_CONFLICT,
    FRAGMENT_ID_CONFLICT,
    FRAGMENT_ID_CONFLICT_REFERENCE,
    GENERATED_REPLACED_LINE,
    GENERATED_VALUE_CONFLICT,
    HASH_CONFLICT_LINE,
    ID_OTHER_CONTENT_LINE,
    ID_OTHER_TYPE_LINE,
    MODEL_NAME_REPLACED_LINE,
    NOT_MEASURED_DROPPED_LINE,
    PROPERTY_CONFLICT_LINE,
    RELATIONSHIP_BOTH_KEPT_BUILT_LINE,
    RELATIONSHIP_BOTH_KEPT_LINE,
    RELATIONSHIP_COMMENTS_JOINED_BUILT_LINE,
    RELATIONSHIP_COMMENTS_JOINED_LINE,
    RELATIONSHIP_CONFLICT,
    RELATIONSHIP_NOTES,
    RELATIONSHIP_UNSAID,
    RUN_RECORDS_DIFFER_LINE,
    RUN_RECORDS_UNWRITTEN_LINE,
)
from pitloom.messages._fragments_provenance import (
    DEFAULTS_UNKNOWN_LINE,
    DEFAULTS_UNKNOWN_MANY_LINE,
    FRAGMENT_UNSUPPORTED_DEFAULT,
    FRAGMENT_UNSUPPORTED_SETTING,
    FRAGMENT_UNSUPPORTED_WORD,
    SETTINGS_UNKNOWN_LINE,
    SETTINGS_UNKNOWN_MANY_LINE,
    WORDS_SUPERSEDED_LINE,
    WORDS_SUPERSEDED_MANY_LINE,
    WORDS_UNKNOWN_LINE,
    WORDS_UNKNOWN_MANY_LINE,
)
from pitloom.messages._fragments_say import (
    say_defaults_unknown,
    say_settings_unknown,
    say_words_superseded,
    say_words_unknown,
)

__all__ = [
    "AMBIGUOUS_REFERENCE_LINE",
    "AMBIGUOUS_REFERENCES_LINE",
    "COMMITS_KEPT_LINE",
    "CONCLUSION_DROPPED_LINE",
    "CONCLUSION_REPLACED_LINE",
    "DEFAULTS_UNKNOWN_LINE",
    "DEFAULTS_UNKNOWN_MANY_LINE",
    "ENTRY_CONFLICT_LINE",
    "FRAGMENT_CONFLICT",
    "FRAGMENT_CONFLICT_RUN_RECORD",
    "FRAGMENT_HASH_CONFLICT",
    "FRAGMENT_ID_CONFLICT",
    "FRAGMENT_ID_CONFLICT_REFERENCE",
    "FRAGMENT_UNSUPPORTED_DEFAULT",
    "FRAGMENT_UNSUPPORTED_SETTING",
    "FRAGMENT_UNSUPPORTED_WORD",
    "GENERATED_REPLACED_LINE",
    "GENERATED_VALUE_CONFLICT",
    "HASH_CONFLICT_LINE",
    "ID_OTHER_CONTENT_LINE",
    "ID_OTHER_TYPE_LINE",
    "MODEL_NAME_REPLACED_LINE",
    "NOT_MEASURED_DROPPED_LINE",
    "PROPERTY_CONFLICT_LINE",
    "RELATIONSHIP_BOTH_KEPT_BUILT_LINE",
    "RELATIONSHIP_BOTH_KEPT_LINE",
    "RELATIONSHIP_COMMENTS_JOINED_BUILT_LINE",
    "RELATIONSHIP_COMMENTS_JOINED_LINE",
    "RELATIONSHIP_CONFLICT",
    "RELATIONSHIP_NOTES",
    "RELATIONSHIP_UNSAID",
    "RUN_RECORDS_DIFFER_LINE",
    "RUN_RECORDS_UNWRITTEN_LINE",
    "SETTINGS_UNKNOWN_LINE",
    "SETTINGS_UNKNOWN_MANY_LINE",
    "WORDS_SUPERSEDED_LINE",
    "WORDS_SUPERSEDED_MANY_LINE",
    "WORDS_UNKNOWN_LINE",
    "WORDS_UNKNOWN_MANY_LINE",
    "DescribedValue",
    "say_conclusion_dropped",
    "say_conclusion_replaced",
    "say_defaults_unknown",
    "say_generated_value_replaced",
    "say_model_name_replaced",
    "say_not_measured_dropped",
    "say_relationship_both_kept",
    "say_relationship_comments_joined",
    "say_run_records_differ",
    "say_settings_unknown",
    "say_words_superseded",
    "say_words_unknown",
    "warn_ambiguous_reference",
    "warn_commits_kept",
    "warn_hash_conflict",
    "warn_id_conflict",
    "warn_property_conflict",
]
