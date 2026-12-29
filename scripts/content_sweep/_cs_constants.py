# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What the content-facts sweep reads from an SBOM, in one place: the
SPDX 3 JSON-LD property names Pitloom writes today, the names of its
provenance entries, the field kinds and the classes of a change.

See also: ``__main__.py`` (the tool), ``_cs_facts.py`` (the reader),
``working-docs/implementation/content-facts-sweep.md``.
"""

from __future__ import annotations

import re

# --- SPDX 3 JSON-LD names (as Pitloom writes them) ---------------------------

#: The element key that lists an element's digests.
DIGEST_PROPERTY = "verifiedUsing"
#: One digest's algorithm and value keys.
DIGEST_ALGORITHM = "algorithm"
DIGEST_VALUE = "hashValue"
#: Element properties that hold a size in bytes.
SIZE_PROPERTIES = ("dataset_datasetSize", "software_contentSize")
#: The hyperparameter entry that holds a model's parameter count, and the
#: field name it is read under (the name of its provenance entry).
PARAMETER_ENTRY = "parameters"
PARAMETER_FIELD = "parameter_count"
HYPERPARAMETER_PROPERTY = "ai_hyperparameter"

# --- provenance statements and comments --------------------------------------

STATEMENT_KIND = "kind"
FIELDS_KIND = "fields"
#: The fields statement of 0.25.2: its one map.
FIELDS_MAP = "fields"
#: The claim records (a name is singular); of a tree between the two
#: forms, the entries not yet claims.
CLAIMS_MAP = "field"
LEGACY_MAP = "legacy"
METADATA_KIND = "artifact-metadata"
METADATA_MAP = "metadata"
#: A provenance comment line (``Metadata provenance: key: text; key: text``);
#: the numbered line holds the claim strings (``Source: x | Kind: y | ...``).
COMMENT_PREFIX = re.compile(r"^Metadata provenance(?:/\d+)?: ")
#: Where one entry of a comment line starts: ``key: Source: ``.
COMMENT_ENTRY = re.compile(r"(?:^|; )([A-Za-z0-9_.\-]+): (?=Source: )")
#: The list of source outcomes of a statement of today.
OUTCOME_KEY = "source_outcome"
#: How the comment line of one source outcome starts.
OUTCOME_LINE_PREFIX = "Source outcome/1: "
#: Where the outcome itself starts in an outcome string.
OUTCOME_MARK = "Outcome: "

# --- field kinds --------------------------------------------------------------

DIGEST = "digest"
SIZE = "size"
COUNT = "count"
#: A source outcome: not a content fact, a record of its own.
OUTCOME = "outcome"
KINDS = (DIGEST, SIZE, COUNT, OUTCOME)
#: The kinds a full corpus must produce on the base side (the guard); a
#: tree before the source outcomes has none.
DEFAULT_EXPECTED = (DIGEST, SIZE, COUNT)

#: A provenance key that names every digest of its element.
PROV_DIGEST_KEY = "verified_using"
#: Provenance keys of a digest that are their own field.
PROV_OWN_DIGEST_KEYS = ("sha256", "sha256_declared")
#: The provenance key of a size, and the element properties it stands for.
PROV_SIZE_KEY = "byte_size"
PROPERTIES_PREFIX = "properties."
#: The provenance key prefix of a property a model reader writes (singular
#: keys, wiring step 3); a fact keeps the artifact metadata's spelling.
PROPERTY_PREFIX = "property."
#: The counts a reader measures from a file's structure, besides
#: ``parameter_count`` and every array length (``properties.<key>.length``).
#: A number a file merely states (``llama.block_count``) is not one.
COUNT_FIELDS = (
    PARAMETER_FIELD,
    "properties.archive_member_count",
    "properties.array_count",
    "properties.GGUF.kv_count",
    "properties.GGUF.tensor_count",
    "properties.layer_count",
    "properties.attribute_count",
    "properties.feature_count",
    "properties.num_labels",
)
_LENGTH_SUFFIX = ".length"


def fact_field(key: str) -> str:
    """The fact field a provenance *key* is about: ``property.<name>`` is
    the fact ``properties.<name>``; any other key is its own field."""
    if key.startswith(PROPERTY_PREFIX):
        return PROPERTIES_PREFIX + key[len(PROPERTY_PREFIX) :]
    return key


def is_count_field(field: str) -> bool:
    """Whether the field *field* (a provenance key: ``parameter_count`` or
    ``properties.<name>``) is a count of what a file holds."""
    return field in COUNT_FIELDS or (
        field.startswith(PROPERTIES_PREFIX) and field.endswith(_LENGTH_SUFFIX)
    )


# --- classes of a change ------------------------------------------------------

VALUE_CHANGED = "value-changed"
PROVENANCE_CHANGED = "provenance-changed"
RECORD_ADDED = "record-added"
RECORD_LOST = "record-lost"
#: In report order: the worst first.
CLASSES = (RECORD_LOST, VALUE_CHANGED, PROVENANCE_CHANGED, RECORD_ADDED)

# --- the runs -----------------------------------------------------------------

#: ``(name, provenance format, provenance detail)``: the settings each run
#: is made under; the first is Pitloom's default.
CONFIGS = (
    ("both-minimal", "both", "minimal"),
    ("both-full", "both", "full"),
    ("annotation-full", "annotation", "full"),
    ("comment-full", "comment", "full"),
)
#: The creation time of every SBOM of a sweep (2026-01-01T00:00:00Z).
EPOCH = "1767225600"
#: The same time as an SBOM writes it.
PINNED_CREATED = "2026-01-01T00:00:00Z"

# --- exit statuses ------------------------------------------------------------

EXIT_SAME = 0
EXIT_DIFFERENT = 1
EXIT_FAILED = 2
