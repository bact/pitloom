# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""What a replaced generated value does to the provenance Annotations: the
base's entry of the field goes from the ``fields`` statement (version 1 and
version 2, the ``_statement_version`` fixture runs each test in both), the
fragments' own statements and comment text stay.

See also: tests/assemble/test_fragments_generated.py (the replacement itself,
and the helpers these tests share) and
tests/assemble/test_fragments_generated_restated.py (a fragment that restates
a generated value).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

import pytest

# pylint: disable-next=unused-import
from tests.assemble.test_fragments_generated import (  # noqa: F401
    _NS,
    _base,
    _levels,
    _merge,
    _provenance_fields,
    _statement_version,  # autouse: both statement versions
)
from tests.provenance_helpers import statement_entries


def test_a_fragment_description_replaces_a_generated_one(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    base = _base({"description": "generated_from_labels", "framework": None})
    model, records, annotations = _merge(
        tmp_path, caplog, base, [{"description": "curated"}]
    )
    assert model["description"] == "curated"
    assert _levels(records) == [logging.INFO]
    assert ": description generated from the model file replaced by a " in records[0][1]
    # The generated value's provenance goes; the other field's stays.
    assert "description:" not in model["comment"]
    assert "framework:" in model["comment"]
    fields = statement_entries(json.loads(annotations[0]["statement"]))
    assert sorted(fields) == ["framework"]


@pytest.mark.parametrize(
    "extra",
    [{}, {"name": "renamed"}],
    ids=["no-rename", "rename"],
)
@pytest.mark.parametrize("form", ["comment", "both"])
def test_the_fragments_own_comment_text_is_never_taken_for_provenance(
    tmp_path: Path, caplog: pytest.LogCaptureFixture, form: str, extra: dict[str, str]
) -> None:
    """A fragment comment is glued onto the base's provenance line; a part of
    it that reads ``domain: ...`` is the fragment's text, not an entry to drop."""
    base = _base(
        {"domain": "derived_from_format", "framework": None},
        annotation=form == "both",
    )
    fragment = {"ai_domain": ["curated"], "comment": "domain: sports; note", **extra}
    model, records, annotations = _merge(tmp_path, caplog, base, [fragment])
    assert model["ai_domain"] == ["curated"]
    assert "derived_from_format" not in model["comment"]
    assert "domain: sports; note" in model["comment"]
    assert "framework: " in model["comment"]
    assert _provenance_fields(model, annotations) >= {"framework"}
    assert "domain" not in {
        f for a in annotations for f in statement_entries(json.loads(a["statement"]))
    }
    assert logging.INFO in _levels(records)


@pytest.mark.parametrize(
    ("fragment", "provenance"),
    [
        ({"name": "renamed"}, {"name": None}),
        ({"description": "curated"}, {"description": "generated_from_labels"}),
        (
            {"name": "renamed", "description": "curated"},
            {"description": None, "name": None},
        ),
    ],
    ids=["rename-only", "replace-only", "both"],
)
def test_a_fragments_own_provenance_annotation_is_kept(
    tmp_path: Path,
    caplog: pytest.LogCaptureFixture,
    fragment: dict[str, Any],
    provenance: dict[str, str | None],
) -> None:
    """Only the base's provenance of a replaced or renamed field goes: the
    fragment says where its own value came from, and that stands."""
    base = _base({"description": "generated_from_labels", "name": "file_name_stem"})
    _, _, annotations = _merge(
        tmp_path, caplog, base, [{**fragment, "_provenance": provenance}]
    )
    own = [a for a in annotations if a["spdxId"].startswith(f"{_NS}#FA-")]
    assert len(own) == 1
    assert sorted(statement_entries(json.loads(own[0]["statement"]))) == sorted(
        provenance
    )
