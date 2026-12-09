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
        assert cited.startswith(("step 4", "step 5", "step 6", "owner", "follows"))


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
