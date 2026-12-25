# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The mapping set of the taxonomy names its own terms under the ruled
namespace, ``.../provenance/terms/<term>`` (release gate RG-N4).

Not every ``loom:`` subject has a term page. Those without one name a key or
a part of a record (``loom:method``, ``loom:tool``, ``loom:source/location``,
``loom:conflict/rule``) or a reserved facet (``loom:stage/original``).

See also: ``working-docs/design/provenance-taxonomy/mappings/``.
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import re

from pitloom.core import claim as cm
from tests._docs_scan import REPO_ROOT

_SET = (
    REPO_ROOT
    / "working-docs/design/provenance-taxonomy/mappings/pitloom-provenance.sssom.tsv"
)
_TEXT = _SET.read_text(encoding="utf-8")
_NAMESPACE = cm.SCHEMA_BASE + "terms/"
_ROWS = [line.split("\t") for line in _TEXT.splitlines() if line.startswith("loom:")]
_WORDS = {word for words in cm.VOCABULARIES.values() for word in words}
_TERMS = _WORDS | {one.name for one in cm.TECHNIQUES} | set(cm.REASON_CLASSES)
#: The subjects that are no term: a key, a part of a record or a reserved
#: facet. A subject in neither set is a misspelling.
_NOT_TERMS = frozenset(
    {
        "asserter",
        "change",
        "claim",
        "conflict",
        "conflict/agreement",
        "conflict/candidates",
        "conflict/concluded-licence",
        "conflict/note",
        "conflict/rule",
        "method",
        "method/act",
        "source",
        "source/location",
        "stage/distribution",
        "stage/effective",
        "stage/original",
        "tool",
    }
)


def test_the_prefixes_are_under_the_ruled_address() -> None:
    assert f"#  loom: {_NAMESPACE}\n" in _TEXT
    assert "pitloom.dev" not in _TEXT
    ours = re.findall(r"(?m)^#(?:  \w+|mapping_set_id): (https://bact\S+)", _TEXT)
    assert len(ours) > 3
    assert f"\n#mapping_set_id: {_NAMESPACE}" in _TEXT
    assert all(url.startswith(cm.SCHEMA_BASE) for url in ours)


def test_every_subject_is_a_term_or_listed_as_none() -> None:
    subjects = {row[0].removeprefix("loom:") for row in _ROWS}
    assert subjects - _TERMS == _NOT_TERMS


def test_a_term_is_named_by_itself() -> None:
    """A subject that ends in a registered word is ``loom:<word>``, the
    address its page is published at; ``loom:method/act`` and the like name
    no term."""
    assert len(_ROWS) > 90
    found = 0
    for subject, label, *_ in _ROWS:
        name = subject.removeprefix("loom:")
        if name in _WORDS:
            assert label.split(" (")[0].lower() == name.lower(), subject
            found += 1
        elif "/" in name:
            assert name.rsplit("/", 1)[1] not in _WORDS, subject
    assert found > 40
