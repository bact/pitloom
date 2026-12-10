# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The classes of the remote-route sweep (``scripts/content_sweep
--remote``): each class on a seeded difference it explains, and beside it
the nearest difference it must leave unexplained.

See also: ``test_content_sweep_remote_classify_match.py`` (which claim
an entry may be matched to), ``test_content_sweep_remote_rules.py`` (the
tables), ``test_content_sweep_remote_main.py`` (the mode).
"""

import json
from types import ModuleType

import pytest

from tests._remote_sweep_seed import (
    DATA,
    HUB,
    INVOKED,
    MODEL,
    WHEEL,
    api_json,
    claim_json,
    claim_text,
    classes,
    legacy_json,
)

pytestmark = pytest.mark.platform


def test_equal_records_give_no_difference(remote_sweep: dict[str, ModuleType]) -> None:
    records = {(MODEL, "statement.legacy", "name"): legacy_json("model_id")}
    assert not classes(remote_sweep, records, dict(records))


@pytest.mark.parametrize(
    ("fld", "location", "head", "expected"),
    [
        ("name", "model_id", api_json("#/id"), "claim-form"),
        (
            "domain",
            "model card YAML (pipeline_tag)",
            claim_json("README.md", "card", "#/pipeline_tag, #/tags"),
            "claim-form",
        ),
        (
            "type_of_model",
            "config.json (model_type)",
            claim_json("config.json", "repository", "#/model_type"),
            "claim-form",
        ),
        # Another source's kind, label or pointer is not the same source.
        ("name", "model_id", claim_json("README.md", "card", "#/id"), "UNEXPLAINED"),
        ("name", "model_id", api_json("#/author"), "UNEXPLAINED"),
        (
            "architecture",
            "config.json (architectures)",
            claim_json("tokenizer_config.json", "repository", "#/architectures/0"),
            "UNEXPLAINED",
        ),
        ("name", "a location no row takes!", api_json("#/id"), "UNEXPLAINED"),
        # A pointer that holds the row's only as a substring is another.
        ("name", "model_id", api_json("#/identity"), "UNEXPLAINED"),
        ("description", "model card", claim_json("README.md", "card", "#/x"), "U"),
    ],
    ids=[
        "api",
        "card",
        "file",
        "kind",
        "pointer",
        "label",
        "no-row",
        "substring",
        "description-at",
    ],
)
def test_a_base_entry_and_its_claim_are_one_difference(
    remote_sweep: dict[str, ModuleType],
    fld: str,
    location: str,
    head: str,
    expected: str,
) -> None:
    base = {(MODEL, "statement.legacy", fld): legacy_json(location)}
    found = classes(remote_sweep, base, {(MODEL, "statement.field", fld): head})
    if expected == "claim-form":
        assert found == [("claim-form", fld)]
    else:
        # The entry is unexplained, and so is the claim left unmatched.
        assert found == [("UNEXPLAINED", fld), ("UNEXPLAINED", fld)]


def test_a_renamed_key_and_a_numbered_key_are_matched(
    remote_sweep: dict[str, ModuleType],
) -> None:
    base = {
        (WHEEL, "statement.legacy", "release_version"): json.dumps(
            {"source": "PyPI JSON API", "value": "1.0.0"}
        )
    }
    head = {
        (WHEEL, "statement.field", "version #2"): claim_json(
            "PyPI JSON API", "registry", "#/info/version"
        )
    }
    assert classes(remote_sweep, base, head) == [("claim-form", "release_version")]


def test_an_entry_of_todays_form_added_or_changed_is_unexplained(
    remote_sweep: dict[str, ModuleType],
) -> None:
    key = (MODEL, "statement.legacy", "name")
    other = (MODEL, "statement.legacy", "licence")
    found = classes(
        remote_sweep,
        {key: legacy_json("model_id")},
        {key: legacy_json("another"), other: legacy_json("x")},
    )
    assert found == [("UNEXPLAINED", "licence"), ("UNEXPLAINED", "name")]


def test_a_lost_entry_with_no_claim_is_unexplained(
    remote_sweep: dict[str, ModuleType],
) -> None:
    base = {(MODEL, "statement.legacy", "name"): legacy_json("model_id")}
    assert classes(remote_sweep, base, {}) == [("UNEXPLAINED", "name")]


@pytest.mark.parametrize(
    ("change", "expected"),
    [
        ({"source": "Hugging Face Hub API", "location": "#/safetensors/total"}, "ok"),
        ({"source": "Hugging Face Hub API", "location": "#/gguf/total"}, ""),
        ({"source": "Hugging Face Hub API", "basis": "declared"}, ""),
    ],
    ids=["label-and-pointer", "another-pointer", "a-facet"],
)
def test_a_claim_changed_in_place_keeps_all_but_label_and_pointer(
    remote_sweep: dict[str, ModuleType], change: dict[str, str], expected: str
) -> None:
    key = (MODEL, "statement.field", "parameter_count")
    before = {
        "asserter": "other-party",
        "basis": "detected",
        "kind": "registry",
        "location": "model_info safetensors.total",
        "source": HUB,
    }
    base = {key: json.dumps(before)}
    head = {key: json.dumps({**before, "location": "#/safetensors/total", **change})}
    cls = "claim-form" if expected else "UNEXPLAINED"
    assert classes(remote_sweep, base, head) == [(cls, "parameter_count")]


def test_two_claims_where_one_stood_is_unexplained(
    remote_sweep: dict[str, ModuleType],
) -> None:
    key = (MODEL, "statement.field", "parameter_count")
    one = json.loads(api_json("#/safetensors/total"))
    found = classes(remote_sweep, {key: json.dumps(one)}, {key: json.dumps([one, one])})
    assert found == [("UNEXPLAINED", "parameter_count")]


@pytest.mark.parametrize("part", ["statement.legacy", "statement.field", "comment.v1"])
def test_an_entry_a_ruling_dropped(
    remote_sweep: dict[str, ModuleType], part: str
) -> None:
    base = {(WHEEL, part, "sha256"): "Source: downloaded file | Value: 00"}
    assert classes(remote_sweep, base, {}) == [("dropped-by-ruling", "sha256")]
    # Still written under another part: not dropped. On another type of
    # element the ruling does not name it.
    still = {(WHEEL, "comment.v2", "sha256"): "Source: x | Kind: registry"}
    assert ("UNEXPLAINED", "sha256") in classes(remote_sweep, base, still)
    other = {(MODEL, part, "sha256"): base[(WHEEL, part, "sha256")]}
    assert classes(remote_sweep, other, {}) == [("UNEXPLAINED", "sha256")]


def test_a_claim_lost_or_added_with_no_rule_is_unexplained(
    remote_sweep: dict[str, ModuleType],
) -> None:
    key = (MODEL, "statement.field", "release_time")
    records = {key: api_json("#/lastModified")}
    assert classes(remote_sweep, records, {}) == [("UNEXPLAINED", "release_time")]
    assert classes(remote_sweep, {}, records) == [("UNEXPLAINED", "release_time")]


def test_the_list_table_has_an_entry_for_each_part(
    remote_sweep: dict[str, ModuleType],
) -> None:
    base = {(MODEL, "statement.legacy", "extra_lists"): legacy_json("model card YAML")}
    part = (MODEL, "statement.field", "extra_list.hf.arxiv")
    head = {part: api_json("#/tags")}
    assert classes(remote_sweep, base, head) == [("key-singular", "extra_lists")]
    # No part's entry: unexplained, unless every part the reference holds
    # is transparent (a comment, or minimal, leaves those out).
    assert classes(remote_sweep, base, {}) == [("UNEXPLAINED", "extra_lists")]
    comment = {(MODEL, "comment.v1", "extra_lists"): "Source: x | Field: y"}
    card = (MODEL, "statement.field", "extra_list.hf.language")
    plain = {card: claim_json("README.md", "card", "#/language")}
    for run in ("case/comment-full", "case/comment-minimal"):
        found = classes(remote_sweep, comment, {}, run, plain)
        assert found == [("key-singular", "extra_lists")]
    # A registry part (kept at minimal, step 6 Q7 A) the head lacks: lost.
    for run in ("case/comment-full", "case/comment-minimal"):
        found = classes(remote_sweep, comment, {}, run, {**plain, **head})
        assert found == [("UNEXPLAINED", "extra_lists")]
    found = classes(remote_sweep, base, {}, "case/annotation-minimal", head)
    assert found == [("UNEXPLAINED", "extra_lists")]
    # The plural key written again is no part.
    plural = {(MODEL, "statement.field", "extra_lists.hf.arxiv"): head[part]}
    assert ("key-singular", "extra_lists") not in classes(remote_sweep, base, plural)


HUB_RUN = "hub-offline-variable/annotation-full"


def test_a_name_taken_from_the_invocation(remote_sweep: dict[str, ModuleType]) -> None:
    base = {(MODEL, "statement.legacy", "name"): legacy_json("model_id")}
    key = (MODEL, "statement.field", "name")
    head = {key: json.dumps(INVOKED)}
    found = classes(remote_sweep, base, head, HUB_RUN)
    assert found == [("invocation-claim", "name")]
    # With no base entry (a minimal run) it is the same class.
    assert classes(remote_sweep, {}, head, HUB_RUN) == [("invocation-claim", "name")]
    # Beside the Hub's own id the claim is unexplained, matched or not.
    hub_id = {(MODEL, "statement.field", "extra_data.hf.model_id"): api_json("#/id")}
    for before in (base, {}):
        found = classes(remote_sweep, before, {**head, **hub_id}, HUB_RUN)
        assert ("UNEXPLAINED", "name") in found
        assert ("invocation-claim", "name") not in found
    # One more facet, or another field: not the invocation's claim.
    more = {key: json.dumps({**INVOKED, "method": "parsed"})}
    assert classes(remote_sweep, {}, more, HUB_RUN) == [("UNEXPLAINED", "name")]
    other = {(MODEL, "statement.field", "version"): json.dumps(INVOKED)}
    assert classes(remote_sweep, {}, other, HUB_RUN) == [("UNEXPLAINED", "version")]


@pytest.mark.parametrize(
    ("run", "element", "entry"),
    [
        ("git-model-file/annotation-full", MODEL, legacy_json("model_id")),
        ("pypi-yanked/annotation-full", WHEEL, legacy_json("model_id")),
        (HUB_RUN, DATA, legacy_json("model_id")),
        (HUB_RUN, MODEL, legacy_json("model card YAML (model_name)")),
        (HUB_RUN, WHEEL, json.dumps({"source": "PyPI JSON API", "value": "x"})),
    ],
    ids=["git-route", "pypi-route", "dataset", "card-entry", "registry-entry"],
)
def test_an_invocation_claim_outside_what_pr_715_writes_is_unexplained(
    remote_sweep: dict[str, ModuleType], run: str, element: str, entry: str
) -> None:
    base = {(element, "statement.legacy", "name"): entry}
    head = {(element, "statement.field", "name"): json.dumps(INVOKED)}
    found = classes(remote_sweep, base, head, run)
    assert ("invocation-claim", "name") not in found
    assert ("UNEXPLAINED", "name") in found
    # Added with no base entry, off the Hub model: the same.
    if element != MODEL or not run.startswith("hub-"):
        assert classes(remote_sweep, {}, head, run) == [("UNEXPLAINED", "name")]


def test_a_dataset_keywords_entry_is_dropped(
    remote_sweep: dict[str, ModuleType],
) -> None:
    base = {(DATA, "statement.legacy", "keywords"): legacy_json("dataset card tags")}
    assert classes(remote_sweep, base, {}) == [("dropped-by-ruling", "keywords")]
    # Still written: unexplained; on a model the ruling does not name it.
    still = {(DATA, "statement.field", "keywords"): claim_json("README.md", "card")}
    assert ("UNEXPLAINED", "keywords") in classes(remote_sweep, base, still)
    model = {(MODEL, "statement.legacy", "keywords"): legacy_json("tags")}
    assert classes(remote_sweep, model, {}) == [("UNEXPLAINED", "keywords")]


def test_a_part_of_the_table_while_the_tables_entry_is_kept(
    remote_sweep: dict[str, ModuleType],
) -> None:
    table = {(MODEL, "statement.legacy", "extra_data"): legacy_json("hub API")}
    part = {(MODEL, "statement.field", "extra_data.hf.author"): api_json("#/author")}
    found = classes(remote_sweep, table, {**table, **part})
    assert found == [("table-part", "extra_data.hf.author")]
    assert classes(remote_sweep, {}, part) == found
    # The table's own entry gone: the part does not stand for it.
    lost = classes(remote_sweep, table, part)
    assert ("table-part", "extra_data.hf.author") not in lost
    assert {cls for cls, _ in lost} == {"UNEXPLAINED"}


def test_a_comment_leaves_a_transparent_claim_out(
    remote_sweep: dict[str, ModuleType],
) -> None:
    base = {
        (MODEL, "comment.v1", "domain"): (
            "Source: Hugging Face Hub | Field: model card YAML (pipeline_tag)"
        )
    }
    key = (MODEL, "statement.field", "domain")
    plain = {key: claim_json("README.md", "card", "#/pipeline_tag")}
    run = "case/comment-full"
    found = classes(remote_sweep, base, {}, run, plain)
    assert found == [("transparent-omitted", "domain")]
    # Not at minimal, not in a statement, not with no reference, not when
    # the reference's claim says how, is of a registry or of another source.
    assert classes(remote_sweep, base, {}, "case/comment-minimal", plain) == [
        ("UNEXPLAINED", "domain")
    ]
    statement = {(MODEL, "statement.legacy", "domain"): legacy_json("model card")}
    assert classes(remote_sweep, statement, {}, "case/annotation-minimal", plain) == [
        ("UNEXPLAINED", "domain")
    ]
    assert classes(remote_sweep, base, {}, run) == [("UNEXPLAINED", "domain")]
    for claim in (
        claim_json("README.md", "card", "#/pipeline_tag", method="parsed"),
        claim_json("README.md", "card", "#/base_model"),
        api_json("#/pipeline_tag"),
    ):
        found = classes(remote_sweep, base, {}, run, {key: claim})
        assert found == [("UNEXPLAINED", "domain")]


CARD_ENTRY = "model card YAML (pipeline_tag)"


@pytest.mark.parametrize(
    ("run", "old", "new"),
    [
        ("case/comment-full", "comment.v1", "comment.v2"),
        ("case/annotation-minimal", "statement.legacy", "statement.field"),
    ],
    ids=["comment", "minimal"],
)
def test_a_transparent_claim_written_where_it_is_left_out(
    remote_sweep: dict[str, ModuleType], run: str, old: str, new: str
) -> None:
    claim = claim_json("README.md", "card", "#/pipeline_tag")
    comment = old == "comment.v1"
    entry = (
        f"Source: {HUB} | Field: {CARD_ENTRY}" if comment else legacy_json(CARD_ENTRY)
    )
    base = {(MODEL, old, "domain"): entry}
    head = {(MODEL, new, "domain"): claim_text(claim) if comment else claim}
    assert classes(remote_sweep, base, head, run) == [("UNEXPLAINED", "domain")]
    # The same in a full statement is the claim form.
    full = {(MODEL, "statement.legacy", "domain"): legacy_json(CARD_ENTRY)}
    head = {(MODEL, "statement.field", "domain"): claim}
    assert classes(remote_sweep, full, head) == [("claim-form", "domain")]


def test_a_claim_kept_at_minimal(remote_sweep: dict[str, ModuleType]) -> None:
    key = (DATA, "statement.field", "version")
    full = {key: api_json("#/sha")}
    kept, lost = [("kept-at-minimal", "version")], [("UNEXPLAINED", "version")]
    for run, part in (
        ("case/annotation-minimal", "statement.field"),
        ("case/comment-minimal", "comment.v2"),
    ):
        text = full[key] if part == "statement.field" else claim_text(full[key])
        head = {(DATA, part, "version"): text}
        assert classes(remote_sweep, {}, head, run, full) == kept
        # Not when the full run lacks the claim, or holds it of another
        # place: minimal keeps a part of what full writes.
        assert classes(remote_sweep, {}, head, run) == lost
        assert classes(remote_sweep, {}, head, run, {}) == lost
        other = {key: api_json("#/id")}
        assert classes(remote_sweep, {}, head, run, other) == lost
        # A field the base holds an entry of is not new.
        held = {(DATA, "comment.v1", "version"): "Source: x"}
        assert classes(remote_sweep, held, {**held, **head}, run, full) == lost
    # At full it has no rule; a transparent claim is not kept at minimal.
    assert classes(remote_sweep, {}, full, reference=full) == lost
    plain = {key: claim_json("README.md", "card", "#/x")}
    assert classes(remote_sweep, {}, plain, "case/annotation-minimal", plain) == lost


def test_a_location_of_several_pointers_is_one_place(
    remote_sweep: dict[str, ModuleType],
) -> None:
    key = (MODEL, "statement.field", "domain")
    several = json.dumps(
        {
            "asserter": "originator",
            "basis": "declared",
            "kind": "card",
            "location": ["#/pipeline_tag", "#/tags"],
            "note": "task names only",
            "source": "README.md",
        }
    )
    head = {
        (MODEL, "comment.v2", "domain"): (
            "Source: README.md | Kind: card | Location: #/pipeline_tag, #/tags | "
            "Asserter: originator | Basis: declared | Note: task names only"
        )
    }
    found = classes(remote_sweep, {}, head, "case/comment-minimal", {key: several})
    assert found == [("UNEXPLAINED", "domain")]  # transparent: not kept
    said = {**json.loads(several), "method": "parsed"}
    head = {key: json.dumps(said)}
    found = classes(remote_sweep, {}, head, "case/annotation-minimal", {key: several})
    assert found == [("kept-at-minimal", "domain")]


@pytest.mark.parametrize(
    ("base_key", "head_key", "expected"),
    [
        ("hyperparameters.hidden_size", "hyperparameter.hidden_size", "key-renamed"),
        ("datasets", "dataset", "key-renamed"),
        # The plural kept, or another key: not the renaming of PR 717.
        ("hyperparameters.hidden_size", "hyperparameters.hidden_size", "UNEXPLAINED"),
        ("datasets", "datasets", "UNEXPLAINED"),
        ("datasets", "data", "UNEXPLAINED"),
    ],
    ids=["prefix", "dataset", "plural-prefix", "plural", "other"],
)
def test_a_key_renamed_singular(
    remote_sweep: dict[str, ModuleType], base_key: str, head_key: str, expected: str
) -> None:
    """A base entry of a key PR 717 made singular and the head's claim of
    the same source under the singular key are one difference."""
    location = {"datasets": "model card YAML (datasets)"}.get(base_key, "hidden_size")
    claim = {
        "datasets": claim_json("README.md", "card", "#/datasets"),
    }.get(base_key, claim_json("config.json", "repository", "#/hidden_size"))
    base = {(MODEL, "statement.legacy", base_key): legacy_json(location)}
    head = {(MODEL, "statement.field", head_key): claim}
    found = classes(remote_sweep, base, head)
    assert found[0][0] == expected


def test_a_renamed_key_on_another_element_is_not_renamed(
    remote_sweep: dict[str, ModuleType],
) -> None:
    """The renaming is of a model's keys only."""
    assert (
        remote_sweep["_cs_remote_rules"].renamed_key("software_Package", "datasets")
        is None
    )
    assert remote_sweep["_cs_remote_rules"].renamed_key("ai_AIPackage", "name") is None
