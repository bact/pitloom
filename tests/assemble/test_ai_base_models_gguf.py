# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The base models a GGUF file names, drawn: a ``name`` is a display name
(no Hub id, no Hub locator), met with a card's id only by the name
``gguf-py`` writes for it; an entry's ``version`` and ``organization`` are
the stub's version and originator, and tell two base models apart; a
count of 0 beside a card is recorded as a conflict.

See also: :mod:`tests.extract.ai_model.test_gguf_base_models` (what the
reader states) and :mod:`tests.assemble.test_ai_base_models_routes` (both
routes of an enrichment).
"""

# pylint: disable=missing-function-docstring

from __future__ import annotations

import json
import logging
import sys
from pathlib import Path
from typing import Any

import pytest
from spdx_python_model.bindings import v3_0_1 as spdx3

from pitloom import __main__
from pitloom.core.ai_metadata import AiModelMetadata
from pitloom.core.base_model_display import BaseDetail, id_to_title
from tests._author_routes import isolate

from ._base_lineage import lineage, said, stub_packages

pytestmark = pytest.mark.platform  # files written and read

_SPELLING = "model-field-conflict/base-model-spelling"


def _loom(monkeypatch: pytest.MonkeyPatch, *argv: str) -> None:
    monkeypatch.setattr(sys, "argv", ["loom", *argv])
    assert __main__.main() == 0


def _graph(path: Path) -> list[dict[str, Any]]:
    graph: list[dict[str, Any]] = json.loads(path.read_text("utf-8"))["@graph"]
    return graph


def _stubs(graph: list[dict[str, Any]]) -> dict[str, tuple[Any, ...]]:
    """Each base model stub by name: its version, the names of its
    originators and its locators."""
    names = {e["spdxId"]: e.get("name") for e in graph if "spdxId" in e}
    return {
        e["name"]: (
            e.get("software_packageVersion"),
            [names[a] for a in e.get("originatedBy", [])],
            [loc for ref in e.get("externalRef", []) for loc in ref.get("locator", [])],
        )
        for e in graph
        if e.get("type") == "ai_AIPackage" and e.get("name") != "ft"
    }


@pytest.mark.parametrize(
    ("text", "title"),
    [
        ("gpt2", "Gpt2"),
        ("bert-base-uncased", "Bert Base Uncased"),
        ("Mistral-7B-v0.1", "Mistral 7B v0.1"),
        ("t5-small", "T5 Small"),
        (" a--b ", "A B"),
    ],
)
def test_the_title_is_the_one_gguf_py_writes(text: str, title: str) -> None:
    """``gguf.metadata.Metadata.id_to_title`` (gguf 0.19.0), compared
    where it is installed."""
    assert id_to_title(text) == title
    metadata = pytest.importorskip("gguf.metadata")
    assert metadata.Metadata.id_to_title(text) == title


def test_a_gguf_py_file_beside_its_card_draws_each_base_once(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A file ``gguf-py`` writes from a card, beside that card: each base
    model one package, the card's id met by the display name written for
    it; the entry's version and organization on the stub."""
    gguf = pytest.importorskip("gguf")
    isolate(tmp_path, monkeypatch)
    card = {"base_model": ["gpt2", "bert-base-uncased", "mistralai/Mistral-7B-v0.1"]}
    metadata = gguf.metadata.Metadata(name="ft")
    metadata = gguf.metadata.Metadata.apply_metadata_heuristic(
        metadata, model_card=card
    )
    writer = gguf.GGUFWriter(str(tmp_path / "m.gguf"), "llama")
    metadata.set_gguf_meta_model(writer)
    writer.write_header_to_file()
    writer.write_kv_data_to_file()
    writer.write_tensors_to_file()
    writer.close()
    front = "".join(f"  - {base}\n" for base in card["base_model"])
    (tmp_path / "README.md").write_text(f"---\nbase_model:\n{front}---\n", "utf-8")
    caplog.set_level(logging.INFO, logger="pitloom")
    _loom(monkeypatch, "model", "m.gguf", "--enrich", "-o", "out.json")
    hub = "https://huggingface.co/mistralai/Mistral-7B-v0.1"
    assert _stubs(_graph(tmp_path / "out.json")) == {
        "Gpt2": (None, [], []),
        "Bert Base Uncased": (None, [], []),
        "mistralai/Mistral-7B-v0.1": ("v0.1", ["Mistralai"], [hub]),
    }
    assert len(said(caplog, _SPELLING)) == 3


