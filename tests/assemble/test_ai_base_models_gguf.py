# SPDX-FileContributor: Arthit Suriyawongkul
# SPDX-FileCopyrightText: 2026-present Arthit Suriyawongkul
# SPDX-FileType: SOURCE
# SPDX-License-Identifier: Apache-2.0

"""The base models a GGUF file names, drawn: a ``name`` is a display name
(no Hub id, no Hub locator), met with a card's id only by the name
``gguf-py`` writes for it; an entry's ``version`` and ``organization`` are
the stub's version and originator, and tell two base models apart; a
count of 0 beside a card is a statement: the card's are linked and the
difference recorded.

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
from pitloom.core.ai_metadata import AiModelFormat, AiModelFormatInfo, AiModelMetadata
from pitloom.core.base_model_display import BaseDetail, id_to_title
from pitloom.core.creation import CreationMetadata
from tests._assembling import build_model
from tests._author_routes import isolate
from tests.warning_helpers import logged_warnings

from ._base_lineage import lineage, said, stub_packages

pytestmark = pytest.mark.platform  # files written and read

_SPELLING = "model-field-conflict/base-model-spelling"
_REPO = "https://huggingface.co/mistralai/Mistral-7B-v0.1"
_MISTRAL = BaseDetail(False, "v0.1", "Mistralai", repo=True)
_HUB = "https://huggingface.co"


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


def _gguf_py_file(tmp_path: Path, bases: list[str]) -> None:
    """``m.gguf`` as ``gguf-py`` writes it from a card stating *bases*,
    and that card beside it as ``README.md``."""
    gguf = pytest.importorskip("gguf")
    metadata = gguf.metadata.Metadata.apply_metadata_heuristic(
        gguf.metadata.Metadata(name="ft"), model_card={"base_model": bases}
    )
    writer = gguf.GGUFWriter(str(tmp_path / "m.gguf"), "llama")
    metadata.set_gguf_meta_model(writer)
    writer.write_header_to_file()
    writer.write_kv_data_to_file()
    writer.write_tensors_to_file()
    writer.close()
    front = "".join(f"  - {base}\n" for base in bases)
    (tmp_path / "README.md").write_text(f"---\nbase_model:\n{front}---\n", "utf-8")


@pytest.mark.parametrize(
    ("text", "title"),
    [
        ("gpt2", "Gpt2"),
        ("bert-base-uncased", "Bert Base Uncased"),
        ("Mistral-7B-v0.1", "Mistral 7B v0.1"),
        ("t5-small", "T5 Small"),
        (" a--b ", "A B"),
        ("llama-2-7b", "Llama 2 7b"),  # a word starting with a digit kept
        ("DeepSeek-R1-Distill", "DeepSeek R1 Distill"),  # mixed case kept
        ("bert_base-x", "Bert_Base X"),  # str.title, not capitalize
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
    it and naming the package, with its Hub link (the display name stays
    in its claim and the spelling line); the entry's version and
    organization on the stub."""
    isolate(tmp_path, monkeypatch)
    _gguf_py_file(tmp_path, ["gpt2", "bert-base-uncased", "mistralai/Mistral-7B-v0.1"])
    caplog.set_level(logging.INFO, logger="pitloom")
    _loom(monkeypatch, "model", "m.gguf", "--enrich", "-o", "out.json")
    hub = "https://huggingface.co/"
    assert _stubs(_graph(tmp_path / "out.json")) == {
        "gpt2": (None, [], [f"{hub}gpt2"]),
        "bert-base-uncased": (None, [], [f"{hub}bert-base-uncased"]),
        "mistralai/Mistral-7B-v0.1": (
            "v0.1",
            ["Mistralai"],
            [f"{hub}mistralai/Mistral-7B-v0.1"],
        ),
    }
    lines = said(caplog, _SPELLING)
    assert len(lines) == 3
    assert "base model Gpt2 (from m.gguf) is gpt2 (from README.md)" in lines[0]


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
        # A version stated by one route only: one package, the version
        # kept, named by the Hub id in either order.
        (["gpt2", "Gpt2"], {1: BaseDetail(True, "v1")}, [("gpt2", "v1", [])]),
        (["Gpt2", "gpt2"], {0: BaseDetail(True, "v1")}, [("gpt2", "v1", [])]),
        # Two stated versions: two packages; the card names both, adds none.
        (
            ["Gpt2", "Gpt2", "gpt2"],
            {0: BaseDetail(True, "v1"), 1: BaseDetail(True, "v2")},
            [("Gpt2", "v1", []), ("Gpt2", "v2", [])],
        ),
        # A version or organization left out is unknown, in either order.
        (
            ["Base", "Base"],
            {0: BaseDetail(True), 1: BaseDetail(True, "v1")},
            [("Base", "v1", [])],
        ),
        (
            [_REPO, _REPO.lower()],
            {0: BaseDetail(False, repo=True), 1: _MISTRAL},
            [("mistralai/Mistral-7B-v0.1", "v0.1", ["Mistralai"])],
        ),
        (
            ["mistralai/Mistral-7B-v0.1", _REPO, _REPO],
            {1: BaseDetail(False, repo=True), 2: _MISTRAL},
            [("mistralai/Mistral-7B-v0.1", "v0.1", ["Mistralai"])],
        ),
        # Two stated organizations of one URL: two packages.
        (
            [_REPO, _REPO],
            {0: BaseDetail(False, "v1", "A"), 1: BaseDetail(False, "v1", "B")},
            [("mistralai/Mistral-7B-v0.1", "v1", ["A"])]
            + [("mistralai/Mistral-7B-v0.1", "v1", ["B"])],
        ),
        # gguf-py writes GPT2 from the id GPT2, which the Hub takes as gpt2:
        # one package, named by the id.
        (["GPT2", "gpt2"], {0: BaseDetail(True)}, [("gpt2", None, [])]),
        # An organization gguf-py wrote from the owner in another letter
        # case: one package, the least spelling's organization kept.
        (
            ["Phi 2", "PHI 2", "microsoft/phi-2"],
            {
                0: BaseDetail(True, organization="Microsoft"),
                1: BaseDetail(True, organization="MICROSOFT"),
            },
            [("microsoft/phi-2", None, ["MICROSOFT"])],
        ),
        # The owner is written as gguf-py writes it, as the organization.
        (
            ["Mistral 7B v0.1", "mistralai/Mistral-7B-v0.1"],
            {0: BaseDetail(True, organization="Mistralai")},
            [("mistralai/Mistral-7B-v0.1", None, ["Mistralai"])],
        ),
        # A text spelt as a display name of an organization is another.
        (
            ["a@b.org", "a@b.org"],
            {0: BaseDetail(True, organization="X")},
            [("a@b.org", None, ["X"]), ("a@b.org", None, [])],
        ),
        # A display name's stated url meets the card's id.
        (
            ["Display", "org/a"],
            {0: BaseDetail(True, url="https://huggingface.co/org/a")},
            [("org/a", None, [])],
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
        "repo-url-alone",
        "card-then-repo-url-alone",
        "two-organizations",
        "id-case",
        "organization-case",
        "owner-written",
        "exact-with-organization",
        "display-url",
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
    """Ruling 5: the file's 0 is no veto. The card's base models are
    linked, and the conflict record lists the file's "none" and each of
    the card's, said by one ``WARNING:``."""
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
    assert sorted(_stubs(graph)) == ["org/a", "org/b"]
    (statement,) = [
        json.loads(e["statement"])
        for e in graph
        if e.get("type") == "Annotation" and '"candidate"' in e.get("statement", "")
    ]
    assert [
        (c["status"], c["value"], c["source"], c["location"])
        for c in statement["candidate"]
    ] == [
        ("coexisting", "org/a", "README.md", "#/base_model/0"),
        ("coexisting", "org/b", "README.md", "#/base_model/1"),
        ("passed-over", "[]", "m.gguf", "general.base_model.count"),
    ]
    (line,) = said(caplog, "model-field-conflict/card-base-models")
    assert "differ on 2 base model(s)" in line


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


@pytest.mark.parametrize(
    ("name", "base", "detail"),
    [
        ("my model", "my model", BaseDetail(True)),
        ("org/m", "Other", BaseDetail(True, url="https://huggingface.co/org/m")),
        ("acme/my-model", "My Model", BaseDetail(True, organization="Acme")),
        ("acme/my-model", "MY MODEL", BaseDetail(True, organization="ACME")),
        ("Llama 3 8B", "LLAMA 3 8B", BaseDetail(True)),
    ],
    ids=[
        "spelt-alike",
        "stated-url",
        "written-from-the-id",
        "written-in-any-case",
        "no-id-in-another-case",
    ],
)
def test_a_display_name_of_the_model_s_own_draws_no_stub(
    name: str, base: str, detail: BaseDetail
) -> None:
    """A display name is the model's own spelt as its name, by the Hub
    model its stated url names, or as ``gguf-py`` writes it from any ASCII
    letter case of the model's own id (name part and owner, the
    organization): the fold's rule."""
    model = AiModelMetadata(
        name=name, base_models=[base], base_model_details={0: detail}
    )
    assert lineage(model)[0] == []


@pytest.mark.parametrize(
    ("name", "base", "detail"),
    [
        ("my model", "My Model", BaseDetail(True)),
        ("acme/my-model", "my model", BaseDetail(True, organization="ACME")),
    ],
    ids=["other-case", "not-written"],
)
def test_a_display_name_the_fold_keeps_apart_is_no_own_name(
    name: str, base: str, detail: BaseDetail
) -> None:
    """A display name the fold would not join with the model's own name is
    a base model of it, as for any other base model."""
    model = AiModelMetadata(
        name=name, base_models=[base], base_model_details={0: detail}
    )
    assert lineage(model)[0] == [(base, None)]


def test_a_display_name_is_never_dot_warned(caplog: pytest.LogCaptureFixture) -> None:
    """A display name names no Hub model, so a ``..`` in it is no dot
    segment of one."""
    model = AiModelMetadata(
        name="m", base_models=["org/m@../x"], base_model_details={0: BaseDetail(True)}
    )
    assert lineage(model)[0] == [("org/m@../x", None)]
    assert not said(caplog, "model-field-invalid/base-dot-segment")


def test_a_base_model_s_organization_is_escaped_as_the_model_s(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A control character in a GGUF base model's organization is written
    escaped, said in the model's own line."""
    model = AiModelMetadata(
        name="m",
        base_models=["Base"],
        base_model_details={0: BaseDetail(True, organization="Org\x1b[31mX")},
        format_info=AiModelFormatInfo(
            file_name="m.gguf", model_format=AiModelFormat.GGUF
        ),
    )
    creation = CreationMetadata(creators=[], creation_datetime="2026-01-01T00:00:00Z")
    graph = json.loads(build_model(model, creation).to_json())["@graph"]
    assert [e["name"] for e in graph if e["type"] == "Agent"] == ["Org\\u001b[31mX"]
    assert logged_warnings(caplog) == [
        "FORMAT=gguf FILE=m.gguf: invisible or bidi control characters written "
        "as \\uXXXX in model originator name"
    ]


@pytest.mark.parametrize(
    ("bases", "stubs"),
    [
        (["gpt2"], {"gpt2": (None, [], [f"{_HUB}/gpt2"])}),
        (
            ["mistralai/Mistral-7B-v0.1", f"{_REPO}/"],
            {"mistralai/Mistral-7B-v0.1": ("v0.1", ["Mistralai"], [_REPO])},
        ),
    ],
    ids=["one-part-id", "id-and-its-url"],
)
def test_a_gguf_py_file_draws_one_package_per_base_beside_its_card(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    bases: list[str],
    stubs: dict[str, tuple[Any, ...]],
) -> None:
    """A one-part id keeps its Hub id and link beside the display name
    written from it; an entry ``gguf-py`` writes with a ``repo_url`` only
    (it reads no id from a URL ending in ``/``) states no version and no
    organization, which is unknown: one package with the other entry's."""
    isolate(tmp_path, monkeypatch)
    _gguf_py_file(tmp_path, bases)
    _loom(monkeypatch, "model", "m.gguf", "--enrich", "-o", "out.json")
    assert _stubs(_graph(tmp_path / "out.json")) == stubs


def test_a_card_naming_two_releases_adds_none_and_says_so(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """A card's id the display names of two releases are written from
    names each: no package and no edge of its own, one line naming both."""
    caplog.set_level(logging.INFO, logger="pitloom")
    model = AiModelMetadata(
        name="m",
        base_models=["Gpt2", "Gpt2", "gpt2"],
        base_model_details={0: BaseDetail(True, "v1"), 1: BaseDetail(True, "v2")},
    )
    found, exporter = lineage(model)
    assert found == [("Gpt2", None), ("Gpt2", None)]
    assert len(stub_packages(exporter)) == 2
    assert said(caplog, _SPELLING) == [
        "FORMAT=unknown FILE=m: base model gpt2 (from m) names each of "
        "Gpt2 (version v1), Gpt2 (version v2); no package of its own"
    ]


@pytest.mark.parametrize("first", [0, 1], ids=["display-first", "id-first"])
def test_a_fold_keeps_the_hub_id_in_either_order(
    caplog: pytest.LogCaptureFixture, first: int
) -> None:
    """The display name and the card's id it is written from: one package
    named by the id, with its Hub link, the display name in the line."""
    caplog.set_level(logging.INFO, logger="pitloom")
    stated = [("Gpt2", BaseDetail(True, "v1")), ("gpt2", None)]
    if first:
        stated.reverse()
    model = AiModelMetadata(
        name="m",
        base_models=[text for text, _ in stated],
        base_model_details={
            i: detail for i, (_, detail) in enumerate(stated) if detail is not None
        },
    )
    found, exporter = lineage(model)
    assert found == [("gpt2", None)]
    (stub,) = stub_packages(exporter)
    assert stub.software_packageVersion == "v1"
    refs = [ref for ref in stub.externalRef if isinstance(ref, spdx3.ExternalRef)]
    assert [str(loc) for ref in refs for loc in ref.locator] == [f"{_HUB}/gpt2"]
    (line,) = said(caplog, _SPELLING)
    assert "Gpt2" in line and "gpt2" in line
