# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""Work once repeated for each file, model or author is done once: each test
counts the calls of the step that would be repeated, never the seconds, and that the
result is the one of the longer way."""

# pylint: disable=missing-function-docstring,protected-access

from __future__ import annotations

import string
from collections import Counter
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom.assemble.spdx3 import _fragments_generated as generated
from pitloom.assemble.spdx3 import _fragments_props as props
from pitloom.assemble.spdx3 import _fragments_unify as unify
from pitloom.assemble.spdx3._fragments_model_names import ModelNames
from pitloom.assemble.spdx3._license_package_claims import with_stated_licences
from pitloom.core import claim as cm
from pitloom.core import provenance
from pitloom.core._ai_model_format import AiModelFormat
from pitloom.core.claim.entry import ClaimEntry
from pitloom.core.claim_entry import claims_entry
from pitloom.core.dataset_metadata import FurtherLicences
from pitloom.core.document import DocumentModel
from pitloom.core.project import ProjectMetadata
from pitloom.core.untrusted_text import DISPLAY_CONTROLS
from pitloom.export.spdx3_json import Spdx3JsonExporter, sha256_hash
from pitloom.extract import _license_classify, env
from pitloom.extract import _license_resolve as resolve
from pitloom.extract._model_licence_conflict import declared_licences_record
from pitloom.id_registry import IdRegistry, _mints
from pitloom.id_registry._counters import RESERVE_CEILING
from pitloom.id_registry._types import RegistryEntry
from tests._assembling import build_deployed
from tests._author_routes import CREATED

_NS = "https://spdx.org/spdxdocs/base"

pytestmark = pytest.mark.platform


def _counted(monkeypatch: pytest.MonkeyPatch, owner: Any, name: str) -> Counter[str]:
    """How often the function *name* of *owner* is called from here on."""
    calls: Counter[str] = Counter()
    original: Callable[..., Any] = getattr(owner, name)

    def counting(*args: Any, **kwargs: Any) -> Any:
        calls[name] += 1
        return original(*args, **kwargs)

    monkeypatch.setattr(owner, name, counting)
    return calls


def _exporter(*objects: spdx3.SHACLObject) -> Spdx3JsonExporter:
    exporter = Spdx3JsonExporter()
    for obj in objects:
        exporter.object_set.add(obj)
    return exporter


def test_generate_reads_the_table_once_for_all_its_files(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    for number in range(30):
        (tmp_path / f"m{number}.py").write_bytes(b"x = %d\n" % number)
        # A model that is a folder has an entry of its own.
        (tmp_path / f"saved{number}").mkdir()
        (tmp_path / f"saved{number}" / "saved_model.pb").write_bytes(
            b"\x08\x01\x12\x00"
        )
    registry = IdRegistry(namespace=_NS)
    held = registry.register("software_File", "old.py", path=True)
    calls = _counted(monkeypatch, IdRegistry, "reserve_id")
    registry.generate([tmp_path], project_root=tmp_path)
    ids = [entry.spdx_id for entry in registry.elements.values()]
    assert len(ids) == len(set(ids)) >= 91 and held in ids
    # One table read of each pass, not one for each file.
    assert calls["reserve_id"] < 3 * len(ids)
    assert registry.held_in_pass is None


def test_a_pass_of_mints_keeps_clear_of_held_and_minted_ids() -> None:
    registry = IdRegistry(namespace=_NS)
    first = registry.register("software_File", "a.py", path=True)
    ids = [first]
    with pytest.raises(RuntimeError), _mints.many_mints(registry):
        for name in ("b.py", "c.py"):
            ids.append(registry.register("software_File", name, path=True))
        assert registry.held_in_pass == set(ids)
        raise RuntimeError
    assert registry.held_in_pass is None  # after a failure too
    assert len(set(ids)) == 3


def test_an_id_no_counter_holds_is_not_given_again_in_a_pass(tmp_path: Path) -> None:
    """``a.py`` changes, so its id above the ceiling leaves the table."""
    for name in ("a.py", "y.py", "z.py"):
        (tmp_path / name).write_bytes(name.encode())
    registry = IdRegistry(namespace=_NS, id_counters={"File": RESERVE_CEILING})
    old = f"{_NS}#File-{RESERVE_CEILING + 2}"
    registry.elements["software_File", "a.py"] = RegistryEntry(old, "0" * 64)
    registry.generate([tmp_path], project_root=tmp_path)
    ids = {entry.spdx_id for entry in registry.elements.values()}
    assert len(ids) == 3 and old not in ids


def test_each_annotation_of_the_base_is_looked_at_once(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    objects: list[spdx3.SHACLObject] = []
    for number in range(20):
        model = spdx3.ai_AIPackage(name=f"m{number}")
        model.spdxId = f"{_NS}#M{number}"
        note = spdx3.Annotation(subject=model.spdxId, statement="x")
        note.spdxId = f"{_NS}#N{number}"
        objects += [model, note]
    exporter = _exporter(*objects)
    names = ModelNames(exporter, exporter.object_set.objects)
    calls = _counted(monkeypatch, generated, "_endpoint_id")
    generated.GeneratedValues(names, exporter.object_set.objects)
    assert calls["_endpoint_id"] == 20


def test_an_agent_is_compared_in_full_with_those_of_its_name_only(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    agents = [spdx3.Person(name=f"p{number}") for number in range(30)]
    for number, agent in enumerate(agents):
        agent.spdxId = f"{_NS}#P{number}"
    index = unify._MergeIndex(_exporter(*agents))
    calls = _counted(monkeypatch, unify, "_signature")
    same, stranger = spdx3.Person(name="p7"), spdx3.Person(name="p99")
    namesake = spdx3.Person(name="p7", comment="another")
    assert index.find_structural_duplicate(same) is agents[7]
    assert calls["_signature"] == 2
    assert index.find_structural_duplicate(stranger) is None
    assert calls["_signature"] == 2
    assert index.find_structural_duplicate(namesake) is None


def test_of_two_equal_agents_the_first_kept_is_the_duplicate() -> None:
    agents = [spdx3.Person(name="p"), spdx3.Person(name="p")]
    for number, agent in enumerate(agents):
        agent.spdxId = f"{_NS}#P{number}"
    index = unify._MergeIndex(_exporter(*agents))
    assert index.find_structural_duplicate(spdx3.Person(name="p")) is agents[0]


def test_the_merge_order_reads_the_content_of_equal_keys_only(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    named = [spdx3.Person(name=name) for name in ("c", "b", "a")]
    for number, person in enumerate(named):
        person.spdxId = f"{_NS}#P{number}"
    blank = [sha256_hash(v * 64) for v in ("2", "1", "3")]
    objects = [*named, *blank]
    # By type, then id, then content.
    whole = [blank[1], blank[0], blank[2], *named]
    calls = _counted(monkeypatch, props, "_signature")
    ordered = props.canonical_order(reversed(objects))
    assert [id(o) for o in ordered] == [id(o) for o in whole]
    assert calls["_signature"] == len(blank)


def test_a_licence_stated_again_is_read_once(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = _counted(monkeypatch, resolve, "_operands")
    first = resolve.resolve_value("mit")
    assert first is not None and first.expression == "MIT"
    assert all(resolve.resolve_value("mit") == first for _ in range(20))
    assert calls["_operands"] == 1
    resolve.clear_resolution_cache()
    assert resolve.resolve_value("mit") == first
    assert calls["_operands"] == 2


@pytest.mark.parametrize("form", ["Terms {}", "License :: A{} :: X"])
def test_the_claims_of_many_licences_are_not_compared_in_pairs(
    monkeypatch: pytest.MonkeyPatch, form: str
) -> None:
    """Each licence of a list has its own claim, found by its value: of
    classifiers with one name too."""

    def reads(number: int) -> int:
        texts = [form.format(at) for at in range(number)]
        source = cm.SourceRef(label="README.md", kind=cm.KIND_CARD)
        claims = [
            cm.Claim(
                field=cm.LICENSE_FIELD,
                source=source,
                asserter=cm.ORIGINATOR,
                basis=cm.DECLARED,
                value=text,
            )
            for text in texts
        ]
        entries: dict[str, str] = {cm.LICENSE_FIELD: claims_entry(*claims)}
        further = FurtherLicences(tuple(texts[1:]), "model card")
        with monkeypatch.context() as patch:
            calls = _counted(patch, _license_classify, "classify_license")
            held = with_stated_licences(entries, texts[0], further)
        entry = held[cm.LICENSE_FIELD]
        assert isinstance(entry, ClaimEntry)
        assert len(entry.claims) == number
        return calls["classify_license"]

    assert 0 < reads(40) <= 2 * reads(20)


def test_plain_text_is_the_text_the_escapes_leave_alone(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    marks = [*map(chr, range(0x100)), *sorted(DISPLAY_CONTROLS), "\ud800", "\u2003"]
    texts = ["", *(t for c in marks for t in (c, f"a{c}b", f"{c}a", f"a{c}"))]
    quick = [provenance.sanitize_provenance_text(text) for text in texts]
    monkeypatch.setattr(provenance, "_is_plain", lambda text: False)
    assert quick == [provenance.sanitize_provenance_text(text) for text in texts]
    assert quick != texts and set(string.ascii_letters) < set(quick)


def test_the_plain_text_of_a_subclass_is_a_str() -> None:
    text = provenance.sanitize_provenance_text(AiModelFormat.GGUF)
    assert text.__class__ is str and text == AiModelFormat.GGUF


def test_the_version_of_pipdeptree_is_asked_once_for_each_run(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Of each run, not of the process: a later one may find another."""
    calls: list[str] = []

    def versioned(name: str) -> str:
        calls.append(name)
        return f"{name} {len(calls)}.0"

    monkeypatch.setattr(env, "backend_tool", versioned)
    tree = [
        {"package": {"key": k, "package_name": k, "installed_version": "1"}}
        for k in ("loom-a", "loom-b", "loom-c")
    ]
    for run in (1, 2):
        project = ProjectMetadata(name="root", version="0")
        doc = DocumentModel(project=project, creation_metadata=CREATED)
        sbom = build_deployed(doc, tree, offline=True).to_json()
        assert calls == ["pipdeptree"] * run
        # Name, version and dependency of each package.
        named = f'\\"tool\\":\\"pipdeptree {run}.0\\"'
        assert sbom.count(named) == 3 * len(tree)


def test_the_sources_of_one_licence_are_listed_in_one_pass(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Each source was hashed again for every later one."""

    def hashes(number: int) -> int:
        declared = [
            (value, cm.parse_claim_string(text, field=cm.LICENSE_FIELD).claim)
            for value, source in [("ISC", "c"), *(("MIT", n) for n in range(number))]
            for text in [
                f"Source: {source} | Kind: package-file | Asserter: originator"
                f" | Basis: declared | Value: {value}"
            ]
        ]
        with monkeypatch.context() as patch:
            calls = _counted(patch, cm.Agreeing, "__hash__")
            record = declared_licences_record(declared)
        assert record is not None
        agreed = [len(one.claim.agrees) for one in record.candidates]
        assert sorted(agreed) == [0, number - 1]
        return calls["__hash__"]

    assert 0 < hashes(80) <= 3 * hashes(40)
