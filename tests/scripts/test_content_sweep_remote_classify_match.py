# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Which head claim a base entry of the remote-route sweep
(``scripts/content_sweep --remote``) may be matched to: one claim for
one entry, a claim that says who asserts it and on what basis, a table
part of the source the reader gives that part, written where its run
writes it.

See also: ``test_content_sweep_remote_classify.py`` (the classes),
``test_content_sweep_remote_rules.py`` (the tables).
"""

import json
from types import ModuleType

import pytest

from tests._remote_sweep_seed import (
    HUB,
    MODEL,
    api_json,
    claim_json,
    classes,
    legacy_json,
)

pytestmark = pytest.mark.platform


@pytest.mark.parametrize(
    ("fld", "claim"),
    [
        ("extra_list.hf.arxiv", claim_json("README.md", "card", "#/tags")),
        ("extra_list.hf.language", api_json("#/language")),
        ("extra_data.hf.author", claim_json("README.md", "card", "#/author")),
        ("extra_data.hf.sha", api_json("#/shax")),
        ("extra_data.hf.unknown", api_json("#/unknown")),
    ],
    ids=["list-kind", "list-label", "table-kind", "table-pointer", "no-row"],
)
def test_a_part_of_another_source_is_unexplained(
    remote_sweep: dict[str, ModuleType], fld: str, claim: str
) -> None:
    head = {(MODEL, "statement.field", fld): claim}
    table = {(MODEL, "statement.legacy", "extra_data"): legacy_json("hub API")}
    lists = {(MODEL, "statement.legacy", "extra_lists"): legacy_json("tags")}
    found = classes(remote_sweep, {**table, **lists}, {**table, **head})
    assert ("UNEXPLAINED", fld) in found
    assert [c for c, _ in found if c in ("key-singular", "table-part")] == []


def test_a_part_written_where_its_run_leaves_it_out(
    remote_sweep: dict[str, ModuleType],
) -> None:
    table = {(MODEL, "statement.legacy", "extra_data"): legacy_json("hub API")}
    key = (MODEL, "statement.field", "extra_data.hf.library_name")
    card = {key: claim_json("README.md", "card", "#/library_name")}
    api = {(MODEL, "statement.field", "extra_data.hf.sha"): api_json("#/sha")}
    run = "case/annotation-minimal"
    # A transparent part written at minimal; a part the full run lacks.
    found = classes(remote_sweep, table, {**table, **card}, run, card)
    assert found == [("UNEXPLAINED", "extra_data.hf.library_name")]
    assert classes(remote_sweep, table, {**table, **api}, run, {}) == [
        ("UNEXPLAINED", "extra_data.hf.sha")
    ]
    assert classes(remote_sweep, table, {**table, **api}, run, api) == [
        ("table-part", "extra_data.hf.sha")
    ]
    # A list's registry part with no base entry of the table: kept at
    # minimal (step 6 Q7 A); at full, or beside the table's entry, not.
    lists = {(MODEL, "statement.field", "extra_list.hf.arxiv"): api_json("#/tags")}
    assert classes(remote_sweep, {}, lists, run, lists) == [
        ("kept-at-minimal", "extra_list.hf.arxiv")
    ]
    lost = [("UNEXPLAINED", "extra_list.hf.arxiv")]
    assert classes(remote_sweep, {}, lists) == lost
    held = {(MODEL, "statement.legacy", "extra_lists"): legacy_json("tags")}
    assert ("UNEXPLAINED", "extra_list.hf.arxiv") in classes(
        remote_sweep, held, {**held, **lists}, run, lists
    )


LICENCE = "model card YAML (license)"


def test_one_claim_stands_for_one_base_entry(
    remote_sweep: dict[str, ModuleType],
) -> None:
    entry = legacy_json(LICENCE)
    base = {
        (MODEL, "statement.legacy", "license"): entry,
        (MODEL, "statement.legacy", "license #2"): entry,
    }
    claim = claim_json("README.md", "card", "#/license", method="parsed")
    head = {(MODEL, "statement.field", "license"): claim}
    assert classes(remote_sweep, base, head) == [
        ("UNEXPLAINED", "license"),
        ("claim-form", "license"),
    ]
    # Two claims for two entries: both explained.
    two = {**head, (MODEL, "statement.field", "license #2"): claim}
    assert classes(remote_sweep, base, two) == [("claim-form", "license")] * 2
    # A second claim beside the one matched is not hidden by the match.
    one = {(MODEL, "statement.legacy", "license"): entry}
    assert classes(remote_sweep, one, two) == [
        ("UNEXPLAINED", "license"),
        ("claim-form", "license"),
    ]
    # Left out of a comment: one reference claim stands for one entry.
    said = f"Source: {HUB} | Field: {LICENCE}"
    comment = {
        (MODEL, "comment.v1", "license"): said,
        (MODEL, "comment.v1", "license #2"): said,
    }
    plain = claim_json("README.md", "card", "#/license")
    reference = {(MODEL, "statement.field", "license"): plain}
    found = classes(remote_sweep, comment, {}, "case/comment-full", reference)
    assert found == [("UNEXPLAINED", "license"), ("transparent-omitted", "license")]


@pytest.mark.parametrize("facet", ["asserter", "basis"])
def test_a_moved_claim_must_say_who_and_on_what_basis(
    remote_sweep: dict[str, ModuleType], facet: str
) -> None:
    base = {(MODEL, "statement.legacy", "name"): legacy_json("model_id")}
    claim = {k: v for k, v in json.loads(api_json("#/id")).items() if k != facet}
    head = {(MODEL, "statement.field", "name"): json.dumps(claim)}
    assert ("claim-form", "name") not in classes(remote_sweep, base, head)
    # Changed in place with the facet gone from both: not the claim form.
    key = (MODEL, "statement.field", "parameter_count")
    before = {k: v for k, v in claim.items() if k != "location"}
    before.update(source=HUB, location="model_info safetensors.total")
    after = {**before, "source": "Hugging Face Hub API", "location": "#/safetensors"}
    changed = classes(remote_sweep, {key: json.dumps(before)}, {key: json.dumps(after)})
    assert changed == [("UNEXPLAINED", "parameter_count")]


def _empty(claim: str, facet: str) -> str:
    """*claim* with *facet* empty."""
    return json.dumps({**json.loads(claim), facet: ""})


FACETS = pytest.mark.parametrize("facet", ["asserter", "basis"])


@FACETS
def test_a_table_part_must_say_who_and_on_what_basis(
    remote_sweep: dict[str, ModuleType], facet: str
) -> None:
    table = {(MODEL, "statement.legacy", "extra_data"): legacy_json("hub API")}
    part = (MODEL, "statement.field", "extra_data.hf.author")
    head = {**table, part: _empty(api_json("#/author"), facet)}
    assert classes(remote_sweep, table, head) == [
        ("UNEXPLAINED", "extra_data.hf.author")
    ]


@FACETS
def test_a_list_part_must_say_who_and_on_what_basis(
    remote_sweep: dict[str, ModuleType], facet: str
) -> None:
    lists = {(MODEL, "statement.legacy", "extra_lists"): legacy_json("tags")}
    arxiv = (MODEL, "statement.field", "extra_list.hf.arxiv")
    found = classes(remote_sweep, lists, {arxiv: _empty(api_json("#/tags"), facet)})
    assert ("key-singular", "extra_lists") not in found


@FACETS
def test_a_claim_kept_at_minimal_must_say_who_and_on_what_basis(
    remote_sweep: dict[str, ModuleType], facet: str
) -> None:
    head = {(MODEL, "statement.field", "version"): _empty(api_json("#/sha"), facet)}
    run = "case/annotation-minimal"
    assert classes(remote_sweep, {}, head, run, head) == [("UNEXPLAINED", "version")]


def test_the_invocation_claim_names_the_cases_model_only(
    remote_sweep: dict[str, ModuleType],
) -> None:
    run = "hub-offline-variable/annotation-minimal"
    said = {
        "source": "command line",
        "kind": "config",
        "location": "target",
        "asserter": "sbom-author",
        "basis": "declared",
    }
    head = {(MODEL, "statement.field", "name"): json.dumps(said)}
    assert classes(remote_sweep, {}, head, run) == [("invocation-claim", "name")]
    other = {("ai_AIPackage other/model", "statement.field", "name"): json.dumps(said)}
    assert classes(remote_sweep, {}, other, run) == [("UNEXPLAINED", "name")]
    # A case that types no Hub id names no model.
    assert classes(remote_sweep, {}, head, "hub-x/annotation-minimal") == [
        ("UNEXPLAINED", "name")
    ]
