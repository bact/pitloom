# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The tables of the remote-route sweep (``scripts/content_sweep
--remote``) and the records it reads out of a run.

See also: ``test_content_sweep_remote_classify.py`` (the classes).
"""

import json
from types import ModuleType
from typing import Any

import pytest

from pitloom.core.run_settings import seconds_text

pytestmark = pytest.mark.platform

HUB = "Hugging Face Hub"
API = "Hugging Face Hub API"
ID = "https://spdx.org/spdxdocs/x"


def test_every_class_but_unexplained_cites_a_ruling(
    remote_sweep: dict[str, ModuleType],
) -> None:
    rules = remote_sweep["_cs_remote_rules"]
    assert rules.CLASSES[0] == "UNEXPLAINED"
    assert rules.CLASSES[1:] == tuple(rules.RULINGS)
    assert len(set(rules.CLASSES)) == len(rules.CLASSES)
    for cited in rules.RULINGS.values():
        assert cited.startswith(
            ("step 3", "step 4", "step 5", "step 6", "step 8", "owner", "follows")
        )


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ('{"source": "a"}', [{"source": "a"}]),
        ('[{"source": "a"}, 3, {"source": "b"}]', [{"source": "a"}, {"source": "b"}]),
        ("Source: a | Kind: card", [{"source": "a", "kind": "card"}]),
        (
            "Source: a | Field: model card",
            [{"source": "a", "field": "model card", "location": "model card"}],
        ),
        ("3", [{"": "3"}]),
    ],
    ids=["record", "list", "string", "todays-form", "neither"],
)
def test_claims_of_text(
    remote_sweep: dict[str, ModuleType], text: str, expected: list[dict[str, str]]
) -> None:
    assert remote_sweep["_cs_remote_rules"].claims_of_text(text) == expected


@pytest.mark.parametrize(
    ("location", "kind", "source", "pointer"),
    [
        ("model card YAML (datasets)", "card", "README.md", "#/datasets/1"),
        ("dataset card", "card", "README.md", ""),
        ("model_info tags (dataset:*)", "registry", API, "#/tags/10"),
        ("dataset_info author", "registry", API, "#/author"),
        ("model_info sha", "registry", API, "#/sha"),
        ("model_info last_modified", "registry", API, "#/lastModified"),
        ("model_info gguf.total", "registry", API, "#/gguf/total"),
        ("config.json (model_type)", "repository", "config.json", "#/model_type"),
        ("generation.top_p", "repository", "generation_config.json", "#/top_p"),
    ],
)
def test_same_source_by_row(
    remote_sweep: dict[str, ModuleType],
    location: str,
    kind: str,
    source: str,
    pointer: str,
) -> None:
    rules = remote_sweep["_cs_remote_rules"]
    base = {"source": HUB, "location": location}
    head: dict[str, Any] = {"kind": kind, "source": source}
    if pointer:
        head["location"] = pointer
    assert rules.same_source(base, head)
    assert not rules.same_source(base, {**head, "kind": "manifest"})
    assert not rules.same_source(base, {**head, "source": "another"})
    assert not rules.same_source({**base, "source": "PyPI"}, head)
    if pointer:
        # The pointer must be stated, and be the row's.
        assert not rules.same_source(base, {"kind": kind, "source": source})
        assert not rules.same_source(base, {**head, "location": "#/other"})


def test_same_source_of_the_index(remote_sweep: dict[str, ModuleType]) -> None:
    rules = remote_sweep["_cs_remote_rules"]
    api = {"kind": "registry", "source": "PyPI JSON API"}
    file_url = {**api, "location": "#/urls/0/url"}
    version = {**api, "location": "#/info/version"}
    assert rules.same_source({"source": "PyPI", "value": "u"}, file_url)
    assert not rules.same_source({"source": "PyPI", "value": "u"}, version)
    assert rules.same_source({"source": "PyPI JSON API", "value": "1"}, version)
    assert not rules.same_source({"source": "wheel filename"}, version)


@pytest.mark.parametrize(
    ("location", "pointer", "expected"),
    [
        ("#/id", "#/id", True),
        ("#/tags/3", "#/tags", True),
        (["#/pipeline_tag", "#/tags"], "#/tags", True),
        ("#/pipeline_tag, #/tags/1", "#/tags", True),
        ("#/urls/0/url", "#/urls", True),
        (None, "", True),
        # A pointer that only holds the row's as a substring is another.
        ("#/identity", "#/id", False),
        ("#/x#/id", "#/id", False),
        ("#/tagsx", "#/tags", False),
        (None, "#/id", False),
        # A description has no location: a claim that states one is another.
        ("#/description", "", False),
    ],
    ids=[
        "equal",
        "below",
        "list",
        "comment-list",
        "urls",
        "none",
        "prefix",
        "inside",
        "suffix",
        "absent",
        "not-none",
    ],
)
def test_a_pointer_is_equal_or_below_never_a_substring(
    remote_sweep: dict[str, ModuleType], location: Any, pointer: str, expected: bool
) -> None:
    assert remote_sweep["_cs_remote_rules"].at_pointer(location, pointer) is expected


def test_a_part_of_a_table_has_its_own_source(
    remote_sweep: dict[str, ModuleType],
) -> None:
    rules = remote_sweep["_cs_remote_rules"]
    said = {"asserter": "originator", "basis": "declared"}
    api = {**said, "kind": "registry", "source": API}
    card = {**said, "kind": "card", "source": "README.md"}
    assert rules.part_source("extra_data.hf.author", {**api, "location": "#/author"})
    assert rules.part_source("extra_list.hf.arxiv", {**api, "location": "#/tags"})
    assert rules.part_source(
        "extra_data.hf.base_model", {**card, "location": "#/base_model/0"}
    )
    relation = "extra_data.hf.base_model_relation"
    assert rules.part_source(relation, {**api, "location": "#/tags/2"})
    assert rules.part_source(relation, {**card, "location": "#/base_model_relation"})
    assert not rules.part_source(relation, {**card, "location": "#/tags"})
    # Another source, pointer or kind; a part the reader does not write.
    assert not rules.part_source(
        "extra_data.hf.author", {**card, "location": "#/author"}
    )
    assert not rules.part_source("extra_data.hf.author", {**api, "location": "#/sha"})
    assert not rules.part_source("extra_list.hf.tags", {**api, "location": "#/tags"})
    assert not rules.part_source("extra_data.hf.other", {**api, "location": "#/x"})
    # A part's claim that does not say who asserts it, or on what basis.
    full = {**api, "location": "#/author", "asserter": "x", "basis": "declared"}
    assert rules.part_source("extra_data.hf.author", full)
    for facet in ("asserter", "basis"):
        assert not rules.part_source("extra_data.hf.author", {**full, facet: ""})


def test_is_complete_needs_asserter_and_basis(
    remote_sweep: dict[str, ModuleType],
) -> None:
    rules = remote_sweep["_cs_remote_rules"]
    claim = {"asserter": "originator", "basis": "declared", "kind": "card"}
    assert rules.is_complete(claim)
    assert not rules.is_complete({k: v for k, v in claim.items() if k != "basis"})
    assert not rules.is_complete({k: v for k, v in claim.items() if k != "asserter"})


def test_the_invocation_claim_is_written_for_a_hub_models_name_only(
    remote_sweep: dict[str, ModuleType],
) -> None:
    place = remote_sweep["_cs_remote_rules"].invocation_place
    model, target = "ai_AIPackage sweep/full", "sweep/full"
    hub_id = {"source": HUB, "location": "model_id"}
    assert place("hub-moved/annotation-full", model, hub_id, target)
    assert place("hub-401/comment-minimal", model, None, target)
    assert place("hub-401/comment-full", model, {**hub_id, "field": "model_id"}, target)
    assert place("hub-401/comment-full", f"{model} (model)", None, target)
    # Another route, element, model or entry replaced; no target.
    run = "hub-full/annotation-full"
    assert not place("git-model-file/annotation-full", model, None, target)
    assert not place("pypi-yanked/annotation-full", model, None, target)
    assert not place(run, "software_Package demo", None, target)
    assert not place(run, "ai_AIPackage other/model", None, target)
    assert not place(run, f"{model}x", None, target)
    assert not place(run, model, None, None)
    assert not place(run, model, {"source": "PyPI"}, target)
    other = {**hub_id, "location": "model card YAML (model_name)"}
    assert not place(run, model, other, target)


def test_the_error_a_refusal_replaces(remote_sweep: dict[str, ModuleType]) -> None:
    replaces = remote_sweep["_cs_remote_rules"].replaces
    page = "https://pypi.org/project/" + "a" * 30 + "/"
    refusal = f"ERROR: loom wheel: URL={page}: longer than 2048 [pypi-url-invalid]"
    quoted = f"ERROR: loom wheel: URL='{page}': holds an invisible [pypi-url-invalid]"
    # The same code, the same URL, or the project of that page.
    assert replaces("ERROR: loom wheel: URL=x: not valid [pypi-url-invalid]", refusal)
    assert replaces(
        f"ERROR: loom wheel: URL='{page}': gone [release-not-found]", quoted
    )
    project = "ERROR: loom wheel: PYPI=" + "a" * 30 + ": no such [release-not-found]"
    assert replaces(project, refusal)
    # Another code and another address: not replaced.
    assert not replaces("ERROR: loom wheel: URL=y: gone [release-not-found]", refusal)
    assert not replaces(
        "ERROR: loom wheel: PYPI=b: no such [release-not-found]", refusal
    )
    assert not replaces("ERROR: something else [hub-unreachable]", refusal)
    assert not replaces("ERROR: no code at all", "ERROR: no code, no URL")


def test_the_invocation_claim_is_exact(remote_sweep: dict[str, ModuleType]) -> None:
    rules = remote_sweep["_cs_remote_rules"]
    claim = dict(rules.INVOCATION_CLAIM)
    assert rules.is_invocation(claim)
    assert not rules.is_invocation({**claim, "rule": "latest"})
    assert not rules.is_invocation({**claim, "kind": "caller"})
    assert not rules.is_invocation({k: v for k, v in claim.items() if k != "basis"})


def test_transparent_is_a_plain_read_of_a_card_or_a_file(
    remote_sweep: dict[str, ModuleType],
) -> None:
    rules = remote_sweep["_cs_remote_rules"]
    plain = {"asserter": "originator", "basis": "declared", "kind": "card"}
    assert rules.is_transparent(plain)
    assert rules.is_transparent({**plain, "kind": "repository"})
    assert not rules.is_transparent({**plain, "kind": "registry"})
    assert not rules.is_transparent({**plain, "kind": "manifest"})
    assert not rules.is_transparent({**plain, "technique": "first-paragraph"})
    assert not rules.is_transparent({**plain, "asserter": "other-party"})


def test_the_new_refusals(remote_sweep: dict[str, ModuleType]) -> None:
    rules = remote_sweep["_cs_remote_rules"]
    head = "ERROR: loom wheel: URL=https://pypi.org/project/x/: "
    code = " [pypi-url-invalid]"
    invisible = "holds an invisible or control character; type the address without it"
    long = "longer than 2048 characters, its query and fragment aside; give x"
    assert rules.is_refusal(head + invisible + code)
    assert rules.is_refusal(head + long + code)
    assert not rules.is_refusal(head + invisible + " [another-code]")
    assert not rules.is_refusal(head + "holds user information" + code)
    assert not rules.is_refusal("WARNING" + (head + long + code)[5:])


def test_a_source_outcome_needs_its_four_facets(
    remote_sweep: dict[str, ModuleType],
) -> None:
    rules = remote_sweep["_cs_remote_rules"]
    text = "Source: README.md | Kind: card | Outcome: refused | Reason: over-limit"
    assert rules.is_outcome(text)
    assert rules.is_outcome(f"Source outcome/1: {text}")
    assert not rules.is_outcome(text.replace("refused", "read"))
    assert not rules.is_outcome(text.replace(" | Reason: over-limit", ""))


# --- the records -----------------------------------------------------------


def _annotation(number: int, subject: str, statement: Any) -> dict[str, Any]:
    return {
        "type": "Annotation",
        "spdxId": f"{ID}#Annotation-{number}",
        "subject": subject,
        "annotationType": "other",
        "statement": statement if isinstance(statement, str) else json.dumps(statement),
        "creationInfo": "_:c",
    }


def _document() -> dict[str, Any]:
    model, run = f"{ID}#model", f"{ID}#sbom"
    fields = {
        "kind": "fields",
        "schema": 2,
        "field": {"name": {"source": API, "kind": "registry"}},
        "legacy": {"licence": {"source": HUB}},
        "source_outcome": ["Source: a | Kind: card | Outcome: failed | Reason: r"],
    }
    comment = (
        "Metadata provenance: name: Source: Hugging Face Hub | Field: model_id\n"
        "Metadata provenance/2: version: Source: b | Kind: registry\n"
        "Source outcome/1: Source: a | Kind: card | Outcome: failed | Reason: r"
    )
    return {
        "@graph": [
            "not an element",
            {
                "type": "ai_AIPackage",
                "spdxId": model,
                "name": "sweep/full",
                "comment": comment,
                "creationInfo": "_:c",
                "software_size": 3,
                "verifiedUsing": [{"relatedTo": f"{ID}#Annotation-7"}],
            },
            {"type": "ai_AIPackage", "spdxId": f"{ID}#a", "name": "twin"},
            {"type": "ai_AIPackage", "spdxId": f"{ID}#b", "name": "twin"},
            {"type": "software_Sbom", "spdxId": run, "comment": ["no text"]},
            {"type": "CreationInfo", "@id": "_:c", "created": "2026-01-01T00:00:00Z"},
            _annotation(1, model, fields),
            _annotation(2, model, {"kind": "fields", "field": {"name": {"x": 1}}}),
            _annotation(3, run, {"kind": "run", "setting": {"hub_timeout": "30 s"}}),
            _annotation(4, model, {"kind": "artifact-metadata", "file": {"a": 1}}),
            _annotation(5, model, {"kind": "other", "note": "n"}),
            _annotation(6, f"{ID}#unknown", "not JSON"),
        ]
    }


def test_document_records(remote_sweep: dict[str, ModuleType]) -> None:
    records = remote_sweep["_cs_remote_records"].document_records(_document())
    model = "ai_AIPackage sweep/full"
    outcome = "Source: a | Kind: card | Outcome: failed | Reason: r"
    expected = {
        (model, "element", ""): "present",
        (model, "statement", "kind"): "fields",
        (model, "statement", "kind #2"): "fields",
        (model, "statement", "schema"): "2",
        (
            model,
            "statement.field",
            "name",
        ): f'{{"kind": "registry", "source": "{API}"}}',
        (model, "statement.field", "name #2"): '{"x": 1}',
        (model, "statement.legacy", "licence"): f'{{"source": "{HUB}"}}',
        (model, "statement.source_outcome", outcome): "present",
        (model, "metadata.file", "a"): "1",
        (model, "metadata", "kind"): "artifact-metadata",
        (model, "statement.other", "kind"): "other",
        (model, "statement.other", "note"): "n",
        (model, "comment.v1", "name"): "Source: Hugging Face Hub | Field: model_id",
        (model, "comment.v2", "version"): "Source: b | Kind: registry",
        (model, "comment.line", f"Source outcome/1: {outcome}"): "present",
        (model, "prop", "name"): "sweep/full",
        (model, "prop", "type"): "ai_AIPackage",
        (model, "prop", "software_size"): "3",
        # An Annotation's number moves when another is added: left out.
        (model, "prop", "verifiedUsing"): '[{"relatedTo": "<annotation>"}]',
        ("run", "run", "kind"): "run",
        ("run", "run.setting", "hub_timeout"): "30 s",
        ("software_Sbom sbom", "prop", "comment"): '["no text"]',
        ("CreationInfo _:c", "prop", "created"): "2026-01-01T00:00:00Z",
        (f"{ID}#unknown", "statement.text", ""): "null",
    }
    for key, text in expected.items():
        assert records.get(key) == text, key
    # Two elements of one type and name are told apart by their ids.
    assert ("ai_AIPackage twin (a)", "element", "") in records
    assert ("ai_AIPackage twin (b)", "element", "") in records
    # Each Annotation's own properties, by subject, a repeat numbered.
    assert records[(f"Annotation of {model}", "prop", "annotationType #4")] == "other"
    assert not [key for key in records if "spdxId" in key or "creationInfo" in key]


def test_run_records_with_and_without_an_sbom(
    remote_sweep: dict[str, ModuleType],
) -> None:
    run_files = remote_sweep["_cs_diff"].RunFiles
    read = remote_sweep["_cs_remote_records"].run_records
    sbom = json.dumps(_document()).encode("ascii")
    records = read(run_files(0, b"SBOM=x\n", b"INFO: a\nINFO: a\n", sbom))
    assert records[("sbom", "written", "")] == "yes"
    assert records[("exit", "status", "")] == "0"
    assert records[("stdout", "line", "SBOM=x")] == "present"
    # A line said twice is two records.
    assert ("stderr", "line", "INFO: a #2") in records
    failed = read(run_files(1, b"", b"ERROR: no\n", None))
    assert failed == {
        ("sbom", "written", ""): "no",
        ("stderr", "line", "ERROR: no"): "present",
        ("exit", "status", ""): "1",
    }
    assert read(run_files(0, b"", b"", b"{}"))[("sbom", "written", "")] == "no"


@pytest.mark.parametrize("seconds", [30.0, 0.5, 1e-5, 1234567.0, 0.25, 120.0])
def test_the_rule_writes_a_time_as_pitloom_does(
    remote_sweep: dict[str, ModuleType], seconds: float
) -> None:
    """Drift guard: the rule's form of a time is the run record's."""
    rules = remote_sweep["_cs_remote_rules"]
    assert rules.seconds_text(seconds) == seconds_text(seconds)