@pytest.mark.parametrize(
    ("bases", "details", "stubs"),
    [
        # Two releases and two makers of one name: three packages; the
        # card's name meets the one entry with no organization.
        (
            ["Mistral", "Mistral", "Mistral", "Mistral"],
            {
                0: BaseDetail(True, "v0.1", "Mistral AI"),
                1: BaseDetail(True, "v0.2"),
                2: BaseDetail(True, "v0.1", "Other"),
            },
            [("Mistral", "v0.1", ["Mistral AI"]), ("Mistral", "v0.2", [])]
            + [("Mistral", "v0.1", ["Other"])],
        ),
        # A version stated by one route only: one package, the version kept.
        (["gpt2", "Gpt2"], {1: BaseDetail(True, "v1")}, [("gpt2", "v1", [])]),
        (["Gpt2", "gpt2"], {0: BaseDetail(True, "v1")}, [("Gpt2", "v1", [])]),
        # Two stated versions: two packages; the card meets the first.
        (
            ["Gpt2", "Gpt2", "gpt2"],
            {0: BaseDetail(True, "v1"), 1: BaseDetail(True, "v2")},
            [("Gpt2", "v1", []), ("Gpt2", "v2", [])],
        ),
        # An entry stated with no detail is one release apart from one with.
        (
            ["Base", "Base"],
            {0: BaseDetail(True), 1: BaseDetail(True, "v1")},
            [("Base", None, []), ("Base", "v1", [])],
        ),
        # A name is never read back into an id: no fold, no Hub locator.
        (
            ["org/a", "Org/A"],
            {1: BaseDetail(True)},
            [("Org/A", None, []), ("org/a", None, [])],
        ),
        # A card's text spelt exactly as the display name: one package.
        (["a@b.org", "a@b.org"], {0: BaseDetail(True)}, [("a@b.org", None, [])]),
    ],
    ids=[
        "releases",
        "card-first",
        "file-first",
        "two-versions",
        "none",
        "no-id",
        "spelt-alike",
    ],
)
def test_a_version_and_an_organization_tell_base_models_apart(
    bases: list[str],
    details: dict[int, BaseDetail],
    stubs: list[tuple[str, str | None, list[str]]],
) -> None:
    model = AiModelMetadata(name="m", base_models=bases, base_model_details=details)
    _, exporter = lineage(model)
    agents = {
        o.spdxId: o.name
        for o in exporter.object_set.objects
        if isinstance(o, spdx3.Agent)
    }
    assert [
        (
            str(p.name),
            p.software_packageVersion,
            [agents[str(a)] for a in p.originatedBy],
        )
        for p in stub_packages(exporter)
    ] == stubs


@pytest.mark.parametrize(
    ("detail", "locators"),
    [
        (BaseDetail(True, url="https://example.org/m"), ["https://example.org/m"]),
        (BaseDetail(True), []),
        (None, ["https://huggingface.co/Mistral"]),
    ],
    ids=["stated-url", "display-name", "card-id"],
)
def test_a_display_name_s_locator_is_the_url_it_states(
    detail: BaseDetail | None, locators: list[str]
) -> None:
    details = {} if detail is None else {0: detail}
    model = AiModelMetadata(
        name="m", base_models=["Mistral"], base_model_details=details
    )
    (stub,) = stub_packages(lineage(model)[1])
    refs = [ref for ref in stub.externalRef if isinstance(ref, spdx3.ExternalRef)]
    assert [str(loc) for ref in refs for loc in ref.locator] == locators


def test_a_count_of_0_beside_a_card_records_the_card_s_bases(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    """The file's "none" stands; the card's base models are each a
    candidate passed over in one conflict record, and the ``INFO:``
    stays."""
    gguf = pytest.importorskip("gguf")
    isolate(tmp_path, monkeypatch)
    writer = gguf.GGUFWriter(str(tmp_path / "m.gguf"), "llama")
    writer.add_name("ft")
    writer.add_uint32("general.base_model.count", 0)
    writer.write_header_to_file()
    writer.write_kv_data_to_file()
    writer.write_tensors_to_file()
    writer.close()
    card = "---\nbase_model:\n  - org/a\n  - org/b\n  - org/a\n---\n"
    (tmp_path / "README.md").write_text(card, "utf-8")
    caplog.set_level(logging.INFO, logger="pitloom")
    _loom(monkeypatch, "model", "m.gguf", "--enrich", "-o", "out.json")
    graph = _graph(tmp_path / "out.json")
    assert not _stubs(graph)
    (statement,) = [
        json.loads(e["statement"])
        for e in graph
        if e.get("type") == "Annotation" and "candidates" in e.get("statement", "")
    ]
    assert [c["value"] for c in statement["candidates"]] == ["", "org/a", "org/b"]
    sources = [c["source"] for c in statement["candidates"]]
    assert "Location: general.base_model.count" in sources[0]
    assert "Source: README.md" in sources[1] and "#/base_model/1" in sources[2]
    (line,) = said(caplog, "model-field-conflict/card-base-models")
    assert "names 2 base model(s)" in line


def test_one_spelling_from_a_file_and_its_card_is_not_said(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A display name and a card's name spelt alike are one package, with
    no spelling line: nothing differs to say."""
    caplog.set_level(logging.INFO, logger="pitloom")
    model = AiModelMetadata(
        name="m",
        base_models=["Mistral", "Mistral"],
        base_model_details={0: BaseDetail(True, "v0.1")},
    )
    found, _ = lineage(model)
    assert found == [("Mistral", None)]
    assert not said(caplog, _SPELLING)
