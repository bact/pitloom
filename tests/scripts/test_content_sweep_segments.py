# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The sweep's readers of a one-line provenance string
(``scripts/content_sweep/_cs_segments.py`` and its callers) read a value
back as the JSON form holds it: a ``|`` and a backslash included.

See also: :mod:`tests.scripts.test_content_sweep_entry_classes`.
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import importlib
from types import ModuleType

import pytest

from pitloom.core import claim as cm
from pitloom.core.provenance import (
    escape_provenance_comment_part,
    provenance_segment,
    provenance_source,
)

pytestmark = pytest.mark.platform

#: A label holding a separator, a backslash, the text of an escape and a
#: ``;`` (which the comment writer escapes too).
_LABEL = "a|b" + chr(0x5C) + "c" + chr(0x5C) + "u007c d;e "


def _module(content_sweep: dict[str, ModuleType], name: str) -> ModuleType:
    assert "_cs_facts" in content_sweep  # their folder is on the path
    return importlib.import_module(name)


def test_each_reader_gives_the_json_forms_value(
    content_sweep: dict[str, ModuleType],
) -> None:
    claim = cm.Claim(field="f", source=cm.SourceRef(label=_LABEL), basis="declared")
    claim_text = cm.claim_string(claim)
    record = cm.claim_record(claim)
    today = escape_provenance_comment_part(
        provenance_segment(provenance_source(_LABEL), "Field", "k")
    )
    claim_text = escape_provenance_comment_part(claim_text)
    assert ";" not in today + claim_text  # as the comment line holds them
    assert "|" in record["source"] and "a|b" not in claim_text  # not vacuous
    segments = _module(content_sweep, "_cs_segments")
    assert segments.segments(today)[0] == ("Source", ": ", _LABEL)
    project = _module(content_sweep, "_cs_project_rules")
    assert project.claim_of_text(claim_text)["source"] == record["source"]
    entries = _module(content_sweep, "_cs_entry_classes")
    assert entries.facets("comment", claim_text)["source"] == record["source"]
    deps = _module(content_sweep, "_cs_deps_rules")
    assert deps.text_entry(today)["source"] == _LABEL
    facts = content_sweep["_cs_facts"]
    outcome = f"{claim_text} | Outcome: refused"
    # pylint: disable-next=protected-access
    assert facts._outcome_parts(outcome)[0] == _LABEL
